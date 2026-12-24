// The dashboard panel: fixed to the right half of the viewport, full height, over the
// LeetCode page (which stays visible and usable on the left). Never modifies the page.
import { useEffect, useRef, type ReactNode } from "react";
import type { SyncController } from "../../hooks/useSync";
import { useEnv } from "../../env";
import { STATUS_LABEL, type BackendStatus } from "../../hooks/useBackendStatus";
import { Mascot } from "../Mascot/Mascot";
import { NavTabs } from "../Navigation/NavTabs";
import { SyncButton, SyncNotice } from "../Sync/Sync";
import type { SectionId } from "../Navigation/sections";
import { Icon } from "../ui/Icon";
import { ConnectionNotice } from "./ConnectionNotice";

interface DashboardPanelProps {
  open: boolean;
  onClose: () => void;
  section: SectionId;
  onSectionChange: (section: SectionId) => void;
  status: BackendStatus;
  onRefresh: () => void;
  sync: SyncController;
  children: ReactNode;
}

export function DashboardPanel({
  open,
  onClose,
  section,
  onSectionChange,
  status,
  onRefresh,
  sync,
  children,
}: DashboardPanelProps) {
  const { mascotSrc } = useEnv();
  const panel = useRef<HTMLElement>(null);
  const body = useRef<HTMLDivElement>(null);

  // Move keyboard focus into the panel when it opens.
  useEffect(() => {
    if (open) panel.current?.focus({ preventScroll: true });
  }, [open]);

  // Start each section at the top.
  useEffect(() => {
    body.current?.scrollTo({ top: 0 });
  }, [section]);

  return (
    <aside
      ref={panel}
      className={`lt-panel ${open ? "is-open" : ""}`}
      aria-label="LeetTracker dashboard"
      aria-hidden={!open}
      inert={!open}
      tabIndex={-1}
      onKeyDown={(event) => {
        if (event.key === "Escape") onClose();
      }}
    >
      <header className="lt-panel__header">
        <Mascot
          src={mascotSrc}
          status={status}
          variant="compact"
          label="Close LeetTracker"
          aria-expanded={open}
          onClick={onClose}
        />
        <div className="lt-brand">
          <span className="lt-brand__name">LeetTracker</span>
          <span className="lt-brand__tagline">Practice dashboard</span>
        </div>
        <span className={`lt-pill lt-pill--status lt-pill--${status}`} role="status">
          <span className="lt-pill__dot" aria-hidden="true" />
          {STATUS_LABEL[status]}
        </span>
        <SyncButton sync={sync} />
        <button type="button" className="lt-icon-button" aria-label="Refresh data" title="Refresh data" onClick={onRefresh}>
          <Icon name="refresh" />
        </button>
        <button type="button" className="lt-icon-button" aria-label="Close dashboard" title="Close (Esc)" onClick={onClose}>
          <Icon name="close" />
        </button>
      </header>
      <NavTabs current={section} onChange={onSectionChange} />
      <ConnectionNotice status={status} onRetry={onRefresh} />
      <SyncNotice sync={sync} />
      <div
        ref={body}
        className="lt-panel__body"
        id="lt-section"
        role="tabpanel"
        aria-labelledby={`lt-tab-${section}`}
      >
        {children}
      </div>
    </aside>
  );
}
