"""LeetCode GraphQL client reusing the Phase 1 retrieval & CDP authentication approach.

- Question catalogue (`problemsetQuestionListV2`) is fetched directly via unauthenticated HTTPS.
- Personal submission history (`submissionList`) is fetched via Chrome DevTools Protocol (CDP)
  inside an already logged-in `leetcode.com` Chrome tab using same-origin
  ``fetch(..., {credentials: "include"})``. No cookies or tokens are ever read, logged,
  or stored.
"""

from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime
from typing import Any

import httpx2
import websockets

from app.integrations.leetcode.normalizer import normalize_question, normalize_submission
from app.integrations.leetcode.types import NormalizedQuestion, NormalizedSubmission

GRAPHQL_URL = "https://leetcode.com/graphql"
DEFAULT_CDP_URL = "http://127.0.0.1:9222"

_DEFAULT_HEADERS = {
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

QUERY_USER_STATUS = """
query globalData {
  userStatus {
    userId
    username
    isSignedIn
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


class LeetCodeGraphQLSource:
    """Concrete `LeetCodeSource` backed by LeetCode's GraphQL endpoint and local Chrome CDP."""

    def __init__(
        self,
        cdp_url: str = DEFAULT_CDP_URL,
        question_page_size: int = 100,
        submission_page_size: int = 20,
        request_delay_seconds: float = 0.25,
        timeout_seconds: float = 20.0,
    ) -> None:
        self.cdp_url = cdp_url.rstrip("/")
        self.question_page_size = question_page_size
        self.submission_page_size = submission_page_size
        self.request_delay_seconds = request_delay_seconds
        self.timeout_seconds = timeout_seconds

    def fetch_questions(self) -> list[NormalizedQuestion]:
        """Retrieve and normalize the full public LeetCode question catalogue."""
        questions_by_id: dict[int, NormalizedQuestion] = {}
        skip = 0

        with httpx2.Client(headers=_DEFAULT_HEADERS, timeout=self.timeout_seconds) as client:
            while True:
                resp = client.post(
                    GRAPHQL_URL,
                    json={
                        "query": QUERY_QUESTION_LIST_V2,
                        "variables": {
                            "limit": self.question_page_size,
                            "skip": skip,
                            "categorySlug": "",
                        },
                    },
                )
                resp.raise_for_status()
                payload = resp.json()
                if payload.get("errors"):
                    raise RuntimeError(f"LeetCode question catalogue GraphQL error: {payload['errors']}")

                node = (payload.get("data") or {}).get("problemsetQuestionListV2")
                if not node:
                    break

                raw_questions = node.get("questions") or []
                for raw_q in raw_questions:
                    nq = normalize_question(raw_q)
                    questions_by_id[nq.leetcode_id] = nq

                has_more = bool(node.get("hasMore"))
                if not has_more or not raw_questions:
                    break

                skip += len(raw_questions)
                if self.request_delay_seconds > 0:
                    time.sleep(self.request_delay_seconds)

        return list(questions_by_id.values())

    def fetch_submissions(self, since: datetime | None = None) -> list[NormalizedSubmission]:
        """Retrieve and normalize personal submission history via the logged-in Chrome CDP tab."""
        return asyncio.run(self._fetch_submissions_async(since=since))

    def _find_leetcode_ws_url(self) -> str:
        """Locate an open `leetcode.com` page tab on the Chrome DevTools HTTP endpoint."""
        resp = httpx2.get(f"{self.cdp_url}/json/list", timeout=5.0)
        resp.raise_for_status()
        for target in resp.json():
            url = target.get("url", "")
            if target.get("type") == "page" and "leetcode.com" in url and target.get("webSocketDebuggerUrl"):
                return str(target["webSocketDebuggerUrl"])
        raise RuntimeError(
            "No open leetcode.com page tab found at CDP endpoint "
            f"{self.cdp_url}. Open https://leetcode.com in the debug-enabled Chrome browser."
        )

    async def _cdp_graphql_query(
        self,
        ws: Any,
        req_id: int,
        query: str,
        variables: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Run a same-origin GraphQL POST inside the logged-in browser tab via CDP."""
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
            raw_msg = await ws.recv()
            msg = json.loads(raw_msg)
            if msg.get("id") != req_id:
                continue
            if "error" in msg:
                raise RuntimeError(f"CDP protocol error: {msg['error']}")
            result = msg["result"]["result"]
            if result.get("subtype") == "error":
                raise RuntimeError(f"Browser evaluation error: {result.get('description', result)}")
            parsed = json.loads(result["value"])
            if int(parsed["status"]) >= 400:
                raise RuntimeError(f"LeetCode GraphQL HTTP {parsed['status']}")
            return json.loads(parsed["body"])

    async def _fetch_submissions_async(self, since: datetime | None = None) -> list[NormalizedSubmission]:
        ws_url = self._find_leetcode_ws_url()
        submissions_by_id: dict[int, NormalizedSubmission] = {}

        async with websockets.connect(ws_url, max_size=16 * 1024 * 1024) as ws:
            req_id = 1
            user_resp = await self._cdp_graphql_query(ws, req_id, QUERY_USER_STATUS)
            req_id += 1
            user_status = (user_resp.get("data") or {}).get("userStatus") or {}
            if not user_status.get("isSignedIn"):
                raise RuntimeError(
                    "The LeetCode Chrome tab is not signed in. Please sign in to LeetCode in Chrome first."
                )

            offset = 0
            last_key: str | None = None
            has_next = True

            while has_next:
                resp = await self._cdp_graphql_query(
                    ws,
                    req_id,
                    QUERY_SUBMISSION_LIST,
                    {
                        "offset": offset,
                        "limit": self.submission_page_size,
                        "lastKey": last_key,
                    },
                )
                req_id += 1
                if resp.get("errors"):
                    raise RuntimeError(f"LeetCode submissionList GraphQL error: {resp['errors']}")

                node = (resp.get("data") or {}).get("submissionList")
                if not node:
                    raise RuntimeError("LeetCode submissionList returned null; session may have expired.")

                raw_subs = node.get("submissions") or []
                reached_cutoff = False
                new_count = 0

                for raw_sub in raw_subs:
                    ns = normalize_submission(raw_sub)
                    if since is not None and ns.submitted_at <= since:
                        reached_cutoff = True
                        continue
                    if ns.leetcode_submission_id not in submissions_by_id:
                        new_count += 1
                    submissions_by_id[ns.leetcode_submission_id] = ns

                has_next = bool(node.get("hasNext"))
                last_key = node.get("lastKey")
                if not raw_subs or reached_cutoff or new_count == 0:
                    break

                offset += len(raw_subs)
                if self.request_delay_seconds > 0:
                    await asyncio.sleep(self.request_delay_seconds)

        return list(submissions_by_id.values())
