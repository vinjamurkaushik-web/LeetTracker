/**
 * Client for our FastAPI backend (REST + JSON).
 *
 * This is the only extension module that knows the backend's address. It is used by the
 * background service worker; the injected dashboard reaches the backend only through
 * messages to that worker. The extension never talks to PostgreSQL directly.
 *
 * The address must match `host_permissions` in manifest.json and the port published in
 * docker-compose.yml (127.0.0.1:8000). 127.0.0.1 is used instead of "localhost" so the
 * request cannot be resolved to IPv6 (::1), which the backend does not listen on.
 */

export const BACKEND_ORIGIN = "http://127.0.0.1:8000";
export const BACKEND_BASE_URL = `${BACKEND_ORIGIN}/api`;

const REQUEST_TIMEOUT_MS = 10_000;

// For each HTTP method, the first path segment under /api/ the dashboard may use.
// Writes are limited to weak-topic preferences, generating recommendations and importing
// submissions retrieved from LeetCode (sync).
const ALLOWED_RESOURCES = {
  GET: new Set([
    "health",
    "questions",
    "submissions",
    "progress",
    "topics",
    "preferences",
    "recommendations",
    "sync",
  ]),
  POST: new Set(["recommendations", "sync"]),
  PUT: new Set(["preferences"]),
  DELETE: new Set(["preferences"]),
};

/**
 * Send a request to a backend API path such as "/progress/summary?x=1".
 * `body` (optional) is sent as JSON.
 *
 * Never throws. Resolves to one of:
 *   { ok: true,  status, data }      data is null for an empty response (204)
 *   { ok: false, status, detail }    HTTP error (status 0: backend unreachable or refused)
 */
export async function apiRequest(method, path, body) {
  const url = resolveApiUrl(method, path);
  if (url === null) {
    return { ok: false, status: 0, detail: "Request not allowed" };
  }

  const init = { method, signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) };
  if (body !== undefined) {
    init.headers = { "Content-Type": "application/json" };
    init.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(url, init);
  } catch {
    return { ok: false, status: 0, detail: "Backend unreachable" };
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    // Empty (204) or not JSON (e.g. a proxy error page); the status still says what happened.
  }
  return response.ok
    ? { ok: true, status: response.status, data }
    : { ok: false, status: response.status, detail: data?.detail ?? null };
}

export function apiGet(path) {
  return apiRequest("GET", path);
}

export async function getHealth() {
  const result = await apiGet("/health");
  if (!result.ok) {
    throw new Error(result.status ? `Backend responded with HTTP ${result.status}` : result.detail);
  }
  return result.data;
}

/** Returns a URL inside BACKEND_BASE_URL, or null if the method/path is not allowed. */
function resolveApiUrl(method, path) {
  const allowed = Object.hasOwn(ALLOWED_RESOURCES, method) ? ALLOWED_RESOURCES[method] : null;
  if (allowed === null || typeof path !== "string" || !path.startsWith("/")) return null;
  let url;
  try {
    url = new URL(`${BACKEND_BASE_URL}${path}`);
  } catch {
    return null;
  }
  const [prefix, resource] = url.pathname.split("/").filter(Boolean);
  const inside = url.origin === BACKEND_ORIGIN && prefix === "api" && allowed.has(resource);
  return inside ? url : null;
}
