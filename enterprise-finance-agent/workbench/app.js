(function () {
  "use strict";

  const core = window.EastfinWorkbench;
  let state = null;
  let gateEvent = null;
  let replayResult = null;

  function $(id) {
    return document.getElementById(id);
  }

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function role() {
    return $("role").value || "approver";
  }

  function readFile(file) {
    const reader = new FileReader();
    reader.onerror = function () {
      renderOutput("Unable to read the selected file.");
    };
    reader.onload = function () {
      try {
        loadState(JSON.parse(String(reader.result)));
      } catch (error) {
        renderOutput("Invalid harden artifact: " + error.message);
      }
    };
    reader.readAsText(file);
  }

  function loadState(payload) {
  function loadServerSample() {
    const button = $("load-server-sample");
    if (button) {
      button.disabled = true;
      button.textContent = "Loading sample...";
    }
    fetch("./_harden.example.json")
      .then(function (response) {
        if (!response.ok) {
          throw new Error("HTTP " + response.status + " " + response.statusText);
        }
        return response.json();
      })
      .then(loadState)
      .catch(function (error) {
        renderOutput("Unable to load server sample: " + error.message);
      })
      .finally(function () {
        if (button) {
          button.disabled = false;
          button.textContent = "Load server sample";
        }
      });
  }
    if (!core) {
      renderOutput("Workbench core is missing. Reload with core.js loaded first.");
      return;
    }
    try {
      state = core.initialWorkbenchState(payload, role());
      gateEvent = null;
      replayResult = null;
      render();
    } catch (error) {
      renderOutput("Workbench cannot load this artifact: " + error.message);
    }
  }

  function render() {
    if (!state) {
      reset();
      return;
    }
    renderCaseSelect();
    renderQueue();
    renderDetail();
    renderGate();
    renderEvidence();
    renderReplay();
    renderOutput("Artifact loaded. Select a case and act through the gate flow.");
  }

  function renderCaseSelect() {
    const select = $("case-select");
    select.innerHTML = state.normalized.cases
      .map(function (caseObj) {
        const label = caseObj.case_id + " · " + caseObj.entity + "/" + caseObj.period + "/" + caseObj.segment;
        const selected = caseObj.case_id === state.caseId ? " selected" : "";
        return '<option value="' + esc(caseObj.case_id) + '"' + selected + ">" + esc(label) + "</option>";
      })
      .join("");
  }

  function renderQueue() {
    const rows = state.normalized.cases.map(function (caseObj) {
      const routing = state.normalized.routing.find(function (item) {
        return item.case_id === caseObj.case_id;
      }) || { primary_route: "no_action", risk_score: 0 };
      const badgeClass = routing.primary_route === "im_alert" ? "ok" : routing.primary_route === "active_case" ? "warn" : "";
      return (
        '<tr><td><button class="link" data-select-case="' + esc(caseObj.case_id) + '">' + esc(caseObj.case_id) + "</button></td>" +
        "<td>" + esc(caseObj.entity + "/" + caseObj.period + "/" + caseObj.segment) + "</td>" +
        '<td><span class="badge ' + badgeClass + '">' + esc(routing.primary_route) + "</span></td>" +
        "<td>" + esc(Number(routing.risk_score).toFixed(4)) + "</td>" +
        "<td>" + esc(caseObj.status) + "</td></tr>"
      );
    });
    $("case-queue").querySelector("tbody").innerHTML = rows.join("");
    Array.from(document.querySelectorAll("[data-select-case]")).forEach(function (button) {
      button.addEventListener("click", function () {
        selectCase(button.getAttribute("data-select-case"));
      });
    });
  }

  function renderDetail() {
    const view = core.caseView(state.normalized, state.caseId);
    const facts = [
      ["Case", view.case.case_id],
      ["Scope", view.case.entity + "/" + view.case.period + "/" + view.case.segment],
      ["Status", view.status],
      ["Route", view.primaryRoute],
      ["High risk", String(view.highRisk)],
      ["Risk score", Number(view.riskScore).toFixed(4)],
      ["Root cause", view.rootCause || "not attributed"],
      ["Contributing", view.contributing.join(", ") || "none"],
      ["Confidence", Number(view.confidenceScore).toFixed(4)],
      ["Evidence records", view.evidenceCount],
    ];
    $("case-detail").innerHTML = facts
      .map(function (item) {
        return "<dt>" + esc(item[0]) + "</dt><dd>" + esc(item[1]) + "</dd>";
      })
      .join("");
  }

  function renderGate() {
    const view = core.caseView(state.normalized, state.caseId);
    const detail = $("gate-detail");
    const pre = $("gate-state");
    if (!gateEvent) {
      detail.innerHTML = "<dt>Gate</dt><dd>closed</dd><dt>Required role</dt><dd>reviewer</dd>";
      pre.textContent = "Open a review gate to start the approval path.";
      return;
    }
    const facts = [
      ["Gate", gateEvent.gate],
      ["Status", gateEvent.status],
      ["Required role", gateEvent.required_role],
      ["Decision", gateEvent.decision || "none"],
      ["Resolved", String(!!gateEvent.resolved)],
    ];
    detail.innerHTML = facts
      .map(function (item) {
        return "<dt>" + esc(item[0]) + "</dt><dd>" + esc(item[1]) + "</dd>";
      })
      .join("");
    pre.textContent = JSON.stringify(
      {
        gate: gateEvent,
        decisions: state.decisions,
        currentStatus: view.status,
        reviewedBy: state.reviewedBy,
        approvedBy: state.approvedBy,
      },
      null,
      2
    );
  }

  function renderEvidence() {
    const view = core.caseView(state.normalized, state.caseId);
    $("evidence-summary").innerHTML =
      "<dt>Findings</dt><dd>" + esc(view.findings.length) + "</dd>" +
      "<dt>Evidence records</dt><dd>" + esc(view.evidenceCount) + "</dd>" +
      "<dt>Confidence</dt><dd>" + esc(Number(view.confidenceScore).toFixed(4)) + "</dd>";
    const rows = view.findings.map(function (finding) {
      return (
        "<tr><td>" + esc(finding.finding_id) + "</td>" +
        "<td>" + esc(finding.rule_id) + "</td>" +
        "<td>" + esc(finding.kind) + "</td>" +
        "<td>" + esc(finding.severity) + "</td>" +
        "<td>" + esc(String(finding.is_material)) + "</td>" +
        "<td>" + esc(finding.evidence_record_ids.length) + "</td></tr>"
      );
    });
    $("findings").querySelector("tbody").innerHTML = rows.join("");
  }

  function renderReplay() {
    const status = core.replayStatus(state.normalized);
    const pre = $("replay-output");
    const facts = [
      ["Deterministic replay", String(status.deterministicReplay)],
      ["Audit integrity", String(status.auditIntegrity)],
      ["Audit entries", status.entryCount],
      ["Metric formula", status.metricFormula],
      ["Raw snapshot", status.rawSnapshotHash.slice(0, 12) + "…"],
    ];
    $("replay-detail").innerHTML = facts
      .map(function (item) {
        return "<dt>" + esc(item[0]) + "</dt><dd>" + esc(item[1]) + "</dd>";
      })
      .join("");
    pre.textContent = JSON.stringify(replayResult || status, null, 2);
  }

  function renderOutput(message) {
    $("output").textContent = message || "";
  }

  function reset() {
    state = null;
    gateEvent = null;
    replayResult = null;
    const select = $("case-select");
    select.innerHTML = '<option value="">—</option>';
    $("case-queue").querySelector("tbody").innerHTML = "";
    $("case-detail").innerHTML = "<dt>Case</dt><dd>none</dd>";
    $("gate-detail").innerHTML = "<dt>Gate</dt><dd>closed</dd>";
    $("gate-state").textContent = "";
    $("evidence-summary").innerHTML = "<dt>Findings</dt><dd>0</dd>";
    $("findings").querySelector("tbody").innerHTML = "";
    $("replay-detail").innerHTML = "<dt>Replay</dt><dd>none</dd>";
    $("replay-output").textContent = "";
    renderOutput("Load a harden artifact to begin.");
  }

  function selectCase(caseId) {
    if (!state) return;
    state.caseId = caseId;
    state.decisions = [];
    state.reviewedBy = null;
    state.approvedBy = null;
    state.lastError = null;
    gateEvent = null;
    replayResult = null;
    render();
  }

  function setRole() {
    if (!state) return;
    state.role = role();
    state.lastError = null;
    render();
  }

  function currentRole() {
    return state ? state.role : role();
  }

  function requireRole(required) {
    if (currentRole() === "auditor") {
      state.lastError = "Auditors are read-only at the case gate.";
      render();
      return false;
    }
    if (currentRole() !== required) {
      state.lastError =
        "This action requires " + required + ", got " + currentRole() + ".";
      render();
      return false;
    }
    return true;
  }

  function prepareCase() {
    if (!state) return;
    if (currentRole() === "auditor") {
      requireRole(" ");
      return;
    }
    const view = core.caseView(state.normalized, state.caseId);
    if (view.status === "new") {
      state = core.applyAction(state, "start", "investigator");
      state = core.applyAction(state, "propose", "investigator");
    } else if (view.status === "investigating") {
      state = core.applyAction(state, "propose", "investigator");
    } else {
      state.lastError = "Case is not in a preparable state.";
    }
    render();
  }

  function openReviewGate() {
    if (!state) return;
    if (currentRole() === "auditor") {
      requireRole("reviewer");
      return;
    }
    const view = core.caseView(state.normalized, state.caseId);
    if (view.status === "new" || view.status === "investigating") {
      prepareCase();
      if (state.lastError) return;
    }
    if (core.caseView(state.normalized, state.caseId).status !== "proposed") {
      state.lastError = "Open gate requires a proposed case.";
      render();
      return;
    }
    gateEvent = {
      case_id: state.caseId,
      gate: "case_reviewed",
      required_role: "reviewer",
      status: "open",
      resolved: false,
      opened_at: new Date().toISOString(),
      decision: null,
    };
    render();
    renderOutput("Review gate is open and requires a reviewer.");
  }

  function approveReview() {
    if (!state) return;
    if (!requireRole("reviewer")) return;
    const view = core.caseView(state.normalized, state.caseId);
    if (view.status !== "proposed") {
      state.lastError = "Review approval requires a proposed case.";
      render();
      return;
    }
    state = core.applyAction(state, "review", "reviewer");
    gateEvent = {
      case_id: state.caseId,
      gate: "case_reviewed",
      required_role: "reviewer",
      decision: "approve",
      status: "resolved",
      resolved: true,
      decided_by: "reviewer",
    };
    render();
    renderOutput("Review approved; next gate requires an approver.");
  }

  function approveApproval() {
    if (!state) return;
    if (!requireRole("approver")) return;
    const view = core.caseView(state.normalized, state.caseId);
    if (view.status !== "reviewed") {
      state.lastError = "Approval requires a reviewed case.";
      render();
      return;
    }
    state = core.applyAction(state, "approve", "approver");
    gateEvent = {
      case_id: state.caseId,
      gate: "high_risk_approval",
      required_role: "approver",
      decision: "approve",
      status: "resolved",
      resolved: true,
      decided_by: "approver",
    };
    render();
    renderOutput("Approval granted; case is approved.");
  }

  function actionCase() {
    if (!state) return;
    if (!requireRole("approver")) return;
    const view = core.caseView(state.normalized, state.caseId);
    if (view.status !== "approved") {
      state.lastError = "Action requires an approved case.";
      render();
      return;
    }
    state = core.applyAction(state, "action", "approver");
    render();
    renderOutput("Case actioned.");
  }

  function archiveCase() {
    if (!state) return;
    if (!requireRole("approver")) return;
    const view = core.caseView(state.normalized, state.caseId);
    if (view.status !== "actioned") {
      state.lastError = "Archive requires an actioned case.";
      render();
      return;
    }
    state = core.applyAction(state, "archive", "approver");
    gateEvent = {
      case_id: state.caseId,
      gate: "terminal",
      required_role: "approver",
      decision: "archive",
      status: "resolved",
      resolved: true,
      decided_by: "approver",
    };
    render();
    renderOutput("Case archived.");
  }

  function sendBack() {
    if (!state) return;
    if (!requireRole("reviewer")) return;
    state = core.sendBack(state, "reviewer");
    gateEvent = {
      case_id: state.caseId,
      gate: "case_reviewed",
      required_role: "reviewer",
      decision: "send_back",
      status: "resolved",
      resolved: true,
      decided_by: "reviewer",
    };
    render();
    renderOutput("Case sent back for more investigation.");
  }

  function rejectCase() {
    if (!state) return;
    if (!requireRole("reviewer")) return;
    state = core.reject(state, "reviewer");
    gateEvent = {
      case_id: state.caseId,
      gate: "case_reviewed",
      required_role: "reviewer",
      decision: "reject",
      status: "resolved",
      resolved: true,
      decided_by: "reviewer",
    };
    render();
    renderOutput("Case rejected and returned for more investigation.");
  }

  function runApprovalFlow() {
    if (!state) return;
    if (currentRole() === "auditor") {
      requireRole("approver");
      return;
    }
    state = core.runApprovalFlow(state);
    gateEvent = {
      case_id: state.caseId,
      gate: "high_risk_approval",
      required_role: "approver",
      decision: "approve",
      status: "resolved",
      resolved: true,
      decided_by: "approver",
    };
    replayResult = core.replayStatus(state.normalized);
    render();
    renderOutput(
      "Approval flow archived the case with segregation; replay status refreshed."
    );
  }

  function replayStatus() {
    if (!state) return;
    replayResult = core.replayStatus(state.normalized);
    render();
    renderOutput("Replay status refreshed from the normalized harden artifact.");
  }

  function bind() {
    reset();
    $("payload-file").addEventListener("change", function (event) {
      const file = event.target.files && event.target.files[0];
      if (file) readFile(file);
    });
    $("role").addEventListener("change", setRole);
    $("case-select").addEventListener("change", function (event) {
      selectCase(event.target.value);
    });
    $("prepare-case").addEventListener("click", prepareCase);
    $("open-gate").addEventListener("click", openReviewGate);
    $("approve-review").addEventListener("click", approveReview);
    $("approve-approval").addEventListener("click", approveApproval);
    $("action-case").addEventListener("click", actionCase);
    $("archive-case").addEventListener("click", archiveCase);
    $("send-back").addEventListener("click", sendBack);
    $("reject").addEventListener("click", rejectCase);
    $("run-approval-flow").addEventListener("click", runApprovalFlow);
    $("replay-status").addEventListener("click", replayStatus);
    $("reset").addEventListener("click", reset);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind, false);
  } else {
    bind();
  }
})();
