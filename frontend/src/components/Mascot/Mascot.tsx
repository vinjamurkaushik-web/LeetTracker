// The LeetTracker mascot as a button. Purely visual: what a click does, and where the
// button sits, are decided by the caller (FloatingMascot, the dashboard header).
import type { ComponentPropsWithRef } from "react";
import { STATUS_LABEL, type BackendStatus } from "../../hooks/useBackendStatus";

interface MascotProps extends Omit<ComponentPropsWithRef<"button">, "children"> {
  src: string;
  status: BackendStatus;
  label: string;
  variant: "floating" | "compact";
}

export function Mascot({ src, status, label, variant, className = "", ...button }: MascotProps) {
  return (
    <button
      type="button"
      className={`lt-mascot lt-mascot--${variant} ${className}`}
      aria-label={`${label} (${STATUS_LABEL[status]})`}
      title={label}
      {...button}
    >
      <img className="lt-mascot__image" src={src} alt="" draggable={false} />
      <span className={`lt-mascot__status lt-status--${status}`} aria-hidden="true" />
    </button>
  );
}
