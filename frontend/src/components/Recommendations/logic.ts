// Pure helpers behind the recommendation and weak-topic screens (unit-tested, no React).
import type {
  Priority,
  RecommendationBatchSummary,
  TopicListItem,
  TopicPreference,
  TopicPreferenceInput,
  TopicRef,
  WeaknessProgress,
} from "../../types/api";

export const MAX_HOME_TOPICS = 2;

export const PRIORITIES: readonly { value: Priority; label: string }[] = [
  { value: "high", label: "High" },
  { value: "medium", label: "Medium" },
  { value: "low", label: "Low" },
];

const PRIORITY_RANK: Record<Priority, number> = { high: 0, medium: 1, low: 2 };

// ---- Topic search ----------------------------------------------------------------------

/**
 * Topics whose name contains `query` (case-insensitive), names starting with it first, then
 * bigger topics. Excluded IDs (already chosen) are left out. Empty query -> no results.
 */
export function filterTopics(
  topics: readonly TopicListItem[],
  query: string,
  excludeIds: ReadonlySet<number> = new Set(),
  limit = 8,
): TopicListItem[] {
  const needle = query.trim().toLowerCase();
  if (!needle) return [];
  return topics
    .filter((topic) => !excludeIds.has(topic.id) && topic.name.toLowerCase().includes(needle))
    .sort((a, b) => {
      const aStarts = a.name.toLowerCase().startsWith(needle) ? 0 : 1;
      const bStarts = b.name.toLowerCase().startsWith(needle) ? 0 : 1;
      return aStarts - bStarts || b.question_count - a.question_count || a.name.localeCompare(b.name);
    })
    .slice(0, limit);
}

/** Adds a topic unless it is already chosen or `max` topics are chosen. */
export function addTopic(selected: readonly TopicRef[], topic: TopicRef, max = MAX_HOME_TOPICS): TopicRef[] {
  if (selected.length >= max || selected.some((item) => item.id === topic.id)) return [...selected];
  return [...selected, topic];
}

export const removeTopic = (selected: readonly TopicRef[], id: number): TopicRef[] =>
  selected.filter((topic) => topic.id !== id);

/** Same topics in the same order. */
export const sameTopics = (a: readonly TopicRef[], b: readonly TopicRef[]): boolean =>
  a.length === b.length && a.every((topic, index) => topic.id === b[index].id);

// ---- Weak-topic preferences (edited as a draft, then saved) ----------------------------

export interface DraftPreference {
  topic: TopicRef;
  priority: Priority;
}

export function sortDraft(draft: readonly DraftPreference[]): DraftPreference[] {
  return [...draft].sort(
    (a, b) => PRIORITY_RANK[a.priority] - PRIORITY_RANK[b.priority] || a.topic.name.localeCompare(b.topic.name),
  );
}

export const draftFromSaved = (saved: readonly TopicPreference[]): DraftPreference[] =>
  sortDraft(saved.map(({ topic, priority }) => ({ topic, priority })));

export function addDraft(
  draft: readonly DraftPreference[],
  topic: TopicRef,
  priority: Priority = "medium",
): DraftPreference[] {
  if (draft.some((item) => item.topic.id === topic.id)) return [...draft];
  return [...draft, { topic, priority }];
}

export const setDraftPriority = (
  draft: readonly DraftPreference[],
  topicId: number,
  priority: Priority,
): DraftPreference[] => draft.map((item) => (item.topic.id === topicId ? { ...item, priority } : item));

export const removeDraft = (draft: readonly DraftPreference[], topicId: number): DraftPreference[] =>
  draft.filter((item) => item.topic.id !== topicId);

/** True when the draft differs from what is saved (order does not matter). */
export function isDraftDirty(draft: readonly DraftPreference[], saved: readonly TopicPreference[]): boolean {
  if (draft.length !== saved.length) return true;
  const savedPriority = new Map(saved.map((item) => [item.topic.id, item.priority]));
  return draft.some((item) => savedPriority.get(item.topic.id) !== item.priority);
}

export const draftPayload = (draft: readonly DraftPreference[]): TopicPreferenceInput[] =>
  draft.map((item) => ({ topic_id: item.topic.id, priority: item.priority }));

/** Phase 4 kept weak topics in the browser as slugs; map the ones that still exist. */
export function topicsFromLegacySlugs(slugs: readonly string[], topics: readonly TopicListItem[]): TopicRef[] {
  const bySlug = new Map(topics.map((topic) => [topic.slug, topic]));
  return slugs.flatMap((slug) => {
    const topic = bySlug.get(slug);
    return topic ? [{ id: topic.id, name: topic.name, slug: topic.slug }] : [];
  });
}

// ---- Batch display ---------------------------------------------------------------------

export function batchProgress(batch: Pick<RecommendationBatchSummary, "solved_count" | "returned_count">) {
  const { solved_count: solved, returned_count: total } = batch;
  return {
    solved,
    total,
    percent: total > 0 ? Math.round((100 * solved) / total) : 0,
    label: `${solved}/${total} solved`,
  };
}

export interface HardStatus {
  unlocked: boolean;
  badge: string;
  /** Solved in the previous Weakness batch, and how many are needed (null: no batch yet). */
  solved: number | null;
  required: number | null;
  total: number | null;
}

export function hardStatus(progress: WeaknessProgress): HardStatus {
  const previous = progress.previous_batch;
  return {
    unlocked: progress.hard_eligible,
    badge: progress.hard_eligible ? "Hard unlocked" : "Easy + Medium",
    solved: previous ? previous.solved_count : null,
    required: progress.required_solved,
    total: previous ? previous.returned_count : null,
  };
}
