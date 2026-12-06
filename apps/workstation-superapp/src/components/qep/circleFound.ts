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
