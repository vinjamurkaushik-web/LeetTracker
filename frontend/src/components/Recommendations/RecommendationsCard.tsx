// "Your next 5 questions". Until the Phase 5 engine exists this shows SAMPLE data only,
// from mocks/recommendations.ts. It is styled and labelled differently from real data.
import { SAMPLE_RECOMMENDATIONS } from "../../mocks/recommendations";
import { leetcodeProblemUrl } from "../../utils/format";
import { DifficultyBadge, SampleBadge, TopicChips } from "../ui/Badges";
import { Card } from "../ui/Card";
import { Icon } from "../ui/Icon";

export function RecommendationsCard() {
  return (
    <Card
      className="lt-card--featured lt-card--sample"
      title="Your next 5 questions"
      subtitle="Placeholder picks until recommendations arrive in Phase 5. They are not based on your progress."
      action={<SampleBadge />}
    >
      <ol className="lt-recs">
        {SAMPLE_RECOMMENDATIONS.map((rec, index) => {
          const url = leetcodeProblemUrl(rec.slug);
          return (
            <li key={rec.slug} className="lt-rec">
              <span className="lt-rec__index">{index + 1}</span>
              <div className="lt-rec__main">
                <a className="lt-rec__title" href={url}>
                  {rec.title}
                </a>
                <div className="lt-row__details">
                  <DifficultyBadge difficulty={rec.difficulty} />
                  <TopicChips topics={rec.topics} />
                </div>
                <p className="lt-rec__reason">{rec.reason}</p>
              </div>
              <a className="lt-button lt-button--ghost lt-rec__open" href={url} aria-label={`Open ${rec.title} on LeetCode`}>
                Open <Icon name="external" size={13} />
              </a>
            </li>
          );
        })}
      </ol>
    </Card>
  );
}
