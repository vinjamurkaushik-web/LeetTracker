// Manual LeetCode sync: the header button and the status strip under the navigation.
import type { SyncController } from "../../hooks/useSync";
import { formatNumber, formatTimeAgo } from "../../utils/format";
import { Icon } from "../ui/Icon";

export function SyncButton({ sync }: { sync: SyncController }) {
  const last = sync.lastSync ? `Last synced ${formatTimeAgo(sync.lastSync.at)}` : "Never synced";
  return (
    <button
      type="button"
      className={`lt-button lt-sync-button ${sync.running ? "is-running" : ""}`}
      disabled={sync.running}
      aria-busy={sync.running}
      title={`Import new submissions from your LeetCode account. ${last}.`}
      onClick={() => void sync.start("incremental")}
    >
      <Icon name="sync" size={14} />
      {sync.running ? "Syncing…" : "Sync"}
    </button>
  );
}

export function SyncNotice({ sync }: { sync: SyncController }) {
  const { state } = sync;
  if (state.phase === "idle") return null;

  if (state.phase === "running") {
    const { progress } = state;
    const text =
      progress.step === "checking"
        ? "Checking the backend and your LeetCode session…"
        : progress.step === "reading"
          ? `Reading your LeetCode submissions… page ${progress.pages} (${formatNumber(progress.found)} found)`
          : `Importing ${formatNumber(progress.found)} submissions…`;
    return (
      <div className="lt-notice lt-notice--sync" role="status" aria-live="polite">
        <Icon name="sync" />
        <div className="lt-notice__body">{text}</div>
      </div>
    );
  }

  if (state.phase === "error") {
    return (
      <div className="lt-notice lt-notice--sync-error" role="alert">
        <Icon name="alert" />
        <div className="lt-notice__body">
          <strong>Sync failed.</strong> {state.message}
        </div>
        <button type="button" className="lt-button lt-button--ghost" onClick={() => void sync.start(state.mode)}>
          Retry
        </button>
        <button type="button" className="lt-icon-button" aria-label="Dismiss" onClick={sync.dismiss}>
          <Icon name="close" />
        </button>
      </div>
    );
  }

  const { result } = state;
  return (
    <div className={`lt-notice lt-notice--sync-done ${result.status === "warning" ? "has-warning" : ""}`} role="status">
      <Icon name={result.status === "warning" ? "alert" : "check"} />
      <div className="lt-notice__body">
        <strong>{result.new_submissions === 0 ? "Up to date." : "Synced."}</strong>{" "}
        <span className="lt-sync-stats">
          {formatNumber(result.total_retrieved)} retrieved · {formatNumber(result.new_submissions)} new ·{" "}
          {formatNumber(result.duplicates_skipped)} already stored · {formatNumber(result.newly_solved_questions)} newly
          solved · {formatNumber(result.total_submissions)} stored in total
        </span>
        {result.newly_solved.length > 0 && (
          <span className="lt-sync-solved">
            Newly solved: {result.newly_solved.map((q) => `${q.frontend_id}. ${q.title}`).join(", ")}
          </span>
        )}
        {result.unmapped_submissions > 0 && (
          <span className="lt-sync-solved">
            {result.unmapped_submissions} submission{result.unmapped_submissions === 1 ? " is" : "s are"} for problems not
            in the local catalogue ({result.unmapped_slugs.join(", ")}); kept, and counted after the next catalogue import.
          </span>
        )}
        {sync.lastSync && <span className="lt-muted"> Last synced {formatTimeAgo(sync.lastSync.at)}.</span>}
      </div>
      <button
        type="button"
        className="lt-link-button"
        title="Read your whole LeetCode history again (slower); existing submissions are still skipped"
        onClick={() => void sync.start("full")}
      >
        Full re-check
      </button>
      <button type="button" className="lt-icon-button" aria-label="Dismiss" onClick={sync.dismiss}>
        <Icon name="close" />
      </button>
    </div>
  );
}
