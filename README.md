# Multi-Rate Pricing Calculator

Full-stack quotes/billing-style web app: users authenticate, create documents with line items, apply per-line discounts and tax, finalize drafts into immutable records, and run a date-range summary report.

**Live URL:** _Add your Vercel URL here after deploy_  
**API URL:** _Add your Render URL here after deploy_

## Architecture

```
React (Vite) on Vercel  --HTTPS JWT-->  FastAPI on Render  -->  Neon Postgres
                              |
                     pure calculations module
                     (integer cents, unit-tested)
```

- **Frontend** never invents money math as source of truth; it displays totals returned by the API.
- **Backend** owns validation, lifecycle (draft/finalized), and all totals.
- **Secrets** live only in platform env vars (Neon / Render / Vercel). Nothing sensitive is committed.

## Stack

| Layer | Choice |
|-------|--------|
| API | FastAPI + SQLAlchemy + Alembic |
| DB | PostgreSQL (local Docker / Neon in prod) |
| Auth | Email + password, JWT bearer tokens |
| UI | React + Vite + React Router |
| Deploy | Vercel (SPA) + Render (API) + Neon (DB) |

## Local setup

### Prerequisites

- Python **3.12+** (recommended; matches the API Docker image)
- Node.js 20+
- Docker (for local Postgres)

### 1. Clone and configure env

```bash
cp .env.example .env
cp frontend/.env.example frontend/.env.local
```

Edit `.env` if needed. Defaults match `docker-compose.yml`.

### 2. Start Postgres

```bash
docker compose up -d
```

### 3. Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### 4. Frontend

```bash
cd frontend
npm install
npm run dev
```

App: http://localhost:5173

## Calculation and rounding policy

**Strategy:** all money is stored and computed as **integer cents**. API request/response fields use decimal strings (`"100.00"`). Conversion happens at the HTTP boundary.

**Per-line algorithm** (discount before tax; round half-up to the nearest cent for percent-derived amounts):

1. `line_subtotal = quantity × unit_price_cents`
2. Discount (exactly one mode):
   - **percent** → `round_half_up(line_subtotal × percent / 100)`
   - **fixed** → fixed amount in cents; **rejected** if it exceeds the line subtotal (we do not clamp)
   - **none** → `0`
3. `after_discount = line_subtotal − discount_amount`
4. `tax_amount = round_half_up(after_discount × tax_percent / 100)` (or `0` if no tax)
5. `line_total = after_discount + tax_amount`

**Document totals:**

| Field | Definition |
|-------|------------|
| Subtotal | Sum of line subtotals (before discounts) |
| Total discount | Sum of line discount amounts |
| Total tax | Sum of line tax amounts |
| Grand total | Sum of line totals (= subtotal − discount + tax) |

### Worked sample (from the assignment)

| Line | Qty | Unit | Discount | Tax | Line total |
|------|-----|------|----------|-----|------------|
| Widget A | 2 | 100.00 | 10% | 5% | 189.00 |
| Widget B | 1 | 50.00 | — | 5% | 52.50 |
| Service fee | 1 | 200.00 | $20 fixed | — | 180.00 |

Document: **subtotal 450.00**, **discount 40.00**, **tax 11.50**, **grand total 421.50**.

Rules confirmed:

1. Discount applies before tax.
2. Tax is on the discounted amount (Widget A: 5% of 180, not 200).
3. A line has percent **or** fixed discount, not both.
4. Fixed discount over subtotal → **422** with a clear error (reject, not clamp).

Unit tests live in `backend/tests/test_calculations.py`.

```bash
cd backend && pytest tests/test_calculations.py -q
```

## Document lifecycle

| Status | Behavior |
|--------|----------|
| `draft` | Fully editable (metadata + lines). Can be deleted. |
| `finalized` | Read-only. PATCH/DELETE return **409** (`Document is finalized and cannot be edited`). |

- `POST /api/documents/{id}/finalize` locks a draft after validation.
- **Finalize validation:** rejects empty title/customer, zero lines, quantity &lt; 1, negative prices, empty descriptions (422 with details).
- **Duplicate:** `POST /api/documents/{id}/duplicate` copies any document into a **new draft** (title gets ` (copy)`, issue date = today).

## Summary report

`GET /api/reports/summary?from=YYYY-MM-DD&to=YYYY-MM-DD`

Includes **finalized documents only** whose `issue_date` falls in the inclusive range. Drafts are excluded so the report reflects issued invoices.

Returns: document count, sum of grand totals, sum of tax, sum of discounts.

## API overview

| Method | Path | Notes |
|--------|------|-------|
| POST | `/api/auth/signup` | Create user |
| POST | `/api/auth/login` | JWT |
| GET | `/api/auth/me` | Current user |
| GET/POST | `/api/documents` | List / create (lines nested on create) |
| GET/PATCH/DELETE | `/api/documents/{id}` | Get / replace draft / delete draft |
| POST | `/api/documents/{id}/finalize` | Lock |
| POST | `/api/documents/{id}/duplicate` | New draft copy |
| GET | `/api/documents/{id}/print` | Server-rendered printable HTML |
| GET | `/api/reports/summary` | Date-range KPIs |

Line items are managed via nested `lines` on create/PATCH (full replace of lines on update).

## Deploy (free tier) — no secrets in Git

### 1. Neon Postgres

1. Create a free project at [neon.tech](https://neon.tech).
2. Copy the connection string.
3. Use the SQLAlchemy form: `postgresql+psycopg://USER:PASSWORD@HOST/DB?sslmode=require`

### 2. Render (API)

1. Connect this GitHub repo.
2. Use Docker runtime with root directory `backend` (or apply `render.yaml`).
3. Set env vars in the Render dashboard:

| Variable | Source |
|----------|--------|
| `DATABASE_URL` | Neon connection string (`postgresql+psycopg://…`) |
| `JWT_SECRET` | Long random string (Render can generate) |
| `CORS_ORIGINS` | Your Vercel origin, e.g. `https://your-app.vercel.app` |

4. Health check: `/health`. The Docker image runs `alembic upgrade head` then uvicorn.

### 3. Vercel (frontend)

1. Import the repo; set **Root Directory** to `frontend`.
2. Framework preset: Vite.
3. Env var: `VITE_API_BASE_URL=https://your-api.onrender.com` (no trailing slash).
4. Redeploy after the API URL is known.

### 4. GitHub Actions

`.github/workflows/ci.yml` runs calculation unit tests and a frontend production build on push/PR. It does **not** need production secrets.

## Assumptions and tradeoffs

- JWT stored in `localStorage` (XSS risk). Acceptable for a take-home; production should prefer httpOnly cookies + CSRF strategy.
- Report = finalized only (documented above).
- Free-tier Render services cold-start; first request after idle may be slow.
- Single currency (implicit); amounts are unitless decimals.
- Delete allowed for drafts only; finalized docs remain for reporting history.
- Printable view is HTML (`window.print()` / server HTML), not PDF generation.

## What I’d improve before production

- httpOnly secure cookies, refresh tokens, rate limiting on auth
- Audit log of finalize / edits
- Optimistic concurrency / `updated_at` checks
- PDF export, email delivery
- Stronger password policy and email verification
- Background job for large reports; pagination on document list
- OpenTelemetry / structured logging

## Project layout

```
pricing-calculator/
  backend/app/services/calculations.py   # pure money math
  backend/app/services/documents.py      # lifecycle
  backend/tests/test_calculations.py
  frontend/src/pages/                    # UI
  docker-compose.yml
  render.yaml
  .env.example
```
