What I checked
Database: docker compose up -d db starts PostgreSQL 17 and it reports healthy.
Backend run locally: it connects to the real database. /api/health and /api/health/db both return {"status":"ok"}, the API docs page loads, and the frontend's address is allowed to call it. Alembic can also connect.
Backend in Docker: docker compose up -d --build builds and runs it, and both health checks pass there too.
Tests: the single smoke test passes, both locally and inside the container.
Frontend: it type-checks and builds.
Extension: manifest.json is valid JSON. I haven't loaded the extension into Chrome; you can do that with "Load unpacked".
This only shows that the plumbing works.

Three things happened on your machine along the way:

Docker Desktop wasn't running, so I started it.
A PostgreSQL installed directly on Windows is already using port 5432, so the container uses 5433. I left your existing install alone.
The db container is still running. Stop it with docker compose down.
I also ran git init but made no commit.

1. Folder structure

LeetTracker/   docker-compose.yml  .env.example  .gitignore  README.md
├─ extension/  manifest.json, popup/, content/, background/, services/
├─ frontend/   index.html, package.json, tsconfig.json, vite.config.ts, public/
│  └─ src/     main.tsx, App.tsx, components/, pages/, charts/, hooks/, services/, types/
└─ backend/    Dockerfile, requirements.txt, alembic.ini, pytest.ini, migrations/, tests/
   └─ app/     main.py, api/routes/, models/, schemas/, services/, recommendation/,
               database/, core/, integrations/leetcode/
The README has the full annotated tree, a table of what each folder is responsible for, Mermaid diagrams, setup steps, and a "where do I put new code?" table.

2. Main architectural decisions
Strict layers in the backend. Routes call services, services call models, and models use SQLAlchemy. Services never import FastAPI, so you can reuse them in scripts and tests.
LeetCode code lives in two places only: backend/app/integrations/leetcode/ and extension/services/leetcode-collector.js. The backend side is just an interface (LeetCodeSource). It doesn't assume any particular query works or that the full submission history is available.
The recommendation engine is plain Python. A service loads the data, passes it in and gets ranked results back, so you can test it without a database or web server.
One .env file at the project root is read by Docker Compose, the backend and Vite. Vite only passes variables starting with VITE_ to the browser. Nothing secret is in the source code, and the database password has no default, so the backend refuses to start without it.
A small connection check in the extension: the popup's "Check backend connection" button sends a message to the background worker, which calls the backend. It's a real test of that link and the pattern later features will follow.
Synchronous SQLAlchemy rather than async, because it's simpler to learn and plenty fast for one user.
3. Changes from your requested structure
Added backend/app/integrations/leetcode/ to keep LeetCode code separate (your boundary 6). Putting it inside services/ would mix it with business logic.
frontend/index.html is at the frontend root, not in public/, because Vite requires it there.
Added tools beyond your stack: Vite, pydantic-settings, psycopg, uvicorn, pytest and httpx2. Each is needed to run, configure or test the stack you chose; the README explains why. Recharts and a page router aren't installed yet.
Added backend/Dockerfile, backend/pytest.ini and a /api/health/db endpoint, so the setup can actually be checked.
The project root is LeetTracker/ (your current folder) rather than a new leetcode-tracker/ folder inside it.
4. Commands

Copy-Item .env.example .env          # then set a real POSTGRES_PASSWORD (and in DATABASE_URL)
docker compose up -d db
cd backend; python -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements.txt; alembic upgrade head; uvicorn app.main:app --reload
cd ..\frontend; npm install; npm run dev
# Extension: chrome://extensions → Developer mode → Load unpacked → extension/
In your copy, .env and the backend's .venv folder already exist. Change the placeholder password change-me in both POSTGRES_PASSWORD and DATABASE_URL. If you change it after the database has been created, also run docker compose down -v, which deletes the database so it's recreated with the new password.

5. Recommendations before you start building
Investigate LeetCode first. Which endpoints you can use, and whether the full history is available, decides whether the extension or the backend collects the data. I'd expect the extension (option A in the README), because it already has your logged-in session and the backend never handles your LeetCode credentials.
Create a users table now with a single row, and give every per-user table a user_id from the first migration. This is the cheapest way to make multi-user support possible later.
Make syncing safe to repeat. Store LeetCode's own submission ID with a unique constraint, so syncing the same data twice never creates duplicates.
Store the raw data LeetCode sends (for example in a JSON column) next to the cleaned-up fields. Then if LeetCode's format changes or your parsing improves, you can reprocess it without fetching again.
Add a simple shared token later. With no login, anything on your machine can call the API. That's acceptable on 127.0.0.1 for now, but a token the extension and frontend send with each request would be a cheap safeguard before auto-sync exists.
Keep the frontend types in step with the backend by hand for now. Generating them from FastAPI's OpenAPI description is possible later, but it isn't worth the extra tooling yet.
