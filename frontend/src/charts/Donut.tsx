// Lightweight SVG donut chart with a legend.
import { formatNumber, formatPercent } from "../utils/format";

export interface DonutSegment {
  label: string;
  value: number;
  tone: "accent" | "accent-2" | "warning" | "danger" | "muted" | "easy" | "medium" | "hard";
}

interface DonutProps {
  segments: DonutSegment[];
  centerValue: string;
  centerLabel: string;
  size?: number;
}

export function Donut({ segments, centerValue, centerLabel, size = 132 }: DonutProps) {
  const total = segments.reduce((sum, segment) => sum + segment.value, 0);
  const radius = 42;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <div className="lt-donut">
      <svg width={size} height={size} viewBox="0 0 100 100" role="img" aria-label={`${centerLabel}: ${centerValue}`}>
        <circle className="lt-donut__track" cx="50" cy="50" r={radius} />
        {total > 0 &&
          segments.map((segment) => {
            const length = (segment.value / total) * circumference;
            const circle = (
              <circle
                key={segment.label}
                className={`lt-donut__segment lt-tone--${segment.tone}`}
                cx="50"
                cy="50"
                r={radius}
                strokeDasharray={`${length} ${circumference - length}`}
                strokeDashoffset={-offset}
              />
            );
            offset += length;
            return circle;
          })}
        <text className="lt-donut__value" x="50" y="49" textAnchor="middle">
          {centerValue}
        </text>
        <text className="lt-donut__label" x="50" y="63" textAnchor="middle">
          {centerLabel}
        </text>
      </svg>
      <ul className="lt-legend">
        {segments.map((segment) => (
          <li key={segment.label}>
            <span className={`lt-legend__swatch lt-tone--${segment.tone}`} />
            <span className="lt-legend__label">{segment.label}</span>
            <span className="lt-legend__value">
              {formatNumber(segment.value)}
              <span className="lt-legend__share">{formatPercent(segment.value, total)}</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
