// Search-as-you-type topic chooser over the topic catalogue from `GET /api/topics`.
import { useId, useState } from "react";
import type { TopicListItem } from "../../types/api";
import { formatNumber } from "../../utils/format";
import { Icon } from "../ui/Icon";
import { filterTopics } from "./logic";

interface TopicPickerProps {
  topics: readonly TopicListItem[];
  excludeIds: ReadonlySet<number>;
  onPick: (topic: TopicListItem) => void;
  disabled?: boolean;
  placeholder?: string;
}

export function TopicPicker({ topics, excludeIds, onPick, disabled = false, placeholder = "Search topics" }: TopicPickerProps) {
  const [query, setQuery] = useState("");
  const listId = useId();
  const matches = filterTopics(topics, query, excludeIds);
  const showList = query.trim() !== "" && !disabled;

  const pick = (topic: TopicListItem) => {
    onPick(topic);
    setQuery("");
  };

  return (
    <div className="lt-picker">
      <label className="lt-search">
        <Icon name="search" />
        <span className="lt-visually-hidden">{placeholder}</span>
        <input
          type="search"
          value={query}
          placeholder={placeholder}
          disabled={disabled}
          maxLength={100}
          aria-controls={listId}
          aria-expanded={showList}
          onChange={(event) => setQuery(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && matches[0]) {
              event.preventDefault();
              pick(matches[0]);
            }
            if (event.key === "Escape") setQuery("");
          }}
        />
      </label>
      {showList && (
        <ul id={listId} className="lt-picker__results" aria-label="Matching topics">
          {matches.length === 0 ? (
            <li className="lt-picker__empty">No matching topic</li>
          ) : (
            matches.map((topic) => (
              <li key={topic.id}>
                <button type="button" className="lt-picker__option" onClick={() => pick(topic)}>
                  <span>{topic.name}</span>
                  <span className="lt-muted">{formatNumber(topic.question_count)} questions</span>
                </button>
              </li>
            ))
          )}
        </ul>
      )}
    </div>
  );
}
