// How API requests leave the dashboard.
//
// Inside the extension the dashboard runs as a content script on leetcode.com, so it asks
// the background service worker to perform the request (see extension/background/).
// In the local preview page (`npm run dev`) it calls the backend directly.
// The rest of the app only sees the `Transport` function type and `ApiError`.

export type ApiErrorKind =
  | "offline" // backend not reachable
  | "database" // backend up, PostgreSQL down (HTTP 503)
  | "not-found" // HTTP 404
  | "invalid" // HTTP 422
  | "http" // any other HTTP error
  | "extension-reloaded"; // the extension was updated; this tab must be refreshed

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number;

  constructor(kind: ApiErrorKind, message: string, status = 0) {
    super(message);
    this.name = "ApiError";
    this.kind = kind;
    this.status = status;
  }
}

export type HttpMethod = "GET" | "POST" | "PUT" | "DELETE";

export interface RequestOptions {
  method?: HttpMethod; // default GET
  body?: unknown; // sent as JSON
  signal?: AbortSignal;
}

/** Request an API path such as "/progress/summary" and resolve to the parsed JSON body
 * (null for an empty response). */
export type Transport = (path: string, options?: RequestOptions) => Promise<unknown>;

/** Shape of the background worker's reply to an `API_GET` / `API_REQUEST` message. */
export interface BackgroundApiReply {
  ok: boolean;
  status: number;
  data?: unknown;
  detail?: unknown;
}

export function errorFromStatus(status: number, detail: unknown): ApiError {
  const message = describeDetail(detail);
  if (status === 0) return new ApiError("offline", "The LeetTracker backend is not reachable.");
  if (status === 503) return new ApiError("database", "The backend cannot reach PostgreSQL.", 503);
  if (status === 404) return new ApiError("not-found", message ?? "Not found.", 404);
  if (status === 422) return new ApiError("invalid", message ?? "Invalid request.", 422);
  return new ApiError("http", message ?? `The backend returned HTTP ${status}.`, status);
}

function describeDetail(detail: unknown): string | null {
  if (typeof detail === "string") return detail;
  // FastAPI validation errors: [{ msg: "...", loc: [...] }, ...]
  if (Array.isArray(detail) && typeof detail[0]?.msg === "string") return detail[0].msg;
  return null;
}

export function replyToResult(reply: BackgroundApiReply | undefined): unknown {
  if (!reply) throw new ApiError("extension-reloaded", "No reply from the extension.");
  if (reply.ok) return reply.data;
  throw errorFromStatus(reply.status, reply.detail);
}

/** Transport used inside the extension: the background worker performs the request. */
export const chromeTransport: Transport = async (path, { method = "GET", body } = {}) => {
  let reply: BackgroundApiReply | undefined;
  const message =
    method === "GET" ? { type: "API_GET", path } : { type: "API_REQUEST", method, path, body };
  try {
    reply = await chrome.runtime.sendMessage(message);
  } catch {
    // "Extension context invalidated": the extension was reloaded or updated.
    throw new ApiError("extension-reloaded", "LeetTracker was updated. Refresh this tab.");
  }
  return replyToResult(reply);
};

/** Transport used by the local preview page: plain fetch (allowed by the backend's CORS). */
export function createFetchTransport(baseUrl: string): Transport {
  return async (path, { method = "GET", body, signal } = {}) => {
    let response: Response;
    try {
      response = await fetch(`${baseUrl}${path}`, {
        method,
        signal,
        ...(body === undefined
          ? {}
          : { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
      });
    } catch (error) {
      if (signal?.aborted) throw error;
      throw errorFromStatus(0, null);
    }
    const data: unknown = await response.json().catch(() => null);
    if (response.ok) return data;
    throw errorFromStatus(response.status, (data as { detail?: unknown } | null)?.detail);
  };
}
