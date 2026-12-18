// Section navigation at the top of the dashboard (ARIA tabs, arrow keys move between them).
import { useRef, type KeyboardEvent } from "react";
import { Icon, type IconName } from "../ui/Icon";
import { SECTIONS, type SectionId } from "./sections";

const ICONS: Record<SectionId, IconName> = {
  home: "home",
  weaknesses: "target",
  analytics: "chart",
  revision: "repeat",
  problems: "list",
};

interface NavTabsProps {
  current: SectionId;
  onChange: (section: SectionId) => void;
}

export function NavTabs({ current, onChange }: NavTabsProps) {
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const focused = tabs.current.indexOf(event.target as HTMLButtonElement);
    const index = focused >= 0 ? focused : SECTIONS.findIndex((section) => section.id === current);
    const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    const next = (index + step + SECTIONS.length) % SECTIONS.length;
    onChange(SECTIONS[next].id);
    tabs.current[next]?.focus();
  };

  return (
    <div className="lt-nav" role="tablist" aria-label="Dashboard sections" onKeyDown={onKeyDown}>
      {SECTIONS.map((section, index) => {
        const selected = section.id === current;
        return (
          <button
            key={section.id}
            ref={(element) => {
              tabs.current[index] = element;
            }}
            type="button"
            role="tab"
            id={`lt-tab-${section.id}`}
            aria-selected={selected}
            aria-controls="lt-section"
            tabIndex={selected ? 0 : -1}
            className={`lt-nav__tab ${selected ? "is-active" : ""}`}
            onClick={() => onChange(section.id)}
          >
            <Icon name={ICONS[section.id]} />
            <span>{section.label}</span>
          </button>
        );
      })}
    </div>
  );
}
