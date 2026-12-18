import type { ReactNode } from "react";

interface CardProps {
  title?: ReactNode;
  subtitle?: ReactNode;
  action?: ReactNode;
  className?: string;
  children: ReactNode;
}

export function Card({ title, subtitle, action, className = "", children }: CardProps) {
  return (
    <section className={`lt-card ${className}`}>
      {(title || action) && (
        <header className="lt-card__header">
          <div className="lt-card__titles">
            {title && <h2 className="lt-card__title">{title}</h2>}
            {subtitle && <p className="lt-card__subtitle">{subtitle}</p>}
          </div>
          {action && <div className="lt-card__action">{action}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

interface StatTileProps {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
}

export function StatTile({ label, value, hint }: StatTileProps) {
  return (
    <div className="lt-stat">
      <span className="lt-stat__label">{label}</span>
      <span className="lt-stat__value">{value}</span>
      {hint && <span className="lt-stat__hint">{hint}</span>}
    </div>
  );
}
