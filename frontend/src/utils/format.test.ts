import { describe, expect, it } from "vitest";
import { formatNumber, formatPercent, formatRelative, formatTimeAgo, leetcodeProblemUrl } from "./format";

describe("format", () => {
  it("formats numbers and percentages", () => {
    expect(formatNumber(4143)).toBe("4,143");
    expect(formatPercent(72, 169)).toBe("42.6%");
    expect(formatPercent(61, 68, 0)).toBe("90%");
    expect(formatPercent(1, 1)).toBe("100%");
    expect(formatPercent(5, 0)).toBe("0%");
  });

  it("formats relative dates", () => {
    const now = Date.parse("2026-12-17T12:00:00Z");
    expect(formatRelative("2026-12-17T08:00:00Z", now)).toBe("today");
    expect(formatRelative("2026-12-14T12:00:00Z", now)).toBe("3 days ago");
    expect(formatRelative("2026-08-17T12:00:00Z", now)).toBe("4 months ago");
    expect(formatRelative("2025-03-14T12:00:00Z", now)).toBe("2 years ago");
  });

  it("builds LeetCode problem URLs", () => {
    expect(leetcodeProblemUrl("two-sum")).toBe("https://leetcode.com/problems/two-sum/");
  });

  it("formats recent times for the last sync", () => {
    const now = Date.parse("2026-12-24T12:00:00Z");
    expect(formatTimeAgo("2026-12-24T11:59:40Z", now)).toBe("just now");
    expect(formatTimeAgo("2026-12-24T11:55:00Z", now)).toBe("5 min ago");
    expect(formatTimeAgo("2026-12-24T09:00:00Z", now)).toBe("3 h ago");
    expect(formatTimeAgo("2026-12-20T09:00:00Z", now)).not.toMatch(/ago/);
  });
});
