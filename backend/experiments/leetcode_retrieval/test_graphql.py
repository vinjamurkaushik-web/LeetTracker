"""Standalone feasibility test for retrieving LeetCode question and submission data via GraphQL.

This experiment is intentionally isolated from the main LeetTracker application:
- No database connections, models, or syncing logic.
- No hardcoded credentials, cookies, or tokens; never reads or logs auth secrets.
- Uses direct HTTP for public queries and Chrome DevTools Protocol (CDP) same-origin
  ``fetch(..., {credentials: "include"})`` against an already logged-in browser tab
  for authenticated personal queries.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import time
from collections import Counter
from datetime import datetime, timezone
from typing import Any

import requests
import websockets

GRAPHQL_URL = "https://leetcode.com/graphql"
DEFAULT_CDP_URL = "http://127.0.0.1:9222"
REQUEST_HEADERS = {
    "Content-Type": "application/json",
    "Referer": "https://leetcode.com/",
    "User-Agent": "Mozilla/5.0",
}

QUERY_QUESTION_LIST_V2 = """
query problemsetQuestionListV2($limit: Int, $skip: Int, $categorySlug: String) {
  problemsetQuestionListV2(limit: $limit, skip: $skip, categorySlug: $categorySlug) {
    totalLength
    hasMore
    questions {
      id
      questionFrontendId
      title
      titleSlug
      difficulty
      paidOnly
      topicTags {
        name
        slug
      }
    }
  }
}
"""

QUERY_QUESTION_LIST_LEGACY = """
query problemsetQuestionList($categorySlug: String, $limit: Int, $skip: Int, $filters: QuestionListFilterInput) {
  problemsetQuestionList: questionList(
    categorySlug: $categorySlug
    limit: $limit
    skip: $skip
    filters: $filters
  ) {
    total: totalNum
    questions: data {
      questionId
      questionFrontendId
      title
      titleSlug
      difficulty
      isPaidOnly
      topicTags {
        name
        slug
      }
    }
  }
}
"""

QUERY_USER_STATUS = """
query globalData {
  userStatus {
    userId
    username
    isSignedIn
    isPremium
  }
}
"""

QUERY_SUBMISSION_LIST = """
query submissionList($offset: Int!, $limit: Int!, $lastKey: String) {
  submissionList(offset: $offset, limit: $limit, lastKey: $lastKey) {
    lastKey
    hasNext
    submissions {
      id
      title
      titleSlug
      status
      statusDisplay
      lang
      langName
      timestamp
      runtime
      memory
      url
    }
  }
}
"""

QUERY_QUESTION_SUBMISSION_LIST = """
query questionSubmissionList($offset: Int!, $limit: Int!, $lastKey: String, $questionSlug: String!) {
  questionSubmissionList(
    offset: $offset
    limit: $limit
    lastKey: $lastKey
    questionSlug: $questionSlug
  ) {
    lastKey
    hasNext
    submissions {
      id
      title
      titleSlug
      status
      statusDisplay
      lang
      langName
      timestamp
      runtime
      memory
    }
  }
}
"""

QUERY_RECENT_SUBMISSIONS = """
query recentSubmissions($username: String!, $limit: Int!) {
  recentSubmissionList(username: $username, limit: $limit) {
    id
    title
    titleSlug
    timestamp
    statusDisplay
    lang
  }
}
"""

QUERY_RECENT_AC_SUBMISSIONS = """
query recentAcSubmissions($username: String!, $limit: Int!) {
  recentAcSubmissionList(username: $username, limit: $limit) {
    id
    title
    titleSlug
    timestamp
    statusDisplay
    lang
  }
}
"""

QUERY_MATCHED_USER_STATS = """
query matchedUserStats($username: String!) {
  matchedUser(username: $username) {
    submitStatsGlobal {
      acSubmissionNum {
        difficulty
        count
        submissions
      }
      totalSubmissionNum {
        difficulty
        count
        submissions
      }
    }
  }
}
"""


def format_timestamp(ts: str | int | None) -> str:
    """Convert a Unix epoch timestamp to a readable UTC string."""
    if ts is None:
        return "N/A"
    try:
        dt = datetime.fromtimestamp(int(ts), tz=timezone.utc)
        return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    except (ValueError, TypeError, OSError):
        return str(ts)


def post_graphql_direct(query: str, variables: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    """Send an unauthenticated GraphQL POST request directly to LeetCode."""
    resp = requests.post(
        GRAPHQL_URL,
        json={"query": query, "variables": variables or {}},
        headers=REQUEST_HEADERS,
        timeout=15,
    )
    return resp.status_code, resp.json()


def print_questions(questions: list[dict[str, Any]], limit: int = 5) -> None:
    """Print question records in a readable format."""
    for q in questions[:limit]:
        tags = ", ".join(t["name"] for t in (q.get("topicTags") or []))
        qid = q.get("questionFrontendId") or q.get("questionId") or q.get("id")
        print(
            f"  [{qid}] {q.get('title')} (slug={q.get('titleSlug')}, "
            f"difficulty={q.get('difficulty')}, tags=[{tags}])"
        )


def print_submissions(submissions: list[dict[str, Any]], limit: int = 10) -> None:
    """Print submission records in a readable format."""
    for s in submissions[:limit]:
        lang = s.get("langName") or s.get("lang")
        print(
            f"  #{s.get('id')} | {format_timestamp(s.get('timestamp'))} | "
            f"{s.get('statusDisplay')} | {lang} | "
            f"{s.get('title')} ({s.get('titleSlug')})"
        )


def test_question_catalogue(delay: float) -> None:
    """Test public question catalogue queries and pagination."""
    print("=== 1. Question Catalogue (Unauthenticated) ===")

    status, v2_p1 = post_graphql_direct(
        QUERY_QUESTION_LIST_V2,
        {"limit": 5, "skip": 0, "categorySlug": ""},
    )
    v2_data = (v2_p1.get("data") or {}).get("problemsetQuestionListV2") or {}
    v2_qs = v2_data.get("questions") or []
    print(
        f"[problemsetQuestionListV2] page 1 (skip=0, limit=5): HTTP {status}, "
        f"totalLength={v2_data.get('totalLength')}, hasMore={v2_data.get('hasMore')}, returned={len(v2_qs)}"
    )
    print_questions(v2_qs)

    time.sleep(delay)
    status, v2_p2 = post_graphql_direct(
        QUERY_QUESTION_LIST_V2,
        {"limit": 5, "skip": 50, "categorySlug": ""},
    )
    v2_p2_qs = ((v2_p2.get("data") or {}).get("problemsetQuestionListV2") or {}).get("questions") or []
    print(
        f"[problemsetQuestionListV2] page (skip=50, limit=5): HTTP {status}, "
        f"returned={len(v2_p2_qs)}, first_id={v2_p2_qs[0].get('questionFrontendId') if v2_p2_qs else None}"
    )

    time.sleep(delay)
    status, leg = post_graphql_direct(
        QUERY_QUESTION_LIST_LEGACY,
        {"categorySlug": "", "limit": 5, "skip": 0, "filters": {}},
    )
    leg_data = (leg.get("data") or {}).get("problemsetQuestionList") or {}
    leg_qs = leg_data.get("questions") or []
    print(
        f"[questionList (legacy)] page 1 (skip=0, limit=5): HTTP {status}, "
        f"total={leg_data.get('total')}, returned={len(leg_qs)}"
    )
    print_questions(leg_qs)
    print()


def test_unauthenticated_personal_baseline() -> None:
    """Verify that personal endpoints reject or return null when unauthenticated."""
    print("=== 2. Personal Endpoints Without Authentication ===")
    status, us = post_graphql_direct(QUERY_USER_STATUS)
    print(f"[userStatus] HTTP {status}: {(us.get('data') or {}).get('userStatus')}")

    status, sl = post_graphql_direct(QUERY_SUBMISSION_LIST, {"offset": 0, "limit": 5, "lastKey": None})
    print(f"[submissionList] HTTP {status}: {(sl.get('data') or {}).get('submissionList')}")

    status, qsl = post_graphql_direct(
        QUERY_QUESTION_SUBMISSION_LIST,
        {"offset": 0, "limit": 5, "lastKey": None, "questionSlug": "two-sum"},
    )
    print(f"[questionSubmissionList] HTTP {status}: {(qsl.get('data') or {}).get('questionSubmissionList')}")
    print()


def find_leetcode_cdp_ws_url(cdp_url: str) -> tuple[str, str]:
    """Locate an open leetcode.com tab on the running Chrome DevTools endpoint."""
    targets = requests.get(f"{cdp_url.rstrip('/')}/json/list", timeout=5).json()
    for target in targets:
        url = target.get("url", "")
        if target.get("type") == "page" and "leetcode.com" in url and target.get("webSocketDebuggerUrl"):
            return target["webSocketDebuggerUrl"], url.split("?")[0]
    raise RuntimeError(
        "No open leetcode.com page tab found at CDP endpoint. "
        "Open https://leetcode.com in the debug-enabled Chrome window and retry."
    )


async def cdp_graphql_query(
    ws: websockets.WebSocketClientProtocol,
    req_id: int,
    query: str,
    variables: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Execute a same-origin GraphQL fetch inside the logged-in Chrome tab via CDP.

    The browser attaches HttpOnly session cookies automatically via ``credentials: "include"``;
    no cookies or tokens are ever read, returned, printed, or stored.
    """
    payload = json.dumps({"query": query, "variables": variables or {}})
    expression = f"""
    (async () => {{
      const resp = await fetch('{GRAPHQL_URL}', {{
        method: 'POST',
        credentials: 'include',
        headers: {{
          'Content-Type': 'application/json',
          'Referer': 'https://leetcode.com/'
        }},
        body: {json.dumps(payload)}
      }});
      return JSON.stringify({{ status: resp.status, body: await resp.text() }});
    }})()
    """
    await ws.send(
        json.dumps(
            {
                "id": req_id,
                "method": "Runtime.evaluate",
                "params": {
                    "expression": expression,
                    "awaitPromise": True,
                    "returnByValue": True,
                },
            }
        )
    )
    while True:
        message = json.loads(await ws.recv())
        if message.get("id") != req_id:
            continue
        if "error" in message:
            raise RuntimeError(f"CDP protocol error: {message['error']}")
        result = message["result"]["result"]
        if result.get("subtype") == "error":
            raise RuntimeError(f"Browser evaluation error: {result.get('description', result)}")
        parsed = json.loads(result["value"])
        return int(parsed["status"]), json.loads(parsed["body"])


async def test_authenticated_via_cdp(
    cdp_url: str,
    max_pages: int,
    page_size: int,
    delay: float,
    question_slug: str | None,
) -> None:
    """Run authenticated GraphQL feasibility tests through an existing Chrome session."""
    print("=== 3. Authenticated Endpoints via Chrome DevTools Protocol ===")
    ws_url, tab_url = find_leetcode_cdp_ws_url(cdp_url)
    print(f"Connected to CDP tab: {tab_url}")

    async with websockets.connect(ws_url, max_size=10 * 1024 * 1024) as ws:
        rid = 1

        # 3a. userStatus
        status, us_resp = await cdp_graphql_query(ws, rid, QUERY_USER_STATUS)
        rid += 1
        user_status = (us_resp.get("data") or {}).get("userStatus") or {}
        print(f"[userStatus] HTTP {status}: {user_status}")
        if not user_status.get("isSignedIn"):
            print("Browser tab is not signed in to LeetCode; skipping authenticated pagination tests.")
            return

        username = user_status.get("username")

        # 3b. submissionList with pagination
        all_submissions: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        offset = 0
        last_key: str | None = None
        has_next = True
        page = 1

        print(f"\n[submissionList] Fetching up to {max_pages} pages (requested limit={page_size})...")
        while has_next and page <= max_pages:
            if page > 1:
                await asyncio.sleep(delay)
            status, sl_resp = await cdp_graphql_query(
                ws,
                rid,
                QUERY_SUBMISSION_LIST,
                {"offset": offset, "limit": page_size, "lastKey": last_key},
            )
            rid += 1
            if sl_resp.get("errors"):
                print(f"  Page {page} GraphQL errors: {sl_resp['errors']}")
                break
            sl = (sl_resp.get("data") or {}).get("submissionList")
            if not sl:
                print(f"  Page {page}: HTTP {status}, submissionList returned null.")
                break

            subs = sl.get("submissions") or []
            new_subs = [s for s in subs if s["id"] not in seen_ids]
            for s in new_subs:
                seen_ids.add(s["id"])
                all_submissions.append(s)

            print(
                f"  Page {page:2d} (offset={offset:3d}): HTTP {status}, "
                f"returned={len(subs):2d}, new_unique={len(new_subs):2d}, "
                f"hasNext={sl.get('hasNext')}, lastKey_present={bool(sl.get('lastKey'))}"
            )
            has_next = bool(sl.get("hasNext"))
            last_key = sl.get("lastKey")
            if not subs or len(new_subs) == 0:
                break
            offset += len(subs)
            page += 1

        print(f"\nTotal unique submissions retrieved: {len(all_submissions)} (hasNext={has_next})")
        if all_submissions:
            newest = max(int(s["timestamp"]) for s in all_submissions)
            oldest = min(int(s["timestamp"]) for s in all_submissions)
            print(f"Date range: {format_timestamp(oldest)} -> {format_timestamp(newest)}")
            print(f"Status counts: {dict(Counter(s['statusDisplay'] for s in all_submissions))}")
            print(f"Language counts: {dict(Counter(s.get('langName') or s.get('lang') for s in all_submissions))}")
            print("\nMost recent 5 submissions:")
            print_submissions(all_submissions, limit=5)
            print("\nOldest 5 retrieved submissions:")
            print_submissions(list(reversed(all_submissions[-5:])), limit=5)

        # 3c. questionSubmissionList for one problem
        target_slug = question_slug or (all_submissions[0]["titleSlug"] if all_submissions else "two-sum")
        await asyncio.sleep(delay)
        status, qsl_resp = await cdp_graphql_query(
            ws,
            rid,
            QUERY_QUESTION_SUBMISSION_LIST,
            {"offset": 0, "limit": 20, "lastKey": None, "questionSlug": target_slug},
        )
        rid += 1
        qsl = (qsl_resp.get("data") or {}).get("questionSubmissionList") or {}
        qsubs = qsl.get("submissions") or []
        print(
            f"\n[questionSubmissionList] slug='{target_slug}': HTTP {status}, "
            f"returned={len(qsubs)}, hasNext={qsl.get('hasNext')}"
        )
        print_submissions(qsubs, limit=5)

        # 3d. Compare with public profile endpoints if username is known
        if username:
            await asyncio.sleep(delay)
            status, rec_resp = await cdp_graphql_query(
                ws, rid, QUERY_RECENT_SUBMISSIONS, {"username": username, "limit": 50}
            )
            rid += 1
            recs = (rec_resp.get("data") or {}).get("recentSubmissionList") or []

            await asyncio.sleep(delay)
            status_ac, rec_ac_resp = await cdp_graphql_query(
                ws, rid, QUERY_RECENT_AC_SUBMISSIONS, {"username": username, "limit": 50}
            )
            rid += 1
            rec_acs = (rec_ac_resp.get("data") or {}).get("recentAcSubmissionList") or []

            await asyncio.sleep(delay)
            _, stats_resp = await cdp_graphql_query(
                ws, rid, QUERY_MATCHED_USER_STATS, {"username": username}
            )
            rid += 1
            stats = ((stats_resp.get("data") or {}).get("matchedUser") or {}).get("submitStatsGlobal") or {}
            total_all = next(
                (item["submissions"] for item in (stats.get("totalSubmissionNum") or []) if item["difficulty"] == "All"),
                None,
            )
            ac_all = next(
                (item["submissions"] for item in (stats.get("acSubmissionNum") or []) if item["difficulty"] == "All"),
                None,
            )
            print(f"\n[Comparison with public profile endpoints for '{username}']")
            print(f"  recentSubmissionList(limit=50) returned:   {len(recs)} (HTTP {status})")
            print(f"  recentAcSubmissionList(limit=50) returned: {len(rec_acs)} (HTTP {status_ac})")
            print(f"  matchedUser total submissions reported:    {total_all} (Accepted: {ac_all})")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="LeetCode GraphQL retrieval feasibility test.")
    parser.add_argument(
        "--cdp-url",
        default=os.environ.get("CHROME_CDP_URL", DEFAULT_CDP_URL),
        help=f"Chrome DevTools Protocol HTTP URL (default: {DEFAULT_CDP_URL}).",
    )
    parser.add_argument(
        "--skip-cdp",
        action="store_true",
        help="Skip authenticated CDP tests and run unauthenticated checks only.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=20,
        help="Maximum submissionList pages to fetch during pagination test (default: 20).",
    )
    parser.add_argument(
        "--page-size",
        type=int,
        default=20,
        help="Requested limit per submissionList page (default: 20).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.4,
        help="Polite delay in seconds between GraphQL requests (default: 0.4).",
    )
    parser.add_argument(
        "--question-slug",
        default=None,
        help="Optional problem titleSlug to test questionSubmissionList.",
    )
    parser.add_argument(
        "--public-username",
        default=os.environ.get("LEETCODE_USERNAME"),
        help="Optional public username to test recentSubmissionList without CDP.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    test_question_catalogue(delay=args.delay)
    test_unauthenticated_personal_baseline()

    if args.public_username:
        print(f"=== Public recentSubmissionList test for '{args.public_username}' ===")
        status, resp = post_graphql_direct(
            QUERY_RECENT_SUBMISSIONS, {"username": args.public_username, "limit": 50}
        )
        items = (resp.get("data") or {}).get("recentSubmissionList") or []
        print(f"HTTP {status}, returned={len(items)} (requested limit=50)")
        print_submissions(items, limit=5)
        print()

    if not args.skip_cdp:
        try:
            asyncio.run(
                test_authenticated_via_cdp(
                    cdp_url=args.cdp_url,
                    max_pages=args.max_pages,
                    page_size=args.page_size,
                    delay=args.delay,
                    question_slug=args.question_slug,
                )
            )
        except Exception as exc:
            print(f"Authenticated CDP test skipped/failed: {exc}")


if __name__ == "__main__":
    main()
