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

export const leetcodeProblemUrl = (slug: string): string =>
  `https://leetcode.com/problems/${encodeURIComponent(slug)}/`;
