// Tracks whether the backend and its database are reachable.
import { useCallback, useEffect, useState } from "react";
import { useEnv } from "../env";
import { ApiError } from "../services/transport";

export type BackendStatus = "checking" | "online" | "database-down" | "offline" | "extension-reloaded";

const POLL_INTERVAL_MS = 30_000;

/** Checks once on mount, then every 30 s while `active` (the dashboard is open). */
export function useBackendStatus(active: boolean): { status: BackendStatus; recheck: () => void } {
  const { transport } = useEnv();
  const [status, setStatus] = useState<BackendStatus>("checking");

  const recheck = useCallback(() => {
    transport("/health/db")
      .then(() => setStatus("online"))
      .catch((error: unknown) => {
        const kind = error instanceof ApiError ? error.kind : "offline";
        setStatus(
          kind === "database"
            ? "database-down"
            : kind === "extension-reloaded"
              ? "extension-reloaded"
              : "offline",
        );
      });
  }, [transport]);

  useEffect(recheck, [recheck]);

  useEffect(() => {
    if (!active) return;
    recheck();
    const timer = window.setInterval(recheck, POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [active, recheck]);

  return { status, recheck };
}

export const STATUS_LABEL: Record<BackendStatus, string> = {
  checking: "Connecting…",
  online: "Connected",
  "database-down": "Database offline",
  offline: "Backend offline",
  "extension-reloaded": "Refresh tab",
};
