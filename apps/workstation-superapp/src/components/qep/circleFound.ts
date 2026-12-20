import { useEffect, useState } from 'react';

// W2407 first-impression pass (2026-12-05; the Owner's check, D2) - WHAT THE CIRCLE'S ONE READ FOUND, for the panels
// that read the circle too. The circle's routes answer 404 "You are in no circle on this platform" to an account in no
// circle; the Quran studio asked four of them (the circle, its teaching, its total and its events) and the browser
// logged each 404. CirclePanel reads the circle and says here what it found: 'unread' while it reads, then 'none' (the
// 404), 'in', or 'other' (a hold or a refusal, which each panel says as before). CircleTeaching and Competitions read
// it when they would ask: never for 'unread' or 'none'. Where no CirclePanel is mounted it stays 'other', and they ask
// as they always did.
export type CircleFound = 'unread' | 'none' | 'in' | 'other';

let found: CircleFound = 'other';
const heard = new Set<() => void>();

export function circleFoundNow(): CircleFound {
  return found;
}

export function setCircleFound(f: CircleFound): void {
  found = f;
  heard.forEach(h => h());
}

/** Whether a panel that reads the circle asks it now. */
export function circleAsks(f: CircleFound): boolean {
  return f === 'in' || f === 'other';
}

export function useCircleFound(): CircleFound {
  const [f, setF] = useState<CircleFound>(found);
  useEffect(() => {
    const h = () => setF(found);
    heard.add(h);
    h();
    return () => { heard.delete(h); };
  }, []);
  return f;
}

// G51 (FU-2907, the Owner's ruling of 20 Dec: "Build them now") - THE CIRCLE BEING VIEWED. An educator who leads more
// than one circle (hold H11, shown for review) picks one on the circle page; the choice is held for this browser
// session only (sessionStorage, or the page's memory where storage is refused) and is only ever an id the server's own
// answer listed as the educator's (CirclePanel drops a choice the server answers as none). The panels that read the
// circle name it (circle_id, or "circle" in a body); the server answers another's id as none, so nothing here widens
// what an account may read. A learner is in one circle and never picks.
const VIEWED_KEY = 'qep.circle.viewed';
let viewed: string | null = null;
let viewedRead = false;

export function viewedCircle(): string | null {
  if (!viewedRead) {
    viewedRead = true;
    try { viewed = window.sessionStorage.getItem(VIEWED_KEY); } catch { viewed = null; }
  }
  return viewed;
}

export function setViewedCircle(id: string | null): void {
  viewed = id;
  viewedRead = true;
  try {
    if (id) window.sessionStorage.setItem(VIEWED_KEY, id);
    else window.sessionStorage.removeItem(VIEWED_KEY);
  } catch {
    viewed = id;   // storage refused (a private window, blocked site data): the choice is held in the page's memory only
  }
  heard.forEach(h => h());
}

/** The url with the circle being viewed named (circle_id), or as it was when none is picked. */
export function withCircle(url: string): string {
  const c = viewedCircle();
  return c ? `${url}${url.includes('?') ? '&' : '?'}circle_id=${encodeURIComponent(c)}` : url;
}

/** A body with the circle being viewed named ("circle"), or as it was when none is picked. */
export function bodyWithCircle<T extends object>(body: T): T & { circle?: string } {
  const c = viewedCircle();
  return c ? { ...body, circle: c } : body;
}

export function useViewedCircle(): string | null {
  const [v, setV] = useState<string | null>(viewedCircle());
  useEffect(() => {
    const h = () => setV(viewedCircle());
    heard.add(h);
    h();
    return () => { heard.delete(h); };
  }, []);
  return v;
}
