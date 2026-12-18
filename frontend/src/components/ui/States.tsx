// Loading, error and empty states shared by every section.
import type { ReactNode } from "react";
import type { ApiState } from "../../hooks/useApi";
import type { ApiError, ApiErrorKind } from "../../services/transport";
import { Icon } from "./Icon";

export function Loading({ rows = 3 }: { rows?: number }) {
  return (
    <div className="lt-skeleton" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }, (_, index) => (
        <span key={index} className="lt-skeleton__line" style={{ width: `${92 - index * 13}%` }} />
      ))}
    </div>
  );
}

// Connection problems are explained, with the fix, by the banner under the navigation
// (ConnectionNotice); here they only say that this part could not load.
const ERROR_TEXT: Record<ApiErrorKind, { title: string; fix?: ReactNode }> = {
  offline: { title: "Could not load: the backend is offline." },
  database: { title: "Could not load: the database is offline." },
  "extension-reloaded": { title: "LeetTracker was updated. Refresh this tab." },
  "not-found": { title: "Not found." },
  invalid: { title: "The request was rejected." },
  http: { title: "The backend returned an error." },
};

interface ErrorStateProps {
  error: ApiError;
  onRetry?: () => void;
  compact?: boolean;
}

export function ErrorState({ error, onRetry, compact = false }: ErrorStateProps) {
  const text = ERROR_TEXT[error.kind];
  const reloadPage = error.kind === "extension-reloaded";
  return (
    <div className={`lt-state lt-state--error ${compact ? "is-compact" : ""}`} role="alert">
      <Icon name="alert" />
      <div className="lt-state__body">
        <p className="lt-state__title">{text.title}</p>
        {!compact && (text.fix || error.kind === "http" || error.kind === "invalid") && (
          <p className="lt-state__hint">{text.fix ?? error.message}</p>
        )}
      </div>
      {(onRetry || reloadPage) && (
        <button
          type="button"
          className="lt-button lt-button--ghost"
          onClick={reloadPage ? () => window.location.reload() : onRetry}
        >
          {reloadPage ? "Refresh tab" : "Retry"}
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, hint }: { title: string; hint?: ReactNode }) {
  return (
    <div className="lt-state lt-state--empty">
      <div className="lt-state__body">
        <p className="lt-state__title">{title}</p>
        {hint && <p className="lt-state__hint">{hint}</p>}
      </div>
    </div>
  );
}

interface AsyncProps<T> {
  state: ApiState<T>;
  loadingRows?: number;
  children: (data: T) => ReactNode;
}

/** Renders loading, error or the data of a `useApi` result. */
export function Async<T>({ state, loadingRows, children }: AsyncProps<T>) {
  if (state.data !== undefined) {
    return (
      <>
        {state.error && <ErrorState error={state.error} onRetry={state.reload} compact />}
        {children(state.data)}
      </>
    );
  }
  if (state.error) return <ErrorState error={state.error} onRetry={state.reload} />;
  return <Loading rows={loadingRows} />;
}
