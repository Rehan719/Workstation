import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';

// W2404 (merged round D03, P11.8) - ONE LIVE REGION SAYS EVERY TOAST. A toast is feedback on the person's own act only
// (a notification - its kinds, its inbox, the bell - is the notification centre's, never a toast). `toast(msg)` keeps
// its signature and puts the message in one queue; <Toaster />, mounted once (components/AdaptiveUIProvider.tsx), draws
// the queue in an aria-live="polite" region, at 14px, in the page's case, each dismissible and gone after TOAST_MS.
// Where no <Toaster /> is mounted (a page rendered alone, as a test renders it), the first toast mounts the same region
// once at the end of the body and every later toast goes there: never an element built and styled by hand.

export const TOAST_MS = 5000;

type Item = { id: number; msg: string };
type Snapshot = { items: Item[]; mounted: number };

let items: Item[] = [];
let mounted = 0;   // how many <Toaster /> regions are mounted
let seq = 0;
let fallbackHost: Element | null = null;
const listeners = new Set<(s: Snapshot) => void>();

function emit(): void {
  const snap = { items, mounted };
  listeners.forEach(l => l(snap));
}

export function dismissToast(id: number): void {
  if (!items.some(t => t.id === id)) return;
  items = items.filter(t => t.id !== id);
  emit();
}

function useQueue(): Snapshot {
  const [snap, setSnap] = useState<Snapshot>({ items, mounted });
  useEffect(() => {
    listeners.add(setSnap);
    setSnap({ items, mounted });
    return () => { listeners.delete(setSnap); };
  }, []);
  return snap;
}

const Region = ({ show }: { show: boolean }) => {
  const { items: list } = useQueue();
  return (
    <div role="status" aria-live="polite" aria-atomic="false" data-testid="toast-region"
         className="fixed bottom-6 right-6 z-50 flex max-w-sm flex-col gap-2">
      {show && list.map(t => (
        <div key={t.id} data-workstation-toast=""
             className="flex items-start gap-3 rounded-xl border border-subtle bg-surface-raised px-4 py-3 text-sm text-ink shadow-2xl">
          <p className="min-w-0 flex-1 leading-normal">{t.msg}</p>
          <button type="button" onClick={() => dismissToast(t.id)} aria-label="Dismiss this message"
                  className="shrink-0 rounded-md px-1 text-ink-muted hover:text-ink">
            <span aria-hidden="true">×</span>
          </button>
        </div>
      ))}
    </div>
  );
};

/** the one region, mounted once beside the app's motion settings */
export const Toaster = () => {
  useEffect(() => {
    mounted += 1;
    emit();
    return () => { mounted -= 1; emit(); };
  }, []);
  return <Region show />;
};

/** the region a toast mounts once when no <Toaster /> is mounted; while one is, it is not drawn at all, so the page
 *  holds one live region (review 1 of D03: an empty second role="status" region was left in the page) */
const FallbackRegion = () => {
  const { mounted: n } = useQueue();
  return n === 0 ? <Region show /> : null;
};

function mountFallback(): void {
  if ((fallbackHost && fallbackHost.isConnected) || typeof document === 'undefined' || !document.body) return;
  document.body.insertAdjacentHTML('beforeend', '<div data-ws-toast-fallback=""></div>');
  const hosts = document.body.querySelectorAll('[data-ws-toast-fallback]');
  fallbackHost = hosts[hosts.length - 1] ?? null;
  if (fallbackHost) createRoot(fallbackHost).render(<FallbackRegion />);
}

export const toast = (msg: string): void => {
  const id = ++seq;
  items = [...items, { id, msg }];
  if (mounted === 0) mountFallback();
  emit();
  setTimeout(() => dismissToast(id), TOAST_MS);
};
