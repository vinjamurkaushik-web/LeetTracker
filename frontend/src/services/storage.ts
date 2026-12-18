// Small key-value stores used by the dashboard.
//
// - `local`: kept across browser restarts and shared by all tabs (chrome.storage.local).
//   Used for manually selected weak topics, saved revision questions and mascot position.
// - `tab`:   kept only for the current tab, across LeetCode page loads (held by the
//   background worker in chrome.storage.session). Used for open/closed state and section.
//
// The local preview page uses window.localStorage / window.sessionStorage instead.

export interface KeyValueStore {
  get(key: string): Promise<unknown>;
  set(key: string, value: unknown): Promise<void>;
  /** Called when another tab changes `key`. Returns an unsubscribe function. */
  subscribe(key: string, listener: (value: unknown) => void): () => void;
}

const LOCAL_PREFIX = "leettracker:";

export const chromeLocalStore: KeyValueStore = {
  async get(key) {
    const items = await chrome.storage.local.get(LOCAL_PREFIX + key);
    return items[LOCAL_PREFIX + key];
  },
  async set(key, value) {
    await chrome.storage.local.set({ [LOCAL_PREFIX + key]: value });
  },
  subscribe(key, listener) {
    const onChanged = (
      changes: Record<string, chrome.storage.StorageChange>,
      area: chrome.storage.AreaName,
    ) => {
      const change = changes[LOCAL_PREFIX + key];
      if (area === "local" && change) listener(change.newValue);
    };
    chrome.storage.onChanged.addListener(onChanged);
    return () => chrome.storage.onChanged.removeListener(onChanged);
  },
};

export const chromeTabStore: KeyValueStore = {
  async get(key) {
    const reply = await chrome.runtime.sendMessage({ type: "TAB_STATE_GET", key });
    return reply?.value;
  },
  async set(key, value) {
    await chrome.runtime.sendMessage({ type: "TAB_STATE_SET", key, value });
  },
  subscribe() {
    return () => {};
  },
};

export function createWebStore(storage: Storage): KeyValueStore {
  return {
    async get(key) {
      const raw = storage.getItem(LOCAL_PREFIX + key);
      return raw === null ? undefined : JSON.parse(raw);
    },
    async set(key, value) {
      storage.setItem(LOCAL_PREFIX + key, JSON.stringify(value));
    },
    subscribe(key, listener) {
      const onStorage = (event: StorageEvent) => {
        if (event.storageArea === storage && event.key === LOCAL_PREFIX + key) {
          listener(event.newValue === null ? undefined : JSON.parse(event.newValue));
        }
      };
      window.addEventListener("storage", onStorage);
      return () => window.removeEventListener("storage", onStorage);
    },
  };
}
