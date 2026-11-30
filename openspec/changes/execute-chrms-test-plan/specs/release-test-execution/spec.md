## Purpose

Defines how the AI-CHRMS test plan (`CHRMS Testing.xlsx`) is executed against a deployment and how its results and report are produced, so that a release-gate decision rests on recorded evidence.

## ADDED Requirements

### Requirement: Production-safe execution
When the target environment is a public production deployment, test execution SHALL NOT run destructive, brute-force, load, stress, spike, soak, or fuzzing cases against it. Concurrency against it SHALL stay at or below 5 parallel requests. Automated tests that create, alter or drop tables SHALL run against an isolated database instance, never the production database.

#### Scenario: Destructive case on production
- **WHEN** a case is marked "Local/staging only", "Staging", or is a Load/Stress/Spike/Soak/Scalability type, and the target is the production host
- **THEN** the case SHALL be left "Not Run" with Remarks "Skipped: destructive on production host" and no traffic for it SHALL be sent

#### Scenario: DB-backed pytest isolation
- **WHEN** backend pytest suites that use `create_tables` or write rows are run
- **THEN** `DATABASE_URL` SHALL point to a throwaway PostgreSQL container with no published host port, and the production `ai-chrms-db-1` database SHALL receive no connections from the test run

### Requirement: Controlled writes on production
Functional cases that write data on production SHALL use only dedicated QA accounts created for the run. Every free-text value they write SHALL carry the marker `[QA-2026-11-25]`. Every account and record created SHALL be listed in the report for cleanup. The run SHALL NOT delete or alter audit_logs rows.

#### Scenario: Record creation during functional test
- **WHEN** a functional case submits a health record on production
- **THEN** it SHALL be submitted by a QA patient account, any notes or symptoms field SHALL contain `[QA-2026-11-25]`, and the record id SHALL appear in the report's cleanup list

#### Scenario: Seeded credential check
- **WHEN** SEC-001 checks whether seeded accounts (admin/demo/doctor) log in on the production URL
- **THEN** the check SHALL use one login attempt per account. If any succeeds, the case SHALL be recorded Fail with severity High, and the report SHALL flag it in the top section

### Requirement: Status semantics
Each test case row SHALL end the run with exactly one Status of Pass, Fail, NA, or Not Run.
- **Pass:** the expected result was observed and evidence was captured.
- **Fail:** the observed result contradicts the expected result.
- **NA:** the feature under test does not exist in the product.
- **Not Run:** the case was not executed. Remarks SHALL state why, using one of these reasons: destructive on production, needs human participants, needs real devices or third-party service, needs duration beyond the run, out of scope (Render), or blocked by an upstream failure (naming the TC ID).

#### Scenario: Feature absent
- **WHEN** a case tests a feature confirmed absent from code and UI (e.g. full Bangla UI translation, MFA settings)
- **THEN** Status SHALL be NA and Remarks SHALL cite where absence was confirmed (file path or page)

#### Scenario: Proposed threshold exceeded
- **WHEN** a measured value exceeds a threshold the sheet labels "proposed" (e.g. LCP ≤ 2.5 s)
- **THEN** Status SHALL be Fail and Remarks SHALL record the measured value and note that the threshold is proposed

### Requirement: Evidence and traceability
Every Pass or Fail SHALL record evidence in Remarks: what was run, the observed result, and a pointer to an evidence file (screenshot, HTTP transcript, scanner output). Executed By and Execution Date SHALL be filled. Every Fail SHALL have a Defect ID and a matching Defect Log row with severity, reproduction steps, and observed vs expected result. Previously recorded results (RG-001, FT Pass cases, AI-ML NA cases) SHALL be re-verified, and SHALL be overwritten only when the new observation differs.

#### Scenario: Failed case logged
- **WHEN** a case is recorded Fail
- **THEN** its Defect ID cell SHALL hold an ID of the form `DEF-NNN`, and the Defect Log sheet SHALL contain a row with that ID, the TC ID, severity, steps and observed result

### Requirement: Workbook integrity
Results SHALL be written to a dated copy of the workbook. The original `CHRMS Testing.xlsx` SHALL remain unmodified. Only the Status, Remarks, Executed By, Execution Date and Defect ID columns of test sheets, and new rows in the Defect Log, SHALL be changed. Summary sheet formulas SHALL be preserved so the counts and gate status recompute when the file is opened.

#### Scenario: Summary recomputes
- **WHEN** the executed copy is opened in a spreadsheet application
- **THEN** the Summary per-sheet Pass/Fail/NA/Not Run counts SHALL match a count of the Status column on each test sheet

### Requirement: Test report
The run SHALL produce a private HTML report published as an artifact. It SHALL contain:
- the release-gate verdict against the Summary sheet's criteria (100% of P1 executed, 0 open P1 failures, ≥95% pass on P2, every Fail has a Defect ID)
- counts by sheet and by priority
- all P1 failures first, then the full defect list
- Not Run cases grouped by reason
- the QA data cleanup list
- the environment tested (host, commit, date)

#### Scenario: Gate cannot pass because P1 cases were not run
- **WHEN** any P1 case remains Not Run
- **THEN** the report SHALL state the gate as INCOMPLETE, list those P1 cases and their reasons, and SHALL NOT state the release as approved
