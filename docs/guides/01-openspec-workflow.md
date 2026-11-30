# Guide 1 — Working on AI-CHRMS with OpenSpec

How to change, maintain, and build new features on this project using the spec-driven OpenSpec workflow that is already set up in this repo.

---

## 1. What OpenSpec is (in this repo)

OpenSpec keeps **behaviour** (what the system must do) in version-controlled Markdown, separate from **code** (how it does it). Every non-trivial change goes through four planning artifacts before code is written, and the main specs are updated when the change ships.

```
openspec/
├── config.yaml              # project context + rules every artifact must follow
├── specs/                   # SOURCE OF TRUTH — current behaviour, one folder per capability
│   ├── README.md            # index of capability domains
│   ├── risk-scoring/spec.md
│   ├── chatbot/spec.md
│   └── …                    # role-registration, national-analytics, data-anonymization, …
└── changes/                 # work in progress — one folder per change
    ├── <change-name>/
    │   ├── .openspec.yaml   # schema + created date
    │   ├── proposal.md      # WHY + what changes + Non-goals
    │   ├── specs/<capability>/spec.md   # DELTA: ADDED / MODIFIED / REMOVED requirements
    │   ├── design.md        # HOW: decisions, trade-offs, risks
    │   └── tasks.md         # checklist of ≤2h tasks (backend / frontend / validation)
    └── archive/YYYY-MM-DD-<change-name>/   # shipped changes, kept for history
```

> **Legacy:** the top-level `specs/` folder (outside `openspec/`) is historical only. Do **not** add to it. All new work goes through `openspec/`.

### Project rules (from `openspec/config.yaml`)

These are enforced when artifacts are generated — follow them when writing by hand too:

| Artifact | Rule |
|---|---|
| proposal.md | < 500 words, **must** have a `## Non-goals` section, name the Phase (1/2/3/∞) and the stakeholder need |
| spec deltas | RFC 2119 keywords (SHALL/MUST/SHOULD/MAY), WHEN/THEN scenarios, include failure paths for API + auth, no library/class names unless they are external contracts |
| tasks.md | Tasks ≤ 2 hours each; separate **backend**, **frontend** and **validation** sections; each task says how to verify it |
| apply | Reuse patterns in `backend/app/ai/` and `frontend/features/`; new LLM/ML capabilities go behind an `ENABLE_*` feature flag |
| archive | Sync delta specs into `openspec/specs/` before archiving if the behaviour shipped |
| privacy | Never expose PII in aggregate / national analytics; anonymise before Phase 3 exports |

---

## 2. Setup

### Install the CLI

The slash commands call the `openspec` CLI. Node.js 20+ is required.

```bash
npm install -g @fission-ai/openspec@latest
openspec --version
cd /path/to/AI-CHRMS
openspec list            # should list the active changes in openspec/changes/
```

### AI assistant integration (already committed)

| Tool | Location | How to invoke |
|---|---|---|
| Claude Code | `.claude/commands/opsx/*.md`, `.claude/skills/openspec-*` | `/opsx:propose`, `/opsx:apply`, … |
| Cursor | `.cursor/` | same commands from the Cursor chat |

If you upgrade the CLI and want refreshed command files, run `openspec update` and review the diff before committing.

---

## 3. The change lifecycle

```
  explore ──► propose ──► (update) ──► apply ──► sync ──► archive
  (optional)   plan only    revise plan   write code   specs ← delta   move to archive/
```

| Step | Slash command | CLI equivalent | Touches code? |
|---|---|---|---|
| Think it through | `/opsx:explore` | — | No |
| Create the plan | `/opsx:propose <description>` | `openspec new change <name>` + `openspec instructions …` | No |
| Revise the plan | `/opsx:update <name>` | edit the artifacts | No |
| Implement | `/opsx:apply <name>` | — | **Yes** |
| Update main specs | `/opsx:sync <name>` | — | No (specs only) |
| Finish | `/opsx:archive <name>` | `openspec archive <name>` | No |

Useful read-only commands at any time:

```bash
openspec list                         # active changes
openspec list --specs                 # capabilities in openspec/specs/
openspec show <change-name>           # print a change
openspec status --change <name>       # which artifacts are done / pending
openspec validate <change-name>       # structural check of the deltas
openspec view                         # interactive dashboard
```

### 3.1 Explore (optional)

Use when the request is fuzzy ("doctors say the dashboard is slow", "should national admins see district data?"). Explore reads the code and existing specs, asks questions, and does not write anything.

```
/opsx:explore why is the prescription PDF slow on Render?
```

### 3.2 Propose

```
/opsx:propose Let doctors add follow-up reminders to a prescription
```

This creates `openspec/changes/add-prescription-follow-up-reminders/` with all four artifacts and **stops**. It never edits code. Review the output before going further:

- **proposal.md**: is the *Why* a real stakeholder need? Are the Non-goals right? Is anything marked **BREAKING**?
- **specs/**: does every behaviour you care about have a WHEN/THEN scenario, including 401/403/422 paths?
- **design.md**: does it reuse existing services (`backend/app/services/`), the `lib/api/` client, and the audit log?
- **tasks.md**: is every task small and does it have a "Verify…" step?

Commit the plan on a branch before implementing, so reviewers can comment on the behaviour first:

```bash
git checkout -b feat/prescription-follow-up-reminders
git add openspec/changes/add-prescription-follow-up-reminders
git commit -m "spec: propose prescription follow-up reminders"
```

### 3.3 Update the plan

If review changes the scope, don't hand-edit one file and leave the others inconsistent:

```
/opsx:update add-prescription-follow-up-reminders  reminders are patient-visible only, drop SMS
```

It keeps proposal, deltas, design and tasks consistent with each other.

### 3.4 Apply (implement)

```
/opsx:apply add-prescription-follow-up-reminders
```

The agent works through `tasks.md` in order and ticks `- [ ]` → `- [x]` as each task is verified. You can stop and resume — progress is the checkbox state in `tasks.md`.

While implementing, keep to the project conventions in `CLAUDE.md`:

- Backend: router in `api/v1/` → logic in `services/` → models in `models/`; mutations write to `audit_logs`.
- Schema changes: add the ORM column **and** an idempotent `ALTER TABLE … ADD COLUMN IF NOT EXISTS` in `backend/app/db/init_db.py::_run_migrations()` (there is no Alembic).
- Frontend: domain code under `frontend/features/<domain>/`, API calls only via `frontend/lib/api/`, forms with react-hook-form + Zod, shadcn components from `components/ui/`.
- New AI behaviour behind an `ENABLE_*` flag in `backend/app/core/config.py` and both compose files.
- Add tests in `backend/tests/` and run `pytest`; run `npm run lint` in `frontend/`.

### 3.5 Sync and archive

When all tasks are `[x]` and the change is merged/deployed:

```
/opsx:archive add-prescription-follow-up-reminders
```

Archive merges the deltas into `openspec/specs/<capability>/spec.md` (ADDED → appended, MODIFIED → replaced, REMOVED → deleted) and moves the folder to `openspec/changes/archive/YYYY-MM-DD-<name>/`. If a new capability was created, add a row to `openspec/specs/README.md`.

Use `/opsx:sync <name>` alone if you want the main specs updated now but need to keep the change open (e.g. phase 2 of the tasks is still pending).

---

## 4. Writing a good delta spec

Deltas describe the change to behaviour, not the whole spec. Requirement names are the merge key — **copy them exactly** when modifying an existing requirement.

```markdown
## ADDED Requirements

### Requirement: Doctor sets a follow-up reminder
A doctor SHALL be able to attach one follow-up date to a prescription they issued.

#### Scenario: Reminder saved
- **WHEN** the issuing doctor submits a follow-up date in the future
- **THEN** the system SHALL store it and show it on the patient's prescription detail

#### Scenario: Another doctor cannot set it
- **WHEN** a doctor who did not issue the prescription submits a follow-up date
- **THEN** the API SHALL respond 403 and store nothing

#### Scenario: Unauthenticated
- **WHEN** the request has no valid access token
- **THEN** the API SHALL respond 401

## MODIFIED Requirements

### Requirement: Patient views prescription detail
<full new text of the requirement, including all scenarios — not just the diff>

## REMOVED Requirements

### Requirement: <exact old name>
**Reason:** …  **Migration:** …
```

Check it with `openspec validate <change-name>`.

---

## 5. Common situations

### Small bug fix — do I need a change?

| Situation | Use OpenSpec? |
|---|---|
| Typo, styling, refactor with no behaviour change, dependency bump | No — normal PR |
| Code does not match an existing spec (a bug) | No new spec needed; reference the requirement in the PR |
| Fix changes what users/API clients observe (new status code, new field, new rule) | **Yes** — propose a change with a MODIFIED requirement |
| New feature, new role permission, new LLM capability, data/privacy impact | **Yes** |

### Two open changes touch the same capability

This already happens (e.g. `role-registration` is touched by both `redesign-signup-ux` and `admin-user-provisioning-pdf-speed-type-scale`). Rules:

1. Say so in the later proposal's *Capabilities* section (as those proposals do).
2. Archive in the order they shipped.
3. After archiving the second one, open `openspec/specs/<capability>/spec.md` and make sure the merged requirement reads correctly.

### Unarchived changes in this repo today

Run `openspec list`. At the time of writing these are still in `openspec/changes/` and should be archived once confirmed shipped:

- `redesign-signup-ux`
- `ingest-and-export-doctors-patients`
- `doctor-patient-location-filter`
- `advices-and-prescriptions`
- `doctor-registration-profile-and-search`
- `doctor-prescription-ux-and-pdf-fix`
- `admin-user-provisioning-pdf-speed-type-scale`
- `execute-chrms-test-plan`

For each: check `tasks.md` is fully `[x]`, confirm the code is on `main`, then `/opsx:archive <name>`. Archive `doctor-prescription-ux-and-pdf-fix` before `admin-user-provisioning-pdf-speed-type-scale` (the latter's `prescription-pdf-export` delta is written on top of the former).

---

## 6. End-to-end example (cheat sheet)

```bash
git checkout main && git pull
git checkout -b feat/<short-name>

# in Claude Code / Cursor
/opsx:propose <what you want, in plain language>
# review + edit artifacts, then:
git add openspec/changes/<name> && git commit -m "spec: propose <name>"

/opsx:apply <name>
cd backend && pytest            # all green
cd ../frontend && npm run lint  # no errors
git add -A && git commit -m "feat: <name>"
# open PR, get review, merge, deploy (see Guide 2)

/opsx:archive <name>
git add openspec && git commit -m "spec: archive <name>"
```
