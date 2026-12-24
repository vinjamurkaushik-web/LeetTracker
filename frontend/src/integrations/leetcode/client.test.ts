import { describe, expect, it, vi } from "vitest";
import { LEETCODE_GRAPHQL_URL, LeetCodeError, retrieveSubmissions, type RawSubmission } from "./client";

const sub = (id: number, timestamp: number): RawSubmission => ({
  id: String(id),
  title: "Two Sum",
  titleSlug: "two-sum",
  status: 10,
  statusDisplay: "Accepted",
  lang: "python3",
  langName: "Python3",
  timestamp: String(timestamp),
  runtime: "40 ms",
  memory: "16 MB",
  url: `/submissions/detail/${id}/`,
});

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

type Page = { submissions: RawSubmission[]; hasNext: boolean; lastKey?: string | null } | null;

/** A fake LeetCode: answers userStatus, then the given submissionList pages in order. */
function fakeLeetCode(pages: Page[], signedIn = true) {
  const queue = [...pages];
  const fn = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
    const { query } = JSON.parse(String(init?.body));
    if (String(query).includes("userStatus")) return json({ data: { userStatus: { isSignedIn: signedIn } } });
    const page = queue.length ? queue.shift() : { submissions: [], hasNext: false };
    return json({ data: { submissionList: page } });
  });
  return fn as unknown as typeof fetch & typeof fn;
}

const base = { mode: "full" as const, cutoffTimestamp: null, delayMs: 0 };

async function expectKind(promise: Promise<unknown>, kind: string) {
  await expect(promise).rejects.toBeInstanceOf(LeetCodeError);
  await expect(promise).rejects.toMatchObject({ kind });
}

describe("retrieveSubmissions", () => {
  it("pages through the whole history with the session cookie and lastKey", async () => {
    const page1 = Array.from({ length: 20 }, (_, i) => sub(200 - i, 2_000_000_000 - i));
    const page2 = [sub(150, 1_900_000_000), sub(149, 1_899_999_999)];
    const fetchFn = fakeLeetCode([
      { submissions: page1, hasNext: true, lastKey: "k1" },
      { submissions: page2, hasNext: false, lastKey: null },
    ]);
    const progress = vi.fn();
    const result = await retrieveSubmissions({ ...base, fetchFn, onProgress: progress });

    expect(result.pages).toBe(2);
    expect(result.submissions.map((s) => s.id)).toEqual([...page1, ...page2].map((s) => s.id));
    expect(progress).toHaveBeenLastCalledWith({ pages: 2, found: 22 });
    const calls = fetchFn.mock.calls;
    expect(calls).toHaveLength(3); // userStatus + 2 pages
    expect(calls[1][0]).toBe(LEETCODE_GRAPHQL_URL);
    expect(calls[1][1]).toMatchObject({ method: "POST", credentials: "include" });
    expect(JSON.parse(String(calls[1][1]?.body)).variables).toEqual({ offset: 0, limit: 20, lastKey: null });
    expect(JSON.parse(String(calls[2][1]?.body)).variables).toEqual({ offset: 20, limit: 20, lastKey: "k1" });
  });

  it("never sends cookies or tokens itself", async () => {
    const fetchFn = fakeLeetCode([{ submissions: [], hasNext: false }]);
    await retrieveSubmissions({ ...base, fetchFn });
    for (const [, init] of fetchFn.mock.calls) {
      expect(Object.keys((init?.headers ?? {}) as object).map((h) => h.toLowerCase())).toEqual(["content-type"]);
    }
  });

  it("stops at the page that reaches the incremental cut-off", async () => {
    const fetchFn = fakeLeetCode([
      { submissions: [sub(5, 500), sub(4, 400)], hasNext: true, lastKey: "a" },
      { submissions: [sub(3, 300), sub(2, 200)], hasNext: true, lastKey: "b" },
      { submissions: [sub(1, 100)], hasNext: false },
    ]);
    const result = await retrieveSubmissions({ ...base, mode: "incremental", cutoffTimestamp: 350, fetchFn });
    expect(result.pages).toBe(2);
    expect(result.submissions.map((s) => s.id)).toEqual(["5", "4", "3", "2"]);
  });

  it("returns an empty history", async () => {
    const result = await retrieveSubmissions({ ...base, fetchFn: fakeLeetCode([{ submissions: [], hasNext: false }]) });
    expect(result).toEqual({ submissions: [], pages: 1 });
  });

  it("keeps one copy of a submission repeated across pages", async () => {
    const fetchFn = fakeLeetCode([
      { submissions: [sub(3, 300), sub(2, 200)], hasNext: true },
      { submissions: [sub(2, 200), sub(1, 100)], hasNext: false },
    ]);
    const result = await retrieveSubmissions({ ...base, fetchFn });
    expect(result.submissions.map((s) => s.id)).toEqual(["3", "2", "1"]);
  });

  it("treats a page with nothing new as incomplete instead of looping", async () => {
    const same = { submissions: [sub(2, 200), sub(1, 100)], hasNext: true };
    await expectKind(retrieveSubmissions({ ...base, fetchFn: fakeLeetCode([same, same, same]) }), "incomplete");
  });

  it("treats hitting the page cap as incomplete", async () => {
    const pages = [1, 2, 3].map((n) => ({ submissions: [sub(n, 100 - n)], hasNext: true }));
    await expectKind(retrieveSubmissions({ ...base, maxPages: 2, fetchFn: fakeLeetCode(pages) }), "incomplete");
  });

  it("waits between pages", async () => {
    const sleep = vi.fn().mockResolvedValue(undefined);
    const fetchFn = fakeLeetCode([
      { submissions: [sub(2, 200)], hasNext: true },
      { submissions: [sub(1, 100)], hasNext: false },
    ]);
    await retrieveSubmissions({ ...base, delayMs: 300, sleep, fetchFn });
    expect(sleep).toHaveBeenCalledTimes(1);
    expect(sleep).toHaveBeenCalledWith(300);
  });

  it("reports not signed in", async () => {
    await expectKind(retrieveSubmissions({ ...base, fetchFn: fakeLeetCode([], false) }), "not-signed-in");
  });

  it("reports an expired session when submissionList is null or errors", async () => {
    await expectKind(retrieveSubmissions({ ...base, fetchFn: fakeLeetCode([null]) }), "session-expired");
    const withErrors = vi.fn(async (_u: RequestInfo | URL, init?: RequestInit) =>
      String(init?.body).includes("userStatus")
        ? json({ data: { userStatus: { isSignedIn: true } } })
        : json({ errors: [{ message: "User is not authorized" }], data: { submissionList: null } }),
    ) as unknown as typeof fetch;
    await expectKind(retrieveSubmissions({ ...base, fetchFn: withErrors }), "session-expired");
  });

  it.each([
    [429, "rate-limited"],
    [403, "session-expired"],
    [401, "session-expired"],
    [503, "unavailable"],
    [418, "unexpected"],
  ])("maps HTTP %i to %s", async (status, kind) => {
    const fetchFn = vi.fn(async () => json({}, status)) as unknown as typeof fetch;
    await expectKind(retrieveSubmissions({ ...base, fetchFn }), kind);
  });

  it("maps network failures and non-JSON answers", async () => {
    const offline = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    }) as unknown as typeof fetch;
    await expectKind(retrieveSubmissions({ ...base, fetchFn: offline }), "network");
    const html = vi.fn(async () => new Response("<html>challenge</html>", { status: 200 })) as unknown as typeof fetch;
    await expectKind(retrieveSubmissions({ ...base, fetchFn: html }), "unexpected");
  });

  it("rejects an unexpected page structure", async () => {
    const bad = fakeLeetCode([{ submissions: [{ id: "1" }], hasNext: false } as unknown as Page]);
    await expectKind(retrieveSubmissions({ ...base, fetchFn: bad }), "unexpected");
    const noHasNext = fakeLeetCode([{ submissions: [] } as unknown as Page]);
    await expectKind(retrieveSubmissions({ ...base, fetchFn: noHasNext }), "unexpected");
  });

  it("refuses to run outside a leetcode.com tab", async () => {
    await expectKind(retrieveSubmissions({ ...base, fetchFn: null }), "not-on-leetcode");
  });
});
