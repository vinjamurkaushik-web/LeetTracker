// Content-script entry point, injected into https://leetcode.com/* (see extension/manifest.json).
// Built by `npm run build` into extension/dist/content.js.
import { chromeTransport } from "../services/transport";
import { chromeLocalStore, chromeTabStore } from "../services/storage";
import { mountLeetTracker } from "./mount";

mountLeetTracker({
  transport: chromeTransport,
  localStore: chromeLocalStore,
  tabStore: chromeTabStore,
  // Served from the extension package (web_accessible_resources), not inlined in this bundle.
  mascotSrc: chrome.runtime.getURL("assets/mascot.png"),
  // Requests to leetcode.com/graphql made with the tab's own session (see integrations/leetcode).
  leetcodeFetch: window.fetch.bind(window),
});
