// Revision: attempted-but-unsolved and solved questions from the backend, plus questions the
// user saved for later (stored in this browser).
import { useState } from "react";
import { Card } from "../components/ui/Card";
import { Pagination, Segmented } from "../components/ui/Controls";
import { ProblemRow, solveState } from "../components/ui/ProblemRow";
import { Async, EmptyState } from "../components/ui/States";
import { useEnv } from "../env";
import { useApi } from "../hooks/useApi";
import { useSavedQuestions } from "../hooks/useLocalLists";
import { useStoredState } from "../hooks/useStoredState";
import { ApiError } from "../services/transport";
import type { QuestionDetail } from "../types/api";
import { formatNumber, formatRelative } from "../utils/format";

type Tab = "unsolved" | "solved" | "saved";
const isTab = (value: unknown): value is Tab => value === "unsolved" || value === "solved" || value === "saved";
const PAGE_SIZE = 20;

export function RevisionPage() {
  const { tabStore } = useEnv();
  const [tab, setTab] = useStoredState<Tab>(tabStore, "revision-tab", "unsolved", isTab);
  const summary = useApi("summary", (api) => api.summary());
  const saved = useSavedQuestions();

  const count = (value: number | undefined) => (value === undefined ? "" : ` (${formatNumber(value)})`);
  const tabs = [
    { value: "unsolved", label: `Not solved yet${count(summary.data?.attempted_unsolved_questions)}` },
    { value: "solved", label: `Solved${count(summary.data?.solved_questions)}` },
    { value: "saved", label: `Saved${count(saved.saved.length)}` },
  ] as const;

  return (
    <div className="lt-page">
      <Segmented label="Revision list" options={tabs} value={tab} onChange={setTab} />
      {tab === "saved" ? <SavedList /> : <ProgressList solved={tab === "solved"} key={tab} />}
    </div>
  );
}

function ProgressList({ solved }: { solved: boolean }) {
  const [page, setPage] = useState(1);
  const saved = useSavedQuestions();
  const state = useApi(
    `progress:${solved}:${page}`,
    (api) => api.progress({ is_solved: solved, page, limit: PAGE_SIZE }),
    { keepPrevious: true },
  );

  return (
    <Card
      title={solved ? "Solved questions" : "Attempted, not solved yet"}
      subtitle={solved ? "Most recent activity first. Revisit them to keep patterns fresh." : "Questions you submitted but never got Accepted."}
    >
      <Async state={state} loadingRows={6}>
        {(data) =>
          data.items.length === 0 ? (
            <EmptyState title={solved ? "No solved questions yet" : "Nothing pending: every attempted question is solved."} />
          ) : (
            <>
              <ul className={`lt-list ${state.loading ? "is-loading" : ""}`}>
                {data.items.map((item) => (
                  <ProblemRow
                    key={item.question.id}
                    question={item.question}
                    state={item.is_solved ? "solved" : "attempted"}
                    saved={saved.ids.has(item.question.id)}
                    onToggleSave={() => saved.toggle(item.question.id)}
                    meta={describeProgress(item)}
                  />
                ))}
              </ul>
              <Pagination page={data.page} totalPages={data.total_pages} total={data.total} limit={data.limit} onChange={setPage} />
            </>
          )
        }
      </Async>
    </Card>
  );
}

function describeProgress(item: {
  is_solved: boolean;
  attempts_count: number;
  first_accepted_at: string | null;
  last_submission_at: string | null;
}): string {
  const attempts = `${item.attempts_count} ${item.attempts_count === 1 ? "attempt" : "attempts"}`;
  if (item.is_solved && item.first_accepted_at) return `${attempts} · solved ${formatRelative(item.first_accepted_at)}`;
  return item.last_submission_at ? `${attempts} · last ${formatRelative(item.last_submission_at)}` : attempts;
}

function SavedList() {
  const saved = useSavedQuestions();
  const ids = saved.saved.map((item) => item.id);
  const state = useApi(
    saved.loaded && ids.length > 0 ? `saved:${ids.join(",")}` : null,
    (api) =>
      Promise.all(
        ids.map((id) =>
          api.question(id).catch((error: unknown) => {
            if (error instanceof ApiError && error.kind === "not-found") return null; // removed from catalogue
            throw error;
          }),
        ),
      ),
    { keepPrevious: true },
  );

  return (
    <Card
      title="Saved for revision"
      subtitle="Saved in this browser only. Use the bookmark button on any problem to add it."
    >
      {ids.length === 0 ? (
        <EmptyState title="No saved questions" hint="Bookmark problems in All Problems or in the other revision lists." />
      ) : (
        <Async state={state} loadingRows={4}>
          {(questions) => (
            <ul className="lt-list">
              {questions
                .filter((question): question is QuestionDetail => question !== null)
                .map((question) => (
                  <ProblemRow
                    key={question.id}
                    question={question}
                    state={solveState(question)}
                    saved
                    onToggleSave={() => saved.toggle(question.id)}
                    meta={
                      question.progress
                        ? describeProgress({ ...question.progress })
                        : "Not attempted"
                    }
                  />
                ))}
            </ul>
          )}
        </Async>
      )}
    </Card>
  );
}
