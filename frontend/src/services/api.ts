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
  RecommendationBatch,
  RecommendationBatchSummary,
  RecommendationHistoryFilters,
  RecommendationMode,
  SortOrder,
  SubmissionFilters,
  SubmissionListItem,
  SyncRequest,
  SyncResult,
  SyncStatus,
  TopicListItem,
  TopicPreference,
  TopicPreferenceInput,
  TopicProgress,
  WeaknessProgress,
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
  const send = <T>(method: "POST" | "PUT" | "DELETE", path: string, body?: unknown) =>
    transport(path, { method, body }) as Promise<T>;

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

    topics: (search?: string) => get<TopicListItem[]>(`/topics${buildQuery({ search })}`),

    preferences: () => get<TopicPreference[]>("/preferences/topics"),
    savePreferences: (topics: TopicPreferenceInput[]) =>
      send<TopicPreference[]>("PUT", "/preferences/topics", { topics }),
    deletePreference: (topicId: number) => send<null>("DELETE", `/preferences/topics/${topicId}`),

    recommendForTopics: (topicIds: number[]) =>
      send<RecommendationBatch>("POST", "/recommendations/topic", { topic_ids: topicIds }),
    recommendTop: () => send<RecommendationBatch>("POST", "/recommendations/top"),
    recommendForWeaknesses: () => send<RecommendationBatch>("POST", "/recommendations/weakness"),
    weaknessProgress: () => get<WeaknessProgress>("/recommendations/weakness/progress"),
    latestRecommendation: (mode: RecommendationMode) =>
      get<RecommendationBatch | null>(`/recommendations/latest${buildQuery({ mode })}`),
    recommendationHistory: (filters: RecommendationHistoryFilters = {}) =>
      get<Page<RecommendationBatchSummary>>(`/recommendations/history${buildQuery(filters)}`),
    recommendationBatch: (id: number) => get<RecommendationBatch>(`/recommendations/${id}`),

    syncStatus: () => get<SyncStatus>("/sync/status"),
    syncLeetCode: (request: SyncRequest) => send<SyncResult>("POST", "/sync/leetcode", request),
  };
}

export type Api = ReturnType<typeof createApi>;
