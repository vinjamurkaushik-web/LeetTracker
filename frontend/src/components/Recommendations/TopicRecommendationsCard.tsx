// Home, option A: "Choose your topics". One or two topics -> 5 Easy/Medium questions.
import { useState } from "react";
import { useApi } from "../../hooks/useApi";
import { useRecommendations } from "../../hooks/useRecommendations";
import type { TopicRef } from "../../types/api";
import { Card } from "../ui/Card";
import { Icon } from "../ui/Icon";
import { EmptyState, ErrorState, Loading } from "../ui/States";
import { addTopic, MAX_HOME_TOPICS, removeTopic, sameTopics } from "./logic";
import { RecommendationList } from "./RecommendationList";
import { TopicPicker } from "./TopicPicker";

export function TopicRecommendationsCard() {
  const topicList = useApi("topic-list", (api) => api.topics());
  const { latest, generate, generating, generateError } = useRecommendations("topic");
  // null = not edited yet: start from the topics of the last batch.
  const [chosen, setChosen] = useState<TopicRef[] | null>(null);

  const batch = latest.data ?? null;
  const batchTopics = batch ? batch.topics.map((item) => item.topic) : [];
  const selected = chosen ?? batchTopics;
  const sameAsBatch = batch !== null && sameTopics(selected, batchTopics);
  const full = selected.length >= MAX_HOME_TOPICS;

  const onGenerate = () => generate((api) => api.recommendForTopics(selected.map((topic) => topic.id)));

  return (
    <Card
      className="lt-card--featured"
      title="Choose your topics"
      subtitle="Pick one or two topics for 5 Easy or Medium questions you have never attempted."
    >
      <div className="lt-chooser">
        {selected.length > 0 && (
          <ul className="lt-selected-topics" aria-label="Chosen topics">
            {selected.map((topic) => (
              <li key={topic.id} className="lt-chip lt-chip--removable is-highlighted">
                {topic.name}
                <button
                  type="button"
                  aria-label={`Remove ${topic.name}`}
                  onClick={() => setChosen(removeTopic(selected, topic.id))}
                >
                  <Icon name="close" size={11} />
                </button>
              </li>
            ))}
          </ul>
        )}
        {topicList.error && !topicList.data ? (
          <ErrorState error={topicList.error} onRetry={topicList.reload} compact />
        ) : (
          <TopicPicker
            topics={topicList.data ?? []}
            excludeIds={new Set(selected.map((topic) => topic.id))}
            onPick={(topic) => setChosen(addTopic(selected, topic))}
            disabled={full || !topicList.data}
            placeholder={full ? "Two topics chosen" : topicList.data ? "Search topics, e.g. Graph" : "Loading topics…"}
          />
        )}
        <button
          type="button"
          className="lt-button lt-button--primary"
          disabled={selected.length === 0 || generating}
          onClick={onGenerate}
        >
          {sameAsBatch && <Icon name="refresh" size={13} />}
          {generating ? "Generating…" : sameAsBatch ? "New batch" : "Generate recommendations"}
        </button>
      </div>

      {generateError && <ErrorState error={generateError} onRetry={onGenerate} compact />}

      {latest.error && !latest.data ? (
        <ErrorState error={latest.error} onRetry={latest.reload} />
      ) : latest.data === undefined ? (
        <Loading rows={3} />
      ) : batch === null ? (
        <EmptyState title="No recommendations yet" hint="Choose a topic and press Generate." />
      ) : (
        <>
          {!sameAsBatch && (
            <p className="lt-batch__caption">
              Your last batch, for {batchTopics.map((topic) => topic.name).join(" + ")}:
            </p>
          )}
          <RecommendationList batch={batch} />
        </>
      )}
    </Card>
  );
}
