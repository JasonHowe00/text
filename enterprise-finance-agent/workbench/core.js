(function (global) {
  "use strict";

  const C = {};

  C.normalize = function (payload) {
    if (!payload || !Array.isArray(payload.cases)) {
      throw new Error("Workbench requires a result payload with cases");
    }
    return {
      run: payload.run || {},
      anomalies: payload.anomalies || [],
      cases: payload.cases || [],
      routing: payload.routing || [],
      imAlerts: payload.im_alerts || [],
      calibration: payload.calibration || null,
      metricRegistry: payload.metric_registry || null,
      auditEntries: payload.audit_entries || [],
      reasoning: payload.reasoning || null,
    };
  };

  C.initialCaseId = function (normalized) {
    const routed = normalized.routing
      .filter(function (item) { return item.im_alert; })
      .sort(function (a, b) {
        if (a.risk_score !== b.risk_score) return b.risk_score - a.risk_score;
        return a.case_id.localeCompare(b.case_id);
      });
    if (routed.length) return routed[0].case_id;
    if (normalized.cases.length) return normalized.cases[0].case_id;
    return null;
  };

  C.caseView = function (normalized, caseId) {
    const caseObj = normalized.cases.find(function (item) {
      return item.case_id === caseId;
    });
    if (!caseObj) throw new Error("Unknown case: " + caseId);
    const routing = normalized.routing.find(function (item) {
      return item.case_id === caseId;
    }) || null;
    const imAlerts = normalized.imAlerts.filter(function (item) {
      return item.payload && item.payload.case_id === caseId;
    });
    return {
      case: caseObj,
      routing: routing,
      imAlerts: imAlerts,
      primaryRoute: routing ? routing.primary_route : "no_action",
      routes: routing ? routing.routes : [],
      reasons: routing ? routing.reasons : [],
      rootCause: caseObj.primary_root_cause || null,
      contributing: caseObj.contributing_causes || [],
      confidenceScore: caseObj.confidence_score || 0,
      confidenceComponents: caseObj.confidence_components || {},
      findings: caseObj.findings || [],
      evidenceCount: caseObj.evidence_record_count || 0,
      highRisk: !!caseObj.high_risk,
      riskScore: caseObj.risk_score || 0,
      status: caseObj.status || "new",
    };
  };

  C.replayStatus = function (normalized) {
    return {
      deterministicReplay: !!normalized.run.deterministic_replay,
      auditIntegrity:
        !!normalized.run.audit_integrity &&
        (!normalized.calibration || normalized.calibration.audit_integrity !== false),
      entryCount: normalized.auditEntries.length,
      rawSnapshotHash: normalized.run.raw_snapshot_hash || "",
      metricFormula:
        normalized.metricRegistry && normalized.metricRegistry.formula_versions
          ? normalized.metricRegistry.formula_versions.revenue
          : "",
    };
  };

  C.initialWorkbenchState = function (payload, role) {
    const normalized = C.normalize(payload);
    return {
      normalized: normalized,
      caseId: C.initialCaseId(normalized),
      role: role || "investigator",
      decisions: [],
      ownerRole: "investigator",
      reviewedBy: null,
      approvedBy: null,
      lastError: null,
    };
  };

  C.applyAction = function (state, action, role) {
    const actor = role || state.role;
    const step = C._stepFor(action, state);
    const result = C._transition(state, step, actor);
    if (!result.ok) {
      return C._withError(state, result.reason);
    }
    return C._applyStep(state, step, actor);
  };

  C.runApprovalFlow = function (state) {
    const steps = [
      { action: "start", from: "new", to: "investigating", role: "investigator" },
      { action: "propose", from: "investigating", to: "proposed", role: "investigator" },
      { action: "review", from: "proposed", to: "reviewed", role: "reviewer" },
      { action: "approve", from: "reviewed", to: "approved", role: "approver" },
      { action: "action", from: "approved", to: "actioned", role: "approver" },
      { action: "archive", from: "actioned", to: "archived", role: "approver" },
    ];
    let next = state;
    for (let i = 0; i < steps.length; i += 1) {
      const result = C._transition(next, steps[i], steps[i].role);
      if (!result.ok) return C._withError(next, result.reason);
      next = C._applyStep(next, steps[i], steps[i].role);
    }
    return next;
  };

  C.sendBack = function (state, role) {
    const view = C.caseView(state.normalized, state.caseId);
    if (role === "auditor") {
      return C._withError(state, "Auditors are read-only");
    }
    if (role !== "reviewer" && role !== "approver") {
      return C._withError(
        state,
        "Send-back requires reviewer or approver role"
      );
    }
    let step = null;
    if (view.status === "proposed") {
      step = { action: "send_back", from: "proposed", to: "investigating" };
    } else if (view.status === "reviewed") {
      step = { action: "send_back", from: "reviewed", to: "proposed" };
    } else {
      return C._withError(
        state,
        "Case is not in a reversible review state"
      );
    }
    return C._applyStep(state, step, role);
  };

  C.reject = function (state, role) {
    return C.sendBack(state, role);
  };

  C._stepFor = function (action, state) {
    const view = C.caseView(state.normalized, state.caseId);
    if (action === "start" && view.status === "new") {
      return { action: action, from: "new", to: "investigating" };
    }
    if (action === "propose" && view.status === "investigating") {
      return { action: action, from: "investigating", to: "proposed" };
    }
    if (action === "review" && view.status === "proposed") {
      return { action: action, from: "proposed", to: "reviewed" };
    }
    if (action === "approve" && view.status === "reviewed") {
      return { action: action, from: "reviewed", to: "approved" };
    }
    if (action === "action" && view.status === "approved") {
      return { action: action, from: "approved", to: "actioned" };
    }
    if (action === "archive" && view.status === "actioned") {
      return { action: action, from: "actioned", to: "archived" };
    }
    throw new Error("Action " + action + " is not legal for status " + view.status);
  };

  C._transition = function (state, step, actor) {
    const view = C.caseView(state.normalized, state.caseId);
    if (view.status !== step.from) {
      return { ok: false, reason: "Expected " + step.from + ", got " + view.status };
    }
    if (actor === "auditor") {
      return { ok: false, reason: "Auditors are read-only" };
    }
    if (step.action === "review" && actor !== "reviewer" && actor !== "approver") {
      return { ok: false, reason: "Only reviewer or approver can review" };
    }
    if (step.action === "approve") {
      if (actor !== "approver") {
        if (actor === state.reviewedBy) {
          return {
            ok: false,
            reason: "reviewer-approval is not allowed; approval requires a distinct approver",
          };
        }
        return { ok: false, reason: "Only an approver can approve" };
      }
      if (actor === state.ownerRole || actor === state.reviewedBy) {
        return { ok: false, reason: "Self-approval or reviewer-approval is not allowed" };
      }
    }
    return { ok: true };
  };

  C._applyStep = function (state, step, actor) {
    const decisions = state.decisions.concat({
      caseId: state.caseId,
      action: step.action,
      from: step.from,
      to: step.to,
      role: actor,
      ok: true,
    });
    const normalized = C._withCaseStatus(state.normalized, state.caseId, step.to);
    return {
      normalized: normalized,
      caseId: state.caseId,
      role: state.role,
      decisions: decisions,
      ownerRole: state.ownerRole,
      reviewedBy: step.action === "review" ? actor : state.reviewedBy,
      approvedBy: step.action === "approve" ? actor : state.approvedBy,
      lastError: null,
    };
  };

  C._withCaseStatus = function (normalized, caseId, status) {
    return Object.assign({}, normalized, {
      cases: normalized.cases.map(function (item) {
        if (item.case_id !== caseId) return item;
        return Object.assign({}, item, { status: status });
      }),
    });
  };

  C._withError = function (state, reason) {
    return Object.assign({}, state, { lastError: reason });
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = C;
  }
  if (global) {
    global.EastfinWorkbench = C;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
