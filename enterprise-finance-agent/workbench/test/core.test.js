const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const C = require("../core.js");

const RESULT_PATH = path.join(
  __dirname,
  "..",
  "..",
  "artifacts",
  "harden-proof",
  "run",
  "harden.json"
);

function loadHardenPayload() {
  return JSON.parse(fs.readFileSync(RESULT_PATH, "utf-8"));
}

test("workbench state constructs from the harden result", () => {
  const payload = loadHardenPayload();
  const state = C.initialWorkbenchState(payload, "investigator");
  assert.ok(state.caseId);
  assert.ok(state.normalized.cases.length >= 6);
  const firstRouting = state.normalized.routing.find(
    (item) => item.im_alert && item.case_id === state.caseId
  );
  assert.ok(firstRouting);
});

test("case view surfaces routing, evidence, and confidence", () => {
  const state = C.initialWorkbenchState(loadHardenPayload(), "investigator");
  const view = C.caseView(state.normalized, state.caseId);
  assert.equal(view.highRisk, true);
  assert.equal(view.primaryRoute, "im_alert");
  assert.ok(view.findings.length > 0);
  assert.ok(view.confidenceScore >= 0 && view.confidenceScore <= 1);
  assert.ok(view.rootCause);
});

test("approval flow archives a high-risk case with segregation", () => {
  const state = C.initialWorkbenchState(loadHardenPayload(), "investigator");
  const result = C.runApprovalFlow(state);
  assert.equal(result.lastError, null);
  assert.equal(result.decisions.length, 6);
  assert.equal(result.reviewedBy, "reviewer");
  assert.equal(result.approvedBy, "approver");
  assert.notEqual(result.approvedBy, result.reviewedBy);
  const finalCase = result.normalized.cases.find(
    (item) => item.case_id === state.caseId
  );
  assert.equal(finalCase.status, "archived");
});

test("auditor is read-only in the workbench", () => {
  const state = C.initialWorkbenchState(loadHardenPayload(), "auditor");
  const result = C.applyAction(state, "start", "auditor");
  assert.ok(result.lastError.includes("read-only"));
});

test("reviewer cannot approve their own review", () => {
  let state = C.initialWorkbenchState(loadHardenPayload(), "reviewer");
  state = C.applyAction(state, "start", "investigator");
  state = C.applyAction(state, "propose", "investigator");
  state = C.applyAction(state, "review", "reviewer");
  state = C.applyAction(state, "approve", "reviewer");
  assert.ok(state.lastError.includes("reviewer-approval"));
});

test("replay status matches the retained harden proof", () => {
  const normalized = C.normalize(loadHardenPayload());
  const status = C.replayStatus(normalized);
  assert.equal(status.deterministicReplay, true);
  assert.equal(status.auditIntegrity, true);
  assert.ok(status.rawSnapshotHash.length > 0);
  assert.equal(status.metricFormula, "2026.12.1");
});
