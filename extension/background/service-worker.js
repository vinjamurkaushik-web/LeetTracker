/**
 * Background service worker: the extension's coordinator.
 *
 * - Performs every backend request for the injected dashboard (content script) and the
 *   popup. Requests made here use the extension's host permission, so they need no CORS
 *   rule on the backend and are not treated as a public website calling localhost.
 * - Keeps the dashboard's per-tab UI state (open/closed, current section) so it
 *   survives LeetCode page loads in that tab.
 * - Will later own scheduled tasks (e.g. periodic sync via chrome.alarms).
 *
 * MV3 service workers are short-lived: do not keep state in global variables;
 * use chrome.storage when persistence is needed.
 */

import { apiGet, apiRequest, getHealth } from "../services/backend-api.js";

const tabStateKey = (tabId, key) => `tab:${tabId}:${key}`;

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  switch (message?.type) {
    case "CHECK_BACKEND":
      getHealth()
        .then(() => sendResponse({ ok: true }))
        .catch((error) => sendResponse({ ok: false, error: error.message }));
      return true; // keep the message channel open for the async response

    case "API_GET":
      apiGet(message.path).then(sendResponse);
      return true;

    case "API_REQUEST": // POST/PUT/DELETE (and GET); backend-api.js enforces the allow-list
      apiRequest(message.method, message.path, message.body).then(sendResponse);
      return true;

    case "TAB_STATE_GET": {
      const tabId = sender.tab?.id;
      if (tabId === undefined) return false;
      const storageKey = tabStateKey(tabId, message.key);
      chrome.storage.session
        .get(storageKey)
        .then((items) => sendResponse({ value: items[storageKey] }));
      return true;
    }

    case "TAB_STATE_SET": {
      const tabId = sender.tab?.id;
      if (tabId === undefined) return false;
      chrome.storage.session
        .set({ [tabStateKey(tabId, message.key)]: message.value })
        .then(() => sendResponse({ ok: true }));
      return true;
    }

    default:
      return false;
  }
});

// Forget a tab's dashboard state when the tab closes.
chrome.tabs.onRemoved.addListener(async (tabId) => {
  const prefix = tabStateKey(tabId, "");
  const keys = Object.keys(await chrome.storage.session.get(null)).filter((key) =>
    key.startsWith(prefix),
  );
  if (keys.length) await chrome.storage.session.remove(keys);
});
