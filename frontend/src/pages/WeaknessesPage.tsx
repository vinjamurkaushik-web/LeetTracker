// Weaknesses: topics the user marks as weak (stored locally), a placeholder for automatic
// detection (Phase 5), and neutral topic-wise progress from the backend.
import { useMemo, useState } from "react";
import { PhaseBadge } from "../components/ui/Badges";
import { Card } from "../components/ui/Card";
import { SearchInput, Segmented } from "../components/ui/Controls";
import { Icon } from "../components/ui/Icon";
import { Async, EmptyState } from "../components/ui/States";
import { useApi } from "../hooks/useApi";
import { useWeakTopics } from "../hooks/useLocalLists";
import type { TopicProgress } from "../types/api";
import { formatNumber } from "../utils/format";

type View = "practised" | "all";

const VIEWS = [
  { value: "practised", label: "Practised" },
  { value: "all", label: "All topics" },
] as const;

export function WeaknessesPage() {
  const topics = useApi("topics", (api) => api.topicProgress());
  const weak = useWeakTopics();
  const [view, setView] = useState<View>("practised");
  const [search, setSearch] = useState("");

  const nameBySlug = useMemo(
    () => new Map((topics.data ?? []).map((topic) => [topic.slug, topic.name])),
    [topics.data],
  );

  return (
    <div className="lt-page">
      <Card
        title="Topics I consider weak"
        subtitle="Your own choice, saved in this browser. Phase 5 will prioritise these in recommendations."
        action={
          weak.slugs.length > 0 && (
            <button type="button" className="lt-link-button" onClick={weak.clear}>
              Clear all
            </button>
          )
        }
      >
        {weak.slugs.length === 0 ? (
          <EmptyState
            title="No topics selected"
            hint={
              <>
                Use the <Icon name="target" size={12} /> button next to a topic below to mark it.
              </>
            }
          />
        ) : (
          <ul className="lt-selected-topics">
            {weak.slugs.map((slug) => (
              <li key={slug} className="lt-chip lt-chip--removable is-highlighted">
                {nameBySlug.get(slug) ?? slug}
                <button type="button" aria-label={`Remove ${nameBySlug.get(slug) ?? slug}`} onClick={() => weak.toggle(slug)}>
                  <Icon name="close" size={11} />
                </button>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title="Detected weaknesses" action={<PhaseBadge phase={5} />} className="lt-card--placeholder">
        <p className="lt-muted">
          Phase 5 will detect weak topics from your submission history. Until then nothing is
          inferred automatically. A low solved count alone is not treated as a weakness, because
          it may only mean you have not practised a topic yet.
        </p>
      </Card>

      <Card
        title="Topic progress"
        subtitle="Solved and attempted questions per topic. A question counts in each of its topics."
        action={<Segmented label="Topics shown" options={VIEWS} value={view} onChange={setView} />}
      >
        <div className="lt-toolbar">
          <SearchInput label="Filter topics" value={search} onChange={setSearch} placeholder="Filter topics" debounceMs={120} />
          <span className="lt-legend-inline">
            <span className="lt-legend__swatch lt-tone--accent" /> Solved
            <span className="lt-legend__swatch lt-tone--warning" /> Attempted, not solved
          </span>
        </div>
        <Async state={topics} loadingRows={6}>
          {(rows) => (
            <TopicTable
              rows={rows}
              view={view}
              search={search}
              selected={weak.selected}
              onToggle={weak.toggle}
            />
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
              aria-label={isWeak ? `Unmark ${row.name} as weak` : `Mark ${row.name} as weak`}
              title={isWeak ? "Marked as weak (click to unmark)" : "Mark as weak"}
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
