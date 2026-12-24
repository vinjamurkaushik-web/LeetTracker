import { describe, expect, it } from "vitest";
import type { TopicListItem, TopicPreference, WeaknessProgress } from "../../types/api";
import {
  addDraft,
  addTopic,
  batchProgress,
  draftFromSaved,
  draftPayload,
  filterTopics,
  hardStatus,
  isDraftDirty,
  removeDraft,
  removeTopic,
  sameTopics,
  setDraftPriority,
  topicsFromLegacySlugs,
} from "./logic";

const topic = (id: number, name: string, question_count = 10): TopicListItem => ({
  id,
  name,
  slug: name.toLowerCase().replace(/ /g, "-"),
  question_count,
});

const TOPICS = [
  topic(1, "Dynamic Programming", 687),
  topic(2, "Graph Theory", 190),
  topic(3, "Bipartite Graph", 10),
  topic(4, "Array", 2280),
  topic(5, "Tree", 272),
];

const saved = (id: number, name: string, priority: TopicPreference["priority"]): TopicPreference => ({
  topic: topic(id, name),
  priority,
  created_at: "2026-12-22T00:00:00Z",
  updated_at: "2026-12-22T00:00:00Z",
});

describe("topic search", () => {
  it("matches case-insensitively, names starting with the query first", () => {
    expect(filterTopics(TOPICS, "GRAPH").map((t) => t.name)).toEqual(["Graph Theory", "Bipartite Graph"]);
  });

  it("leaves out chosen topics and returns nothing for an empty query", () => {
    expect(filterTopics(TOPICS, "graph", new Set([2])).map((t) => t.id)).toEqual([3]);
    expect(filterTopics(TOPICS, "   ")).toEqual([]);
    expect(filterTopics(TOPICS, "zzz")).toEqual([]);
  });

  it("limits the number of results", () => {
    expect(filterTopics(TOPICS, "a", new Set(), 2)).toHaveLength(2);
  });
});

describe("home topic selection", () => {
  it("allows at most two topics and no duplicates", () => {
    let selected = addTopic([], TOPICS[0]);
    selected = addTopic(selected, TOPICS[0]);
    expect(selected.map((t) => t.id)).toEqual([1]);
    selected = addTopic(addTopic(selected, TOPICS[1]), TOPICS[2]);
    expect(selected.map((t) => t.id)).toEqual([1, 2]);
    expect(removeTopic(selected, 1).map((t) => t.id)).toEqual([2]);
  });

  it("compares selections in order", () => {
    expect(sameTopics([TOPICS[0], TOPICS[1]], [TOPICS[0], TOPICS[1]])).toBe(true);
    expect(sameTopics([TOPICS[1], TOPICS[0]], [TOPICS[0], TOPICS[1]])).toBe(false);
    expect(sameTopics([], [TOPICS[0]])).toBe(false);
  });
});

describe("weak-topic draft", () => {
  const savedList = [saved(5, "Tree", "medium"), saved(1, "Dynamic Programming", "high")];

  it("loads saved preferences sorted by priority", () => {
    expect(draftFromSaved(savedList).map((d) => d.topic.name)).toEqual(["Dynamic Programming", "Tree"]);
  });

  it("tracks additions, priority changes and removals as unsaved changes", () => {
    const draft = draftFromSaved(savedList);
    expect(isDraftDirty(draft, savedList)).toBe(false);

    const added = addDraft(draft, TOPICS[1]);
    expect(added.at(-1)).toMatchObject({ topic: { id: 2 }, priority: "medium" });
    expect(addDraft(added, TOPICS[1])).toHaveLength(3);
    expect(isDraftDirty(added, savedList)).toBe(true);

    const changed = setDraftPriority(draft, 5, "low");
    expect(changed.find((d) => d.topic.id === 5)?.priority).toBe("low");
    expect(isDraftDirty(changed, savedList)).toBe(true);
    expect(isDraftDirty(setDraftPriority(changed, 5, "medium"), savedList)).toBe(false);

    expect(isDraftDirty(removeDraft(draft, 1), savedList)).toBe(true);
  });

  it("builds the save request", () => {
    expect(draftPayload(draftFromSaved(savedList))).toEqual([
      { topic_id: 1, priority: "high" },
      { topic_id: 5, priority: "medium" },
    ]);
  });

  it("maps Phase 4 browser-saved slugs to topics, skipping unknown ones", () => {
    expect(topicsFromLegacySlugs(["tree", "gone", "array"], TOPICS).map((t) => t.id)).toEqual([5, 4]);
  });
});

describe("batch display", () => {
  it("formats progress, including empty batches", () => {
    expect(batchProgress({ solved_count: 6, returned_count: 10 })).toEqual({
      solved: 6,
      total: 10,
      percent: 60,
      label: "6/10 solved",
    });
    expect(batchProgress({ solved_count: 0, returned_count: 0 }).percent).toBe(0);
  });

  const progress = (patch: Partial<WeaknessProgress>): WeaknessProgress => ({
    hard_eligible: false,
    required_solved: null,
    previous_batch: null,
    message: "",
    ...patch,
  });

  it("describes the difficulty progression", () => {
    expect(hardStatus(progress({}))).toEqual({
      unlocked: false,
      badge: "Easy + Medium",
      solved: null,
      required: null,
      total: null,
    });
    const previous = {
      id: 4, mode: "weakness" as const, created_at: "", requested_count: 10, returned_count: 10,
      solved_count: 6, hard_eligible: false, repeat_relaxed: false, notes: [], topics: [],
    };
    expect(hardStatus(progress({ hard_eligible: true, required_solved: 6, previous_batch: previous }))).toEqual({
      unlocked: true,
      badge: "Hard unlocked",
      solved: 6,
      required: 6,
      total: 10,
    });
  });
});
