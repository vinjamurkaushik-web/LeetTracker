// Data loading for components: loading / error / data states with a small in-memory cache.
//
// Cached data is shown immediately when a section is reopened, while a fresh request runs
// in the background. Bumping RefreshContext (header refresh button, backend coming back
// online) makes every mounted query load again.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useEnv } from "../env";
import { createApi, type Api } from "../services/api";
import { ApiError } from "../services/transport";

export const RefreshContext = createContext(0);

const cache = new Map<string, unknown>();

export function clearApiCache(): void {
  cache.clear();
}

/** Store a result for `key` (e.g. after saving), so the next `useApi(key)` starts with it. */
export function setApiCache(key: string, data: unknown): void {
  cache.set(key, data);
}

export function toApiError(reason: unknown): ApiError {
  return reason instanceof ApiError ? reason : new ApiError("http", "Unexpected error.");
}

export function useApiClient(): Api {
  const { transport } = useEnv();
  return useMemo(() => createApi(transport), [transport]);
}

export interface ApiState<T> {
  data: T | undefined;
  error: ApiError | null;
  loading: boolean;
  reload: () => void;
}

interface Snapshot<T> {
  key: string | null;
  data: T | undefined;
  error: ApiError | null;
  loading: boolean;
}

/**
 * Runs `load` whenever `key` changes (`null` = do not load). `key` must identify the
 * request completely, e.g. include its parameters.
 *
 * With `keepPrevious`, the previous result stays visible while a new key loads, which
 * avoids layout jumps when paging or filtering.
 */
export function useApi<T>(
  key: string | null,
  load: (api: Api) => Promise<T>,
  { keepPrevious = false }: { keepPrevious?: boolean } = {},
): ApiState<T> {
  const api = useApiClient();
  const refreshEpoch = useContext(RefreshContext);
  const [nonce, setNonce] = useState(0);
  const loadRef = useRef(load);
  loadRef.current = load;

  const [snapshot, setSnapshot] = useState<Snapshot<T>>(() => ({
    key,
    data: key === null ? undefined : (cache.get(key) as T | undefined),
    error: null,
    loading: key !== null,
  }));

  useEffect(() => {
    if (key === null) {
      setSnapshot({ key, data: undefined, error: null, loading: false });
      return;
    }
    let active = true;
    setSnapshot((previous) => ({
      key,
      data: cache.has(key)
        ? (cache.get(key) as T)
        : previous.key === key || keepPrevious
          ? previous.data
          : undefined,
      error: null,
      loading: true,
    }));
    loadRef.current(api).then(
      (data) => {
        if (!active) return;
        cache.set(key, data);
        setSnapshot({ key, data, error: null, loading: false });
      },
      (reason: unknown) => {
        if (!active) return;
        const error = toApiError(reason);
        setSnapshot((previous) => ({
          key,
          data: previous.key === key ? previous.data : undefined,
          error,
          loading: false,
        }));
      },
    );
    return () => {
      active = false;
    };
  }, [api, key, keepPrevious, refreshEpoch, nonce]);

  const reload = useCallback(() => setNonce((value) => value + 1), []);

  // Between a key change and the effect running, do not show the old key's result.
  if (snapshot.key !== key) {
    const cached = key === null ? undefined : (cache.get(key) as T | undefined);
    return {
      data: cached ?? (keepPrevious ? snapshot.data : undefined),
      error: null,
      loading: key !== null,
      reload,
    };
  }
  return { data: snapshot.data, error: snapshot.error, loading: snapshot.loading, reload };
}
