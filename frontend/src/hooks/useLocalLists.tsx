// User choices kept in this browser (chrome.storage.local), not in the database:
// - questions saved for revision
// Weak topics moved to PostgreSQL in Phase 5 (`/api/preferences/topics`); the old browser
// copy ("weak-topics") is only read once by the Weaknesses page to offer an import.
//
// One provider owns the state so every section sees the same lists immediately.
import { createContext, useCallback, useContext, useMemo, type ReactNode } from "react";
import { useEnv } from "../env";
import { useStoredState } from "./useStoredState";

export interface SavedQuestion {
  id: number;
  savedAt: string;
}

const isSavedList = (value: unknown): value is SavedQuestion[] =>
  Array.isArray(value) &&
  value.every(
    (item) =>
      typeof item === "object" &&
      item !== null &&
      Number.isInteger((item as SavedQuestion).id) &&
      typeof (item as SavedQuestion).savedAt === "string",
  );

interface SavedQuestions {
  /** Newest first. */
  saved: SavedQuestion[];
  ids: ReadonlySet<number>;
  toggle: (id: number) => void;
  loaded: boolean;
}

const LocalListsContext = createContext<{ saved: SavedQuestions } | null>(null);

export function LocalListsProvider({ children }: { children: ReactNode }) {
  const { localStore } = useEnv();
  const [saved, setSaved, savedLoaded] = useStoredState<SavedQuestion[]>(
    localStore,
    "revision-saved",
    [],
    isSavedList,
  );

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
      saved: {
        saved,
        ids: new Set(saved.map((item) => item.id)),
        toggle: toggleSaved,
        loaded: savedLoaded,
      },
    }),
    [saved, toggleSaved, savedLoaded],
  );

  return <LocalListsContext.Provider value={value}>{children}</LocalListsContext.Provider>;
}

function useLocalLists() {
  const lists = useContext(LocalListsContext);
  if (!lists) throw new Error("Wrap the app in <LocalListsProvider>");
  return lists;
}

export const useSavedQuestions = (): SavedQuestions => useLocalLists().saved;
