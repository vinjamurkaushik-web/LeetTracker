// Horizontal bar list. Each row can stack several segments (e.g. solved + attempted).
import type { ReactNode } from "react";
import type { DonutSegment } from "./Donut";

export interface BarRow {
  key: string;
  label: ReactNode;
  segments: { value: number; tone: DonutSegment["tone"]; title?: string }[];
  /** Value that fills the whole bar. */
  max: number;
  annotation?: ReactNode;
  trailing?: ReactNode;
}

export function BarList({ rows, labelWidth = 120 }: { rows: BarRow[]; labelWidth?: number }) {
  return (
    <ul className="lt-bars" style={{ gridTemplateColumns: `${labelWidth}px 1fr auto` }}>
      {rows.map((row) => (
        <li key={row.key} className="lt-bars__row">
          <span className="lt-bars__label">{row.label}</span>
          <span className="lt-bars__track">
            {row.segments.map((segment, index) => (
              <span
                key={index}
                className={`lt-bars__fill lt-tone--${segment.tone}`}
                style={{ width: `${row.max > 0 ? (100 * segment.value) / row.max : 0}%` }}
                title={segment.title}
              />
            ))}
          </span>
          <span className="lt-bars__annotation">
            {row.annotation}
            {row.trailing}
          </span>
        </li>
      ))}
    </ul>
  );
}
