// Vite configuration.
//
// - `npm run build` bundles the dashboard into ONE classic script,
//   ../extension/dist/content.js, which the extension injects into leetcode.com.
//   (Content scripts cannot be ES modules, so the output is a self-contained IIFE.)
// - `npm run dev` serves index.html: a local preview page that mounts the same dashboard
//   and calls the backend directly, for fast UI work without reloading the extension.
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ command }) => ({
  plugins: [react()],
  // Read the shared project-root .env. Only VITE_* variables reach browser code.
  envDir: "..",
  server: {
    port: 5173,
    // The preview page loads the mascot from the extension's assets folder.
    fs: { allow: [".", "../extension/assets"] },
  },
  // Library builds leave `process.env.NODE_ENV` in place; React needs it replaced.
  define:
    command === "build" ? { "process.env.NODE_ENV": JSON.stringify("production") } : {},
  build: {
    outDir: "../extension/dist",
    emptyOutDir: true,
    copyPublicDir: false,
    lib: {
      entry: fileURLToPath(new URL("./src/content/main.tsx", import.meta.url)),
      formats: ["iife"],
      name: "LeetTrackerContent",
      fileName: () => "content.js",
    },
  },
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
  },
}));
