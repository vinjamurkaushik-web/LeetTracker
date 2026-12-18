// ============================================================================================
// SAMPLE DATA - NOT FROM THE BACKEND, NOT PERSONALISED.
//
// Placeholder content for the "Your next 5 questions" card until the Phase 5 recommendation
// engine exists. These are well-known LeetCode problems chosen by hand; they are not based on
// your submissions, and whether you have solved them is not checked. The UI labels every
// item as sample data. Delete this file when real recommendations are available.
// ============================================================================================
import type { Difficulty } from "../types/api";

export interface SampleRecommendation {
  /** Discriminator so sample items can never be mistaken for API data. */
  readonly source: "sample";
  readonly title: string;
  readonly slug: string;
  readonly difficulty: Difficulty;
  readonly topics: readonly string[];
  readonly reason: string;
}

export const SAMPLE_RECOMMENDATIONS: readonly SampleRecommendation[] = [
  {
    source: "sample",
    title: "Longest Substring Without Repeating Characters",
    slug: "longest-substring-without-repeating-characters",
    difficulty: "Medium",
    topics: ["Hash Table", "String", "Sliding Window"],
    reason: "Example reason: a standard sliding-window exercise.",
  },
  {
    source: "sample",
    title: "Merge Intervals",
    slug: "merge-intervals",
    difficulty: "Medium",
    topics: ["Array", "Sorting"],
    reason: "Example reason: practises sorting followed by a single linear pass.",
  },
  {
    source: "sample",
    title: "Number of Islands",
    slug: "number-of-islands",
    difficulty: "Medium",
    topics: ["Depth-First Search", "Breadth-First Search", "Matrix"],
    reason: "Example reason: introduces grid traversal with DFS or BFS.",
  },
  {
    source: "sample",
    title: "Coin Change",
    slug: "coin-change",
    difficulty: "Medium",
    topics: ["Array", "Dynamic Programming"],
    reason: "Example reason: a classic bottom-up dynamic programming problem.",
  },
  {
    source: "sample",
    title: "Trapping Rain Water",
    slug: "trapping-rain-water",
    difficulty: "Hard",
    topics: ["Two Pointers", "Stack", "Dynamic Programming"],
    reason: "Example reason: one problem, three different techniques.",
  },
];
