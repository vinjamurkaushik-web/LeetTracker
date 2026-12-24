// Home: headline numbers, the two recommendation options and a short progress overview.
import { BarList } from "../charts/BarList";
import type { SectionId } from "../components/Navigation/sections";
import { TopicRecommendationsCard } from "../components/Recommendations/TopicRecommendationsCard";
import { TopRecommendationsCard } from "../components/Recommendations/TopRecommendationsCard";
import { DifficultyBadge } from "../components/ui/Badges";
import { Card, StatTile } from "../components/ui/Card";
import { Async } from "../components/ui/States";
import { useApi } from "../hooks/useApi";
import { formatNumber, formatPercent } from "../utils/format";

const DIFFICULTY_TONE = { Easy: "easy", Medium: "medium", Hard: "hard" } as const;

export function HomePage({ onNavigate }: { onNavigate: (section: SectionId) => void }) {
  const summary = useApi("summary", (api) => api.summary());
  const difficulty = useApi("difficulty", (api) => api.difficultyProgress());

  return (
    <div className="lt-page">
      <Async state={summary} loadingRows={2}>
        {(s) => (
          <div className="lt-stats">
            <StatTile
              label="Solved"
              value={formatNumber(s.solved_questions)}
              hint={`of ${formatNumber(s.total_questions)} questions`}
            />
            <StatTile
              label="Attempted"
              value={formatNumber(s.attempted_questions)}
              hint={`${formatNumber(s.attempted_unsolved_questions)} not solved yet`}
            />
            <StatTile
              label="Submissions"
              value={formatNumber(s.total_submissions)}
              hint={`${formatNumber(s.accepted_submissions)} accepted (${formatPercent(s.accepted_submissions, s.total_submissions)})`}
            />
          </div>
        )}
      </Async>

      <TopicRecommendationsCard />
      <TopRecommendationsCard />
      <p className="lt-footnote">
        Recommendations use the progress stored in your local database. Questions solved on
        LeetCode since your last sync count as unsolved until you press Sync at the top of the
        dashboard.
      </p>

      <Card
        title="Progress overview"
        subtitle="Solved questions by difficulty"
        action={
          <button type="button" className="lt-link-button" onClick={() => onNavigate("analytics")}>
            Analytics
          </button>
        }
      >
        <Async state={difficulty} loadingRows={3}>
          {(rows) => {
            const maxSolved = Math.max(1, ...rows.map((row) => row.solved));
            return (
              <BarList
                labelWidth={76}
                rows={rows.map((row) => ({
                  key: row.difficulty,
                  label: <DifficultyBadge difficulty={row.difficulty} />,
                  segments: [{ value: row.solved, tone: DIFFICULTY_TONE[row.difficulty] }],
                  max: maxSolved,
                  annotation: (
                    <>
                      <strong>{formatNumber(row.solved)}</strong> / {formatNumber(row.total_questions)}
                      <span className="lt-muted"> · {formatPercent(row.solved, row.total_questions)}</span>
                    </>
                  ),
                }))}
              />
            );
          }}
        </Async>
      </Card>
    </div>
  );
}
