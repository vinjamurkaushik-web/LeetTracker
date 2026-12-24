// Small inline SVG icon set (stroke icons, 16 px, currentColor). No icon library needed.
const PATHS = {
  home: "M2.5 7.5 8 3l5.5 4.5V13a.5.5 0 0 1-.5.5H10V10H6v3.5H3a.5.5 0 0 1-.5-.5z",
  target: "M8 14.5a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13ZM8 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm0-2.5a.5.5 0 1 0 0-1 .5.5 0 0 0 0 1Z",
  chart: "M2.5 13.5h11M4.5 11V8m3.5 3V4.5m3.5 6.5V7",
  repeat: "M3 6.5A5 5 0 0 1 12.2 4M13 2v2.5h-2.5M13 9.5A5 5 0 0 1 3.8 12M3 14v-2.5h2.5",
  list: "M5.5 4h8m-8 4h8m-8 4h8M2.5 4h.01M2.5 8h.01M2.5 12h.01",
  close: "M4 4l8 8M12 4l-8 8",
  external: "M9 2.5h4.5V7M13.5 2.5 7.5 8.5M11.5 9.5v3a1 1 0 0 1-1 1h-7a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1h3",
  refresh: "M13.5 8A5.5 5.5 0 1 1 11.9 4M13.5 2v3h-3",
  search: "M7 12a5 5 0 1 0 0-10 5 5 0 0 0 0 10Zm3.6-1.4L14 14",
  bookmark: "M4 2.5h8v11L8 10.5l-4 3z",
  check: "M3 8.5 6.5 12 13 4.5",
  chevronLeft: "M10 3.5 5.5 8l4.5 4.5",
  chevronRight: "M6 3.5 10.5 8 6 12.5",
  sparkle: "M8 2v3m0 6v3M2 8h3m6 0h3M4.2 4.2l1.6 1.6m4.4 4.4 1.6 1.6m0-7.6-1.6 1.6m-4.4 4.4-1.6 1.6",
  plus: "M8 3v10M3 8h10",
  sync: "M8 2.5v7m0 0L5 6.5m3 3 3-3M3 11v1.5a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1V11",
  alert: "M8 5.5V9m0 2.5h.01M7.1 2.6 1.9 11.8a1 1 0 0 0 .9 1.5h10.4a1 1 0 0 0 .9-1.5L8.9 2.6a1 1 0 0 0-1.8 0Z",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 16 }: { name: IconName; size?: number }) {
  return (
    <svg
      className="lt-icon"
      width={size}
      height={size}
      viewBox="0 0 16 16"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <path d={PATHS[name]} />
    </svg>
  );
}
