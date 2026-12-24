// All Problems: browse the catalogue with search, filters and pagination.
// Filters are kept per tab, so they survive opening a problem and coming back.
import { useCallback, useMemo } from "react";
import { Card } from "../components/ui/Card";
import { Pagination, SearchInput, Segmented, SelectField } from "../components/ui/Controls";
import { ProblemRow, solveState } from "../components/ui/ProblemRow";
import { Async, EmptyState } from "../components/ui/States";
import { useEnv } from "../env";
import { useApi } from "../hooks/useApi";
import { useSavedQuestions } from "../hooks/useLocalLists";
import { useStoredState } from "../hooks/useStoredState";
import type { AttemptStatus, Difficulty } from "../types/api";
import { formatNumber } from "../utils/format";

interface Filters {
  search: string;
  difficulty: "all" | Difficulty;
  status: "all" | AttemptStatus;
  topic: string; // topic slug, "" = any
  page: number;
}

const DEFAULT_FILTERS: Filters = { search: "", difficulty: "all", status: "all", topic: "", page: 1 };

const isFilters = (value: unknown): value is Filters => {
  const f = value as Filters | null;
  return (
    typeof f === "object" &&
    f !== null &&
    typeof f.search === "string" &&
    ["all", "Easy", "Medium", "Hard"].includes(f.difficulty) &&
    ["all", "solved", "attempted_unsolved", "unattempted"].includes(f.status) &&
    typeof f.topic === "string" &&
    Number.isInteger(f.page) &&
    f.page >= 1
  );
};

const DIFFICULTIES = [
  { value: "all", label: "All" },
  { value: "Easy", label: "Easy" },
  { value: "Medium", label: "Medium" },
  { value: "Hard", label: "Hard" },
] as const;

const STATUSES = [
  { value: "all", label: "Any status" },
  { value: "solved", label: "Solved" },
  { value: "attempted_unsolved", label: "Attempted, not solved" },
  { value: "unattempted", label: "Not attempted" },
] as const;

const PAGE_SIZE = 20;

export function ProblemsPage() {
  const { tabStore } = useEnv();
  const [filters, setFilters] = useStoredState<Filters>(tabStore, "problems-filters", DEFAULT_FILTERS, isFilters);
  const topics = useApi("topics", (api) => api.topicProgress());
  const saved = useSavedQuestions();
  const preferences = useApi("preferences", (api) => api.preferences());
  // Weak topics (saved in the database) are highlighted in the topic chips.
  const weakSlugs = useMemo(
    () => new Set((preferences.data ?? []).map((pref) => pref.topic.slug)),
    [preferences.data],
  );

  // Any filter change returns to page 1.
  const update = useCallback(
    (patch: Partial<Omit<Filters, "page">>) => setFilters((current) => ({ ...current, ...patch, page: 1 })),
    [setFilters],
  );
  const setSearch = useCallback((search: string) => update({ search }), [update]);

  const topicOptions = useMemo(
    () => [
      { value: "", label: "Any topic" },
      ...[...(topics.data ?? [])]
        .sort((a, b) => a.name.localeCompare(b.name))
        .map((topic) => ({ value: topic.slug, label: `${topic.name} (${formatNumber(topic.total_questions)})` })),
    ],
    [topics.data],
  );

  const query = {
    search: filters.search.trim() || undefined,
    difficulty: filters.difficulty === "all" ? undefined : filters.difficulty,
    attempt_status: filters.status === "all" ? undefined : filters.status,
    topic: filters.topic || undefined,
    page: filters.page,
    limit: PAGE_SIZE,
  };
  const questions = useApi(`questions:${JSON.stringify(query)}`, (api) => api.questions(query), {
    keepPrevious: true,
  });
  const filtered =
    filters.search.trim() !== "" || filters.difficulty !== "all" || filters.status !== "all" || filters.topic !== "";

  return (
    <div className="lt-page">
      <Card
        title="All problems"
        subtitle={
          questions.data
            ? `${formatNumber(questions.data.total)} ${filtered ? "matching" : "in the catalogue"}`
            : "LeetCode catalogue"
        }
        action={
          filtered && (
            <button type="button" className="lt-link-button" onClick={() => setFilters(DEFAULT_FILTERS)}>
              Reset filters
            </button>
          )
        }
      >
        <div className="lt-filters">
          <SearchInput label="Search problems by title" value={filters.search} onChange={setSearch} placeholder="Search by title" />
          <Segmented label="Difficulty" options={DIFFICULTIES} value={filters.difficulty} onChange={(difficulty) => update({ difficulty })} />
          <SelectField label="Status" options={STATUSES} value={filters.status} onChange={(status) => update({ status })} />
          <SelectField label="Topic" options={topicOptions} value={filters.topic} onChange={(topic) => update({ topic })} />
        </div>

        <Async state={questions} loadingRows={8}>
          {(data) =>
            data.items.length === 0 ? (
              <EmptyState
                title={data.total > 0 ? "This page is empty" : "No problems match these filters"}
                hint={data.total > 0 ? "Go back to the first page." : "Try removing a filter or changing the search."}
              />
            ) : (
              <>
                <ul className={`lt-list ${questions.loading ? "is-loading" : ""}`}>
                  {data.items.map((question) => (
                    <ProblemRow
                      key={question.id}
                      question={question}
                      state={solveState(question)}
                      saved={saved.ids.has(question.id)}
                      onToggleSave={() => saved.toggle(question.id)}
                      highlightedTopics={weakSlugs}
                    />
                  ))}
                </ul>
                <Pagination
                  page={data.page}
                  totalPages={data.total_pages}
                  total={data.total}
                  limit={data.limit}
                  onChange={(page) => setFilters((current) => ({ ...current, page }))}
                />
              </>
            )
          }
        </Async>
      </Card>
    </div>
  );
}
