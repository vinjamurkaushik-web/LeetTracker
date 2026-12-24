// Manual LeetCode sync: read new submissions in the leetcode.com tab, then hand them to the
// backend (through the background worker), which inserts the new ones and recalculates
// progress. Pure functions with injected dependencies, so they are unit-tested.
import { LeetCodeError, retrieveSubmissions, type RetrieveOptions } from "../integrations/leetcode/client";
import type { SyncMode, SyncResult } from "../types/api";
import type { Api } from "./api";
import { ApiError } from "./transport";

export type SyncProgress =
  | { step: "checking" }
  | { step: "reading"; pages: number; found: number }
  | { step: "importing"; found: number };

export interface RunSyncOptions {
  api: Pick<Api, "syncStatus" | "syncLeetCode">;
  fetchFn: typeof fetch | null;
  mode: SyncMode;
  onProgress?: (progress: SyncProgress) => void;
  /** Overrides for tests (page delay, sleep, page cap). */
  retrieve?: Partial<Pick<RetrieveOptions, "delayMs" | "sleep" | "maxPages">>;
}

export async function runSync({ api, fetchFn, mode, onProgress, retrieve = {} }: RunSyncOptions): Promise<SyncResult> {
  onProgress?.({ step: "checking" });
  // Ask the backend first: it must be reachable before LeetCode is read, and incremental
  // sync reads back only to the newest stored submission.
  const status = await api.syncStatus();
  const cutoff =
    mode === "incremental" && status.latest_submission_at
      ? Math.floor(Date.parse(status.latest_submission_at) / 1000)
      : null;

  const retrieval = await retrieveSubmissions({
    fetchFn,
    mode,
    cutoffTimestamp: cutoff,
    onProgress: ({ pages, found }) => onProgress?.({ step: "reading", pages, found }),
    ...retrieve,
  });

  onProgress?.({ step: "importing", found: retrieval.submissions.length });
  return api.syncLeetCode({
    mode,
    complete: true,
    pages_fetched: retrieval.pages,
    submissions: retrieval.submissions,
  });
}

/** Wraps an async function so that calls made while one is running share its promise. */
export function singleFlight<A extends unknown[], T>(fn: (...args: A) => Promise<T>) {
  let running: Promise<T> | null = null;
  const run = (...args: A): Promise<T> => {
    if (!running) {
      running = fn(...args).finally(() => {
        running = null;
      });
    }
    return running;
  };
  return Object.assign(run, { isRunning: () => running !== null });
}

/** A plain-language message for any sync failure (never a stack trace). */
export function describeSyncError(error: unknown): string {
  if (error instanceof LeetCodeError) return error.message;
  if (error instanceof ApiError) {
    switch (error.kind) {
      case "offline":
        return "The LeetTracker backend is not running, so nothing was synced. Start Docker Desktop and retry.";
      case "database":
        return "The backend cannot reach PostgreSQL, so nothing was synced.";
      case "extension-reloaded":
        return "LeetTracker was updated. Refresh this tab, then sync again.";
      case "invalid":
        return `The backend rejected the LeetCode data, so nothing was imported (${error.message}).`;
      default:
        return `The backend could not import the submissions (${error.message}).`;
    }
  }
  return "Sync failed unexpectedly. Nothing was imported.";
}
