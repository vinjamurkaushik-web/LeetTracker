// Banner under the navigation when the backend or database is unavailable.
import type { BackendStatus } from "../../hooks/useBackendStatus";
import { Icon } from "../ui/Icon";

export function ConnectionNotice({ status, onRetry }: { status: BackendStatus; onRetry: () => void }) {
  if (status === "online" || status === "checking") return null;

  const reloaded = status === "extension-reloaded";
  return (
    <div className={`lt-notice lt-notice--${status}`} role="alert">
      <Icon name="alert" />
      <div className="lt-notice__body">
        {status === "offline" && (
          <>
            <strong>Backend offline.</strong> Start Docker Desktop; the backend starts with it. If it
            still does not connect, run <code>docker compose up -d</code> in the LeetTracker folder.
          </>
        )}
        {status === "database-down" && (
          <>
            <strong>Database offline.</strong> Run <code>docker compose up -d db</code> in the
            LeetTracker folder.
          </>
        )}
        {reloaded && (
          <>
            <strong>LeetTracker was updated.</strong> Refresh this tab to reconnect.
          </>
        )}
      </div>
      <button type="button" className="lt-button lt-button--ghost" onClick={reloaded ? () => window.location.reload() : onRetry}>
        {reloaded ? "Refresh tab" : "Retry"}
      </button>
    </div>
  );
}
