/**
 * Popup UI logic.
 *
 * The popup only displays state and forwards user actions to the background
 * service worker via chrome.runtime messages. It never calls the backend or
 * LeetCode itself, so all network logic stays in one place (background + services).
 */

const statusEl = document.getElementById("status");

document.getElementById("check-backend").addEventListener("click", async () => {
  statusEl.textContent = "Checking...";
  const response = await chrome.runtime.sendMessage({ type: "CHECK_BACKEND" });
  statusEl.textContent = response.ok
    ? "Backend is reachable."
    : `Backend not reachable: ${response.error}`;
});
