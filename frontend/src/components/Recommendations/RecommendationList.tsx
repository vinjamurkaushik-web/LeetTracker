// One recommendation batch: explanatory notes, then the questions with their reasons.
// Solved status is live from the database, so questions solved since show a tick.
import type { RecommendationBatch } from "../../types/api";
import { formatRelative } from "../../utils/format";
import { DifficultyBadge, SolveStateIcon, TopicChips } from "../ui/Badges";
import { Icon } from "../ui/Icon";
import { EmptyState } from "../ui/States";
import { solveState } from "../ui/ProblemRow";
import { batchProgress } from "./logic";

interface RecommendationListProps {
  batch: RecommendationBatch;
  /** Notes already shown elsewhere (e.g. the Hard message on the Weaknesses page). */
  hideNotes?: readonly string[];
}

export function RecommendationList({ batch, hideNotes = [] }: RecommendationListProps) {
  const notes = batch.notes.filter((note) => !hideNotes.includes(note));
  const progress = batchProgress(batch);

  return (
    <div className="lt-batch">
      {notes.length > 0 && (
        <ul className="lt-notes">
          {notes.map((note) => (
            <li key={note}>
              <Icon name="alert" size={13} />
              {note}
            </li>
          ))}
        </ul>
      )}

      {batch.items.length === 0 ? (
        <EmptyState title="No questions to recommend" hint="See the note above for the reason." />
      ) : (
        <ol className="lt-recs">
          {batch.items.map(({ position, reason, topic, question }) => {
            const state = solveState(question);
            return (
              <li key={question.id} className={`lt-rec ${state === "solved" ? "is-solved" : ""}`}>
                <span className="lt-rec__index">{position}</span>
                <div className="lt-rec__main">
                  <a className="lt-rec__title" href={question.url}>
                    <span className="lt-row__number">{question.frontend_id}.</span> {question.title}
                  </a>
                  <div className="lt-row__details">
                    <DifficultyBadge difficulty={question.difficulty} />
                    <TopicChips
                      // The topic the question was picked for goes first so it is never hidden.
                      topics={topic ? [topic, ...question.topics.filter((t) => t.slug !== topic.slug)] : question.topics}
                      highlighted={topic ? new Set([topic.slug]) : undefined}
                    />
                    {state !== "none" && (
                      <span className="lt-rec__status">
                        <SolveStateIcon state={state} />
                        {state === "solved" ? "Solved since" : "Attempted since"}
                      </span>
                    )}
                  </div>
                  {reason && <p className="lt-rec__reason">{reason}</p>}
                </div>
                <a
                  className="lt-button lt-button--ghost lt-rec__open"
                  href={question.url}
                  aria-label={`Open ${question.title} on LeetCode`}
                >
                  Open <Icon name="external" size={13} />
                </a>
              </li>
            );
          })}
        </ol>
      )}

      <p className="lt-batch__meta">
        Batch #{batch.id} · generated {formatRelative(batch.created_at)} · {batch.returned_count} of{" "}
        {batch.requested_count} questions · {progress.label}
      </p>
    </div>
  );
}
