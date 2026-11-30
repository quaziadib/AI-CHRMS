# Guide 3 — Local Deployment Guideline

How to run AI-CHRMS on your own machine. Pick **one** of the three options:

| Option | Use when | Hot reload | Command |
|---|---|---|---|
| **A. Local dev stack** (recommended) | Day-to-day development | Backend + frontend | `docker compose -f docker-compose.local.yml up --build` |
| **B. Full stack** | Production-like run, demos | No | `docker compose up --build` |
| **C. Hybrid** | Debugging with an IDE / breakpoints | Yes | DB + Redis in Docker, backend and frontend on the host |

---

## 1. Prerequisites

| Tool | Version | Needed for |
|---|---|---|
| Git | any | all |
| Docker Desktop **or** Docker Engine + Compose v2 | Compose ≥ 2.20 | all |
| Python | 3.12+ | option C, running tests |
| Node.js + pnpm | Node 20+ (22 recommended), `corepack enable pnpm` | option C, linting |
| WeasyPrint system libs (pango, cairo, gdk-pixbuf, fontconfig) | — | option C only (prescription PDFs) |
| An LLM API key (Anthropic / OpenAI / Google / Groq) | — | optional; AI features only |

Resources: ~4 GB free RAM for Docker and ~5 GB disk for images.

Ports used by default: **3000** (frontend), **8000** (backend), **5433** (Postgres), **6379** (Redis). Override them if taken (see §6).

```bash
git clone <repo-url> AI-CHRMS
cd AI-CHRMS
```

---

## 2. Configure the environment

```bash
cp .env.example .env
```

Edit `.env`:

```dotenv
# REQUIRED for option B (option A has a dev default). ≥32 random chars:
JWT_SECRET_KEY=<paste output of: python3 -c "import secrets; print(secrets.token_urlsafe(48))">

# Optional — enables risk scoring, recommendations, chatbot, summaries, plans
LLM_PROVIDER=anthropic            # anthropic | openai | google | groq
LLM_MODEL=                        # blank = backend default for the provider
ANTHROPIC_API_KEY=<your key>      # the key that matches LLM_PROVIDER

# 50 synthetic patients with 10 assessments each
SEED_SYNTHETIC_DATA=true
```

Without an API key, login, forms, records, admin and prescriptions all work; AI endpoints return errors.

`.env` is git-ignored. Never commit it and never copy production values into it.

---

## 3. Option A — Local dev stack (recommended)

```bash
docker compose -f docker-compose.local.yml up --build
```

First start takes a few minutes (image build + `pnpm install` + seeding 50 patients). It is ready when:

- backend logs show `Database bootstrap complete` / `Application startup complete`
- frontend logs show `Ready` on port 3000

What you get:

- `backend/app/` is bind-mounted; uvicorn `--reload` restarts on save.
- `frontend/` is bind-mounted; Next.js dev server with HMR.
- A Celery worker for forecasting jobs.
- Isolated project name `chrms-local`, so it won't collide with option B containers/volumes.

Daily use:

```bash
docker compose -f docker-compose.local.yml up -d          # start in background
docker compose -f docker-compose.local.yml logs -f backend
docker compose -f docker-compose.local.yml down           # stop, keep data
docker compose -f docker-compose.local.yml down -v        # stop AND wipe DB + node_modules volumes
```

After changing `backend/pyproject.toml`: `docker compose -f docker-compose.local.yml up --build backend celery_worker`.
After changing `frontend/package.json`: `docker compose -f docker-compose.local.yml down && docker volume rm chrms-local_fe_node_modules && docker compose -f docker-compose.local.yml up`.

---

## 4. Option B — Full stack (production-like)

```bash
docker compose up --build            # foreground
docker compose up --build -d         # background
docker compose down                  # stop (keeps postgres_data volume)
```

Requires `JWT_SECRET_KEY` in `.env` — Compose refuses to start without it. Frontend is a production Next.js build; code changes need `docker compose up --build`.

Optional Nginx reverse proxy on 80/443 (needs certs in `nginx/ssl/`):

```bash
docker compose --profile production up --build
```

> `docker-compose.server.yml` is the real production server config (TLS, backups, certbot). Don't use it on a laptop.

---

## 5. Option C — Hybrid (backend + frontend on the host)

### 5.1 Infrastructure

```bash
docker compose -f docker-compose.local.yml up -d db redis
```

### 5.2 Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -e . pytest
```

Create `backend/.env`:

```dotenv
DATABASE_URL=postgresql://healthadmin:healthpass123@localhost:5433/healthdb
REDIS_URL=redis://localhost:6379/0
JWT_SECRET_KEY=<32+ char secret>
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=<key>
SEED_SYNTHETIC_DATA=true
```

Note the host view: `localhost:5433` (inside Docker it is `db:5432`).

```bash
uvicorn app.main:app --reload --port 8000
# optional, second terminal — async forecasting jobs:
celery -A app.celery_app worker --loglevel=info
```

PDF rendering needs WeasyPrint's native libraries on the host:
- Debian/Ubuntu: `sudo apt install libpango-1.0-0 libpangoft2-1.0-0 libcairo2 libgdk-pixbuf-2.0-0 fontconfig fonts-dejavu-core`
- macOS: `brew install pango`

### 5.3 Frontend

```bash
cd frontend
corepack enable pnpm
pnpm install
BACKEND_URL=http://localhost:8000 pnpm dev
```

`BACKEND_URL` tells the Next.js `/v1/*` rewrite where the API is (default `backend:8000` only resolves inside Docker).

---

## 6. Verify it works

| Check | URL / command | Expected |
|---|---|---|
| Frontend | http://localhost:3000 | Landing / login page |
| API health | `curl http://localhost:8000/health` | `{"status": "ok", …}` |
| API docs | http://localhost:8000/docs | Swagger UI |
| Proxy path | http://localhost:3000/docs, or log in via the UI | Swagger UI served through Next.js → FastAPI |
| DB | `docker compose -f docker-compose.local.yml exec db psql -U healthadmin -d healthdb -c "select count(*) from users;"` | > 50 with synthetic data |

### Seed accounts (local only)

| Role | Email | Password |
|---|---|---|
| Admin | `admin@health.local` | `admin123` |
| Patient (demo) | `demo@health.local` | `demo123` |
| Doctor | `doctor@health.local` | `doctor123` |
| National admin | `national@health.local` | `national123` |
| Synthetic patients | `patient001@health.local` … `patient050@health.local` | `patient123` |

Full roster: [docs/demo-users/README.md](../demo-users/README.md).

Quick smoke test: log in as **demo** → submit the health form → see a risk result; log in as **doctor** → open a patient → write a prescription → log in as **demo** → download the PDF; log in as **national** → national dashboard loads.

---

## 7. Running tests and checks locally

```bash
# Backend — DB-backed tests run when Postgres is reachable at DATABASE_URL, otherwise they skip
cd backend && source .venv/bin/activate
DATABASE_URL=postgresql://healthadmin:healthpass123@localhost:5433/healthdb pytest

# Frontend
cd frontend
pnpm lint
npx tsc --noEmit      # build ignores type errors; check them here
pnpm build            # optional: production build check
```

Only ever point tests at a **local** database. They create and delete rows.

---

## 8. Port conflicts and overrides

Add to `.env`:

| Stack | Variables |
|---|---|
| Option A (`docker-compose.local.yml`) | `LOCAL_FRONTEND_PORT`, `LOCAL_BACKEND_PORT`, `LOCAL_DB_PORT`, `LOCAL_REDIS_PORT` |
| Option B (`docker-compose.yml`) | `FRONTEND_PORT`, `BACKEND_PORT`, `REDIS_PORT` (Postgres fixed at 5433) |

Example: `LOCAL_BACKEND_PORT=8001`, then API docs are at http://localhost:8001/docs.

---

## 9. Troubleshooting

| Problem | Cause / fix |
|---|---|
| `JWT_SECRET_KEY must be set in .env` | Option B needs it in root `.env`. |
| `port is already allocated` | Another service (or the other compose stack) uses the port. `docker ps`, stop it, or override ports (§8). |
| Backend: `password authentication failed` | DB volume was created with different `POSTGRES_*` creds. Wipe: `down -v` (destroys local data). |
| Backend: `could not translate host name "db"` | Running backend on host with the Docker URL. Use `localhost:5433` (option C). |
| Frontend loads, API calls 404/502 | Next.js can't reach backend — set `BACKEND_URL` (option C) or check `backend` container logs. |
| Login works then immediately logs out | `JWT_SECRET_KEY` changed between restarts, or browser has stale tokens — clear site data. |
| Risk score / chatbot errors | No or wrong LLM key for `LLM_PROVIDER`; check backend logs. Or turn off with `ENABLE_*=false`. |
| `OSError: cannot load library 'pango…'` | WeasyPrint libs missing on host (option C) — see §5.2. |
| Frontend changes not picked up in Docker on macOS/Windows | `WATCHPACK_POLLING=true` is set in option A; for option B you must rebuild. |
| `pnpm install` fails in container after dependency change | Remove the `fe_node_modules` volume (§3). |
| Seeding is slow on first start | Expected with `SEED_SYNTHETIC_DATA=true`; set `false` for a faster empty DB. |

### Reset everything

```bash
docker compose -f docker-compose.local.yml down -v
docker compose down -v
docker compose -f docker-compose.local.yml up --build
```
