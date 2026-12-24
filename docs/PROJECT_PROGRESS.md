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

## Phase 5: Recommendation Engine — Completed

### What was built
- **Migration `08d4d528af37`** (adds tables only; existing tables and data untouched; upgrade → downgrade → upgrade verified in a throwaway schema; a `pg_dump` backup was taken before applying it to the dev database):
  - `user_topic_preferences`: `topic_id` (unique FK, cascade), `priority` (check: high/medium/low), timestamps.
  - `recommendation_batches`: `mode` (check: topic/top/weakness), `created_at`, `requested_count`, `returned_count` (checked ≤ requested), `hard_eligible`, `repeat_relaxed`, `notes` (JSON list of explanations).
  - `recommendation_batch_topics`: batch ↔ topic with the priority at the time; unique per batch.
  - `recommendation_items`: batch, question, `position`, `reason`, `topic_id` (slot topic, SET NULL), `created_at`; unique (batch, question).
- **Engine** `backend/app/recommendation/` (pure Python, no DB): `config.py` (all thresholds), `analysis.py` (topic assessment, Top-mode ranking, Hard threshold), `selection.py` (priority allocation, difficulty mix, repeat avoidance with gradual relaxation), `reasons.py` (explanations built from real numbers).
- **Services:** `recommendation_service.py` (SQL candidate filtering, three modes, history, Hard progression), `preference_service.py`, `topic_service.py`. `question_service.attempt_status_condition` is now shared so "unattempted" means the same everywhere.
- **Endpoints:** `GET /api/topics`; `GET`/`PUT /api/preferences/topics`, `DELETE /api/preferences/topics/{topic_id}`; `POST /api/recommendations/{topic,top,weakness}`; `GET /api/recommendations/{weakness/progress,latest,history,{batch_id}}`. API version 0.5.0.
- **Extension:** the background worker accepts `API_REQUEST` with a method and JSON body; the allow-list is per method (POST only to `recommendations`, PUT/DELETE only to `preferences`). Version 0.5.0.
- **Dashboard:** Home has *Choose your topics* (searchable picker, max 2, Generate / New batch) and *Top recommended questions* (generated automatically the first time, New batch). Weaknesses has the preference editor (search, High/Medium/Low, remove, Save; Phase 4 browser-saved topics offered once as an import), *Generate 10 questions*, and the Hard progression strip with the previous batch's progress. All Problems highlights weak topics from the backend. Mock recommendations and their sample badge were removed.

### Algorithm decisions
- Never relaxed: solved, attempted-but-unsolved and paid-only questions are filtered in SQL before ranking (paid-only because they cannot be opened without a subscription; none of the 795 appear in the history).
- Repeat avoidance per mode, window 3 batches, relaxed 3 → 2 → 1 → 0 only when it adds questions; never-recommended questions first, then the longest-ago ones.
- Low exposure (< 3 attempted questions) is "insufficient exposure", never weakness; such topics appear in Top mode only as labelled exploration picks (1 of 5 slots).
- Weakness: manual priority decides the allocation (3 : 2 : 1, largest remainder, every topic ≥ 1 slot when possible, shortfalls redistributed); automatic assessment only adds context and breaks ties.
- Hard: eligible when ≥ ceil(60% × returned) of the previous Weakness batch is solved (6/10), evaluated on current `user_progress`; Home batches are ignored.
- Reopening the dashboard shows the latest stored batch (`/recommendations/latest`) instead of generating, so page loads do not consume repeat-avoidance history.

### Verification
- Backend: `pytest`, `180 passed` (119 existing, 23 engine unit tests, 28 API tests covering the 20 required cases plus preferences, history, validation and query counts, 10 OpenAPI contract checks).
- Frontend: `tsc` clean, Vitest `30 passed`. Extension: `node --test`, `7 passed`.
- Real data, on a throwaway copy of the database: DP + Graph Theory gave 5 questions, the refresh 5 different ones; Top mode led with Counting (2 of 4 solved) and labelled Heap as exploration; Weakness with DP High, Graph Theory High, Tree Medium gave 4/4/2 and 4 Easy + 6 Medium; after marking 6 of them solved, Hard unlocked and the next batch was 3 Easy + 5 Medium + 2 Hard.
- Browser (Playwright, built extension, backend on a throwaway copy): 27 checks passed, including generate/refresh, max two topics, batches kept across page loads, preferences saved and reloaded, generate blocked while unsaved, Hard unlocking at 6/10, and no console errors. The Phase 4 mascot checks still pass.
- The dev database ends with the same row counts and no batches or preferences created by testing.

### Known limitations
- **No synchronisation yet:** the database snapshot has 61 solved questions while the live account has 62. Questions solved on LeetCode after the import still count as unsolved and can be recommended until Phase 6 updates `user_progress`. Everything reads `user_progress` at request time, so it will follow sync automatically.
- Unsaved weak-topic edits are lost if you switch sections before saving.
- Revision bookmarks remain in `chrome.storage.local` (unchanged by design).

---

## Phase 6: Manual LeetCode Submission Sync — Implemented, real-account verification pending

### What was built
- **No schema change, no migration.** It uses the existing unique index on `submissions.leetcode_submission_id`. The last sync time is kept in `chrome.storage.local`.
- **Backend:** `POST /api/sync/leetcode` and `GET /api/sync/status` (`api/routes/sync.py`, `schemas/sync.py`). `sync_service.sync_submissions` validates and normalises with the existing `normalize_submission`, takes a transaction-scoped advisory lock, inserts with `ON CONFLICT DO NOTHING RETURNING`, recalculates `user_progress` with the existing `recalculate_user_progress`, and commits once (rollback on any error). Unmapped problems are stored with `question_id` NULL, as in Phase 2, and reported as a warning. The Phase 2 import path is unchanged. API version 0.6.0.
- **Retrieval** (`frontend/src/integrations/leetcode/client.ts`): same-origin GraphQL from the leetcode.com tab with the signed-in session (`userStatus`, then `submissionList` with offset/lastKey, 20 per page, 300 ms apart). Incremental mode stops at the page that reaches the newest stored submission; full mode reads everything. Caps are 100/500 pages. All or nothing: any failure or incomplete pagination sends nothing.
- **Extension:** the worker allow-list now permits `GET /api/sync/…` and `POST /api/sync/…`. No new permissions. Version 0.6.0. `leetcode-collector.js` now only points to the real location.
- **Dashboard:** a Sync button in the header (disabled and "Syncing…" while running; a second click joins the running sync; the tooltip shows the last sync). A status strip shows progress, then the result (retrieved, new, already stored, newly solved with names, total, unmapped warning, last sync, *Full re-check*) or a plain-language error with Retry. Success reloads every section. The Home footnote no longer says sync is missing.

### Verification
- Backend: `pytest`, `203 passed` (180 existing plus 21 sync API tests and 2 contract checks). The sync tests cover inserting all attempts, non-Accepted attempts, existing rows untouched, idempotency, repeated records, unmapped problems, empty history, 8 invalid-data cases, incomplete retrieval refused, DB failure rollback, status, progress/recommendation APIs following the sync (old batch not rewritten, new batch excludes the newly solved question) and 3 overlapping syncs inserting exactly once.
- Frontend: `tsc` clean, Vitest `56 passed` (new: the LeetCode client's pagination, cut-off, dedupe, stuck pagination, page cap, not signed in, expired session, 401/403/429/5xx/network/non-JSON/bad format; the sync controller; duplicate-click prevention; error messages; the API methods; time formatting). Extension: `node --test`, `8 passed`. `npm run build` OK.
- Browser (Playwright, built extension, backend on a throwaway copy of the real data, LeetCode GraphQL mocked): every sync check passed. That covers the button, loading state, double click starting one sync, incremental stopping after 1 page, result counts, a WA + AC pair stored as two attempts and solved, a WA-only question attempted, Home stats refreshing, last sync remembered, a second sync importing nothing, a full re-check over 2 pages importing nothing, five error cases importing nothing, Retry, and navigation and mascot afterwards. The Phase 5 (27) and Phase 4 mascot checks still pass (84 checks in all).
- Dev database after all testing: 169 submissions, 61 solved, 17 batches, 4 preferences, Alembic head `08d4d528af37`, no leftover test schemas.

### Still to do before Phase 6 is complete
- **Run a sync with the real account on leetcode.com** (instructions in the Phase 6 report): confirm the 169 existing submissions are skipped, new ones are imported, and the newly solved question leaves the recommendations. Automated browsers cannot reach leetcode.com, so this has not been done.

### Known limitations
- If LeetCode starts requiring a CSRF header for `submissionList`, the sync stops with "LeetCode refused the request" and imports nothing. It is not worked around.
- Submissions for problems newer than the local catalogue count only after `scripts/import_leetcode.py --questions-only`.
- Sync works only in a leetcode.com tab (not the dev preview). No background sync.

---

## Upcoming Phases (Not Yet Implemented)
- Automatic background sync (`chrome.alarms`), if wanted.
- Later: persistent revision bookmarks in PostgreSQL if wanted.
