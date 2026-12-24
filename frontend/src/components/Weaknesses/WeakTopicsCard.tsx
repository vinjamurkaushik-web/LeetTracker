// Editing the weak-topic list: search to add, High/Medium/Low per topic, remove, then
// Save (stored in PostgreSQL through `PUT /api/preferences/topics`).
import type { ApiError } from "../../services/transport";
import type { Priority, TopicListItem, TopicRef } from "../../types/api";
import { PRIORITIES, type DraftPreference } from "../Recommendations/logic";
import { TopicPicker } from "../Recommendations/TopicPicker";
import { Card } from "../ui/Card";
import { Segmented } from "../ui/Controls";
import { Icon } from "../ui/Icon";
import { EmptyState, ErrorState } from "../ui/States";

interface WeakTopicsCardProps {
  topics: readonly TopicListItem[] | undefined;
  draft: readonly DraftPreference[];
  dirty: boolean;
  saving: boolean;
  saveError: ApiError | null;
  legacyTopics: readonly TopicRef[];
  onAdd: (topic: TopicRef) => void;
  onPriority: (topicId: number, priority: Priority) => void;
  onRemove: (topicId: number) => void;
  onSave: () => void;
  onDiscard: () => void;
  onImportLegacy: () => void;
  onDismissLegacy: () => void;
}

export function WeakTopicsCard(props: WeakTopicsCardProps) {
  const { topics, draft, dirty, saving, saveError, legacyTopics } = props;
  return (
    <Card
      title="My weak topics"
      subtitle="Your own choice, saved in the database. Priority decides how the 10 Weakness questions are shared out (High 3 : Medium 2 : Low 1)."
    >
      {legacyTopics.length > 0 && (
        <div className="lt-callout">
          <span>
            {legacyTopics.length} weak topic{legacyTopics.length === 1 ? " was" : "s were"} saved in this
            browser by the previous version: {legacyTopics.map((topic) => topic.name).join(", ")}.
          </span>
          <button type="button" className="lt-link-button" onClick={props.onImportLegacy}>
            Add to list
          </button>
          <button type="button" className="lt-link-button" onClick={props.onDismissLegacy}>
            Dismiss
          </button>
        </div>
      )}

      <TopicPicker
        topics={topics ?? []}
        excludeIds={new Set(draft.map((item) => item.topic.id))}
        onPick={(topic) => props.onAdd(topic)}
        disabled={!topics}
        placeholder={topics ? "Search topics to add" : "Loading topics…"}
      />

      {draft.length === 0 ? (
        <EmptyState title="No weak topics yet" hint="Search above to add the topics you want to improve." />
      ) : (
        <ul className="lt-prefs" aria-label="Weak topics">
          {draft.map(({ topic, priority }) => (
            <li key={topic.id} className="lt-prefs__row">
              <span className="lt-prefs__name">{topic.name}</span>
              <Segmented
                label={`Priority of ${topic.name}`}
                options={PRIORITIES}
                value={priority}
                onChange={(value) => props.onPriority(topic.id, value)}
              />
              <button
                type="button"
                className="lt-icon-button"
                aria-label={`Remove ${topic.name}`}
                title="Remove"
                onClick={() => props.onRemove(topic.id)}
              >
                <Icon name="close" />
              </button>
            </li>
          ))}
        </ul>
      )}

      {saveError && <ErrorState error={saveError} onRetry={props.onSave} compact />}
      <div className="lt-card__footer">
        <span className={`lt-save-state ${dirty ? "is-dirty" : ""}`}>
          {saving ? "Saving…" : dirty ? "Unsaved changes" : "All changes saved"}
        </span>
        {dirty && !saving && (
          <button type="button" className="lt-link-button" onClick={props.onDiscard}>
            Discard
          </button>
        )}
        <button
          type="button"
          className="lt-button lt-button--primary"
          disabled={!dirty || saving}
          onClick={props.onSave}
        >
          Save
        </button>
      </div>
    </Card>
  );
}
