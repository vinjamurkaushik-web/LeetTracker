# LeetCode GraphQL Retrieval Feasibility Test

Standalone experimental script to verify whether LeetCode's GraphQL endpoint (`https://leetcode.com/graphql`) can retrieve:

1. **Question catalogue metadata** (`id` / `questionFrontendId`, `title`, `titleSlug`, `difficulty`, `topicTags`)
2. **Personal submission history** (`id`, `title`, `titleSlug`, `status`, `statusDisplay`, `lang`, `langName`, `timestamp`) and whether older submissions can be retrieved via pagination.

This folder is completely isolated from the main LeetTracker application and does not touch PostgreSQL, SQLAlchemy models, or syncing pipelines.

## Prerequisites

- Python 3.12+ with `requests` and `websockets` installed
- For authenticated personal submission tests: Google Chrome running with remote debugging enabled (for example at `http://127.0.0.1:9222`) and an open `https://leetcode.com` tab signed into your account

> **Security note:** Never paste or store passwords, `LEETCODE_SESSION`, or `csrftoken` values in source files or logs. This script executes authenticated GraphQL requests inside your existing logged-in Chrome tab over Chrome DevTools Protocol (`fetch(..., { credentials: "include" })`) so no cookies or tokens are ever read, printed, or saved.

## Usage

Run both unauthenticated and authenticated (CDP) checks:

```bash
python backend/experiments/leetcode_retrieval/test_graphql.py
```

Run unauthenticated question catalogue & baseline checks only:

```bash
python backend/experiments/leetcode_retrieval/test_graphql.py --skip-cdp
```

Options:

- `--cdp-url`: CDP base URL (default: `http://127.0.0.1:9222`, or `CHROME_CDP_URL` env var)
- `--max-pages`: Max `submissionList` pages to paginate through (default: `20`)
- `--page-size`: Requested `limit` per page (default: `20`; LeetCode caps `submissionList` at 20 per request)
- `--delay`: Seconds to pause between requests (default: `0.4`)
- `--question-slug`: Specific `titleSlug` to test `questionSubmissionList`
- `--public-username`: Optional public username to test `recentSubmissionList` unauthenticated

## Summary of Observed Capabilities

- **Introspection (`__schema`)**: Disabled (`"Query unavailable"`).
- **Question catalogue (`problemsetQuestionListV2` & legacy `questionList`)**: Works unauthenticated and supports `skip`/`limit` pagination across the full catalogue.
- **Personal endpoints (`userStatus`, `submissionList`, `questionSubmissionList`)**: Require authentication; return `isSignedIn: false` / `null` unauthenticated.
- **Public recent submissions (`recentSubmissionList`, `recentAcSubmissionList`)**: Work unauthenticated given a `username`, but are capped at **20** results regardless of `limit`.
- **Authenticated `submissionList` pagination**: Supports `offset`-based pagination (`limit` capped at 20 per response, `hasNext` boolean) and retrieves historical submissions beyond the 20-item public cap, including non-Accepted statuses (`Wrong Answer`, `Time Limit Exceeded`, etc.).
