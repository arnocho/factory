import { useEffect, useRef } from 'react';

// The boxes open above the page (the new-ticket box, a confirmation), the last opened on top.
// Escape closes the top one and nothing else: one layer per press.
const layers: { current: () => void }[] = [];
let listening = false;

function onKey(e: KeyboardEvent): void {
  if (e.key !== 'Escape') return;
  const top = layers.at(-1);
  if (!top) return;
  e.stopImmediatePropagation();
  top.current();
}

/** While `open` holds, Escape calls `close` when this box is the top one, and reaches nothing behind it. */
export function useEscape(open: boolean, close: () => void): void {
  const latest = useRef(close);
  latest.current = close;
  useEffect(() => {
    if (!open) return;
    if (!listening) {
      document.addEventListener('keydown', onKey, true);
      listening = true;
    }
    layers.push(latest);
    return () => {
      const i = layers.indexOf(latest);
      if (i !== -1) layers.splice(i, 1);
    };
  }, [open]);
}
