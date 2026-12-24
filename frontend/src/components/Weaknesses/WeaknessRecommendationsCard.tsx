// "Generate 10 questions" for the saved weak topics, with the Hard progression state and
// the progress of the previous Weakness batch.
import { useApi } from "../../hooks/useApi";
import { useRecommendations } from "../../hooks/useRecommendations";
import { batchProgress, hardStatus } from "../Recommendations/logic";
import { RecommendationList } from "../Recommendations/RecommendationList";
import { Card } from "../ui/Card";
import { Icon } from "../ui/Icon";
import { EmptyState, ErrorState, Loading } from "../ui/States";

interface WeaknessRecommendationsCardProps {
  savedCount: number;
  dirty: boolean;
}

export function WeaknessRecommendationsCard({ savedCount, dirty }: WeaknessRecommendationsCardProps) {
  const { latest, generate, generating, generateError } = useRecommendations("weakness");
  const progress = useApi("weakness-progress", (api) => api.weaknessProgress());

  const blocked = savedCount === 0 ? "Save at least one weak topic first." : dirty ? "Save your changes first." : null;
  const onGenerate = async () => {
    const batch = await generate((api) => api.recommendForWeaknesses());
    if (batch) progress.reload(); // the new batch is now the "previous" one
  };

  return (
    <Card
      className="lt-card--featured"
      title="Questions for my weak topics"
      subtitle="Your priorities decide the mix. Your history is only added as context in the reasons."
      action={
        <button
          type="button"
          className="lt-button lt-button--primary"
          disabled={blocked !== null || generating}
          title={blocked ?? undefined}
          onClick={onGenerate}
        >
          <Icon name="sparkle" size={13} />
          {generating ? "Generating…" : "Generate 10 questions"}
        </button>
      }
    >
      {blocked && <p className="lt-muted lt-hint">{blocked}</p>}

      {progress.data && <Progression progress={progress.data} />}
      {progress.error && !progress.data && <ErrorState error={progress.error} onRetry={progress.reload} compact />}

      {generateError && <ErrorState error={generateError} onRetry={onGenerate} compact />}
      {latest.error && !latest.data ? (
        <ErrorState error={latest.error} onRetry={latest.reload} />
      ) : latest.data === undefined ? (
        <Loading rows={4} />
      ) : latest.data === null ? (
        <EmptyState title="No Weakness batch yet" hint="Save your weak topics, then generate 10 questions." />
      ) : (
        // The first note of a Weakness batch is the Hard message at the time; the strip
        // above shows the current one instead.
        <RecommendationList batch={latest.data} hideNotes={latest.data.notes.slice(0, 1)} />
      )}
    </Card>
  );
}

function Progression({ progress }: { progress: import("../../types/api").WeaknessProgress }) {
  const status = hardStatus(progress);
  const previous = progress.previous_batch;
  const done = previous ? batchProgress(previous) : null;
  return (
    <div className={`lt-progression ${status.unlocked ? "is-unlocked" : ""}`}>
      <div className="lt-progression__head">
        <span className={`lt-badge ${status.unlocked ? "lt-badge--unlocked" : "lt-badge--locked"}`}>{status.badge}</span>
        <span className="lt-progression__text">{progress.message}</span>
      </div>
      {done && status.required !== null && status.total ? (
        <div className="lt-progression__meter">
          <span className="lt-meter" aria-label={`Previous batch: ${done.label}`} role="img">
            <span className="lt-meter__fill" style={{ width: `${done.percent}%` }} />
            <span className="lt-meter__mark" style={{ left: `${(100 * status.required) / status.total}%` }} title={`${status.required} needed for Hard`} />
          </span>
          <span className="lt-progression__count">
            Previous batch: <strong>{done.label}</strong> · {status.required} needed
          </span>
        </div>
      ) : null}
    </div>
  );
}
