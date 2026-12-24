// Everything the dashboard needs from its host: where requests go, where state is kept,
// and where the mascot image lives. The extension and the preview page supply different
// implementations; components read them through `useEnv()`.
import { createContext, useContext } from "react";
import type { Transport } from "./services/transport";
import type { KeyValueStore } from "./services/storage";

export interface AppEnv {
  transport: Transport;
  /** Persistent, shared by all tabs. */
  localStore: KeyValueStore;
  /** Current tab only, survives page loads. */
  tabStore: KeyValueStore;
  mascotSrc: string;
  /** Same-origin fetch of the leetcode.com tab, for LeetCode sync; null outside LeetCode. */
  leetcodeFetch: typeof fetch | null;
}

export const EnvContext = createContext<AppEnv | null>(null);

export function useEnv(): AppEnv {
  const env = useContext(EnvContext);
  if (!env) throw new Error("useEnv must be used inside <EnvContext.Provider>");
  return env;
}
