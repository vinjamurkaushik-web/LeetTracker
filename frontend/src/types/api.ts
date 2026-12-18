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
