# LeetCode Tracker — Project Progress

## Phase 1: LeetCode GraphQL Retrieval Feasibility Test — Completed

- Verified public unauthenticated retrieval of the LeetCode question catalogue (`problemsetQuestionListV2` and `questionList`) with pagination (`skip`, `limit`, `hasMore`).
- Verified personal submission endpoints (`userStatus`, `submissionList`, `questionSubmissionList`) require an authenticated LeetCode session, whereas public `recentSubmissionList` / `recentAcSubmissionList` are capped at 20 items.
- Verified that connecting to an existing logged-in Chrome browser via Chrome DevTools Protocol (CDP) safely executes same-origin GraphQL requests (`credentials: "include"`) without reading, printing, or storing cookies/tokens.
- Confirmed `submissionList` paginates full personal submission history (20 items/page via `offset` + `hasNext`), preserving all submission statuses.
- Isolated experiment preserved in `backend/experiments/leetcode_retrieval/`.

---

## Phase 2: Database Design and Initial LeetCode Data Import — Completed

### Database & Migrations
- Designed and implemented single-user SQLAlchemy 2 models in `backend/app/models/`:
  - `questions` (`Question`)
  - `topics` (`Topic`)
  - `question_topics` (`QuestionTopic`)
  - `submissions` (`Submission`, storing `BigInteger` `leetcode_submission_id`, UTC `submitted_at`, and nullable `question_id` with `question_title_slug` retained for reconciliation)
  - `user_progress` (`UserProgress`, 1-to-1 aggregated progress per attempted question)
- Generated, reviewed, and applied Alembic migration `20261215_2109_3418d93eed72_create_initial_leetcode_tables.py` to PostgreSQL 17.

### Integration, Services & Import CLI
- Implemented typed normalized records (`types.py`), payload normalizers (`normalizer.py`), and `LeetCodeGraphQLSource` (`client.py`) in `backend/app/integrations/leetcode/`.
- Implemented idempotent import and reconciliation logic (`import_service.py`), progress aggregation (`progress_service.py`), and orchestration (`sync_service.py`) in `backend/app/services/`.
- Added CLI command `backend/scripts/import_leetcode.py`.

### Verified Import Results & Tests
- **Questions imported:** `4,143` (`175` topics, `13,032` question-topic links)
- **Submissions imported:** `169` (all statuses preserved; `0` unmapped)
- **Accepted submission attempts:** `72`
- **Unique questions solved:** `61` (independently computed from `UserProgress` / distinct accepted `question_id`s)
- **Unique questions attempted:** `68` (`4,082` catalogue questions not yet solved)
- **Idempotency check:** Re-running `python -m scripts.import_leetcode` inserted `0`, updated `0`, and left `4,143` questions + `169` submissions unchanged.
- **Automated tests:** `pytest` passed (`9 passed` across `test_health.py` and `test_phase2_import_and_progress.py`, including isolated schema Alembic migration verification, duplicate import checks, progress aggregation checks, and unmapped submission reconciliation).

---

## Phase 3: Backend REST API — Completed

### Endpoints
- Questions: `GET /api/questions`, `/api/questions/{question_id}`, `/api/questions/{question_id}/submissions`
- Submissions: `GET /api/submissions`, `/api/submissions/{submission_id}`
- Progress: `GET /api/progress`, `/api/progress/summary`, `/api/progress/topics`, `/api/progress/difficulty`

Parameters, examples, error responses and run/test commands are in the README ("REST API (Phase 3)"). Interactive documentation: `http://localhost:8000/docs`.

### Design decisions
- Thin routes call services; services return ORM objects or dataclasses; routes convert them to Pydantic schemas.
- Filtering, sorting, counting and pagination run in PostgreSQL. Related topics and progress are eagerly loaded, so a list request uses 2-3 queries regardless of page size.
- No schema change or migration was needed.
- `/api/progress` lists attempted questions only. Never-attempted questions are available from `/api/questions?is_solved=false`.
- Unknown topic, status or language values return an empty page; unknown query parameters and invalid values return 422.
- A database outage returns 503 with a generic message; details go only to the server log.

### Verification
- `pytest`: `112 passed` (9 existing + 103 new), using an isolated temporary schema.
- Summary, difficulty and all 175 topic rows matched separate SQL over the raw `submissions` table in the real database (4,143 questions, 68 attempted, 61 solved, 169 submissions, 72 accepted).
- Paging through all questions returned each one exactly once.

### Known limitations
- Date filters use UTC days, not the local time zone.
- `runtime` and `memory` are LeetCode's text values (`35 ms`, `N/A`), so they cannot be sorted numerically.

---

## Phase 4: Chrome Extension Dashboard — Completed

### What was built
- **Chrome extension (Manifest V3)** that injects a floating mascot into every `https://leetcode.com/*` page. Clicking it opens a dashboard covering the right 50% of the viewport at full height, with LeetCode still visible and usable on the left. It closes with the header mascot, the × button or Esc. Below 560 px wide the dashboard takes the full width.
- **Mascot:** the supplied artwork, unchanged in `assets/mascot/mascot-original.png`, plus a cropped 256 px copy without the baked-in ground shadow and generator watermark (`extension/assets/mascot.png`) and 16–128 px toolbar icons. It floats gently, reacts to hover, can be dragged along the right edge, and shows the backend connection as a coloured dot.
- **Five sections:** Home (real totals plus **clearly labelled sample** "Your next 5 questions"), Weaknesses (manual weak-topic selection, Phase 5 placeholder for detection, topic progress), Analytics (SVG/CSS charts), Revision (attempted-unsolved, solved, saved), All Problems (search, difficulty, status, topic, pagination).
- **Backend addition (approved):** optional `attempt_status=solved|attempted_unsolved|unattempted` filter and `is_attempted` field on `/api/questions`. No schema change or migration.
- **Automatic backend start:** `restart: unless-stopped` on `db` and `backend`. The backend container runs without `--reload`, and `docker-compose.dev.yml` adds it for development.

### Architecture decisions
- **Shadow DOM isolation:** the dashboard is mounted on `<html>` outside LeetCode's React tree. Styles are attached as a constructed stylesheet, so the page's CSP cannot block them. `all: initial` on the host, px instead of rem, and key events stopped at the host.
- **Requests through the background worker:** a content script's requests count as coming from leetcode.com, so it would need CORS and a public-site-to-localhost exception. The worker uses the extension's host permission and allows only `GET` on `/api/{health,questions,submissions,progress}` at `http://127.0.0.1:8000`.
- **One backend address:** `http://127.0.0.1:8000` in `manifest.json` (`host_permissions`), `services/backend-api.js` and the `docker-compose.yml` port binding.
- **State:** open/closed, section and All Problems filters per tab (`chrome.storage.session` via the worker), so they survive LeetCode page loads. Weak topics, saved questions and mascot position are kept in `chrome.storage.local`. Persisting them in PostgreSQL needs new tables and endpoints, proposed for Phase 5.
- **Charts** are hand-written SVG/CSS instead of Recharts. The bundle loads on every LeetCode page: 275 kB, 84 kB gzipped, including React.
- **Mock data** lives only in `frontend/src/mocks/recommendations.ts`, has its own type (`source: "sample"`), and is shown with a "Sample data" badge and a dashed outline.

### Verification
- Backend: `pytest`, `119 passed` (the 112 from Phase 3 plus 7 for `attempt_status`/`is_attempted`; one existing assertion gained the new `is_attempted` field).
- Frontend: `tsc` clean, Vitest `15 passed`. Extension: `node --test`, `4 passed` (including path-escape refusal).
- Browser: the built extension was loaded into Chromium with Playwright. The page was served at `https://leetcode.com/...` with a LeetCode-style CSP and hostile page CSS, because LeetCode's Cloudflare blocks automated browsers. 50 checks passed:
  - injection and CSS isolation in both directions
  - exact 50% layout and the narrow-screen fallback
  - open/close by mascot, header mascot and Esc
  - keyboard isolation, and drag that persists without opening the panel
  - per-tab state surviving navigation
  - every section matching the API's numbers
  - offline banner and recovery via Retry
- Database row counts were unchanged after the containers were recreated (4,143 questions, 175 topics, 13,032 links, 169 submissions, 68 progress rows). A `pg_dump` backup was taken beforehand.
- Restarting Docker Desktop brought `db` and `backend` back healthy in about 10 s with no command. The idle backend container uses about 72 MB and 0.1% CPU.

### Known limitations
- Not yet checked on the live leetcode.com (automated browsers are blocked there). Load the unpacked extension and confirm the mascot does not cover LeetCode controls on the pages you use; it can be dragged if it does.
- Weak topics and saved questions exist only in this Chrome profile until Phase 5 adds tables for them.
- After reloading the extension, already open LeetCode tabs must be refreshed (the dashboard says so).

---

## Upcoming Phases (Not Yet Implemented)
- Phase 5: recommendation engine, weakness detection, persistent topic preferences and revision bookmarks.
- Later: Chrome extension incremental submission sync.
