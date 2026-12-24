// TypeScript types mirroring the backend's Pydantic response schemas
// (backend/app/schemas/). Keep them in sync when the API changes.

export type Difficulty = "Easy" | "Medium" | "Hard";
export type AttemptStatus = "solved" | "attempted_unsolved" | "unattempted";
export type SortOrder = "asc" | "desc";

export interface HealthResponse {
  status: string;
}

export interface Page<T> {
  items: T[];
  page: number;
  limit: number;
  total: number;
  total_pages: number;
}

export interface TopicTag {
  name: string;
  slug: string;
}

export interface QuestionSummary {
  id: number;
  frontend_id: string;
  title: string;
  title_slug: string;
  /** Normally a Difficulty; typed as string because the catalogue does not enforce it. */
  difficulty: string;
  url: string;
  is_paid_only: boolean;
  topics: TopicTag[];
}

export interface QuestionListItem extends QuestionSummary {
  is_solved: boolean;
  is_attempted: boolean;
}

export interface QuestionProgress {
  is_solved: boolean;
  attempts_count: number;
  accepted_count: number;
  first_submission_at: string | null;
  last_submission_at: string | null;
  first_accepted_at: string | null;
  last_accepted_at: string | null;
}

export interface QuestionDetail extends QuestionListItem {
  progress: QuestionProgress | null;
}

export interface SubmissionListItem {
  id: number;
  leetcode_submission_id: number;
  question_id: number | null;
  question_title: string;
  question_title_slug: string;
  status: number;
  status_display: string;
  lang: string;
  lang_name: string;
  submitted_at: string;
  runtime: string | null;
  memory: string | null;
  url: string;
}

export interface ProgressItem extends QuestionProgress {
  question: QuestionSummary;
}

export interface ProgressSummary {
  total_questions: number;
  attempted_questions: number;
  solved_questions: number;
  attempted_unsolved_questions: number;
  unattempted_questions: number;
  total_submissions: number;
  accepted_submissions: number;
  unmapped_submissions: number;
  solved_easy: number;
  solved_medium: number;
  solved_hard: number;
}

export interface ProgressBreakdown {
  total_questions: number;
  attempted: number;
  solved: number;
  attempted_unsolved: number;
  unattempted: number;
  solved_percentage: number;
}

export interface DifficultyProgress extends ProgressBreakdown {
  difficulty: Difficulty;
}

export interface TopicProgress extends ProgressBreakdown {
  name: string;
  slug: string;
}

// ---- Topics, weak-topic preferences and recommendations (Phase 5) ----

export type Priority = "high" | "medium" | "low";
export type RecommendationMode = "topic" | "top" | "weakness";

export interface TopicRef {
  id: number;
  name: string;
  slug: string;
}

export interface TopicListItem extends TopicRef {
  question_count: number;
}

export interface TopicPreference {
  topic: TopicRef;
  priority: Priority;
  created_at: string;
  updated_at: string;
}

export interface TopicPreferenceInput {
  topic_id: number;
  priority: Priority;
}

export interface RecommendedQuestion {
  position: number;
  reason: string | null;
  topic: TopicRef | null;
  /** Current solved/attempted status, not the status when it was recommended. */
  question: QuestionListItem;
}

export interface BatchTopic {
  topic: TopicRef;
  priority: Priority | null;
}

export interface RecommendationBatchSummary {
  id: number;
  mode: RecommendationMode;
  created_at: string;
  requested_count: number;
  returned_count: number;
  solved_count: number;
  hard_eligible: boolean;
  repeat_relaxed: boolean;
  notes: string[];
  topics: BatchTopic[];
}

export interface RecommendationBatch extends RecommendationBatchSummary {
  items: RecommendedQuestion[];
}

export interface WeaknessProgress {
  hard_eligible: boolean;
  required_solved: number | null;
  previous_batch: RecommendationBatchSummary | null;
  message: string;
}

// ---- LeetCode sync (Phase 6) ----

export type SyncMode = "incremental" | "full";

export interface SyncStatus {
  total_submissions: number;
  solved_questions: number;
  latest_submission_at: string | null;
  latest_leetcode_submission_id: number | null;
}

export interface SyncRequest {
  mode: SyncMode;
  complete: true;
  pages_fetched: number;
  submissions: unknown[];
}

export interface NewlySolvedQuestion {
  id: number;
  frontend_id: string;
  title: string;
  title_slug: string;
  difficulty: string;
}

export interface SyncResult {
  status: "success" | "warning";
  mode: SyncMode;
  total_retrieved: number;
  new_submissions: number;
  duplicates_skipped: number;
  unmapped_submissions: number;
  unmapped_slugs: string[];
  newly_solved_questions: number;
  newly_solved: NewlySolvedQuestion[];
  total_submissions: number;
  solved_questions: number;
  message: string;
}

// ---- Query parameters ----

interface PageParams {
  page?: number;
  limit?: number;
}

export interface QuestionFilters extends PageParams {
  difficulty?: Difficulty;
  topic?: string;
  attempt_status?: AttemptStatus;
  search?: string;
  sort_by?: "frontend_id" | "title" | "difficulty";
  order?: SortOrder;
}

export interface ProgressFilters extends PageParams {
  is_solved?: boolean;
  difficulty?: Difficulty;
  topic?: string;
}

export interface SubmissionFilters extends PageParams {
  status?: string;
  language?: string;
  question_id?: number;
  question_slug?: string;
  date_from?: string;
  date_to?: string;
  order?: SortOrder;
}

export interface RecommendationHistoryFilters extends PageParams {
  mode?: RecommendationMode;
}
