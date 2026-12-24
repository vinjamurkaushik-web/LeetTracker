// Weaknesses: the user's own weak topics with priorities (saved in PostgreSQL), 10
// recommendations for them with the Hard progression, and neutral topic-wise progress.
import { useMemo, useState } from "react";
import {
  addDraft,
  draftFromSaved,
  draftPayload,
  isDraftDirty,
  removeDraft,
  setDraftPriority,
  sortDraft,
  topicsFromLegacySlugs,
  type DraftPreference,
} from "../components/Recommendations/logic";
import { Card } from "../components/ui/Card";
import { SearchInput, Segmented } from "../components/ui/Controls";
import { Icon } from "../components/ui/Icon";
import { Async, EmptyState } from "../components/ui/States";
import { WeakTopicsCard } from "../components/Weaknesses/WeakTopicsCard";
import { WeaknessRecommendationsCard } from "../components/Weaknesses/WeaknessRecommendationsCard";
import { useEnv } from "../env";
import { useAction } from "../hooks/useAction";
import { setApiCache, useApi } from "../hooks/useApi";
import { useStoredState } from "../hooks/useStoredState";
import type { TopicPreference, TopicPreferenceInput, TopicProgress } from "../types/api";
import { formatNumber } from "../utils/format";

type View = "practised" | "all";

const VIEWS = [
  { value: "practised", label: "Practised" },
  { value: "all", label: "All topics" },
] as const;

const isStringArray = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((item) => typeof item === "string");

export function WeaknessesPage() {
  const { localStore } = useEnv();
  const topicList = useApi("topic-list", (api) => api.topics());
  const topicProgress = useApi("topics", (api) => api.topicProgress());
  const preferences = useApi("preferences", (api) => api.preferences());
  const save = useAction((api, payload: TopicPreferenceInput[]) => api.savePreferences(payload));
  // Phase 4 kept weak topics in this browser; they are offered once as an import.
  const [legacySlugs, setLegacySlugs] = useStoredState<string[]>(localStore, "weak-topics", [], isStringArray);

  // What the server has (updated right after a save), and the user's unsaved edits.
  const [savedOverride, setSavedOverride] = useState<TopicPreference[] | null>(null);
  const [edited, setEdited] = useState<DraftPreference[] | null>(null);
  const saved = savedOverride ?? preferences.data;
  const draft = edited ?? (saved ? draftFromSaved(saved) : []);
  const dirty = saved ? isDraftDirty(draft, saved) : false;

  const [view, setView] = useState<View>("practised");
  const [search, setSearch] = useState("");

  const legacyTopics = useMemo(
    () =>
      topicsFromLegacySlugs(legacySlugs, topicList.data ?? []).filter(
        (topic) => !draft.some((item) => item.topic.id === topic.id),
      ),
    [legacySlugs, topicList.data, draft],
  );
  const topicBySlug = useMemo(
    () => new Map((topicList.data ?? []).map((topic) => [topic.slug, topic])),
    [topicList.data],
  );
  const draftSlugs = new Set(draft.map((item) => item.topic.slug));

  const onSave = async () => {
    const result = await save.run(draftPayload(draft));
    if (!result) return;
    setApiCache("preferences", result);
    setSavedOverride(result);
    setEdited(null);
    if (legacySlugs.length > 0) setLegacySlugs([]); // the browser copy is no longer needed
  };

  const toggleFromTable = (slug: string) => {
    const topic = topicBySlug.get(slug);
    if (!topic) return;
    setEdited(draftSlugs.has(slug) ? removeDraft(draft, topic.id) : sortDraft(addDraft(draft, topic)));
  };

  return (
    <div className="lt-page">
      {preferences.data === undefined && savedOverride === null ? (
        <Card title="My weak topics">
          <Async state={preferences} loadingRows={3}>
            {() => null}
          </Async>
        </Card>
      ) : (
        <WeakTopicsCard
          topics={topicList.data}
          draft={draft}
          dirty={dirty}
          saving={save.pending}
          saveError={save.error}
          legacyTopics={legacyTopics}
          onAdd={(topic) => setEdited(sortDraft(addDraft(draft, topic)))}
          onPriority={(id, priority) => setEdited(sortDraft(setDraftPriority(draft, id, priority)))}
          onRemove={(id) => setEdited(removeDraft(draft, id))}
          onSave={onSave}
          onDiscard={() => setEdited(null)}
          onImportLegacy={() =>
            setEdited(sortDraft(legacyTopics.reduce((list, topic) => addDraft(list, topic), draft)))
          }
          onDismissLegacy={() => setLegacySlugs([])}
        />
      )}

      <WeaknessRecommendationsCard savedCount={saved?.length ?? 0} dirty={dirty} />

      <Card
        title="Topic progress"
        subtitle="Solved and attempted questions per topic. A question counts in each of its topics. Use the target button to add a topic to your weak topics."
        action={<Segmented label="Topics shown" options={VIEWS} value={view} onChange={setView} />}
      >
        <div className="lt-toolbar">
          <SearchInput label="Filter topics" value={search} onChange={setSearch} placeholder="Filter topics" debounceMs={120} />
          <span className="lt-legend-inline">
            <span className="lt-legend__swatch lt-tone--accent" /> Solved
            <span className="lt-legend__swatch lt-tone--warning" /> Attempted, not solved
          </span>
        </div>
        <Async state={topicProgress} loadingRows={6}>
          {(rows) => (
            <TopicTable rows={rows} view={view} search={search} selected={draftSlugs} onToggle={toggleFromTable} />
          )}
        </Async>
      </Card>
    </div>
  );
}

interface TopicTableProps {
  rows: TopicProgress[];
  view: View;
  search: string;
  selected: ReadonlySet<string>;
  onToggle: (slug: string) => void;
}

function TopicTable({ rows, view, search, selected, onToggle }: TopicTableProps) {
  const needle = search.trim().toLowerCase();
  const shown = rows
    .filter((row) => (view === "all" || row.attempted > 0) && row.name.toLowerCase().includes(needle))
    .sort((a, b) => b.attempted - a.attempted || b.total_questions - a.total_questions || a.name.localeCompare(b.name));
  const maxAttempted = Math.max(1, ...shown.map((row) => row.attempted));

  if (shown.length === 0) {
    return (
      <EmptyState
        title={needle ? "No topic matches this filter" : "No practised topics yet"}
        hint={view === "practised" && !needle ? "Choose “All topics” to see the full list." : undefined}
      />
    );
  }

  return (
    <ul className="lt-topics">
      {shown.map((row) => {
        const isWeak = selected.has(row.slug);
        return (
          <li key={row.slug} className="lt-topics__row">
            <button
              type="button"
              className={`lt-icon-button lt-weak-toggle ${isWeak ? "is-on" : ""}`}
              aria-pressed={isWeak}
              aria-label={isWeak ? `Remove ${row.name} from weak topics` : `Add ${row.name} to weak topics`}
              title={isWeak ? "In your weak topics (click to remove, then Save)" : "Add to weak topics (then Save)"}
              onClick={() => onToggle(row.slug)}
            >
              <Icon name="target" />
            </button>
            <span className="lt-topics__name">{row.name}</span>
            <span className="lt-bars__track" title={`${row.solved} solved, ${row.attempted_unsolved} attempted but not solved`}>
              <span className="lt-bars__fill lt-tone--accent" style={{ width: `${(100 * row.solved) / maxAttempted}%` }} />
              <span className="lt-bars__fill lt-tone--warning" style={{ width: `${(100 * row.attempted_unsolved) / maxAttempted}%` }} />
            </span>
            <span className="lt-topics__numbers">
              <strong>{formatNumber(row.solved)}</strong> solved · {formatNumber(row.attempted)} tried ·{" "}
              <span className="lt-muted">{formatNumber(row.total_questions)} total</span>
            </span>
          </li>
        );
      })}
    </ul>
  );
}
