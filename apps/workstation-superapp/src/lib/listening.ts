import { useEffect, useRef, useSyncExternalStore } from 'react';

//  W1918 review 2 (P6.9 clause 3: "never shown during a recording or a recitation score") - WHETHER A RECORDING OR A
//  SCORE IS ON THE PAGE NOW. The recorder (HearYourself: asking for the microphone, recording, or holding a take) and
//  recitation scoring (sending a take, or showing its findings) each say so here while it lasts; a view that teaches and
//  must never sit beside an assessment (the articulation view) reads it and closes until both have stopped (the recorder
//  through the studio's onBusy callback, so HearYourself itself imports nothing new: test_w1775's pin). It holds
//  only who is on (a tab-local name per mounted part), never a recording, a score or anything about the learner.
const on = new Set<string>();
const subs = new Set<() => void>();
let seq = 0;

function tell() { subs.forEach(f => f()); }

/** Say that one part of the page is (or no longer is) recording, holding a take, or showing a score. */
export function markListening(who: string, now: boolean): void {
  const had = on.has(who);
  if (now) on.add(who); else on.delete(who);
  if (had !== now) tell();
}

/** Whether any part of the page is recording, holding a take, or showing a score right now. */
export function listeningNow(): boolean {
  return on.size > 0;
}

function subscribe(f: () => void) { subs.add(f); return () => { subs.delete(f); }; }

/** The hook a teaching view reads: true while a recording or a score is on the page. */
export function useListening(): boolean {
  return useSyncExternalStore(subscribe, listeningNow, listeningNow);
}

/** The hook a recorder or a scorer calls: marks this mounted part on while `now`, and off when it goes. */
export function useMarkListening(now: boolean): void {
  const id = useRef('');
  if (!id.current) { seq += 1; id.current = `part-${seq}`; }
  useEffect(() => {
    markListening(id.current, now);
    return () => markListening(id.current, false);
  }, [now]);
}
