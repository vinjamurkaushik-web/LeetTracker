// Typed client for the LeetTracker backend. Every backend call made by the dashboard goes
// through here; components never build URLs themselves.
import type {
  DifficultyProgress,
  HealthResponse,
  Page,
  ProgressFilters,
  ProgressItem,
  ProgressSummary,
  QuestionDetail,
  QuestionFilters,
  QuestionListItem,
  SortOrder,
  SubmissionFilters,
  SubmissionListItem,
  TopicProgress,
} from "../types/api";
import type { Transport } from "./transport";

type QueryValue = string | number | boolean | undefined | null;

/** "?a=1&b=x" from the defined, non-empty values; "" when there are none. */
export function buildQuery(params: object): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params) as [string, QueryValue][]) {
    if (value === undefined || value === null || value === "") continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export function createApi(transport: Transport) {
  const get = <T>(path: string) => transport(path) as Promise<T>;

  return {
    databaseHealth: () => get<HealthResponse>("/health/db"),

    summary: () => get<ProgressSummary>("/progress/summary"),
    difficultyProgress: () => get<DifficultyProgress[]>("/progress/difficulty"),
    topicProgress: () => get<TopicProgress[]>("/progress/topics"),
    progress: (filters: ProgressFilters = {}) =>
      get<Page<ProgressItem>>(`/progress${buildQuery(filters)}`),

    questions: (filters: QuestionFilters = {}) =>
      get<Page<QuestionListItem>>(`/questions${buildQuery(filters)}`),
    question: (id: number) => get<QuestionDetail>(`/questions/${id}`),
    questionSubmissions: (id: number, params: { page?: number; limit?: number; order?: SortOrder } = {}) =>
      get<Page<SubmissionListItem>>(`/questions/${id}/submissions${buildQuery(params)}`),

    submissions: (filters: SubmissionFilters = {}) =>
      get<Page<SubmissionListItem>>(`/submissions${buildQuery(filters)}`),
  };
}

export type Api = ReturnType<typeof createApi>;
