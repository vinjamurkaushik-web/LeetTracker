// Display formatting helpers.

const numberFormat = new Intl.NumberFormat("en-US");

export const formatNumber = (value: number): string => numberFormat.format(value);

export function formatPercent(part: number, whole: number, digits = 1): string {
  if (whole <= 0) return "0%";
  return `${((100 * part) / whole).toFixed(digits).replace(/\.0+$/, "")}%`;
}

const dateFormat = new Intl.DateTimeFormat("en-US", { day: "numeric", month: "short", year: "numeric" });
const relativeFormat = new Intl.RelativeTimeFormat("en-US", { numeric: "auto" });

export const formatDate = (iso: string): string => dateFormat.format(new Date(iso));

/** "today", "3 days ago", "2 months ago"... */
export function formatRelative(iso: string, now = Date.now()): string {
  const days = Math.round((new Date(iso).getTime() - now) / 86_400_000);
  if (Math.abs(days) < 1) return "today";
  if (Math.abs(days) < 30) return relativeFormat.format(days, "day");
  if (Math.abs(days) < 365) return relativeFormat.format(Math.round(days / 30), "month");
  return relativeFormat.format(Math.round(days / 365), "year");
}

/** "just now", "5 min ago", "3 h ago", then a date. For recent events such as a sync. */
export function formatTimeAgo(iso: string, now = Date.now()): string {
  const minutes = Math.floor((now - new Date(iso).getTime()) / 60_000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  if (minutes < 24 * 60) return `${Math.floor(minutes / 60)} h ago`;
  return formatDate(iso);
}

export const leetcodeProblemUrl = (slug: string): string =>
  `https://leetcode.com/problems/${encodeURIComponent(slug)}/`;
