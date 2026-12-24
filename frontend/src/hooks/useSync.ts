// State of the manual Sync button. Lives at the App level so the header button and the
// status strip share it, and a running sync continues if the user switches sections.
import { useCallback, useMemo, useRef, useState } from "react";
import { useEnv } from "../env";
import { describeSyncError, runSync, singleFlight, type SyncProgress } from "../services/sync";
import type { SyncMode, SyncResult } from "../types/api";
import { useApiClient } from "./useApi";
import { useStoredState } from "./useStoredState";

export type SyncState =
  | { phase: "idle" }
  | { phase: "running"; progress: SyncProgress }
  | { phase: "success"; result: SyncResult }
  | { phase: "error"; message: string; mode: SyncMode };

export interface LastSync {
  at: string;
  newSubmissions: number;
  totalSubmissions: number;
}

const isLastSync = (value: unknown): value is LastSync =>
  typeof value === "object" &&
  value !== null &&
  typeof (value as LastSync).at === "string" &&
  typeof (value as LastSync).newSubmissions === "number" &&
  typeof (value as LastSync).totalSubmissions === "number";

export function useSync(onSynced: () => void) {
  const { leetcodeFetch, localStore } = useEnv();
  const api = useApiClient();
  const [state, setState] = useState<SyncState>({ phase: "idle" });
  // The last successful sync, kept in this browser (no database table needed).
  const [lastSync, setLastSync] = useStoredState<LastSync | null>(
    localStore,
    "last-sync",
    null,
    (value): value is LastSync | null => value === null || isLastSync(value),
  );
  const onSyncedRef = useRef(onSynced);
  onSyncedRef.current = onSynced;

  // One sync at a time: extra clicks while it runs join the running sync.
  const start = useMemo(
    () =>
      singleFlight(async (mode: SyncMode) => {
        setState({ phase: "running", progress: { step: "checking" } });
        try {
          const result = await runSync({
            api,
            fetchFn: leetcodeFetch,
            mode,
            onProgress: (progress) => setState({ phase: "running", progress }),
          });
          setState({ phase: "success", result });
          setLastSync({
            at: new Date().toISOString(),
            newSubmissions: result.new_submissions,
            totalSubmissions: result.total_submissions,
          });
          onSyncedRef.current(); // reload every section from the updated database
        } catch (error) {
          setState({ phase: "error", message: describeSyncError(error), mode });
        }
      }),
    [api, leetcodeFetch, setLastSync],
  );

  const dismiss = useCallback(() => setState({ phase: "idle" }), []);
  return { state, lastSync, start, dismiss, running: state.phase === "running" };
}

export type SyncController = ReturnType<typeof useSync>;
