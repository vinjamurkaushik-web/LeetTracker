// Mounts the dashboard into an isolated Shadow DOM attached to the page.
//
// Isolation rules:
// - The host element hangs off <html>, outside LeetCode's React tree, so LeetCode's own
//   rendering never touches it and we never modify LeetCode's elements.
// - Styles are attached to the shadow root as a constructed stylesheet: LeetCode's CSS
//   cannot reach in, ours cannot leak out, and the page's Content Security Policy does not
//   block it (unlike an injected <style> element).
// - `all: initial` on the host stops inherited page styles (font, colour, line-height).
// - Key events from inside the dashboard stop at the host, so typing in our inputs cannot
//   trigger LeetCode's keyboard shortcuts.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "../App";
import { EnvContext, type AppEnv } from "../env";
import { stylesheet } from "../styles";

export const HOST_TAG = "leettracker-root";

const HOST_STYLE = [
  "all: initial",
  "position: fixed",
  "top: 0",
  "left: 0",
  "width: 0",
  "height: 0",
  "z-index: 2147483000",
].map((rule) => `${rule} !important;`).join(" ");

export function mountLeetTracker(env: AppEnv): void {
  if (document.querySelector(HOST_TAG)) return; // already injected

  const host = document.createElement(HOST_TAG);
  host.setAttribute("style", HOST_STYLE);
  for (const type of ["keydown", "keyup", "keypress"]) {
    host.addEventListener(type, (event) => event.stopPropagation());
  }

  const shadow = host.attachShadow({ mode: "open" });
  const sheet = new CSSStyleSheet();
  sheet.replaceSync(stylesheet);
  shadow.adoptedStyleSheets = [sheet];

  const container = document.createElement("div");
  container.className = "lt-root";
  shadow.append(container);
  document.documentElement.append(host);

  createRoot(container).render(
    <StrictMode>
      <EnvContext.Provider value={env}>
        <App />
      </EnvContext.Provider>
    </StrictMode>,
  );
}
