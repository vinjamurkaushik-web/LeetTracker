/**
 * LeetCode data collection (extension side): where it lives.
 *
 * Phase 6 implemented manual submission sync. The LeetCode requests are in
 * frontend/src/integrations/leetcode/client.ts, bundled into the dashboard content script
 * (dist/content.js). They must run in the leetcode.com page, where a same-origin request
 * uses the session you are already signed in with. This background worker cannot do that
 * without broader permissions and cookie handling, which LeetTracker deliberately avoids.
 *
 * The background worker only forwards the retrieved records to the backend
 * (POST /api/sync/leetcode, see backend-api.js). This file is intentionally empty.
 */
