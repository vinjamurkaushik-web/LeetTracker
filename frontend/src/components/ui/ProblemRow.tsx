// One problem in a list: status, number and title (opens LeetCode), difficulty, topics,
// optional details and a save-for-revision toggle.
import type { ReactNode } from "react";
import type { QuestionSummary } from "../../types/api";
import { DifficultyBadge, SolveStateIcon, TopicChips, type SolveState } from "./Badges";
import { Icon } from "./Icon";

interface ProblemRowProps {
  question: QuestionSummary;
  state?: SolveState;
  meta?: ReactNode;
  saved?: boolean;
  onToggleSave?: () => void;
  highlightedTopics?: ReadonlySet<string>;
}

export function ProblemRow({ question, state, meta, saved, onToggleSave, highlightedTopics }: ProblemRowProps) {
  return (
    <li className="lt-row">
      {state && <SolveStateIcon state={state} />}
      <div className="lt-row__main">
        <a className="lt-row__title" href={question.url} title="Open on LeetCode">
          <span className="lt-row__number">{question.frontend_id}.</span> {question.title}
          {question.is_paid_only && <span className="lt-row__premium" title="LeetCode Premium">Premium</span>}
        </a>
        <div className="lt-row__details">
          <DifficultyBadge difficulty={question.difficulty} />
          <TopicChips topics={question.topics} highlighted={highlightedTopics} />
          {meta && <span className="lt-row__meta">{meta}</span>}
        </div>
      </div>
      {onToggleSave && (
        <button
          type="button"
          className={`lt-icon-button lt-save ${saved ? "is-saved" : ""}`}
          aria-pressed={saved}
          aria-label={saved ? "Remove from revision list" : "Save for revision"}
          title={saved ? "Remove from revision list" : "Save for revision"}
          onClick={onToggleSave}
        >
          <Icon name="bookmark" />
        </button>
      )}
    </li>
  );
}

export function solveState(question: { is_solved: boolean; is_attempted: boolean }): SolveState {
  if (question.is_solved) return "solved";
  return question.is_attempted ? "attempted" : "none";
}
