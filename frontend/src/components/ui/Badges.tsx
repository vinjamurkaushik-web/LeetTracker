import type { TopicTag } from "../../types/api";
import { Icon } from "./Icon";

export function DifficultyBadge({ difficulty }: { difficulty: string }) {
  return (
    <span className={`lt-difficulty lt-difficulty--${difficulty.toLowerCase()}`}>{difficulty}</span>
  );
}

/** Marks content that does not come from the user's data. */
export function SampleBadge({ label = "Sample data" }: { label?: string }) {
  return (
    <span className="lt-badge lt-badge--sample" title="Not from your database">
      {label}
    </span>
  );
}

export function PhaseBadge({ phase }: { phase: number }) {
  return <span className="lt-badge lt-badge--phase">Coming in Phase {phase}</span>;
}

interface TopicChipsProps {
  topics: readonly (TopicTag | string)[];
  max?: number;
  highlighted?: ReadonlySet<string>;
}

export function TopicChips({ topics, max = 3, highlighted }: TopicChipsProps) {
  const names = topics.map((topic) => (typeof topic === "string" ? { name: topic, slug: topic } : topic));
  const shown = names.slice(0, max);
  const hidden = names.length - shown.length;
  return (
    <span className="lt-chips">
      {shown.map((topic) => (
        <span key={topic.slug} className={`lt-chip ${highlighted?.has(topic.slug) ? "is-highlighted" : ""}`}>
          {topic.name}
        </span>
      ))}
      {hidden > 0 && (
        <span className="lt-chip lt-chip--more" title={names.slice(max).map((t) => t.name).join(", ")}>
          +{hidden}
        </span>
      )}
    </span>
  );
}

export type SolveState = "solved" | "attempted" | "none";

const SOLVE_LABEL: Record<SolveState, string> = {
  solved: "Solved",
  attempted: "Attempted, not solved",
  none: "Not attempted",
};

export function SolveStateIcon({ state }: { state: SolveState }) {
  return (
    <span className={`lt-solve lt-solve--${state}`} title={SOLVE_LABEL[state]} aria-label={SOLVE_LABEL[state]} role="img">
      {state === "solved" && <Icon name="check" size={12} />}
    </span>
  );
}
