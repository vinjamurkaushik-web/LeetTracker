// Tests for the background worker's backend client (run: node --test extension/services).
// Checks that only the allowed backend API paths can be requested.
import { test } from "node:test";
import assert from "node:assert/strict";
import { apiGet, apiRequest, BACKEND_BASE_URL } from "./backend-api.js";

function stubFetch(response) {
  const calls = [];
  globalThis.fetch = async (url, init = {}) => {
    calls.push(init.method && init.method !== "GET" ? `${init.method} ${url} ${init.body ?? ""}`.trim() : String(url));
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
    "/admin/users",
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

test("sends allowed writes as JSON", async () => {
  const calls = stubFetch(new Response(JSON.stringify({ id: 1 }), { status: 200 }));
  const reply = await apiRequest("POST", "/recommendations/topic", { topic_ids: [3] });
  assert.deepEqual(reply, { ok: true, status: 200, data: { id: 1 } });
  assert.deepEqual(calls, [`POST ${BACKEND_BASE_URL}/recommendations/topic {"topic_ids":[3]}`]);
});

test("treats an empty 204 response as success", async () => {
  stubFetch(new Response(null, { status: 204 }));
  assert.deepEqual(await apiRequest("DELETE", "/preferences/topics/3"), {
    ok: true,
    status: 204,
    data: null,
  });
});

test("refuses writes outside their allowed resources and unknown methods", async () => {
  const calls = stubFetch(new Response("{}", { status: 200 }));
  for (const [method, path] of [
    ["POST", "/questions"],
    ["PUT", "/recommendations/1"],
    ["DELETE", "/questions/1"],
    ["DELETE", "/recommendations/1"],
    ["POST", "/preferences/topics"],
    ["PATCH", "/preferences/topics"],
    ["constructor", "/preferences/topics"],
    ["POST", "/../recommendations/topic/../../questions"],
  ]) {
    const reply = await apiRequest(method, path, {});
    assert.equal(reply.ok, false, `allowed: ${method} ${path}`);
  }
  assert.equal(calls.length, 0);
});

test("allows sync status and submission import, and nothing else under sync", async () => {
  const calls = stubFetch(new Response(JSON.stringify({ status: "success" }), { status: 200 }));
  assert.equal((await apiGet("/sync/status")).ok, true);
  const body = { mode: "incremental", complete: true, pages_fetched: 1, submissions: [] };
  assert.equal((await apiRequest("POST", "/sync/leetcode", body)).ok, true);
  for (const method of ["PUT", "DELETE"]) {
    assert.equal((await apiRequest(method, "/sync/leetcode", body)).ok, false, method);
  }
  assert.equal(calls.length, 2);
  assert.match(calls[1], /^POST http:\/\/127\.0\.0\.1:8000\/api\/sync\/leetcode /);
});
