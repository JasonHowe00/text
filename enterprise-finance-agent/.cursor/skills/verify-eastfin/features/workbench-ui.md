# Work with cases in the workbench

The workbench lets a finance user load a retained harden artifact, pick a high-risk case, review routing and evidence, open a review gate, approve under segregation of duties, action and archive the case, and inspect deterministic replay status. The browser click path is not yet proven because Playwright is not installed; the Node core and file-loading logic are proven, so the map marks the browser path as unverified instead of claiming it.

## Sub-features

- `load-artifact` loads a retained harden result through the file picker.
- `case-queue` lists every case with route, risk, and status.
- `case-view` shows the selected case identity, root cause, contributing causes, and confidence.
- `evidence-view` lists findings, severity, materiality, evidence record counts, and signals.
- `review-gate` opens a review gate requiring a reviewer.
- `approval-gate` approves under segregation of duties with a distinct approver.
- `action-terminal` actions and archives an approved case.
- `send-back-reject` sends a proposed or reviewed case back for more investigation.
- `replay-panel` shows deterministic replay and audit integrity from the harden artifact.
- `reset-view` clears the workbench and returns to the file picker.

## How to get to it (user POV)

- Open `workbench/index.html` in a file-enabled browser.
- Choose the `Load harden artifact` control and select a retained `harden.json` produced by the harden run.
- Pick a case from `Case queue` or the case selector, then act through the gate buttons.

## Driving it with a local file browser

Preconditions:

- The workbench opens as a local HTML file; no server is required.
- A retained `harden.json` exists under the harden proof artifacts.
- The browser is file-enabled and allows the file picker to read the artifact locally.
- Playwright is not installed and no browser control harness exists, so this feature map cannot yet claim an automated browser drive.

- **Load artifact (proven path).** Open `workbench/index.html`, choose the file picker, and select the retained `harden.json`. The Node core proof and the workbench core tests verify that a file payload can be normalized into the case queue, case view, evidence view, gate state, replay status, and reset state.
- **Browser click path (unproven).** Opening the file, choosing a case, clicking gate buttons, and reading rendered panels in a real browser have not been executed on this machine. Do not report the browser interaction as verified; report the attempted command as unavailable and the unmet precondition as a missing browser control harness.
- **Confirm core proof.** Run `node --test workbench/test/core.test.js`; the six Node tests must pass against the retained harden artifact.
- **Confirm syntax.** Run `node --check workbench/core.js` and `node --check workbench/app.js`; both must exit `0`.

## Gotchas

- A file-browser `fetch` of the local JSON is not a reliable path; use the file picker instead.
- The review gate requires a reviewer; the terminal approval requires a distinct approver, and no self-approval is allowed.
- The approval flow through `runApprovalFlow` is proven in Node, not through the browser buttons.
- Audit replay comes from the retained harden artifact, not from a freshly typed UI state.
- Do not claim the browser UI verified until a Playwright or browser-control run covers it; the current proof is core-only.
