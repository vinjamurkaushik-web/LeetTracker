// User choices kept in this browser (chrome.storage.local), not in the database:
// - topics the user marks as weak
// - questions saved for revision
// Moving them to PostgreSQL needs new tables and endpoints; that is planned for Phase 5.
//
// One provider owns the state so every section sees the same lists immediately.
import { createContext, useCallback, useContext, useMemo, type ReactNode } from "react";
import { useEnv } from "../env";
import { useStoredState } from "./useStoredState";

export interface SavedQuestion {
  id: number;
  savedAt: string;
}

const isStringArray = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((item) => typeof item === "string");

const isSavedList = (value: unknown): value is SavedQuestion[] =>
  Array.isArray(value) &&
  value.every(
    (item) =>
      typeof item === "object" &&
      item !== null &&
      Number.isInteger((item as SavedQuestion).id) &&
      typeof (item as SavedQuestion).savedAt === "string",
  );

interface WeakTopics {
  slugs: string[];
  selected: ReadonlySet<string>;
  toggle: (slug: string) => void;
  clear: () => void;
  loaded: boolean;
}

interface SavedQuestions {
  /** Newest first. */
  saved: SavedQuestion[];
  ids: ReadonlySet<number>;
  toggle: (id: number) => void;
  loaded: boolean;
}

const LocalListsContext = createContext<{ weak: WeakTopics; saved: SavedQuestions } | null>(null);

export function LocalListsProvider({ children }: { children: ReactNode }) {
  const { localStore } = useEnv();
  const [slugs, setSlugs, weakLoaded] = useStoredState<string[]>(localStore, "weak-topics", [], isStringArray);
  const [saved, setSaved, savedLoaded] = useStoredState<SavedQuestion[]>(
    localStore,
    "revision-saved",
    [],
    isSavedList,
  );

  const toggleWeak = useCallback(
    (slug: string) =>
      setSlugs((current) =>
        current.includes(slug) ? current.filter((item) => item !== slug) : [...current, slug],
      ),
    [setSlugs],
  );
  const clearWeak = useCallback(() => setSlugs([]), [setSlugs]);
  const toggleSaved = useCallback(
    (id: number) =>
      setSaved((current) =>
        current.some((item) => item.id === id)
          ? current.filter((item) => item.id !== id)
          : [{ id, savedAt: new Date().toISOString() }, ...current],
      ),
    [setSaved],
  );

  const value = useMemo(
    () => ({
      weak: { slugs, selected: new Set(slugs), toggle: toggleWeak, clear: clearWeak, loaded: weakLoaded },
      saved: {
        saved,
        ids: new Set(saved.map((item) => item.id)),
        toggle: toggleSaved,
        loaded: savedLoaded,
      },
    }),
    [slugs, toggleWeak, clearWeak, weakLoaded, saved, toggleSaved, savedLoaded],
  );

  return <LocalListsContext.Provider value={value}>{children}</LocalListsContext.Provider>;
}

function useLocalLists() {
  const lists = useContext(LocalListsContext);
  if (!lists) throw new Error("Wrap the app in <LocalListsProvider>");
  return lists;
}

export const useWeakTopics = (): WeakTopics => useLocalLists().weak;
export const useSavedQuestions = (): SavedQuestions => useLocalLists().saved;
