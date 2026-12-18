import { describe, expect, it, vi } from "vitest";
import { buildQuery, createApi } from "./api";
import { ApiError, createFetchTransport, errorFromStatus, replyToResult } from "./transport";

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
