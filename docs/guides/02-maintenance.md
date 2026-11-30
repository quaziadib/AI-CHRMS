# Guide 2 — Maintenance Guideline

Day-to-day upkeep of AI-CHRMS: code hygiene, database, backups, releases, monitoring, security and incident handling. Applies to the self-hosted production server (`bndms.info.bd`, `docker-compose.server.yml`) and, where noted, the Render deployment (`render.yaml`).

For feature work, use the OpenSpec workflow in [Guide 1](01-openspec-workflow.md). For a local environment, see [Guide 3](03-local-deployment.md).

---

## 1. Environments at a glance

| Environment | Compose / config | Database | Seeds demo data? |
|---|---|---|---|
| Local dev (hot reload) | `docker-compose.local.yml` | local Postgres container (`pg_local` volume) | Yes |
| Local full stack | `docker-compose.yml` | local Postgres container (`postgres_data` volume) | Yes |
| Self-hosted production | `docker-compose.server.yml` + root `.env` | Postgres container with TLS, daily `db_backup` | **No** |
| Render (free tier) | `render.yaml`, `deploy/render/Dockerfile` | external (Supabase) via `DATABASE_URL` | **No** |
| Vercel | `vercel.json`, `.env.production.example` | Supabase | **No** |

Production services on the server: `db`, `redis`, `backend`, `celery_worker`, `frontend`, `nginx`, `certbot`, `db_backup`.

Shorthand used below:

```bash
cd /home/deploy/AI-CHRMS
C="docker compose -f docker-compose.server.yml"
set -a; . ./.env; set +a      # makes $POSTGRES_USER / $POSTGRES_DB available to the commands below
```

---

## 2. Routine checklist

### Daily (or automated)
- [ ] `$C ps` — every service `Up`, `db` is `(healthy)`.
- [ ] `curl -fsS https://bndms.info.bd/health` returns OK.
- [ ] Latest backup exists and is non-zero: `ls -lh backups/ | tail -3`.
- [ ] `$C logs --since 24h backend | grep -E "ERROR|Traceback" | tail` — investigate anything new.

### Weekly
- [ ] Copy the newest backup **off the server** (see §4.2).
- [ ] Review `$C logs --since 7d db_backup | grep FAILED` — must be empty.
- [ ] Check disk: `df -h /` and `docker system df`. Keep > 20 % free.
- [ ] Review LLM provider usage/billing dashboard for spikes.
- [ ] Review the admin panel for pending role requests and unexpected new admin/national-admin accounts.

### Monthly
- [ ] Restore-test a backup into a scratch database (§4.3). An untested backup is not a backup.
- [ ] Dependency review (§6). Apply security patches.
- [ ] `docker image prune -f` and `docker builder prune -f --filter until=720h`.
- [ ] Check TLS expiry: `echo | openssl s_client -connect bndms.info.bd:443 2>/dev/null | openssl x509 -noout -enddate` (certbot renews automatically every 12 h; this confirms it is working).
- [ ] Archive any shipped OpenSpec changes (`openspec list`).

### Quarterly
- [ ] Rotate `JWT_SECRET_KEY` (logs every user out — schedule it) and LLM API keys.
- [ ] Rotate the Postgres password (update `.env`, `ALTER USER … PASSWORD …`, restart backend + worker + db_backup).
- [ ] Review `audit_logs` growth and DB size (`SELECT pg_size_pretty(pg_database_size(current_database()));`).

---

## 3. Releasing a change to production

1. Work is merged to `main` via PR (spec + code + tests; see Guide 1).
2. On the server:

```bash
cd /home/deploy/AI-CHRMS
git status                       # must be clean — never edit code directly on the server
git pull --ff-only origin main

# take an on-demand backup before any release that touches models/init_db.py
$C exec db_backup sh -c 'pg_dump -Fc -f /backups/${PGDATABASE}_prerelease_$(date -u +%Y%m%dT%H%M%SZ).dump'

$C build backend celery_worker frontend
$C up -d backend celery_worker frontend
$C ps
$C logs -f --tail 100 backend    # wait for "Startup schema verification complete"
curl -fsS https://bndms.info.bd/health
```

3. Smoke test in the browser: log in as admin, open a patient record, download a prescription PDF, open the national dashboard.
4. Do **not** rebuild/restart `db`, `nginx`, `certbot` or `db_backup` unless the change is about them.

### Rollback

```bash
git log --oneline -5
git checkout <previous-good-sha>      # detached HEAD is fine for an emergency
$C build backend celery_worker frontend && $C up -d backend celery_worker frontend
```

Schema migrations are additive (`ADD COLUMN IF NOT EXISTS`), so older code normally runs against a newer schema. If a release corrupted data, restore from the pre-release dump (§4.3). Return to `main` once a fix is merged.

### Render

Render auto-deploys from `main` using `deploy/render/Dockerfile`. `DB_INIT_ON_STARTUP=false` there, so schema changes still apply (lifespan always runs `create_tables()`), but seeding does not. Roll back from the Render dashboard → *Deploys* → *Rollback*.

---

## 4. Database

### 4.1 Schema changes

There is no Alembic. Schema evolution works like this:

- `Base.metadata.create_all()` creates **new tables**.
- `backend/app/db/init_db.py::_run_migrations()` applies **idempotent SQL** for changes to existing tables, on every startup.

Rules:
- Only additive, idempotent statements: `ADD COLUMN IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`, guarded `DO $$ … $$` blocks.
- New columns on existing tables must be nullable or have a default.
- Never `DROP` a column/table in the same release that stops using it. Stop using it first; drop in a later release after a backup.
- Test the migration against a copy of production data (restore a dump locally, start the backend, check logs).

### 4.2 Backups

The `db_backup` service writes `backups/healthdb_<UTC timestamp>.dump` (pg_dump custom format) every 24 h and deletes dumps older than 14 days. Files are `chmod 600` — they contain patient health data.

Copy off-host at least weekly (the server disk is a single point of failure):

```bash
# from your workstation
rsync -av --chmod=F600 deploy@<server>:/home/deploy/AI-CHRMS/backups/ ./chrms-backups/
```

Store copies encrypted and with access limited to the maintainers.

### 4.3 Restore

Restore-test into a scratch DB (safe, does not touch production):

```bash
$C exec db createdb -U "$POSTGRES_USER" restore_test
docker cp backups/<file>.dump "$($C ps -q db)":/tmp/r.dump
$C exec db pg_restore -U "$POSTGRES_USER" -d restore_test --no-owner /tmp/r.dump
$C exec db psql -U "$POSTGRES_USER" -d restore_test -c "select count(*) from users; select count(*) from patient_records;"
$C exec db dropdb -U "$POSTGRES_USER" restore_test
```

Real production restore (data loss incident):

```bash
$C stop backend celery_worker frontend
$C exec db dropdb -U "$POSTGRES_USER" "$POSTGRES_DB"
$C exec db createdb -U "$POSTGRES_USER" "$POSTGRES_DB"
docker cp backups/<file>.dump "$($C ps -q db)":/tmp/r.dump
$C exec db pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner /tmp/r.dump
$C start backend celery_worker frontend
```

Record the incident (what was lost between the dump time and the incident).

### 4.4 Data rules

- **`audit_logs` is append-only.** Never `DELETE`/`UPDATE` it, not even to clean test data.
- Never point `pytest` or a local dev backend at the production database — DB-backed tests in `backend/tests/` create and delete rows.
- Do not set `SEED_DEMO_USERS` or `SEED_SYNTHETIC_DATA` to `true` in production (the config refuses `SEED_DEMO_USERS` in production).
- National / aggregate analytics must only use anonymised data (`data-anonymization` spec).

---

## 5. Logs and monitoring

| What | Command |
|---|---|
| Backend | `$C logs -f --tail 200 backend` (also persisted in `logs/backend/`) |
| Celery (forecasting jobs) | `$C logs -f --tail 200 celery_worker` |
| Frontend | `$C logs -f --tail 200 frontend` |
| Nginx access/errors | `$C logs -f --tail 200 nginx` |
| Backups | `$C logs --tail 20 db_backup` |
| Resource use | `docker stats --no-stream` |

Things to watch for:

- `QueuePool limit … overflow` → DB pool exhausted. Pool is `pool_size=10, max_overflow=20`; don't create a second engine — find the leaking session instead.
- LLM errors (`401`, `429`, timeouts) → check the API key / quota for `LLM_PROVIDER`. Core CRUD keeps working; AI features fail. Disable the affected feature with its `ENABLE_*` flag if it is noisy.
- Repeated `401` on `/v1/auth/refresh` across all users → `JWT_SECRET_KEY` changed.
- Celery worker restarting → usually memory; it runs with `--concurrency=1` on the server.

Render free tier sleeps after inactivity; `.github/workflows/keep-render-awake.yml` pings `/health` every 12 min. Disable that workflow if moving to a paid always-on plan.

---

## 6. Dependencies and security updates

### Backend (`backend/pyproject.toml`, `backend/uv.lock`)

```bash
cd backend
uv lock --upgrade-package <pkg>      # targeted upgrade
uv sync && pytest
```

Watch especially: `fastapi`, `pydantic`, `sqlalchemy`, `PyJWT`, `langchain-*`, `weasyprint`, `celery`. `bcrypt<4.0.0` is pinned on purpose (passlib compatibility) — don't lift it without testing login.

### Frontend (`frontend/package.json`, `pnpm-lock.yaml`)

```bash
cd frontend
pnpm outdated
pnpm update <pkg>
pnpm lint && pnpm build
```

- Don't hand-edit `components/ui/` — re-generate shadcn components.
- `ignoreBuildErrors: true` is set in `next.config.mjs`; still run `npx tsc --noEmit` and fix type errors rather than relying on it.
- Keep `pnpm-lock.yaml` as the lockfile in use (there is also a stale `package-lock.json`; don't update both).

### Base images

`pgvector/pgvector:pg16`, `redis:7-alpine`, `nginx:1.27-alpine`, `certbot/certbot:v2.11.0`: pull and recreate monthly:

```bash
$C pull redis nginx certbot
$C up -d redis nginx certbot
```

Upgrade Postgres **major** versions only with a dump/restore plan.

---

## 7. Configuration and secrets

- Production secrets live in the root `.env` on the server (mode `600`, not in git). `.env.example` / `.env.production.example` are templates only.
- Required in production: `APP_ENV=production`, strong `JWT_SECRET_KEY` (≥ 32 chars), `ADMIN_EMAIL` / `ADMIN_PASSWORD` (≥ 16 chars), `DB_INIT_ON_STARTUP=false`, `SEED_DEMO_USERS=false`, DB URL with `sslmode=require`.
- The dev seed accounts (`admin@health.local / admin123`, etc.) must **never** exist in production. Check: `$C exec db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select email from users where email like '%@health.local';"` → expect 0 rows.
- Feature flags (`ENABLE_*`) are the first lever in an incident — turning a flag off is safer than reverting code.
- After editing `.env`: `$C up -d backend celery_worker` (re-creates containers so new env is read).
- Elevated accounts (doctor approval aside) are created by an admin via **Admin → Users → Create user**; public signup only allows patient and doctor.

---

## 8. Incident playbook

| Symptom | First checks | Fix |
|---|---|---|
| Site down | `$C ps`, `$C logs --tail 50 nginx frontend` | `$C up -d`; if `nginx` fails, check `server-nginx/conf.d/*.conf` syntax: `$C exec nginx nginx -t` |
| 502 from nginx | backend/frontend container up? | `$C restart backend frontend`; check backend startup logs |
| Backend crash-loops at startup | `$C logs backend` — usually a config validation error or a failing migration | fix `.env` or revert the migration; restore if data damaged |
| TLS error / expired cert | `$C logs certbot` | `$C run --rm --entrypoint certbot certbot renew` then `$C exec nginx nginx -s reload` |
| Disk full | `df -h`, `du -sh backups logs`, `docker system df` | prune images/build cache; move old backups off-host; rotate `logs/backend/` |
| AI features failing | backend logs for provider errors | check key/quota; switch `LLM_PROVIDER`; or set the feature's `ENABLE_*=false` |
| PDF download slow/failing | backend logs for warm-up / WeasyPrint errors | `$C restart backend`; fonts must be cached in the image (`fc-cache`) |
| Suspected breach | `audit_logs`, nginx logs | rotate `JWT_SECRET_KEY`, DB password, API keys; disable compromised accounts; preserve logs |

After any incident: write a short note (what, when, impact, fix, follow-up) and, if behaviour has to change, open an OpenSpec change.

---

## 9. Code-health rules for maintainers

- Keep `main` deployable; every PR runs `pytest` (backend) and `npm run lint` (frontend) locally before merge.
- Every behaviour change has a spec (Guide 1). Keep `openspec/specs/` matching what is deployed.
- Don't add raw `fetch`/`axios` in the frontend; use `lib/api/`.
- Don't add a second SQLAlchemy engine.
- Remove `*.bak*` files (e.g. `docker-compose.server.yml.bak-20261125`) once the change they guarded has been stable for a release.
- Update `CLAUDE.md` and `README.md` when commands, env vars or architecture change.
