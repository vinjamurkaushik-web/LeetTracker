// Running a write request (generate recommendations, save preferences) from a button,
// with pending and error state. Reads use `useApi` instead.
import { useCallback, useEffect, useRef, useState } from "react";
import type { Api } from "../services/api";
import type { ApiError } from "../services/transport";
import { toApiError, useApiClient } from "./useApi";

export interface ActionState<A extends unknown[], T> {
  /** Resolves to the result, or to undefined on failure (the error is then in `error`). */
  run: (...args: A) => Promise<T | undefined>;
  pending: boolean;
  error: ApiError | null;
  clearError: () => void;
}

export function useAction<A extends unknown[], T>(
  action: (api: Api, ...args: A) => Promise<T>,
): ActionState<A, T> {
  const api = useApiClient();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const actionRef = useRef(action);
  actionRef.current = action;
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const run = useCallback(
    async (...args: A) => {
      setPending(true);
      setError(null);
      try {
        return await actionRef.current(api, ...args);
      } catch (reason) {
        if (mounted.current) setError(toApiError(reason));
        return undefined;
      } finally {
        if (mounted.current) setPending(false);
      }
    },
    [api],
  );

  const clearError = useCallback(() => setError(null), []);
  return { run, pending, error, clearError };
}
