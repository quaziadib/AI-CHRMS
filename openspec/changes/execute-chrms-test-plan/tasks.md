## 1. Setup and classification

- [x] 1.1 Create a scratchpad venv with `openpyxl`, `httpx`, `pyjwt`. Copy `/home/deploy/CHRMS Testing.xlsx` to `/home/deploy/CHRMS Testing - Executed 2026-11-25.xlsx`, and record the original's sha256 so it can be shown unchanged at the end. Verify: the copy opens with openpyxl and lists all 15 sheets by name.
- [x] 1.2 Record the environment: `git rev-parse HEAD`, `docker ps` image digests and uptime, the domain, and the backend env flags (`DEBUG`, `ENABLE_*`, `LLM_PROVIDER`, without secrets). Save as `evidence/environment.txt`. Verify: the file exists and contains no keys or passwords.
- [x] 1.3 Classify all 361 rows into Run-safe / Run-write / Skip-destructive / Skip-human-device-time, using the rules in design.md §1. Write `classification.csv` (TC ID, sheet, priority, mode, reason, tool). Verify: the row count is 361, every Skip row has a reason from the spec's reason list, and the per-sheet totals match the Summary column C.
- [x] 1.4 Write Not Run remarks for every Skip row into the workbook copy now, filling Remarks, Executed By = "Claude (AI agent)" and Date = 2026-11-25, with Status left Not Run. Save. Verify: a recount shows these rows still counted as Not Run.

## 2. Access and QA accounts

- [x] 2.1 Run SEC-001: one login attempt each for the seeded admin, demo and doctor accounts against `https://bndms.info.bd/v1/auth/login`. Record Pass or Fail (High). Verify: evidence file with status codes only, no tokens saved.
- [x] 2.2 Get an admin session. Use the seeded admin only if it is live (already a Fail); otherwise ask the user for an admin login. Verify: `GET /v1/auth/me` returns admin roles.
- [x] 2.3 Create the QA accounts (qa-patient-a, qa-patient-b, qa-doctor, qa-national `@qa.invalid`) via register and admin provisioning. Append the ids to `evidence/cleanup.csv`. Verify: each logs in and `/me` shows the expected role.

## 3. Unit and component (UT-Unit, CT-Component)

- [x] 3.1 Start the throwaway `chrms-qa-pg` (pgvector pg16, private network, no published port) and a `python:3.12-slim` runner with `backend/` mounted. Run `pip install -e .` and `pytest -q --junitxml=junit.xml` with `DATABASE_URL` set to the throwaway DB. Verify: `docker exec ai-chrms-db-1` shows no new connections or tables from the run, and junit.xml exists.
- [x] 3.2 Map each UT/CT case to a pytest test or a scratchpad ad-hoc check (validators, risk mapping, schemas, components). Frontend component cases with no test harness are Not Run with the reason "no frontend test harness". Record the results. Verify: every UT/CT row is non-blank in Remarks.
- [x] 3.3 Save the workbook. Tear down `chrms-qa-pg` and the runner. Verify: `docker ps -a` shows no `chrms-qa-*` containers.

## 4. API and integration (IT-API-Integration)

- [x] 4.1 Execute the IT cases with httpx scripts over HTTPS using the QA tokens: auth chain (login/refresh/logout/me), RBAC matrix per role, record CRUD + audit, risk-score, sharing, messaging, prescriptions, admin, national endpoints. Save `<TC>.http.txt` per case with bodies redacted. Verify: every IT row has a status and an evidence pointer.
- [x] 4.2 Log any Fail to the Defect Log (DEF-NNN, severity, steps, observed vs expected). Save the workbook.

## 5. Functional E2E and regression in Chrome (FT-Functional, RG-Regression)

- [x] 5.1 Load the claude-in-chrome skill and open `https://bndms.info.bd`. Verify: a screenshot of the landing page shows no console errors, or the errors are recorded.
- [x] 5.2 Run the FT cases per role in the browser: registration and role request, login, the 8-step health form with draft persistence, records, risk result, profile, doctor flows, admin tabs and CSV export, national map and analytics. Use QA accounts and tag free text with `[QA-2026-11-25]`. Take a screenshot per case. Re-verify the 2 existing FT Pass cases. Verify: every FT row is recorded.
- [x] 5.3 Run the RG smoke/sanity/regression cases. Re-verify RG-001. Mark RG-021 (compose `down -v`) and RG-020 (clean DB) Skip-destructive, RG-022 Not Run (no Playwright baseline), and RG-023 Not Run unless a previous openapi.json is available. Verify: RG counts recompute.
- [x] 5.4 Save the workbook and log defects.

## 6. Security (SEC-Security)

- [x] 6.1 Run the passive web checks: headers (SEC-024/025), CORS preflight (SEC-023), TLS scan with testssl.sh in a container (SEC-027), `/docs` and `/openapi.json` (SEC-029), verbose errors via malformed input (SEC-028), open redirect (SEC-026), and CSRF reasoning from SameSite/CORS (SEC-022). Verify: evidence per case.
- [x] 6.2 Run the session/authz checks: JWT tamper and alg=none (SEC-007/008), token storage in Chrome (SEC-009), refresh reuse (SEC-010), logout revocation (SEC-011), vertical escalation (SEC-012), IDOR qa-patient-a vs b (SEC-013), mass assignment (SEC-014), revoked doctor access (SEC-015), role self-approval (SEC-016). Verify: each case has a request transcript.
- [x] 6.3 Run the injection checks, single payloads only and no fuzzers: stored XSS in QA name/notes/chat (SEC-018), a CSV formula value then admin export (SEC-019), prompt injection (SEC-020). Mark SEC-017 (sqlmap/ZAP) and SEC-021 SSRF fuzzing as Skip-destructive. Verify: XSS screenshots show encoded output or the alert.
- [x] 6.4 Run the repo and host checks: `gitleaks detect` on the repo (SEC-030), `pip-audit` and `npm audit` in containers (SEC-031), `ss -ltnp` and `docker port` for Postgres/Redis exposure (SEC-038), read-only SELECTs for NID hashing and password/refresh-token hashing reporting counts only (SEC-032/033), log grep for PHI and credentials (SEC-036), and an audit-log mutability check by reviewing API routes and DB grants (SEC-037). Use NA or code citation for MFA (SEC-006), rate limiting (SEC-040: one burst of ≤5 calls plus code review), and privacy rights (SEC-041). Verify: no secrets copied into evidence; redact matches.
- [x] 6.5 Save the workbook and log defects. Use severity High for any P1 security Fail.

## 7. Performance, usability and AI (PRF, UX, AI-ML)

- [x] 7.1 PRF: run PRF-001 (Lighthouse or Performance API in Chrome, desktop and mobile emulation), PRF-016 (EXPLAIN on key queries via read-only SELECT), PRF-019 (frontend build stats, if a build container is feasible without touching production), PRF-020/021 (Chrome throttling). Mark PRF-002 Not Run (Render, out of scope). Leave the rest Skip-destructive as classified. Verify: measured numbers are in Remarks.
- [x] 7.2 UX: in Chrome, run keyboard-only (UX-005), axe contrast scan (UX-007), 200% zoom (UX-008), 375/768/1440 widths (UX-009/010/011), back/forward and two-tab logout (UX-014), Bangla input (UX-015), time zone display (UX-016), offline mid-form (UX-018), the disclaimer on AI output (UX-020), branding/meta (UX-021) and print preview (UX-022). Use NA for UX-017 if the UI is English-only. Mark UX-001/006/012/013 Not Run for human/device/BrowserStack reasons. Verify: a screenshot per executed case.
- [x] 7.3 AI-ML: run each case within the budget in design.md §7 (≤50 LLM calls total) against risk scoring, chat/RAG, recommendations, forecasting and anonymization, using QA data. Re-verify the 2 existing NA cases. Verify: the LLM call count is logged in `evidence/ai-budget.txt`.
- [x] 7.4 OPS-Deploy-DB-Compliance: `/health`, container health and restart policies, backup presence, migrations/`create_tables` behaviour by code review, certbot renewal config, log rotation, CI config presence, and compliance documentation. Mark destructive resilience cases (kill DB, failover) Skip-destructive. Verify: every OPS row is recorded.
- [x] 7.5 Save the workbook and log defects.

## 8. Close out

- [x] 8.1 Deactivate the QA accounts via admin PATCH `is_active=false`. Mark cleanup.csv rows done, and list QA records that remain on production. Verify: QA logins now fail.
- [x] 8.2 Integrity check: the original workbook's sha256 is unchanged. In the copy, only columns J–N and the Defect Log differ (diff via openpyxl). Every Fail has a DEF ID with a matching Defect Log row. A Python recount per sheet matches what the Summary formulas will compute. Verify: the script prints OK for each check.
- [x] 8.3 Compute the release-gate verdict per the Summary criteria (P1 executed %, open P1 fails, P2 pass %, Fail-with-Defect-ID).
- [x] 8.4 Load the artifact-design (and dataviz) skills. Build and publish the private "CHRMS Test Report" HTML artifact with the sections in design.md §9, with no PHI or credentials. Verify: the artifact link works and the counts match 8.2.
- [x] 8.5 Give the user the report link, the path of the executed workbook, the top P1 failures, the INCOMPLETE reasons, and the cleanup list.
