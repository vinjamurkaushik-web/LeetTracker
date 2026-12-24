// Local preview entry point (`npm run dev`, http://localhost:5173).
// Mounts the same dashboard over a stand-in page and calls the backend directly
// (the backend's CORS setting allows this origin). Not part of the extension build.
import { mountLeetTracker } from "../content/mount";
import { createFetchTransport } from "../services/transport";
import { createWebStore } from "../services/storage";
import mascotSrc from "../../../extension/assets/mascot.png";

mountLeetTracker({
  transport: createFetchTransport(import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000/api"),
  localStore: createWebStore(window.localStorage),
  tabStore: createWebStore(window.sessionStorage),
  mascotSrc,
  leetcodeFetch: null, // the preview page is not on leetcode.com, so sync is unavailable
});
