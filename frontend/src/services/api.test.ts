import { describe, expect, it, vi } from "vitest";
import { buildQuery, createApi } from "./api";
import { ApiError, chromeTransport, createFetchTransport, errorFromStatus, replyToResult } from "./transport";

describe("buildQuery", () => {
  it("skips empty values and encodes the rest", () => {
    expect(buildQuery({ page: 2, search: "two sum", topic: undefined, x: null, y: "", is_solved: false })).toBe(
      "?page=2&search=two+sum&is_solved=false",
    );
  });

  it("returns an empty string when nothing is set", () => {
    expect(buildQuery({})).toBe("");
  });
});

describe("createApi", () => {
  it("calls the sync endpoints", async () => {
    const transport = vi.fn().mockResolvedValue({});
    const api = createApi(transport);
    await api.syncStatus();
    const request = { mode: "incremental" as const, complete: true as const, pages_fetched: 1, submissions: [] };
    await api.syncLeetCode(request);
    expect(transport.mock.calls[0][0]).toBe("/sync/status");
    expect(transport.mock.calls[1][0]).toBe("/sync/leetcode");
    expect(transport.mock.calls[1][1]).toMatchObject({ method: "POST", body: request });
  });

  it("builds endpoint paths with filters", async () => {
    const transport = vi.fn().mockResolvedValue({});
    const api = createApi(transport);
    await api.questions({ difficulty: "Medium", attempt_status: "unattempted", page: 3, limit: 20 });
    await api.progress({ is_solved: false });
    await api.question(162);
    await api.submissions({ status: "Wrong Answer", limit: 1 });
    expect(transport.mock.calls.map(([path]) => path)).toEqual([
      "/questions?difficulty=Medium&attempt_status=unattempted&page=3&limit=20",
      "/progress?is_solved=false",
      "/questions/162",
      "/submissions?status=Wrong+Answer&limit=1",
    ]);
  });
});

describe("errors", () => {
  it.each([
    [0, "offline"],
    [503, "database"],
    [404, "not-found"],
    [422, "invalid"],
    [500, "http"],
  ] as const)("HTTP %i -> %s", (status, kind) => {
    expect(errorFromStatus(status, null).kind).toBe(kind);
  });

  it("uses the backend's message for 404 and validation errors", () => {
    expect(errorFromStatus(404, "Question not found").message).toBe("Question not found");
    expect(errorFromStatus(422, [{ msg: "Input should be 'Easy'" }]).message).toBe("Input should be 'Easy'");
  });

  it("turns a background reply into data or an ApiError", () => {
    expect(replyToResult({ ok: true, status: 200, data: [1] })).toEqual([1]);
    expect(() => replyToResult({ ok: false, status: 503, detail: "Database unavailable" })).toThrow(ApiError);
    expect(() => replyToResult(undefined)).toThrow(/No reply/);
  });
});

describe("createFetchTransport", () => {
  it("reports an unreachable backend as offline", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const transport = createFetchTransport("http://127.0.0.1:8000/api");
    await expect(transport("/health")).rejects.toMatchObject({ kind: "offline" });
    vi.unstubAllGlobals();
  });

  it("maps HTTP errors and returns JSON bodies", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(new Response(JSON.stringify({ status: "ok" }), { status: 200 }))
        .mockResolvedValueOnce(new Response(JSON.stringify({ detail: "Database unavailable" }), { status: 503 })),
    );
    const transport = createFetchTransport("http://127.0.0.1:8000/api");
    await expect(transport("/health")).resolves.toEqual({ status: "ok" });
    await expect(transport("/health/db")).rejects.toMatchObject({ kind: "database", status: 503 });
    vi.unstubAllGlobals();
  });
});

describe("Phase 5 endpoints", () => {
  it("sends reads as GET and writes with their method and JSON body", async () => {
    const transport = vi.fn().mockResolvedValue({});
    const api = createApi(transport);
    await api.topics("dyn");
    await api.topics();
    await api.preferences();
    await api.savePreferences([{ topic_id: 3, priority: "high" }]);
    await api.deletePreference(3);
    await api.recommendForTopics([3, 7]);
    await api.recommendTop();
    await api.recommendForWeaknesses();
    await api.weaknessProgress();
    await api.latestRecommendation("top");
    await api.recommendationHistory({ mode: "weakness", page: 2 });
    await api.recommendationBatch(12);
    expect(transport.mock.calls).toEqual([
      ["/topics?search=dyn"],
      ["/topics"],
      ["/preferences/topics"],
      ["/preferences/topics", { method: "PUT", body: { topics: [{ topic_id: 3, priority: "high" }] } }],
      ["/preferences/topics/3", { method: "DELETE", body: undefined }],
      ["/recommendations/topic", { method: "POST", body: { topic_ids: [3, 7] } }],
      ["/recommendations/top", { method: "POST", body: undefined }],
      ["/recommendations/weakness", { method: "POST", body: undefined }],
      ["/recommendations/weakness/progress"],
      ["/recommendations/latest?mode=top"],
      ["/recommendations/history?mode=weakness&page=2"],
      ["/recommendations/12"],
    ]);
  });

  it("explains a 409 (no weak topics saved) with the backend's message", () => {
    const error = errorFromStatus(409, "Save at least one weak topic first");
    expect(error).toMatchObject({ kind: "http", status: 409, message: "Save at least one weak topic first" });
  });

  it("fetch transport sends JSON bodies and accepts empty 204 responses", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ id: 1, items: [] }), { status: 200 }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);
    const transport = createFetchTransport("http://127.0.0.1:8000/api");
    await expect(transport("/recommendations/topic", { method: "POST", body: { topic_ids: [3] } })).resolves.toEqual({
      id: 1,
      items: [],
    });
    await expect(transport("/preferences/topics/3", { method: "DELETE" })).resolves.toBeNull();
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://127.0.0.1:8000/api/recommendations/topic");
    expect(init).toMatchObject({ method: "POST", body: '{"topic_ids":[3]}', headers: { "Content-Type": "application/json" } });
    expect(fetchMock.mock.calls[1][1]).not.toHaveProperty("body");
    vi.unstubAllGlobals();
  });

  it("chrome transport uses API_GET for reads and API_REQUEST for writes", async () => {
    const sendMessage = vi.fn().mockResolvedValue({ ok: true, status: 200, data: { ok: 1 } });
    vi.stubGlobal("chrome", { runtime: { sendMessage } });
    await chromeTransport("/topics");
    await chromeTransport("/recommendations/top", { method: "POST" });
    await chromeTransport("/preferences/topics", { method: "PUT", body: { topics: [] } });
    expect(sendMessage.mock.calls.map(([message]) => message)).toEqual([
      { type: "API_GET", path: "/topics" },
      { type: "API_REQUEST", method: "POST", path: "/recommendations/top", body: undefined },
      { type: "API_REQUEST", method: "PUT", path: "/preferences/topics", body: { topics: [] } },
    ]);
    sendMessage.mockResolvedValueOnce({ ok: false, status: 404, detail: "Unknown topic id(s): 9" });
    await expect(chromeTransport("/recommendations/topic", { method: "POST", body: { topic_ids: [9] } })).rejects.toMatchObject({
      kind: "not-found",
      message: "Unknown topic id(s): 9",
    });
    sendMessage.mockRejectedValueOnce(new Error("Extension context invalidated."));
    await expect(chromeTransport("/topics")).rejects.toMatchObject({ kind: "extension-reloaded" });
    vi.unstubAllGlobals();
  });
});
