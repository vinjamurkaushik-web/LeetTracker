// Tests for the background worker's backend client (run: node --test extension/services).
// Checks that only the allowed backend API paths can be requested.
import { test } from "node:test";
import assert from "node:assert/strict";
import { apiGet, BACKEND_BASE_URL } from "./backend-api.js";

function stubFetch(response) {
  const calls = [];
  globalThis.fetch = async (url) => {
    calls.push(String(url));
    if (response instanceof Error) throw response;
    return response;
  };
  return calls;
}

test("requests allowed API paths", async () => {
  const calls = stubFetch(new Response(JSON.stringify({ total: 1 }), { status: 200 }));
  const reply = await apiGet("/questions?difficulty=Easy&page=2");
  assert.deepEqual(reply, { ok: true, status: 200, data: { total: 1 } });
  assert.deepEqual(calls, [`${BACKEND_BASE_URL}/questions?difficulty=Easy&page=2`]);
});

test("refuses paths outside the allowed API resources", async () => {
  const calls = stubFetch(new Response("{}", { status: 200 }));
  for (const path of [
    "questions",
    "//evil.example/api/questions",
    "/../../docs",
    "/%2e%2e/openapi.json",
    "/docs",
    "@evil.example/api/questions",
    "/sync/submissions",
    42,
  ]) {
    const reply = await apiGet(path);
    assert.equal(reply.ok, false, `allowed: ${path}`);
    assert.equal(reply.status, 0);
  }
  assert.equal(calls.length, 0);
});

test("reports an unreachable backend as status 0", async () => {
  stubFetch(new TypeError("Failed to fetch"));
  assert.deepEqual(await apiGet("/health"), { ok: false, status: 0, detail: "Backend unreachable" });
});

test("passes HTTP errors through with the detail", async () => {
  stubFetch(new Response(JSON.stringify({ detail: "Database unavailable" }), { status: 503 }));
  assert.deepEqual(await apiGet("/health/db"), { ok: false, status: 503, detail: "Database unavailable" });
});
