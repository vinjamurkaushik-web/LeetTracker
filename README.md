# LeetCode Tracker

A personal, locally run platform for tracking LeetCode practice and recommending what to solve next.

> **Status: Phase 6 implemented (manual LeetCode sync); awaiting verification with the real account.** The database, the idempotent LeetCode import, the REST API, a dashboard injected into leetcode.com by a Chrome extension, weak-topic preferences, a rule-based recommendation engine and a manual **Sync** button that imports new submissions from your signed-in LeetCode session are implemented and tested. The sync has been tested against a mocked LeetCode, not yet against leetcode.com itself (see [LeetCode sync](#leetcode-sync-phase-6)). The backend starts automatically with Docker Desktop. Automatic background syncing is not implemented. See [Planned features](#11-planned-features-not-implemented-yet).

---

## 1. What the project does

When finished, LeetCode Tracker will:

- Retrieve your LeetCode questions and submission history.
- Store that data in **your own** PostgreSQL database.
- Track solved questions, topics covered, difficulty levels and submission history.
- Analyse your strengths and weaknesses across DSA topics.
- Recommend LeetCode questions based on your performance and preferences.
- Sync new submissions when you press **Sync** (implemented). Automatic background sync may follow.

It is built for **one user running it on their own machine**. The code is organised so that multi-user support could be added later without restructuring the project.

---

## 2. Technologies

| Part | Technology | Why |
|---|---|---|
| Browser extension | Chrome Manifest V3 | Injects the dashboard into leetcode.com; runs inside your logged-in LeetCode session |
| Frontend | React + TypeScript, built with **Vite** | Dashboard UI, bundled as the extension's content script |
| Charts | Hand-written SVG/CSS | Small bundle (the dashboard loads on every LeetCode page); no chart library |
| Backend | Python + FastAPI | REST API and business logic |
| Database | PostgreSQL 17 | Stores all data |
| ORM | SQLAlchemy 2 | Python ↔ database mapping |
| Migrations | Alembic | Versioned database schema changes |
| Settings | pydantic-settings | Loads typed config from environment variables |
| Containers | Docker + Docker Compose | Runs PostgreSQL and the backend; both restart automatically |
| Tests | pytest, Vitest, node:test | Backend, frontend and extension tests |
| Version control | Git | |

**Additions beyond the requested stack, and why:**

- **Vite** (frontend build tool and dev server). A React + TypeScript app needs some bundler. Vite is the current standard; Create React App is deprecated.
- **pydantic-settings**. It is FastAPI's standard way to read environment variables into a validated settings object. It ships from the same project as Pydantic, which FastAPI already uses.
- **psycopg 3**. SQLAlchemy needs a PostgreSQL driver.
- **uvicorn**. FastAPI needs an ASGI server to run.
- **pytest + httpx2**. These run the backend tests; FastAPI's `TestClient` needs httpx2.
- **Vitest** (dev only). Runs the frontend unit tests with the same configuration as Vite.
- **@types/chrome** (dev only). TypeScript types for the Chrome extension APIs.

---

## 3. Folder structure

```
LeetTracker/                      <- project root (the "leetcode-tracker" folder)
├── docker-compose.yml            PostgreSQL + backend containers (restart automatically)
├── docker-compose.dev.yml        Optional: backend with auto-reload for backend development
├── assets/mascot/                Original mascot artwork (kept unchanged)
├── .env.example                  Template for environment variables (copy to .env)
├── .gitignore
├── README.md
│
├── extension/                    Chrome extension (Manifest V3) - load this folder in Chrome
│   ├── manifest.json             Extension definition, permissions, entry points
│   ├── assets/                   mascot.png (256 px) and toolbar icons
│   ├── dist/content.js           Built dashboard (from frontend/, git-ignored)
│   ├── popup/
│   │   ├── popup.html            The window shown when you click the toolbar icon
│   │   └── popup.js              Popup UI logic; talks only to the background worker
│   ├── background/
│   │   └── service-worker.js     Performs backend requests; keeps per-tab dashboard state
│   └── services/
│       ├── backend-api.js        The only place that calls our FastAPI backend
│       └── leetcode-collector.js Pointer only: LeetCode requests live in frontend/src/integrations/leetcode/
│
├── frontend/                     React + TypeScript dashboard (Vite), built into the extension
│   ├── index.html                Local preview page (`npm run dev`)
│   ├── package.json              Dependencies and npm scripts
│   ├── tsconfig.json             TypeScript compiler settings
│   ├── vite.config.ts            Builds extension/dist/content.js; preview server
│   └── src/
│       ├── content/              Content-script entry and Shadow DOM mount
│       ├── dev/                  Preview-page entry
│       ├── App.tsx               Mascot + dashboard panel, per-tab open state
│       ├── env.tsx               Host services (transport, storage, mascot URL) via context
│       ├── components/           Mascot, Dashboard, Navigation, Recommendations, Weaknesses, ui/
│       ├── pages/                The five sections (Home, Weaknesses, Analytics, Revision, All Problems)
│       ├── charts/               SVG/CSS donut and bar charts
│       ├── hooks/                useApi, useAction, useRecommendations, useStoredState, ...
│       ├── services/             api.ts (typed endpoints), transport.ts, storage.ts
│       ├── styles/               Design tokens, reset, stylesheet bundle for the Shadow DOM
│       └── types/api.ts          TypeScript types matching backend responses
│
└── backend/                      Python + FastAPI
    ├── Dockerfile                Container image for the backend
    ├── requirements.txt          Python dependencies
    ├── alembic.ini               Alembic configuration
    ├── pytest.ini                Pytest configuration
    ├── app/
    │   ├── main.py               Creates the FastAPI app, CORS, mounts routes
    │   ├── core/
    │   │   └── config.py         Settings loaded from environment variables
    │   ├── database/
    │   │   ├── base.py           SQLAlchemy declarative Base for all models
    │   │   └── session.py        Engine, sessions, get_db dependency
    │   ├── api/
    │   │   ├── router.py         Collects all route modules under /api
    │   │   ├── errors.py         Shared error responses (404 docs, 503 handler)
    │   │   └── routes/
    │   │       ├── health.py     GET /api/health and /api/health/db
    │   │       ├── questions.py  GET /api/questions...
    │   │       ├── submissions.py GET /api/submissions...
    │   │       └── progress.py   GET /api/progress...
    │   ├── models/               SQLAlchemy models (Question, Topic, QuestionTopic, Submission, UserProgress)
    │   ├── schemas/              Pydantic request/response models (API contract)
    │   │   ├── common.py         Pagination, sorting, filter types, error body
    │   │   ├── health.py
    │   │   ├── question.py
    │   │   ├── submission.py
    │   │   └── progress.py
    │   ├── services/             Business logic: import, sync, API queries, pagination, progress
    │   ├── recommendation/       Recommendation engine (pure Python)
    │   └── integrations/
    │       └── leetcode/         GraphQL/CDP client, normalizers, typed domain records, LeetCodeSource protocol
    ├── scripts/                  CLI scripts (e.g. `import_leetcode.py`)
    ├── experiments/              Isolated feasibility experiments (Phase 1 `leetcode_retrieval/`)
    ├── migrations/               Alembic migration environment
    │   ├── env.py
    │   ├── script.py.mako        Template for new migration files
    │   └── versions/             Generated migration files
    └── tests/
        ├── conftest.py           Isolated-schema database and API client fixtures
        ├── factories.py          Test record builders
        ├── test_health.py
        ├── test_phase2_import_and_progress.py
        ├── test_questions_api.py
        ├── test_submissions_api.py
        ├── test_progress_api.py
        └── test_api_contract.py
```

Empty folders hold a `.gitkeep` file so that Git tracks them.

---

## 4. Responsibilities

The most important rule: **each layer talks only to the layer directly below it.**

### Extension (`extension/`)

| Folder | Responsibility | Must NOT |
|---|---|---|
| `popup/` | Shows status and buttons; sends messages to the background worker | Call the backend or LeetCode directly |
| `dist/` | The dashboard content script, built from `frontend/`. Never edit it by hand | |
| `background/` | Receives messages, performs backend requests via `services/`, stores per-tab dashboard state, later runs scheduled syncs (`chrome.alarms`) | Keep important state in global variables (MV3 workers are short-lived; use `chrome.storage`) |
| `services/` | `backend-api.js` talks to FastAPI (allow-listed paths only) | Talk to LeetCode. The LeetCode requests run in the page, in `frontend/src/integrations/leetcode/` |

### Frontend (`frontend/src/`)

| Folder | Responsibility |
|---|---|
| `content/` | Mounts the dashboard into an isolated Shadow DOM on leetcode.com |
| `components/` | Reusable UI building blocks with no data fetching |
| `pages/` | One component per dashboard section; assembles components and charts |
| `charts/` | Lightweight SVG/CSS charts |
| `hooks/` | Data-loading and state logic (e.g. `useApi()` calls `services/api.ts`) |
| `services/` | The **only** place that talks to the backend (through the background worker in the extension); `sync.ts` runs a sync |
| `integrations/leetcode/` | The **only** place that talks to LeetCode: same-origin GraphQL requests with the signed-in session (sync) |
| `types/` | TypeScript interfaces that mirror backend schemas |

Data flows through the frontend as **page → hook → service → backend**.

### Backend (`backend/app/`)

| Folder | Responsibility | Must NOT |
|---|---|---|
| `api/routes/` | HTTP endpoints. Validate input, call a service, return a schema | Contain business logic or raw SQL |
| `schemas/` | Pydantic models: the JSON shapes the API accepts and returns | Be used as database tables |
| `services/` | Business logic: syncing, deduplicating, computing progress | Import FastAPI (so services stay reusable from scripts and tests) |
| `models/` | SQLAlchemy tables | Be returned directly from routes |
| `database/` | Engine, sessions, Base class | Know about specific tables |
| `recommendation/` | Ranking and selection of questions to suggest | Access HTTP or the frontend. Ideally it receives data and returns results |
| `integrations/leetcode/` | Everything LeetCode-specific: formats, field names, endpoints | Leak LeetCode field names into services or models |
| `core/` | Settings and shared utilities (later: logging, custom errors) | |
| `migrations/` | Alembic migration scripts (schema history) | Be edited after being applied. Create a new migration instead |
| `tests/` | pytest tests | |

---

## 5. How the parts communicate

```mermaid
flowchart LR
    subgraph Browser
        LC[leetcode.com page]
        subgraph Extension
            CS[content script:<br/>React dashboard in Shadow DOM]
            BG[background service worker]
            PU[popup]
            ES[services: backend-api]
        end
    end

    subgraph Backend [FastAPI backend - 127.0.0.1:8000, Docker]
        R[api/routes]
        S[services]
        REC[recommendation]
        INT[integrations/leetcode]
        M[models + database]
    end

    DB[(PostgreSQL<br/>Docker container)]

    CS -. injected into .-> LC
    CS -- chrome message --> BG
    PU -- chrome message --> BG
    BG --> ES
    CS -- same-origin GraphQL, your session --> LC
    ES -- REST / JSON --> R
    R --> S
    S --> INT
    S --> REC
    S --> M
    M -- SQLAlchemy --> DB
```

Rules enforced by this design:

1. The dashboard and popup reach the backend **only** through the background worker, via REST + JSON on `http://127.0.0.1:8000/api/...`.
2. **Nothing except the backend touches PostgreSQL.** The database port is bound to `127.0.0.1` only.
3. Routes call services, services call models, and models use SQLAlchemy.
4. LeetCode details are isolated in two places: `frontend/src/integrations/leetcode/` (browser side, used by sync) and `backend/app/integrations/leetcode/` (server side, used by the initial import).
5. Database models (`models/`) and API shapes (`schemas/`) are separate.
6. Secrets and configuration come from environment variables (`.env`), never from source code.

---

## 6. Data flow: LeetCode → database

There are two ways in, and both write through `backend/app/services/sync_service.py`:

- **Initial import (Phase 2):** `python scripts/import_leetcode.py` loads the question catalogue and, using a Chrome session over CDP, your full history.
- **Sync button (Phase 6):** the dashboard reads new submissions in your signed-in leetcode.com tab and sends them to the backend.

```mermaid
sequenceDiagram
    participant LC as leetcode.com/graphql
    participant CS as Dashboard (content script)
    participant BG as Background worker
    participant API as POST /api/sync/leetcode
    participant DB as PostgreSQL

    CS->>BG: GET /api/sync/status
    BG-->>CS: newest stored submission (the cut-off)
    CS->>LC: userStatus, then submissionList pages (same origin, your cookies)
    LC-->>CS: submissions, newest first
    CS->>BG: all retrieved records (only if retrieval was complete)
    BG->>API: POST JSON
    API->>DB: insert missing (ON CONFLICT DO NOTHING), recalculate user_progress, one transaction
    API-->>CS: counts: retrieved, new, already stored, newly solved
```

Your LeetCode cookies are HttpOnly: no LeetTracker code reads, stores or forwards them, and the backend never contacts LeetCode for sync.

---

## 7. How the recommendation engine fits in

```
Dashboard --POST /api/recommendations/{topic|top|weakness}--> routes/recommendations.py
    -> services/recommendation_service.py
         1. PostgreSQL filters the candidates (never solved, never attempted, free,
            allowed difficulty, wanted topics) and loads topic stats and preferences
         2. calls app/recommendation/ (pure Python: assessment, allocation, selection)
         3. saves the batch and its questions (recommendation history)
    <- returns schemas.RecommendationBatch (questions, reasons, notes)
```

Because `recommendation/` receives plain data and returns plain results, it is unit-tested without a database, and the strategy can change without touching the API, database or frontend. See [Recommendation engine (Phase 5)](#recommendation-engine-phase-5) for the rules.

---

## 8. Local setup

### Prerequisites

- Git
- Docker Desktop (running)
- Python 3.12+
- Node.js 20+ and npm
- Google Chrome (for the extension)

### Steps

```powershell
# 1. Create your environment file
Copy-Item .env.example .env        # macOS/Linux: cp .env.example .env
#    then open .env and set a real POSTGRES_PASSWORD (and update DATABASE_URL to match)

# 2. Start PostgreSQL and the backend (they then restart with Docker Desktop)
docker compose up -d --build

# 3. Backend tools on your machine (migrations, import, tests)
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1         # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head               # applies migrations
cd ..

# 4. Build the dashboard into the extension
cd frontend
npm install
npm run build                      # writes extension/dist/content.js
cd ..

# 5. Extension
#   Chrome -> chrome://extensions -> enable "Developer mode"
#   -> "Load unpacked" -> select the extension/ folder
#   Open https://leetcode.com/ and click the mascot in the bottom-right corner
```

### Check that it works

| URL | Expected |
|---|---|
| http://localhost:8000/api/health | `{"status":"ok"}` (API running) |
| http://localhost:8000/api/health/db | `{"status":"ok"}` (API can reach PostgreSQL) |
| http://localhost:8000/docs | Interactive API documentation |
| https://leetcode.com/ | Mascot in the bottom-right corner; clicking it opens the dashboard showing **Connected** |

Run the backend tests with `cd backend` and then `pytest`.

---

## 9. Environment variables

All configuration lives in **one** `.env` file at the project root. It is git-ignored. `.env.example` is the committed template.

| Variable | Used by | Meaning |
|---|---|---|
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | Docker Compose | Credentials and database name for the PostgreSQL container |
| `POSTGRES_PORT` | Docker Compose | Port on your machine for PostgreSQL. Defaults to **5433** so it does not clash with a PostgreSQL installed directly on Windows (which uses 5432) |
| `DATABASE_URL` | Backend, Alembic | Connection string used when running the backend on your machine. Must match the values above |
| `APP_ENV` | Backend | `development` for now |
| `CORS_ORIGINS` | Backend | Comma-separated browser origins allowed to call the API |
| `VITE_API_BASE_URL` | Frontend | Backend URL used by the preview page (`npm run dev`). The extension does not use it. **Anything starting with `VITE_` is visible in the browser, so never put secrets in these** |

How each part reads its configuration:

- The backend reads settings in `app/core/config.py` (environment variables first, then the root `.env`).
- Vite is pointed at the root `.env` by `envDir: ".."` in `vite.config.ts`.
- When the backend runs inside Docker Compose, `docker-compose.yml` builds its `DATABASE_URL` with host `db` instead of `localhost`.
- The extension cannot read `.env`. Its backend address, `http://127.0.0.1:8000`, is the constant in `extension/services/backend-api.js` and must match `host_permissions` in `extension/manifest.json` and the backend port in `docker-compose.yml`. (`127.0.0.1` rather than `localhost`, so the request never goes to IPv6 `::1`.)

---

## 10. Running the database and backend

```powershell
# PostgreSQL + backend in Docker (normal use; both restart automatically)
docker compose up -d --build
docker compose ps                  # both should show "(healthy)"

# Backend development with auto-reload, in Docker
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d backend

# OR: backend on your machine (stop the container first so port 8000 is free)
docker compose stop backend
cd backend; .venv\Scripts\Activate.ps1; uvicorn app.main:app --reload

# Stop everything (data is kept in the postgres_data volume)
docker compose down
# Stop and DELETE all database data
docker compose down -v
```

### Database migrations and initial LeetCode import

```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
```

To run the controlled, idempotent initial import (public question catalogue via HTTPS + personal submission history via an already logged-in Chrome browser with remote debugging enabled at `http://127.0.0.1:9222`):

```powershell
cd backend
.\.venv\Scripts\python.exe -m scripts.import_leetcode
```

Optional flags:

- `--questions-only`: import/update only the public `questions`, `topics`, and `question_topics` catalogue.
- `--submissions-only`: import only personal `submissions` and recalculate `user_progress`.
- `--cdp-url http://127.0.0.1:9222`: specify a custom Chrome DevTools Protocol URL.

Re-running `import_leetcode` is safe and idempotent: existing questions, topics, and submissions are deduplicated by `leetcode_id` / `slug` / `leetcode_submission_id` without creating duplicates or storing any cookies/credentials.

### Implemented database schema (Phase 2)

| Table | Purpose | Key Constraints & Indexes |
|---|---|---|
| `questions` | Master LeetCode problem catalogue | Unique `leetcode_id` & `title_slug`; indexed `frontend_id`, `difficulty` |
| `topics` | LeetCode topic tags | Unique indexed `slug` |
| `question_topics` | Many-to-many join between `questions` and `topics` | Unique `(question_id, topic_id)`; FK `CASCADE` |
| `submissions` | Every submission attempt (Accepted and non-Accepted) | Unique `BigInteger` `leetcode_submission_id`; nullable FK `question_id` (`SET NULL`); `question_title_slug` retained for reconciliation; UTC `submitted_at` |
| `user_progress` | Single-user aggregated progress per attempted question (1-to-1) | Unique FK `question_id` (`CASCADE`); `is_solved`, `attempts_count`, `accepted_count`, first/last submission & accepted UTC timestamps |

Remember to import every new model module in `app/models/__init__.py`, or Alembic autogenerate will not see it.

### REST API (Phase 3)

Start the backend as shown above, then open **http://localhost:8000/docs** for Swagger UI, where every endpoint can be tried in the browser. These Phase 3 endpoints are read-only; the Phase 5 endpoints are listed [below](#recommendation-engine-phase-5).

| Endpoint | Returns | Parameters |
|---|---|---|
| `GET /api/questions` | Question catalogue | `difficulty`, `topic`, `is_solved`, `search`, `sort_by` (`frontend_id`, `title`, `difficulty`), `order` |
| `GET /api/questions/{question_id}` | One question with topics and progress | |
| `GET /api/questions/{question_id}/submissions` | All attempts at one question | `order` |
| `GET /api/submissions` | Submission history | `status`, `language`, `question_id`, `question_slug`, `date_from`, `date_to`, `order` |
| `GET /api/submissions/{submission_id}` | One submission with its question | |
| `GET /api/progress` | Progress of each **attempted** question | `is_solved`, `difficulty`, `topic` |
| `GET /api/progress/summary` | Overall totals | |
| `GET /api/progress/topics` | Counts per topic | |
| `GET /api/progress/difficulty` | Counts for Easy, Medium, Hard | |

Behaviour shared by all endpoints:

- **Pagination:** lists (except the two statistics lists) take `page` (from 1) and `limit` (default 20, max 100) and return `items`, `page`, `limit`, `total` and `total_pages`. Filters apply first. A page past the end is empty, not an error.
- **IDs:** URLs use the internal `id`, not LeetCode's `frontend_id` or `leetcode_submission_id`.
- **Topic, status and language** ignore case. `topic` accepts a name or slug. Unknown values return an empty page.
- **`is_solved=false`** on `/questions` includes never-attempted questions; on `/progress` it means attempted but not solved.
- **Dates** are whole UTC days, both ends included. All timestamps are UTC.
- **Unmapped submissions** (question not in the catalogue) are listed with `question_id: null`.
- **Topic statistics overlap:** a question counts once in each of its topics, so do not add topic rows together.

| Error | When | Body |
|---|---|---|
| 404 | The question or submission does not exist | `{"detail": "Question not found"}` |
| 422 | Invalid value, or an unknown query parameter | FastAPI's standard list of validation errors |
| 503 | PostgreSQL is unreachable | `{"detail": "Database unavailable"}` |

Examples (in PowerShell, use `curl.exe` or `Invoke-RestMethod`):

```powershell
curl.exe "http://localhost:8000/api/questions?difficulty=Medium&topic=Array&is_solved=true&limit=1"
curl.exe "http://localhost:8000/api/submissions?status=Accepted&language=python3&date_from=2026-12-01"
curl.exe "http://localhost:8000/api/progress/summary"
```

```json
{
  "items": [
    {
      "id": 11,
      "frontend_id": "11",
      "title": "Container With Most Water",
      "title_slug": "container-with-most-water",
      "difficulty": "Medium",
      "url": "https://leetcode.com/problems/container-with-most-water/",
      "is_paid_only": false,
      "topics": [
        {"name": "Array", "slug": "array"},
        {"name": "Greedy", "slug": "greedy"},
        {"name": "Two Pointers", "slug": "two-pointers"}
      ],
      "is_solved": true
    }
  ],
  "page": 1,
  "limit": 1,
  "total": 17,
  "total_pages": 17
}
```

```json
{
  "total_questions": 4143,
  "attempted_questions": 68,
  "solved_questions": 61,
  "attempted_unsolved_questions": 7,
  "unattempted_questions": 4075,
  "total_submissions": 169,
  "accepted_submissions": 72,
  "unmapped_submissions": 0,
  "solved_easy": 38,
  "solved_medium": 22,
  "solved_hard": 1
}
```

### Chrome extension (Phase 4)

The dashboard lives **inside leetcode.com**. A floating mascot appears in the bottom-right corner of every LeetCode page. Click it to open the dashboard over the right half of the page; LeetCode stays visible and usable on the left.

**Install (once):**

```powershell
cd frontend
npm install
npm run build                      # writes extension/dist/content.js
```

Then in Chrome: `chrome://extensions` → enable **Developer mode** → **Load unpacked** → select the `extension/` folder. Open any `https://leetcode.com/` page.

After changing dashboard code, run `npm run build` again (or keep `npm run watch` running), click the reload icon on the extension card in `chrome://extensions`, and refresh the LeetCode tab.

**Using it:**

| Action | How |
|---|---|
| Open the dashboard | Click the mascot |
| Close it | Click the mascot in the dashboard header, the × button, or press Esc |
| Move the mascot | Drag it up or down; the position is remembered |
| Open a problem | Click its title; the dashboard stays open on the next page |
| Refresh data | ⟳ button in the dashboard header |

The coloured dot on the mascot and the pill in the header show the connection: **Connected**, **Database offline** (backend up, PostgreSQL down) or **Backend offline**. When something is down, a banner explains the command that fixes it.

| Section | Data |
|---|---|
| Home | Totals, then two recommendation options: **Choose your topics** (search, pick 1–2 topics, Generate → 5 questions) and **Top recommended questions** (5 questions chosen from your history, generated automatically the first time). Both show the reason for each question and keep showing your last batch until you ask for a new one |
| Weaknesses | Your weak topics with High / Medium / Low priority, saved in PostgreSQL; **Generate 10 questions** for them; the Hard progression (locked / unlocked) with the previous batch's progress (e.g. 6/10 solved); neutral topic progress from `/api/progress/topics` |
| Analytics | Solved vs attempted, submission outcomes (`/api/submissions?status=…`), difficulty table, most-practised topics |
| Revision | Attempted-but-unsolved and solved questions from `/api/progress`; questions you bookmark, stored in the browser |
| All Problems | `/api/questions` with title search, difficulty, status (solved / attempted, not solved / not attempted), topic and pagination |

**Where state is kept:**

- Open/closed state, current section and All Problems filters: per tab, in `chrome.storage.session` (survive LeetCode page loads, forgotten when the tab closes).
- Weak topics and their priorities: **PostgreSQL** (`/api/preferences/topics`). Topics marked as weak in Phase 4 (kept in the browser) are offered once as an import on the Weaknesses page.
- Saved revision questions and mascot position: `chrome.storage.local` in this Chrome profile.

**How it is built:**

- The React dashboard (`frontend/src/`) is bundled by Vite into one classic script, `extension/dist/content.js`, that Chrome injects into `https://leetcode.com/*`.
- It renders inside a **Shadow DOM** attached to `<html>`: LeetCode's CSS cannot reach it, its CSS cannot reach LeetCode, and LeetCode's own DOM is never modified. Styles use px (not rem) so LeetCode's font size has no effect, and key presses inside the dashboard do not trigger LeetCode shortcuts.
- All backend requests go through the background service worker (`extension/background/service-worker.js` → `extension/services/backend-api.js`), which only allows `GET` to `/api/health`, `questions`, `submissions`, `progress`, `topics`, `preferences`, `recommendations` and `sync`, `POST` to `/api/recommendations/…` and `/api/sync/…`, and `PUT`/`DELETE` to `/api/preferences/…`, all on `http://127.0.0.1:8000`. No CORS change is needed for leetcode.com.
- The mascot image is `extension/assets/mascot.png`, a cropped 256 px copy of the original, which is kept unchanged in `assets/mascot/mascot-original.png`.

**Preview page:** `cd frontend; npm run dev` opens http://localhost:5173, which mounts the same dashboard over a stand-in page and calls the backend directly (allowed by `CORS_ORIGINS`). Useful for UI work; the real product is the extension.

### Recommendation engine (Phase 5)

Plain Python and SQL; no LLM or machine learning. Every rule's numbers live in `backend/app/recommendation/config.py`.

| Endpoint | Purpose |
|---|---|
| `GET /api/topics?search=` | Topic catalogue with IDs and question counts (for the pickers) |
| `GET /api/preferences/topics` | Saved weak topics with priority |
| `PUT /api/preferences/topics` | Replace the whole list: `{"topics": [{"topic_id": 12, "priority": "high"}]}` |
| `DELETE /api/preferences/topics/{topic_id}` | Remove one weak topic (the topic itself stays) |
| `POST /api/recommendations/topic` | `{"topic_ids": [12, 46]}` (1 or 2) → 5 questions |
| `POST /api/recommendations/top` | 5 questions chosen from your history |
| `POST /api/recommendations/weakness` | 10 questions for the saved weak topics (409 if none saved) |
| `GET /api/recommendations/weakness/progress` | Hard eligibility and the previous Weakness batch's progress |
| `GET /api/recommendations/latest?mode=` | Last batch of a mode, or `null` |
| `GET /api/recommendations/history?mode=&page=&limit=` | All batches, newest first, with solved counts |
| `GET /api/recommendations/{batch_id}` | One batch with its questions |

**Rules shared by all modes**

- Never recommended: solved questions, attempted-but-unsolved questions, paid-only questions. These rules are never relaxed.
- Easy and Medium only (Weakness mode can add Hard, see below). The difficulty mix aims for 2 Easy + 3 Medium (Weakness: 4 + 6) but follows what is available.
- A question tagged with several requested topics appears once, and is preferred.
- Questions from the last **3** batches of the same mode are skipped; never-recommended questions come first; older recommendations become eligible again. If too few remain, the window shrinks 3 → 2 → 1 → 0 and the batch says so (`repeat_relaxed`, `notes`).
- Fewer questions than requested are returned, with an explanation, when the pool is too small.

**Top recommended.** Each topic you have practised is assessed from `user_progress`:

| Assessment | Rule (defaults) |
|---|---|
| Insufficient exposure | fewer than 3 attempted questions; never called weak |
| Demonstrated difficulty | success rate below 70%, or 2+ unsolved questions with 3+ submissions per question |
| Strong | 5+ attempted, success rate 85%+, fewer than 3 submissions per question |
| Unclassified | enough attempts, mixed evidence |

Topics are taken in this order, one question each: demonstrated difficulty (lowest success rate first), unclassified (most practice useful), strong topics not practised for 60+ days, and one low-exposure topic as an *exploration pick*. Strong topics practised recently are skipped. Each reason quotes the numbers behind it, for example *"You have a low success rate in Counting: 2 of 4 attempted questions solved."*

**Weakness mode.** Your priorities decide the mix: slots are shared High 3 : Medium 2 : Low 1 (DP High + Graphs High + Trees Medium → 4 + 4 + 2), every topic gets at least one slot when possible, and slots a topic cannot fill go to the others. The automatic assessment only adds context to the reasons and breaks ties within the same priority.

**Hard progression.** Hard becomes eligible when at least 60% (6 of 10) of the **previous Weakness batch** is solved, judged on current `user_progress`. Home batches and overall totals do not count. Eligible is not forced: the mix then aims for 3 Easy + 5 Medium + 2 Hard.

**History.** Each batch is stored in `recommendation_batches` (mode, time, requested and returned counts, Hard eligibility, relaxation, notes), with its topics in `recommendation_batch_topics` and its questions in `recommendation_items` (position, reason, topic). Whether an item is solved is read live from `user_progress`.

**Keeping it current.** Recommendations use `user_progress` as stored. A question solved on LeetCode since your last sync still counts as unsolved until you press **Sync**. A sync updates `user_progress`, and every rule above (exclusions, solved counts, Hard unlocking) follows on the next request. Stored batches are not rewritten; their items show as solved.

### LeetCode sync (Phase 6)

Press **Sync** in the dashboard header (on a leetcode.com tab where you are signed in). It is manual only; nothing syncs in the background.

| Endpoint | Purpose |
|---|---|
| `GET /api/sync/status` | Stored totals and the newest stored submission (the cut-off for incremental sync) |
| `POST /api/sync/leetcode` | Import submissions retrieved from LeetCode; returns the counts |

Request (sent by the dashboard; the submission objects are LeetCode's `submissionList` nodes):

```json
{"mode": "incremental", "complete": true, "pages_fetched": 1,
 "submissions": [{"id": "2216035946", "title": "Two Sum", "titleSlug": "two-sum", "status": 10,
   "statusDisplay": "Accepted", "lang": "python3", "langName": "Python3",
   "timestamp": "1797240000", "runtime": "1 ms", "memory": "17.9 MB", "url": "/submissions/detail/2216035946/"}]}
```

Response:

```json
{"status": "success", "mode": "incremental", "total_retrieved": 5, "new_submissions": 3,
 "duplicates_skipped": 2, "unmapped_submissions": 0, "unmapped_slugs": [],
 "newly_solved_questions": 1, "newly_solved": [{"id": 1, "frontend_id": "1", "title": "Two Sum", "title_slug": "two-sum", "difficulty": "Easy"}],
 "total_submissions": 172, "solved_questions": 62, "message": "Imported 3 new submissions. 1 newly solved."}
```

**How it works**

- **Authentication:** the request to `https://leetcode.com/graphql` is made from the leetcode.com page itself with `credentials: "include"`, exactly like LeetCode's own pages. LeetTracker never asks for, reads, stores or logs cookies or tokens, and no extension permission was added.
- **Pagination:** `submissionList` returns at most 20 per page, newest first. *Incremental* (the button) reads until the page that reaches the newest stored submission. *Full re-check* (link in the result strip) reads the whole history. There is a 300 ms pause between pages and a cap of 100 pages (incremental) or 500 (full).
- **All or nothing:** if anything goes wrong (not signed in, expired session, 403/429/5xx, network error, unexpected format, pagination not advancing, page cap reached), nothing is sent and the strip says why. The backend also refuses `"complete": false`.
- **No duplicates:** submissions are matched by LeetCode's submission ID, which has a unique index. Inserts use `ON CONFLICT DO NOTHING`, existing rows are never modified or deleted, every attempt (including Wrong Answer, TLE...) is kept, and a PostgreSQL advisory lock serialises overlapping syncs. Running it twice imports nothing the second time.
- **Progress:** after inserting, the existing `recalculate_user_progress` rebuilds `user_progress` in the same transaction. Any failure rolls everything back.
- **Problems not in the local catalogue** (published after your last catalogue import) are stored with no question link and reported as a warning. Run `python scripts/import_leetcode.py --questions-only`, then the next sync or import links them.
- **After a sync** every dashboard section reloads. No recommendation batch is generated, and old batches are not rewritten. The time of the last successful sync is kept in `chrome.storage.local`, so no schema change was needed.

**Limitations**

- Not yet run against leetcode.com itself: automated browsers are blocked there, so tests use a mocked GraphQL endpoint with the same shapes as the Phase 1 findings. If LeetCode refuses the request (for example by requiring a CSRF header), the strip shows *"LeetCode refused the request"* and nothing is imported.
- Sync works only inside a leetcode.com tab, not in the `npm run dev` preview.

### Automatic backend start

The backend runs as a Docker container next to PostgreSQL. Both have `restart: unless-stopped`, and Docker Desktop is set to start when you sign in to Windows, so **after a one-time `docker compose up -d` the API is available whenever Docker Desktop is running**. Nothing is started from the extension, and both ports are bound to `127.0.0.1` only.

- Cost when idle: about 70 MB of memory and ~0.1% CPU for the backend container. The backend runs without `--reload`, because watching a Windows folder from Docker costs constant CPU.
- Make sure Docker Desktop's setting *General → Start Docker Desktop when you sign in to your computer* is on.
- Backend code changes: `docker compose restart backend` (the source folder is mounted). Dependency changes: `docker compose up -d --build backend`.
- Developing the backend with auto-reload: `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d backend`, or stop the container (`docker compose stop backend`) and run uvicorn yourself on port 8000.
- `docker compose stop` keeps the services stopped (also after a reboot) until the next `docker compose up -d`.

### Frontend and extension tests

```powershell
cd frontend
npm run typecheck                  # TypeScript
npm test                           # Vitest: API client, transports, error mapping, recommendation/preference logic, LeetCode sync client
cd ..
node --test extension/services/backend-api.test.mjs   # background worker's allowed-path checks
```

### Backend tests

```powershell
docker compose up -d db            # the tests need PostgreSQL
cd backend
.\.venv\Scripts\python.exe -m pytest                              # everything
.\.venv\Scripts\python.exe -m pytest tests/test_questions_api.py  # one resource
```

Database tests create a temporary PostgreSQL schema and drop it afterwards. They never modify your imported data.

---

## 11. Planned features (not implemented yet)

- [x] **Investigation:** which LeetCode endpoints are usable, and whether full submission history is retrievable (Phase 1)
- [x] Database schema and first migration (`questions`, `topics`, `question_topics`, `submissions`, `user_progress`) (Phase 2)
- [x] Backend `LeetCodeGraphQLSource` + idempotent initial import CLI + `UserProgress` calculation (Phase 2)
- [x] Manual LeetCode submission sync (`POST /api/sync/leetcode`, Sync button) (Phase 6; real-account check pending)
- [x] Question catalogue, submission, progress, and topic statistics API endpoints (Phase 3)
- [x] Chrome extension dashboard injected into leetcode.com, with SVG/CSS charts (Phase 4)
- [x] Automatic backend start with Docker Desktop (Phase 4)
- [x] Topic preferences (Phase 5)
- [x] Recommendation engine and recommendation history (Phase 5)
- [ ] Automatic background sync (`chrome.alarms` in the extension)
- [ ] (Future, optional) Authentication and multi-user support

### Implemented & planned data model

```mermaid
erDiagram
    QUESTION ||--o{ QUESTION_TOPIC : tagged
    TOPIC ||--o{ QUESTION_TOPIC : tags
    QUESTION ||--o{ SUBMISSION : has
    QUESTION ||--o| USER_PROGRESS : tracks
    TOPIC ||--o| USER_TOPIC_PREFERENCE : "marked weak"
    RECOMMENDATION_BATCH ||--o{ RECOMMENDATION_BATCH_TOPIC : "generated for"
    TOPIC ||--o{ RECOMMENDATION_BATCH_TOPIC : ""
    RECOMMENDATION_BATCH ||--o{ RECOMMENDATION_ITEM : contains
    QUESTION ||--o{ RECOMMENDATION_ITEM : recommended
```

- **Implemented (Phase 2, single-user):** `questions`, `topics`, `question_topics`, `submissions`, and `user_progress`.
- **Implemented (Phase 5):** `user_topic_preferences`, `recommendation_batches`, `recommendation_batch_topics`, `recommendation_items`.
- **Possible later:** multi-user support.

---

## Where do I put new code?

| I want to... | Put it in |
|---|---|
| Add an API endpoint | `backend/app/api/routes/<resource>.py`, then register it in `api/router.py` |
| Define request/response JSON | `backend/app/schemas/<resource>.py` |
| Add a database table | `backend/app/models/<entity>.py`, import it in `models/__init__.py`, then autogenerate a migration |
| Write business logic | `backend/app/services/<area>_service.py` |
| Change how LeetCode data is read | `backend/app/integrations/leetcode/` (import) and/or `frontend/src/integrations/leetcode/` (sync) |
| Change recommendation logic | `backend/app/recommendation/` |
| Add a config value | `backend/app/core/config.py` and `.env.example` |
| Call a new endpoint from the dashboard | `frontend/src/services/api.ts`, plus a type in `frontend/src/types/` |
| Add a dashboard section | `frontend/src/pages/`, then list it in `frontend/src/components/Navigation/sections.ts` and `App.tsx` |
| Add a chart | `frontend/src/charts/` |
| React to something on leetcode.com | `frontend/src/content/` → message → `extension/background/service-worker.js` |
