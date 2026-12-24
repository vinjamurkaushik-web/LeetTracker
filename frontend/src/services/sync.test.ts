import { describe, expect, it, vi } from "vitest";
import { LeetCodeError } from "../integrations/leetcode/client";
import type { SyncResult, SyncStatus } from "../types/api";
import { describeSyncError, runSync, singleFlight } from "./sync";
import { ApiError } from "./transport";

const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });

function leetcode(timestamps: number[]) {
  return vi.fn(async (_u: RequestInfo | URL, init?: RequestInit) => {
    if (String(init?.body).includes("userStatus")) return json({ data: { userStatus: { isSignedIn: true } } });
    const submissions = timestamps.map((t, i) => ({
      id: String(1000 - i),
      title: "Two Sum",
      titleSlug: "two-sum",
      status: 10,
      statusDisplay: "Accepted",
      lang: "python3",
      langName: "Python3",
      timestamp: String(t),
      runtime: null,
      memory: null,
      url: null,
    }));
    return json({ data: { submissionList: { submissions, hasNext: true, lastKey: "x" } } });
  }) as unknown as typeof fetch;
}

const result = { status: "success", new_submissions: 1 } as SyncResult;

function fakeApi(status: Partial<SyncStatus>) {
  return {
    syncStatus: vi.fn().mockResolvedValue({ total_submissions: 0, solved_questions: 0, latest_submission_at: null, latest_leetcode_submission_id: null, ...status }),
    syncLeetCode: vi.fn().mockResolvedValue(result),
  };
}

describe("runSync", () => {
  it("reads back to the newest stored submission, then posts a complete retrieval", async () => {
    const api = fakeApi({ latest_submission_at: "2026-12-13T09:10:06Z" });
    const cutoff = Date.parse("2026-12-13T09:10:06Z") / 1000;
    const progress = vi.fn();
    const out = await runSync({
      api,
      fetchFn: leetcode([cutoff + 60, cutoff - 1]), // reaches the cut-off on page 1
      mode: "incremental",
      onProgress: progress,
      retrieve: { delayMs: 0 },
    });
    expect(out).toBe(result);
    expect(api.syncLeetCode).toHaveBeenCalledTimes(1);
    const request = api.syncLeetCode.mock.calls[0][0];
    expect(request).toMatchObject({ mode: "incremental", complete: true, pages_fetched: 1 });
    expect(request.submissions).toHaveLength(2);
    expect(progress.mock.calls.map(([p]) => p.step)).toEqual(["checking", "reading", "importing"]);
  });

  it("does not post anything when the retrieval is incomplete", async () => {
    const api = fakeApi({ latest_submission_at: null });
    await expect(
      runSync({ api, fetchFn: leetcode([500, 400]), mode: "full", retrieve: { delayMs: 0 } }),
    ).rejects.toMatchObject({ kind: "incomplete" });
    expect(api.syncLeetCode).not.toHaveBeenCalled();
  });

  it("checks the backend before contacting LeetCode", async () => {
    const api = fakeApi({});
    api.syncStatus.mockRejectedValue(new ApiError("offline", "down"));
    const fetchFn = leetcode([1]);
    await expect(runSync({ api, fetchFn, mode: "incremental" })).rejects.toBeInstanceOf(ApiError);
    expect(fetchFn).not.toHaveBeenCalled();
  });
});

describe("singleFlight", () => {
  it("runs once while a call is in flight, and again afterwards", async () => {
    let release!: () => void;
    const fn = vi.fn(() => new Promise<void>((resolve) => (release = resolve)));
    const run = singleFlight(fn);
    const a = run();
    const b = run(); // a second click while syncing
    expect(fn).toHaveBeenCalledTimes(1);
    expect(a).toBe(b);
    expect(run.isRunning()).toBe(true);
    release();
    await a;
    expect(run.isRunning()).toBe(false);
    const c = run();
    expect(fn).toHaveBeenCalledTimes(2);
    release();
    await c;
  });

  it("allows a retry after a failure", async () => {
    const fn = vi.fn().mockRejectedValueOnce(new Error("x")).mockResolvedValueOnce("ok");
    const run = singleFlight(fn);
    await expect(run()).rejects.toThrow("x");
    await expect(run()).resolves.toBe("ok");
  });
});

describe("describeSyncError", () => {
  it("gives plain-language messages for every failure", () => {
    expect(describeSyncError(new LeetCodeError("not-signed-in", "You are not signed in to LeetCode."))).toBe(
      "You are not signed in to LeetCode.",
    );
    expect(describeSyncError(new ApiError("offline", "x"))).toMatch(/backend is not running/);
    expect(describeSyncError(new ApiError("database", "x"))).toMatch(/PostgreSQL/);
    expect(describeSyncError(new ApiError("extension-reloaded", "x"))).toMatch(/Refresh this tab/);
    expect(describeSyncError(new ApiError("invalid", "bad slug", 422))).toMatch(/rejected.*bad slug/);
    expect(describeSyncError(new Error("Traceback ... secret"))).toBe("Sync failed unexpectedly. Nothing was imported.");
  });
});
