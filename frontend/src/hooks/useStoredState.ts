// React state backed by a KeyValueStore (see services/storage.ts).
import { useCallback, useEffect, useRef, useState } from "react";
import type { KeyValueStore } from "../services/storage";

export type SetStoredState<T> = (next: T | ((previous: T) => T)) => void;

/**
 * Returns [value, setValue, loaded]. Until the stored value has been read, `value` is
 * `initial` and `loaded` is false. Changes made in other tabs are picked up live.
 * `isValid` guards against stored data of an older or unexpected shape.
 */
export function useStoredState<T>(
  store: KeyValueStore,
  key: string,
  initial: T,
  isValid: (value: unknown) => value is T,
): [T, SetStoredState<T>, boolean] {
  const [value, setValue] = useState<T>(initial);
  const [loaded, setLoaded] = useState(false);
  const valueRef = useRef(value);
  const initialRef = useRef(initial);
  const isValidRef = useRef(isValid);

  useEffect(() => {
    let cancelled = false;
    const accept = (stored: unknown) => {
      const next = isValidRef.current(stored) ? stored : initialRef.current;
      valueRef.current = next;
      setValue(next);
    };
    store
      .get(key)
      .then((stored) => !cancelled && accept(stored))
      .catch(() => {}) // storage unavailable (e.g. extension reloaded): keep the default
      .finally(() => !cancelled && setLoaded(true));
    const unsubscribe = store.subscribe(key, accept);
    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, [store, key]);

  const update = useCallback<SetStoredState<T>>(
    (next) => {
      const resolved =
        typeof next === "function" ? (next as (previous: T) => T)(valueRef.current) : next;
      valueRef.current = resolved;
      setValue(resolved);
      store.set(key, resolved).catch(() => {});
    },
    [store, key],
  );

  return [value, update, loaded];
}
