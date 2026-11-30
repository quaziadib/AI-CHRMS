## Why

`/home/deploy/CHRMS Testing.xlsx` defines 361 test cases across 10 test sheets (unit to compliance). Only 3 have been executed (RG-001, 2 FT cases); 2 are NA and 356 are "Not Run". The release gate on the Summary sheet reads "INCOMPLETE: 356 cases not run". Nobody can say whether the deployed system is release-ready until the plan is actually executed and the results are recorded where the Summary formulas can count them.

## What Changes

- Execute every test case in the workbook that an AI agent can run. Tools: pytest, curl/HTTP scripts, `docker exec`, database inspection, static scanners, and the Chrome browser via the claude-in-chrome extension for UI cases.
- Target environment: **the stack running on this server** (`docker-compose.server.yml`, nginx on :80/:443, public domain `bndms.info.bd`). This is a public, production-style deployment. So:
  - Destructive, brute-force, load, stress, spike and soak cases are **not** run against it. They stay "Not Run" with the remark "Skipped: destructive on production host".
  - Write operations are limited to dedicated QA accounts and tagged data (see design.md).
  - pytest DB-backed tests run against a throwaway Postgres container, never the production DB.
- Record results in a **dated copy** of the workbook (`CHRMS Testing - Executed 2026-11-25.xlsx`, next to the original). For every executed case, fill Status (Pass/Fail/NA), Remarks (evidence), Executed By, Execution Date and Defect ID. Leave the Summary formulas intact so they recompute.
- Cases that need people, devices or time an agent does not have stay "Not Run" with the reason in Remarks. Examples: 5 real test users and SUS scores, real iOS and Android devices, BrowserStack, NVDA or VoiceOver, an 8-hour soak. NA is used only when the feature does not exist (for example Bangla UI or MFA).
- Log every Fail in the Defect Log sheet with a severity and a reproduction.
- Publish a private HTML test report as an artifact. It covers the release-gate verdict, pass/fail/not-run counts per sheet, P1 failures, the defect list, untestable cases with reasons, and an evidence appendix.

## Capabilities

### New Capabilities
- `release-test-execution`: how the CHRMS test plan is executed against a deployment and how results and the report are produced (environment safety rules, status semantics, evidence, deliverables).

### Modified Capabilities
- None. This change produces test results and documentation and does not change product behaviour. Defects it finds become their own changes.

## Impact

- No changes to application code, schema, or configuration of the running stack.
- New files:
  - `/home/deploy/CHRMS Testing - Executed 2026-11-25.xlsx` (outside the repo).
  - An evidence folder of screenshots, curl transcripts and scanner output under the session scratchpad. Selected items are copied to `docs/testing/evidence-2026-11-25/` only if the user asks.
  - The published HTML report.
- Temporary resources: a throwaway Postgres container for pytest, a Python venv with `openpyxl`/`pytest`/scanners in the scratchpad, and QA test accounts on the production stack (listed in the report for cleanup).
- Load on production is limited to single-user functional traffic, with no concurrency above about 5 requests.
- Permanent side effect: audit-log rows written by QA actions cannot be deleted (audit_logs is append-only by design). They are tagged so they can be identified.

## Non-goals

- Fixing defects found. Each Fail gets a Defect ID, and fixes are proposed separately.
- Running destructive or high-load cases anywhere. A separate staging run is needed for PRF-003..018, SEC-002/003 and similar.
- Building a permanent automated test suite, CI pipeline, or Playwright project.
- Testing the Render deployment (`ai-chrms.onrender.com`), except where a case explicitly names it (e.g. PRF-002 cold start). Those are marked Not Run because Render is out of the chosen scope.
