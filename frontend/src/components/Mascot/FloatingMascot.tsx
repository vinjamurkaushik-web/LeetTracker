// The mascot floating over the LeetCode page. Click to open the dashboard; drag it up or
// down along the right edge if it covers something (the position is remembered).
import { useRef, useState, type PointerEvent, type Ref } from "react";
import { useEnv } from "../../env";
import type { BackendStatus } from "../../hooks/useBackendStatus";
import { useStoredState } from "../../hooks/useStoredState";
import { Mascot } from "./Mascot";

const SIZE = 60;
const EDGE_GAP = 12;
const DEFAULT_BOTTOM = 96; // clear of LeetCode's bottom-right corner controls
const DRAG_THRESHOLD = 4;

const isNumber = (value: unknown): value is number =>
  typeof value === "number" && Number.isFinite(value);

const clampBottom = (bottom: number) =>
  Math.min(Math.max(bottom, EDGE_GAP), Math.max(EDGE_GAP, window.innerHeight - SIZE - EDGE_GAP));

interface FloatingMascotProps {
  hidden: boolean;
  status: BackendStatus;
  onOpen: () => void;
  buttonRef?: Ref<HTMLButtonElement>;
}

export function FloatingMascot({ hidden, status, onOpen, buttonRef }: FloatingMascotProps) {
  const { localStore, mascotSrc } = useEnv();
  const [bottom, setBottom] = useStoredState(localStore, "mascot-bottom", DEFAULT_BOTTOM, isNumber);
  const [dragBottom, setDragBottom] = useState<number | null>(null);
  const drag = useRef<{ startY: number; startBottom: number; moved: boolean } | null>(null);
  const suppressClick = useRef(false);

  const onPointerDown = (event: PointerEvent<HTMLButtonElement>) => {
    if (event.button !== 0) return;
    drag.current = { startY: event.clientY, startBottom: clampBottom(bottom), moved: false };
    event.currentTarget.setPointerCapture(event.pointerId);
  };

  const onPointerMove = (event: PointerEvent<HTMLButtonElement>) => {
    const current = drag.current;
    if (!current) return;
    const delta = current.startY - event.clientY;
    if (!current.moved && Math.abs(delta) < DRAG_THRESHOLD) return;
    current.moved = true;
    setDragBottom(clampBottom(current.startBottom + delta));
  };

  const onPointerUp = (event: PointerEvent<HTMLButtonElement>) => {
    const current = drag.current;
    drag.current = null;
    if (!current?.moved) return;
    suppressClick.current = true; // the click that ends a drag must not open the dashboard
    setBottom(clampBottom(current.startBottom + current.startY - event.clientY));
    setDragBottom(null);
  };

  const onClick = () => {
    if (suppressClick.current) {
      suppressClick.current = false;
      return;
    }
    onOpen();
  };

  return (
    <div
      className={`lt-floating ${hidden ? "is-hidden" : ""} ${dragBottom !== null ? "is-dragging" : ""}`}
      style={{ bottom: clampBottom(dragBottom ?? bottom) }}
      inert={hidden}
    >
      <Mascot
        ref={buttonRef}
        src={mascotSrc}
        status={status}
        variant="floating"
        label="Open LeetTracker"
        aria-expanded={false}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={() => {
          drag.current = null;
          setDragBottom(null);
        }}
        onClick={onClick}
      />
      <span className="lt-floating__hint" aria-hidden="true">
        LeetTracker
      </span>
    </div>
  );
}
