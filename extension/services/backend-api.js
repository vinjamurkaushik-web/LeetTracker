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

// First path segment under /api/ that the dashboard is allowed to read.
const ALLOWED_RESOURCES = new Set(["health", "questions", "submissions", "progress"]);

/**
 * GET a backend API path such as "/progress/summary?x=1".
 *
 * Never throws. Resolves to one of:
 *   { ok: true,  status, data }
 *   { ok: false, status, detail }   HTTP error (status 0: backend unreachable or path refused)
 */
export async function apiGet(path) {
  const url = resolveApiUrl(path);
  if (url === null) {
    return { ok: false, status: 0, detail: "Path not allowed" };
  }

  let response;
  try {
    response = await fetch(url, { signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
  } catch {
    return { ok: false, status: 0, detail: "Backend unreachable" };
  }

  let body = null;
  try {
    body = await response.json();
  } catch {
    // Not JSON (e.g. a proxy error page); the status code still says what happened.
  }
  return response.ok
    ? { ok: true, status: response.status, data: body }
    : { ok: false, status: response.status, detail: body?.detail ?? null };
}

export async function getHealth() {
  const result = await apiGet("/health");
  if (!result.ok) {
    throw new Error(result.status ? `Backend responded with HTTP ${result.status}` : result.detail);
  }
  return result.data;
}

/** Returns a URL inside BACKEND_BASE_URL, or null if `path` would escape it. */
function resolveApiUrl(path) {
  if (typeof path !== "string" || !path.startsWith("/")) return null;
  let url;
  try {
    url = new URL(`${BACKEND_BASE_URL}${path}`);
  } catch {
    return null;
  }
  const [prefix, resource] = url.pathname.split("/").filter(Boolean);
  const inside = url.origin === BACKEND_ORIGIN && prefix === "api" && ALLOWED_RESOURCES.has(resource);
  return inside ? url : null;
}
