# Transfer Value Transition Simulator

> "If we sign this player, what happens to their value — and how do you know?"

A full-stack tool that turns a **player + a hypothetical destination** into an
evidence-backed answer: a predicted market-value **range** 12 months after the
move, and — crucially — the **real, named historical transfers** that back that
prediction up. It is built to convince a non-technical club owner in 30 seconds,
not to impress with a black-box score.

- **Backend:** Python + FastAPI (service/repository architecture, typed throughout)
- **Frontend:** React + TypeScript (Vite)
- **Data:** Transfermarkt via the public [`davidcariboo/player-scores`](https://www.kaggle.com/datasets/davidcariboo/player-scores) dataset
- **Runs with a single `docker compose up`**

---

## Quick start (Docker — recommended)

The prepared data artefacts are committed to the repo, so no data download is
needed to run the app.

```bash
cp .env.example .env      # optional; defaults work as-is
docker compose up --build
```

Then open **http://localhost:8080**. The API is on **http://localhost:8000**
(interactive docs at http://localhost:8000/docs).

That's it — no manual data steps.

---

## What it does — the three views

### View 1 · Player search
Accent-insensitive name search. Each result shows position, club, league and
current market value, and links straight into the profile.

### View 2 · Player profile
The baseline picture: age, club, league (with its strength tier), value and peak
value, a market-value history chart, and **performance in context** — per-90
metrics expressed as **percentiles within the player's position group**, because
a raw "0.6 goals per 90" means nothing to an owner but "88th percentile among
attackers" does.

### View 3 · Transition Simulator (the core)
Pick a destination (a specific club, or at minimum a league) and get:

- A **predicted value range** (e.g. "€38–46M within 12 months"), never a single
  false-precision number, with a **confidence level**.
- A **Similar Transitions** panel: real, named players who made a comparable
  move, each with a **before → after mini chart** so the pattern is visible at a
  glance — including moves where value **went down**.
- A **plain-language narrative** stitching the comps together the way a scout
  would say it out loud.
- **Visible uncertainty**: when the comparable pool is thin, the UI says so
  instead of dressing up a small sample as a confident forecast.

---

# Methodology write-up

This is the part that matters most. The whole design is built around one
principle: **the prediction and the evidence are the same thing.** The forecast
is literally the middle of the distribution of what happened to comparable
players — so every number on screen is traceable to named precedents.

## 1. How we framed the problem

An owner does not want a model score; they want **precedent**. So we did not
train an opaque regressor to predict a value delta. Instead we built an
**empirical, comparable-transitions engine**: find real transfers that resemble
the move in question, then report the distribution of what actually happened to
those players' values. The "similar transitions" panel is not an explanation
bolted onto a prediction — it *is* the prediction.

Trade-off: this ties forecast quality directly to how many good comparables
exist. For common moves that is a strength (lots of evidence); for unusual
profiles it produces small samples — which we surface honestly rather than hide.

## 2. Data: what we used, how we processed it, what we discarded

**Source.** The [`davidcariboo/player-scores`](https://www.kaggle.com/datasets/davidcariboo/player-scores)
Transfermarkt dataset (mirrored publicly, weekly-updated). We use six tables:
`players`, `player_valuations`, `transfers`, `clubs`, `competitions`,
`appearances`.

**The analytical core is precomputed by an offline ETL**
([`backend/scripts/build_transitions.py`](backend/scripts/build_transitions.py))
into compact parquet artefacts the API serves. Row counts after processing:

| Artefact | Rows | Purpose |
|---|---|---|
| `transitions` | ~7,500 | the comparable-move pool (before/after per real transfer) |
| `players` | ~50,000 | search + profile |
| `valuations` | ~508,000 | value-history timeline |
| `player_stats` | ~9,300 | per-90 metrics + percentiles |
| `leagues` | 32 | league strength + tier |
| `clubs` | ~800 | destination picker |

**Building a transition.** For each real transfer we find:
- **value before** = the latest valuation on/before the transfer date (within 12
  months prior); fallback to the market value stamped on the transfer record.
- **value after** = the valuation **nearest to +365 days**, accepted only inside
  a 180–550 day window so we never stretch a stale valuation across an
  implausible gap.

**What we discarded** (and why):
- Transfers with far-future/garbage dates (Transfermarkt has some), self-moves
  (same club id), and moves where the player's origin/destination league can't
  be tiered.
- Transfers with no usable before **or** after valuation in-window — no
  evidence, no comp.
- Deltas below −95% or above +1000% — data errors, not real value moves.
- `appearances` older than mid-2021 for the percentile view, so "performance in
  context" reflects a player's **current** level, not their career average.
  Players with <900 minutes are excluded as too small a sample.

## 3. How we define "similar" (and why)

Two dimensions, stated explicitly:

**"Similar league" is data-driven, not hand-ranked.** We score each league by
the **90th-percentile market value of its players** and bucket leagues into
**5 tiers** (1 = strongest). We chose a high percentile over the mean because it
captures *the level of top talent a league sustains* while ignoring the long
tail of fringe squad players. We deliberately avoided a hand-maintained ranking
(or wage-budget/UEFA-coefficient joins) because those add external data we'd
have to defend and keep current; a value-based tier is transparent and derived
from the same source as everything else.
*(Honest caveat — see Limitations: this puts the Saudi Pro League and MLS higher
than football intuition would, because a handful of superstar signings inflate
their 90th percentile.)*

**"Similar move" is a weighted similarity score** over four features
([`comparables_service.py`](backend/app/services/comparables_service.py)):

| Feature | Weight | Rationale |
|---|---|---|
| Destination tier | 0.35 | the question is fundamentally "into a league like this" |
| Origin tier | 0.30 | where you're coming *from* shapes the jump |
| Age at move | 0.20 | value dynamics differ sharply by age curve |
| Pre-move value | 0.15 | a €5M and a €80M move aren't the same market |

**Position is a hard filter** (a striker's value dynamics are not evidence for a
keeper's). Everything else is soft. Comps below a similarity floor are dropped,
and the pool is capped for stable percentiles.

## 4. From comps to a forecast

The predicted range is the **25th–75th percentile of the comparable delta
distribution, weighted by similarity**
([`valuation_service.py`](backend/app/services/valuation_service.py)), applied to
the player's current value. The midpoint is the weighted median. We report a
range, not a point, on purpose — it is the middle of the evidence.

**Confidence** is a function of sample size *and* agreement:
- `<3` comps → very low, `3–7` → low, `8–19` → medium, `20+` → high.
- If the comps strongly disagree (wide inter-quartile spread), confidence is
  knocked down a level. Wide disagreement is not high confidence.

## 5. Design tensions (addressed explicitly, on screen)

- **Survivorship bias.** We never filter to winners. Around **half** of all
  transitions in the dataset saw value fall, and the comps panel shows the
  losers alongside the gainers. The "% of comps that lost value" is displayed
  prominently.
- **Confounding.** A value can move because of the transfer, or because the
  whole market inflated. We compute a **market-inflation index** (median market
  value over time) and report the median outcome **both raw and
  inflation-adjusted**, so an owner can see "was it the move, or the market?".
  We explicitly **do not** control for age curve, playing time or injuries — and
  we say so in the on-screen method notes.
- **Small-N.** For thin pools the UI shows a warning banner and the confidence
  drops to low/very-low; with zero comps it refuses to fake a forecast.
- **Time window.** One horizon — **12 months** — chosen once and applied
  identically to every comp, so the panel is internally consistent.

## 6. Limitations & what we'd change to trust it with real money

- **The tiering metric is imperfect.** The 90th-percentile-value tier over-rates
  leagues with a few superstar signings (Saudi, MLS). With more time: use a
  trimmed mean or blend in wage budgets / UEFA coefficients.
- **No causal inference.** We adjust for market inflation but not for age curve,
  minutes, injuries, or the fee paid. The forecast is "what happened to similar
  moves", not "what this move *causes*".
- **Valuations are Transfermarkt's crowd estimates**, not transfer fees or
  balance-sheet values — directionally useful, not audited.
- **Thin tails.** For €100M+ or very unusual profiles the comparable pool is
  genuinely small; the tool tells you so rather than pretending otherwise.
- **To put real money on it** we'd add: fee data and wage budgets, a proper
  hold-out backtest of the range's calibration (do 50% of outcomes really land
  in the 25–75 band?), age-curve adjustment, and per-league valuation-lag
  correction.

---

## Architecture

```
backend/
  app/
    main.py                    # FastAPI app factory + CORS + health
    core/                      # settings, shared constants, utils
    data/loader.py             # THE only filesystem touch point (parquet -> memory)
    repositories/              # data access, one per table (no logic)
    services/                  # comparables / valuation / percentile / narrative / orchestration
    schemas/                   # Pydantic response models
    api/routes/                # thin endpoint handlers
  scripts/
    download_data.py           # fetch raw CSVs
    build_transitions.py       # offline ETL -> data/prep/*.parquet
  tests/                       # matching + value-delta unit tests
  data/prep/                   # committed prepared artefacts (served at runtime)
frontend/
  src/
    api/                       # typed client + response types
    components/                # charts, pickers, percentile bars, states
    pages/                     # SearchPage / ProfilePage / SimulatorPage
```

**Separation of concerns** is strict: endpoints depend only on services;
services depend on repositories; **only** `data/loader.py` reads files. No
DataFrame ever leaks into an endpoint handler.

## API

| Method | Path | Description |
|---|---|---|
| GET | `/api/players/search?q=&limit=` | name search |
| GET | `/api/players/{id}` | full profile + percentiles + value history |
| GET | `/api/leagues` | destination leagues (with tier) |
| GET | `/api/clubs/search?q=` | destination clubs |
| GET | `/api/players/{id}/simulate?to_league_id=` or `?to_club_id=` | the simulation |
| GET | `/api/health` | data row counts |

## Tests

The brief requires tests on the logic that matters most — comparable matching
and the value-delta calculation. Both are covered with synthetic fixtures (fast,
no data dependency):

```bash
cd backend
python -m venv .venv && .venv/Scripts/activate   # (Windows) or: source .venv/bin/activate
pip install -r requirements.txt
pytest
```

## Local development (without Docker)

**Backend**
```bash
cd backend
python -m venv .venv && .venv/Scripts/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend**
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, proxies /api -> :8000
```

## Regenerating the data (optional)

The prepared artefacts are committed, but the pipeline is fully reproducible:

```bash
cd backend
python scripts/download_data.py       # raw CSVs -> data/raw/ (gitignored)
python scripts/build_transitions.py   # -> data/prep/*.parquet
```

## Environment variables

See [`.env.example`](.env.example): `FRONTEND_PORT`, `BACKEND_PORT`, and
`DATA_DIR` (path inside the backend container to the parquet artefacts).

## Deploy on Vercel (frontend + API on one project)

This repo includes a [`vercel.json`](vercel.json) that builds the React app and
runs the FastAPI backend as a **Python serverless function** at `/api/*`, with
the same-origin setup as Docker (no `VITE_API_BASE` needed).

### Steps

1. Push the repo to GitHub (if not already).
2. Go to [vercel.com/new](https://vercel.com/new) → **Import** your repository.
3. Leave **Root Directory** as the repo root (`.`).
4. Vercel reads `vercel.json` automatically:
   - **Build:** `frontend` (Vite → `frontend/dist`)
   - **API:** [`api/index.py`](api/index.py) bundles [`backend/app`](backend/app) and [`backend/data/prep`](backend/data/prep) via `includeFiles`
5. Click **Deploy**.

After deploy, open your `*.vercel.app` URL. Test the API at `/api/health`.

### Optional env vars (Vercel → Project → Settings → Environment Variables)

| Variable | Purpose |
|---|---|
| `DATA_DIR` | Only if you relocate parquet files; default is `backend/data/prep` inside the function bundle |
| `CORS_ORIGINS` | Comma-separated extra origins (e.g. a custom domain) |

CORS already allows `https://*.vercel.app` and the current deployment URL.

### Plan / limits (important)

The API loads **pandas + ~5MB of parquet** on cold start. That can take several
seconds and needs enough memory:

- **Hobby:** function timeout is **10s** and memory is limited — the first API
  request after idle may time out. If that happens, upgrade to **Pro** (see
  `maxDuration: 60` in `vercel.json`) or use the split deploy below.
- **Pro:** usually sufficient for this demo workload.

For a production-grade API, many teams host the **frontend on Vercel** and the
**backend on Render/Railway/Fly** (Docker), then set `VITE_API_BASE` to the
backend URL at build time. Docker Compose remains the simplest local/full-stack
option.

### Split deploy (frontend on Vercel only)

1. In Vercel, set **Root Directory** to `frontend`.
2. Build command: `npm run build`, output: `dist`.
3. Deploy the backend elsewhere (e.g. Render web service from `backend/Dockerfile`).
4. Add Vercel env var **`VITE_API_BASE`** = `https://your-api.onrender.com` (no trailing slash).
5. Redeploy the frontend so Vite bakes in the API URL.

## Deploy on Render (recommended for full stack)

Render runs the **FastAPI backend in Docker** (with your parquet data) and hosts the
**React app as a static site**. This avoids Vercel’s serverless cold-start limits
for pandas.

### Option A — Blueprint (easiest)

1. Push this repo to GitHub.
2. [Render Dashboard](https://dashboard.render.com/) → **New** → **Blueprint**.
3. Connect the repo; Render reads [`render.yaml`](render.yaml).
4. Apply the blueprint. You get two services:
   - **`transfer-value-api`** — Docker web service (`backend/Dockerfile`)
   - **`transfer-value-web`** — static site; `VITE_API_BASE` is set from the API’s
     `RENDER_EXTERNAL_URL` at build time.
5. Open the **static site URL** (e.g. `https://transfer-value-web.onrender.com`).
   The first API call after idle may take ~30s on the **free** plan while the API wakes up.

Health check: `https://transfer-value-api.onrender.com/api/health`

### Option B — Manual (two services)

**1. Backend (Web Service)**

| Setting | Value |
|--------|--------|
| Type | Web Service |
| Runtime | Docker |
| Root Directory | `backend` |
| Dockerfile | `./Dockerfile` |
| Plan | Free (or paid for always-on) |

No extra env vars required; `DATA_DIR` defaults to `data/prep` inside the image.

**2. Frontend (Static Site)**

| Setting | Value |
|--------|--------|
| Root Directory | `frontend` |
| Build Command | `npm install && npm run build` |
| Publish Directory | `dist` |

**Environment variable (required at build time):**

| Key | Value |
|-----|--------|
| `VITE_API_BASE` | `https://<your-api-service>.onrender.com` (no trailing slash) |

Add a **Rewrite** rule: `/*` → `/index.html` (SPA routing).

Redeploy the static site after the API URL is final so the build picks up `VITE_API_BASE`.

### Render vs Vercel for this project

| | Render | Vercel (`vercel.json`) |
|--|--------|------------------------|
| API | Long-lived Docker container | Serverless Python |
| Cold start | ~30s after sleep (free tier) | Heavy pandas import; 10s limit on Hobby |
| Best for | **Full stack / assessment demo** | Frontend-only + external API |

Docker Compose on your machine is still the fastest local experience.

## Deploy on Railway

Railway runs **two services** from the same repo: Docker API + Node static server for the
React build. Config: [`backend/railway.toml`](backend/railway.toml) and
[`frontend/railway.toml`](frontend/railway.toml).

### 1. Create the project

1. [railway.com/new](https://railway.com/new) → **Deploy from GitHub repo** → select this repository.
2. You’ll start with one service; we’ll add a second.

### 2. Backend service (`transfer-value-api`)

1. Open the service → **Settings** → **Root Directory** → `backend`.
2. **Settings** → **Build** → builder should use **Dockerfile** (from `railway.toml`).
3. **Settings** → **Networking** → **Generate domain** (e.g. `transfer-value-api-production.up.railway.app`).
4. Deploy and wait until healthy. Test: `https://<api-domain>/api/health`.

Rename the service to **`transfer-value-api`** (optional but matches variable references below).

### 3. Frontend service (`transfer-value-web`)

1. In the same Railway project: **+ New** → **GitHub Repo** → same repository (second service).
2. **Root Directory** → `frontend`.
3. **Variables** → add (required at **build** time for Vite):

   | Variable | Value |
   |----------|--------|
   | `VITE_API_BASE` | `https://${{transfer-value-api.RAILWAY_PUBLIC_DOMAIN}}` |

   Replace `transfer-value-api` with your **backend service name** if different. No trailing slash.

4. **Networking** → **Generate domain** for the public UI URL.
5. Deploy. Open the frontend domain in the browser.

If the UI loads but API calls fail, check **CORS** (API allows `*.up.railway.app`) and that
`VITE_API_BASE` was set **before** the frontend build (trigger **Redeploy** after changing it).

### 4. Pricing note

Railway bills via **usage credits** (trial for new accounts, then pay-as-you-go). It is not
the same as Render’s always-free web tier, but setup is fast and Docker + pandas run reliably.

### Quick checklist

- [ ] Backend root: `backend`, health: `/api/health`
- [ ] Frontend root: `frontend`, `VITE_API_BASE` → `https://<api-domain>`
- [ ] Both services have public domains
- [ ] Search → profile → simulator works end-to-end
