// Reads the user's LeetCode submission history from inside the logged-in leetcode.com tab.
//
// The dashboard is a content script on leetcode.com, so a same-origin request with
// `credentials: "include"` uses the session the user is already signed in with, exactly as
// LeetCode's own pages do (and as the Phase 1 CDP script did). Cookies are HttpOnly: this
// code never reads, stores or forwards them. Only the submission records are passed on, to
// the backend, through the background worker.
//
// Everything LeetCode-specific in the extension lives in this folder.

export const LEETCODE_GRAPHQL_URL = "https://leetcode.com/graphql";
export const PAGE_SIZE = 20; // LeetCode caps submissionList at 20 per request
export const PAGE_DELAY_MS = 300; // polite pause between pages
export const MAX_PAGES = { incremental: 100, full: 500 } as const;

const QUERY_USER_STATUS = `query globalData { userStatus { isSignedIn } }`;

// Same fields as backend/app/integrations/leetcode/client.py (QUERY_SUBMISSION_LIST).
const QUERY_SUBMISSION_LIST = `
query submissionList($offset: Int!, $limit: Int!, $lastKey: String) {
  submissionList(offset: $offset, limit: $limit, lastKey: $lastKey) {
    lastKey
    hasNext
    submissions { id title titleSlug status statusDisplay lang langName timestamp runtime memory url }
  }
}`;

/** One `submissionList` node, passed to the backend unchanged. */
export interface RawSubmission {
  id: string;
  title: string;
  titleSlug: string;
  status: string | number;
  statusDisplay: string;
  lang: string;
  langName: string;
  timestamp: string | number;
  runtime: string | null;
  memory: string | null;
  url: string | null;
}

export type LeetCodeErrorKind =
  | "not-on-leetcode" // not running inside a leetcode.com tab (e.g. the preview page)
  | "not-signed-in"
  | "session-expired"
  | "rate-limited"
  | "unavailable" // LeetCode 5xx
  | "network"
  | "incomplete" // stopped before the end of the history; nothing is imported
  | "unexpected"; // a response we do not understand

export class LeetCodeError extends Error {
  readonly kind: LeetCodeErrorKind;

  constructor(kind: LeetCodeErrorKind, message: string) {
    super(message);
    this.name = "LeetCodeError";
    this.kind = kind;
  }
}

export interface RetrieveOptions {
  fetchFn: typeof fetch | null;
  mode: "incremental" | "full";
  /** Incremental: stop after the page that reaches submissions older than this (Unix s). */
  cutoffTimestamp: number | null;
  maxPages?: number;
  delayMs?: number;
  sleep?: (ms: number) => Promise<void>;
  onProgress?: (progress: { pages: number; found: number }) => void;
}

export interface Retrieval {
  submissions: RawSubmission[];
  pages: number;
}

const defaultSleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

async function graphql(fetchFn: typeof fetch, query: string, variables: object): Promise<Record<string, unknown>> {
  let response: Response;
  try {
    response = await fetchFn(LEETCODE_GRAPHQL_URL, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, variables }),
    });
  } catch {
    throw new LeetCodeError("network", "Could not reach LeetCode. Check your internet connection.");
  }
  if (response.status === 429) {
    throw new LeetCodeError("rate-limited", "LeetCode is limiting requests right now. Try again in a few minutes.");
  }
  if (response.status === 401 || response.status === 403) {
    throw new LeetCodeError("session-expired", "LeetCode refused the request. Reload LeetCode, sign in again and retry.");
  }
  if (response.status >= 500) {
    throw new LeetCodeError("unavailable", "LeetCode is temporarily unavailable. Try again later.");
  }
  if (!response.ok) {
    throw new LeetCodeError("unexpected", `LeetCode answered with HTTP ${response.status}.`);
  }
  const body: unknown = await response.json().catch(() => null);
  if (typeof body !== "object" || body === null) {
    throw new LeetCodeError("unexpected", "LeetCode sent a response LeetTracker does not understand.");
  }
  return body as Record<string, unknown>;
}

function isRawSubmission(value: unknown): value is RawSubmission {
  const item = value as RawSubmission | null;
  return (
    typeof item === "object" &&
    item !== null &&
    (typeof item.id === "string" || typeof item.id === "number") &&
    typeof item.titleSlug === "string" &&
    typeof item.statusDisplay === "string" &&
    (typeof item.timestamp === "string" || typeof item.timestamp === "number")
  );
}

/** Raises a LeetCodeError unless the user is signed in to LeetCode in this browser. */
export async function ensureSignedIn(fetchFn: typeof fetch): Promise<void> {
  const body = await graphql(fetchFn, QUERY_USER_STATUS, {});
  const status = (body.data as { userStatus?: { isSignedIn?: unknown } } | undefined)?.userStatus;
  if (!status || typeof status.isSignedIn !== "boolean") {
    throw new LeetCodeError("unexpected", "LeetCode did not report whether you are signed in.");
  }
  if (!status.isSignedIn) {
    throw new LeetCodeError("not-signed-in", "You are not signed in to LeetCode. Sign in on leetcode.com, then sync again.");
  }
}

/**
 * Reads `submissionList` page by page (newest first) until the end of the history, or, in
 * incremental mode, until it reaches submissions older than `cutoffTimestamp`.
 *
 * All or nothing: any problem raises a LeetCodeError and nothing is returned, so the
 * backend never receives a partial history (incremental sync relies on everything up to
 * the newest stored submission being present).
 */
export async function retrieveSubmissions(options: RetrieveOptions): Promise<Retrieval> {
  const { fetchFn, mode, cutoffTimestamp, onProgress } = options;
  if (!fetchFn) {
    throw new LeetCodeError("not-on-leetcode", "Sync works inside a leetcode.com tab.");
  }
  const maxPages = options.maxPages ?? MAX_PAGES[mode];
  const delayMs = options.delayMs ?? PAGE_DELAY_MS;
  const sleep = options.sleep ?? defaultSleep;

  await ensureSignedIn(fetchFn);

  const byId = new Map<string, RawSubmission>();
  let offset = 0;
  let lastKey: string | null = null;

  for (let page = 1; page <= maxPages; page++) {
    const body = await graphql(fetchFn, QUERY_SUBMISSION_LIST, { offset, limit: PAGE_SIZE, lastKey });
    if (Array.isArray(body.errors) && body.errors.length > 0) {
      throw new LeetCodeError("session-expired", "LeetCode refused to list your submissions. Sign in again and retry.");
    }
    const node = (body.data as { submissionList?: unknown } | undefined)?.submissionList as
      | { submissions?: unknown; hasNext?: unknown; lastKey?: unknown }
      | null
      | undefined;
    // LeetCode returns null here when the session is no longer valid.
    if (node === null || node === undefined) {
      throw new LeetCodeError("session-expired", "Your LeetCode session has expired. Reload LeetCode, sign in and retry.");
    }
    if (!Array.isArray(node.submissions) || typeof node.hasNext !== "boolean") {
      throw new LeetCodeError("unexpected", "LeetCode's submission list had an unexpected format.");
    }
    if (!node.submissions.every(isRawSubmission)) {
      throw new LeetCodeError("unexpected", "A LeetCode submission had an unexpected format.");
    }

    const items = node.submissions as RawSubmission[];
    let added = 0;
    let reachedCutoff = false;
    for (const item of items) {
      const key = String(item.id);
      if (!byId.has(key)) {
        byId.set(key, item);
        added++;
      }
      if (cutoffTimestamp !== null && Number(item.timestamp) < cutoffTimestamp) reachedCutoff = true;
    }
    onProgress?.({ pages: page, found: byId.size });

    if (items.length === 0 || !node.hasNext || reachedCutoff) {
      return { submissions: [...byId.values()], pages: page };
    }
    if (added === 0) {
      // A full page of records we already have: pagination is not advancing.
      throw new LeetCodeError("incomplete", "LeetCode kept returning the same submissions. Nothing was imported; try again later.");
    }
    offset += items.length;
    lastKey = typeof node.lastKey === "string" ? node.lastKey : null;
    if (delayMs > 0) await sleep(delayMs);
  }
  throw new LeetCodeError(
    "incomplete",
    `Stopped after ${maxPages} pages before reaching the end of your history. Nothing was imported.`,
  );
}
