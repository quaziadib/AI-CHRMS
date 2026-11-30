## Context

See proposal.md for motivation. What I observed on 2026-11-25:

- **Workbook** `/home/deploy/CHRMS Testing.xlsx` has these sheets: Summary, STLC Plan, Test Data & Env, Traceability, UT-Unit (50), CT-Component (32), IT-API-Integration (44), FT-Functional (70), RG-Regression (25), SEC-Security (41), PRF-Load-Perf (21), UX-Usability-Compat (22), AI-ML (28), OPS-Deploy-DB-Compliance (28), Defect Log. Every test sheet has the columns `TC ID | Module | Test Scenario | Test Type | Preconditions | Test Steps | Test Data / Role | Expected Result | Priority | Status | Remarks | Executed By | Execution Date | Defect ID`. The Summary counts come from formulas over each Status column.
  - Gotcha: the worksheet XML file numbers do not follow sheet order (e.g. `sheet10.xml` is not the 10th tab). Always address sheets by name via openpyxl, never by index.
- **Target stack** comes from `docker-compose.server.yml`. Containers: `ai-chrms-{nginx,frontend,backend,celery_worker,db,redis,certbot}`, up 2 weeks. Only nginx publishes ports (80/443). The domain is `bndms.info.bd` (`server-nginx/conf.d/http.conf`). Backend env: `DEBUG=false`, `ENABLE_API_DOCS=false`, `LLM_PROVIDER=groq`. This deployment is public, so it may hold real user data.
- **Host tooling:** python3 is present but has no openpyxl or pytest. The host has no node/npx/openspec, no unzip, and no host-side psql role. The backend container has no pytest. The repo's backend tests (17 files in `backend/tests/`) include DB-backed suites that call `create_tables` against `DATABASE_URL` and skip when no Postgres is reachable.
- **Not implemented, from a quick grep of `backend/app`:** rate-limiting libraries (no slowapi/limiter) and MFA/TOTP. Several SEC and UX cases will therefore be Fail or NA, and those outcomes are expected.
- **Browser:** the claude-in-chrome skill drives the user's Chrome. It is needed for FT, UX, the visual parts of RG, and the token-storage SEC case.

## Goals / Non-Goals

**Goals:** execute every agent-runnable case safely against the running server stack; produce a filled workbook copy whose Summary is accurate; produce a private HTML report that a QA lead can act on.

**Non-Goals:** fixing defects; staging/load testing; permanent automation; Render testing.

## Decisions

1. **Classify before executing.** First pass over all 361 rows tags each case with one of four execution modes:
   - **Run-safe:** read-only HTTP, static analysis, pytest in isolation, single-user browser flows.
   - **Run-write:** needs QA data on production.
   - **Skip-destructive:** "Local/staging only", Load/Stress/Spike/Soak/Scalability, fuzzing (ZAP/sqlmap), nmap from outside, malicious pickle, 1000-patient dataset, 200x/min AI calls, compose `down -v`.
   - **Skip-human/device/time.**

   The classification is saved as a CSV in the scratchpad and becomes the work queue. This means the "Not Run" reasons are decided up front, not invented at the end. Alternative: work sheet by sheet as I go. Rejected, because the skip rules would drift between sheets.

2. **pytest in a throwaway Postgres.** Run `docker run -d --rm --name chrms-qa-pg -e POSTGRES_USER=health_user -e POSTGRES_PASSWORD=qa -e POSTGRES_DB=health_test pgvector/pgvector:pg16` with no `-p`, on a private docker network. The tests run in a `python:3.12-slim` container joined to that network, with the repo's `backend/` mounted read-only plus a writable copy for caches, `pip install -e .[test]`/`pytest`, and `DATABASE_URL` pointing at `chrms-qa-pg`. Alternative: exec pytest inside `ai-chrms-backend-1`. Rejected, because that container's `DATABASE_URL` is the production DB, and `create_tables` plus test rows would land there.

   UT/CT cases that map to existing tests take their result from those tests. Where no test exists, the case is checked by a short ad-hoc script in the scratchpad that imports the module, such as a validator or risk mapping. Repo test files are not added, so no project code changes.

3. **API/integration over HTTPS through nginx.** Use curl/httpx against `https://bndms.info.bd/v1/...` with `-k` only if the cert fails, which is itself a finding. Each call's request and response are saved as `evidence/<TC>.http.txt`. Tokens come from QA accounts.

4. **QA accounts on production (Run-write).** Cases that need roles beyond patient get them through the admin-provisioning flow. For example, PATCH a doctor to approved, or create a national_admin via `POST /v1/admin/users` as admin. The admin token comes from the seeded admin account only if SEC-001 shows it is still live, and that is a Fail regardless. Otherwise, it is the one thing I ask the user for.

   Accounts:
   - `qa-patient-a@qa.invalid`, `qa-patient-b@qa.invalid` (for IDOR), `qa-doctor@qa.invalid`, `qa-national@qa.invalid`
   - password: random 20-char, stored only in the scratchpad

   All free text carries `[QA-2026-11-25]`. Every created id is appended to `evidence/cleanup.csv`.

5. **Browser cases via claude-in-chrome.** Load the skill and open `https://bndms.info.bd` in a new tab.
   - Lighthouse/axe: use Chrome DevTools if the extension exposes it. Otherwise, inject axe-core from cdnjs into the page via the extension and record violation counts.
   - Responsive cases: resize the window to 375/768/1440.
   - Token storage: read `localStorage` and cookies.
   - Screenshots are saved per TC.

   If the extension cannot reach the site, the browser cases are marked Not Run with the reason "blocked: browser unavailable" rather than guessed.

6. **Security scans that are passive and safe on production:**
   - response headers and CORS preflight with `Origin: https://evil.example`
   - `testssl.sh`/`sslyze` handshake scan, which is single-connection
   - `/docs` and `/openapi.json` exposure
   - JWT tamper/alg=none replay, which is a handful of requests
   - IDOR between QA patients
   - mass-assignment fields on QA register/profile
   - `gitleaks` on the repo and `pip-audit`/`npm audit` on the lockfiles (read-only, run in containers)
   - an internal port check from the host with `ss -ltnp` and `docker port`, instead of an external nmap
   - plaintext-NID and password-hash checks via read-only `SELECT`s using the DB container's own credentials, with column names only and counts, never dumping PHI into evidence

   Brute force (SEC-002/003) and sqlmap/ZAP fuzzing (SEC-017) are Skip-destructive.

7. **AI/ML cases.** Make one call to the risk-score and chat endpoints per case, with QA data, using the configured Groq provider. Prompt injection (SEC-020, AI cases) uses the sheet's exact strings. Cases that need an LLM mock, a fixture set of 20 patients scored repeatedly, or model retraining are evaluated only if they run in under 10 minutes and under ~50 LLM calls. Otherwise they are Not Run with the reason "exceeds run budget".

8. **Writing the workbook.** Create a scratchpad venv with `openpyxl`. Load the original with `openpyxl.load_workbook(path)` (formulas kept, not `data_only`), write only columns J–N, append Defect Log rows, and save to the dated copy. Afterwards, reload with a formula-evaluating pass (LibreOffice headless in a container if available, otherwise a Python recount) and check that the Summary would equal the recount.

   Risk: openpyxl drops some features, such as charts and images. The original has neither, as verified by the zip listing. Data validation and conditional formatting survive.

9. **Report.** Publish a single private HTML artifact (via the Artifact tool and the artifact-design skill) titled "CHRMS Test Report". Sections:
   - gate verdict and key numbers
   - P1 failures
   - a per-sheet results chart: stacked bar of Pass/Fail/NA/Not Run, since these parts sum to the sheet total
   - defects table
   - Not Run by reason
   - environment and commit
   - cleanup list

   The workbook copy is linked by its local path; it is not uploaded.

## Risks / Trade-offs

- **Production data exposure in evidence.** Mitigation: evidence captures headers, status codes and field names. Response bodies containing other users' data are truncated or redacted before saving, and the report never embeds PHI.
- **Permanent audit rows and QA accounts on production.** Accepted by choosing the running stack. Mitigation: tagging and a cleanup list. Deactivate the accounts at the end via admin PATCH `is_active=false`, not delete.
- **Most P1 load/security cases cannot run here,** so the gate will almost certainly read INCOMPLETE. That is the honest outcome. The report lists exactly what a staging run must cover.
- **Run length.** About 361 cases, with maybe 200 executable. Expect a multi-hour session. Work proceeds sheet by sheet with the workbook saved after each sheet, so progress survives interruption.

## Open Questions

- Admin credentials for the production stack if the seeded admin is disabled (expected and desirable). The user must supply one admin login or approve creating QA roles another way.
- Whether the user wants the redacted evidence files copied into the repo (`docs/testing/evidence-2026-11-25/`). The default is no.
