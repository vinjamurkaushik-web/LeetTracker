// Root component: the floating mascot plus the dashboard panel it opens.
// Open/closed state and the current section are kept per tab, so they survive
// LeetCode page loads.
import { useCallback, useEffect, useRef, useState } from "react";
import { DashboardPanel } from "./components/Dashboard/DashboardPanel";
import { FloatingMascot } from "./components/Mascot/FloatingMascot";
import { isSectionId, type SectionId } from "./components/Navigation/sections";
import { useEnv } from "./env";
import { clearApiCache, RefreshContext } from "./hooks/useApi";
import { useBackendStatus } from "./hooks/useBackendStatus";
import { LocalListsProvider } from "./hooks/useLocalLists";
import { useStoredState } from "./hooks/useStoredState";
import { useSync } from "./hooks/useSync";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { HomePage } from "./pages/HomePage";
import { ProblemsPage } from "./pages/ProblemsPage";
import { RevisionPage } from "./pages/RevisionPage";
import { WeaknessesPage } from "./pages/WeaknessesPage";

const isBoolean = (value: unknown): value is boolean => typeof value === "boolean";

export default function App() {
  const { tabStore } = useEnv();
  const [open, setOpen, openLoaded] = useStoredState(tabStore, "open", false, isBoolean);
  const [section, setSection] = useStoredState<SectionId>(tabStore, "section", "home", isSectionId);
  const { status, recheck } = useBackendStatus(open);
  const [refreshEpoch, setRefreshEpoch] = useState(0);
  const mascotButton = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(open);
  const previousStatus = useRef(status);

  // When the dashboard closes, give keyboard focus back to the mascot.
  useEffect(() => {
    if (wasOpen.current && !open) mascotButton.current?.focus({ preventScroll: true });
    wasOpen.current = open;
  }, [open]);

  // When the backend comes back, reload whatever failed while it was away.
  useEffect(() => {
    const before = previousStatus.current;
    previousStatus.current = status;
    if (status === "online" && (before === "offline" || before === "database-down")) {
      setRefreshEpoch((epoch) => epoch + 1);
    }
  }, [status]);

  const refresh = useCallback(() => {
    clearApiCache();
    setRefreshEpoch((epoch) => epoch + 1);
    recheck();
  }, [recheck]);

  // After a successful sync every section reloads from the updated database. Stored
  // recommendation batches are not regenerated; they show their questions' new status.
  const sync = useSync(refresh);

  if (!openLoaded) return null; // avoid flashing the closed state before it is restored

  return (
    <RefreshContext.Provider value={refreshEpoch}>
      <LocalListsProvider>
        <FloatingMascot hidden={open} status={status} onOpen={() => setOpen(true)} buttonRef={mascotButton} />
        <DashboardPanel
          open={open}
          onClose={() => setOpen(false)}
          section={section}
          onSectionChange={setSection}
          status={status}
          onRefresh={refresh}
          sync={sync}
        >
          {/* Sections load data only while the dashboard is open. */}
          {open && <Section id={section} onNavigate={setSection} />}
        </DashboardPanel>
      </LocalListsProvider>
    </RefreshContext.Provider>
  );
}

function Section({ id, onNavigate }: { id: SectionId; onNavigate: (section: SectionId) => void }) {
  switch (id) {
    case "home":
      return <HomePage onNavigate={onNavigate} />;
    case "weaknesses":
      return <WeaknessesPage />;
    case "analytics":
      return <AnalyticsPage />;
    case "revision":
      return <RevisionPage />;
    case "problems":
      return <ProblemsPage />;
  }
}
