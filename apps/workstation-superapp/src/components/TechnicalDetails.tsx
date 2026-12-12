// W1257 - THE PLAIN-LANGUAGE VIEW (the Owner's acceptance of 2026-11-22: "a plain-language view: a details toggle hides
// the technical labels"). The Owner's live test of 2026-11-27 found wording a newcomer cannot follow, or that alarms:
// "§10 BAR: 0 MEASURED · 1 ATTESTED ...", "DETERMINISTIC FLOOR ACTIVE", "POLLING EVERY 10S — LIVE SSE UNAVAILABLE (AUTH
// MODE OR STREAM ERROR)" and the lens names shown bare.
//
// One setting, "Show technical details", off unless the person turns it on, remembered in this browser (localStorage,
// under TECHNICAL_DETAILS_KEY) and shared by every page: the header carries its one switch, and every <Technical>
// wrapper on every page follows it at once. A page says the same thing in plain words beside the wrapper, so turning
// the details off hides labels and never the fact. When the browser refuses storage, the choice holds for this visit.
import React, { useLayoutEffect, useState } from 'react';
import { LENS_GLOSS } from '../lib/plainWords';

export const TECHNICAL_DETAILS_KEY = 'ws:technical-details';
const CHANGED = 'ws:technical-details';

//  the choice made on this visit when the browser refused to store it (null: storage holds the choice)
let keptHere: boolean | null = null;

/** Whether "Show technical details" is on in this browser. Off unless the person turned it on. */
export function readTechnicalDetails(): boolean {
  if (keptHere !== null) return keptHere;
  try { return window.localStorage.getItem(TECHNICAL_DETAILS_KEY) === 'on'; } catch { return false; }
}

/** Turns "Show technical details" on or off for every page, and remembers it in this browser. */
export function setTechnicalDetails(on: boolean): void {
  try { window.localStorage.setItem(TECHNICAL_DETAILS_KEY, on ? 'on' : 'off'); keptHere = null; } catch { keptHere = on; }
  window.dispatchEvent(new CustomEvent<boolean>(CHANGED, { detail: on }));
}

//  W479 - the listeners are attached in a layout effect, which runs in the same commit that puts the wrapper on the
//  page. In a passive effect (useEffect, and useSyncExternalStore's own subscription in React 18) they were attached
//  a task later, so a change made in that gap (a page whose status arrived outside act, then the switch turned off)
//  reached no listener, and the technical label stayed on screen until the next change. The setting is read again
//  once listening, for a change made between rendering and the commit.
/** The setting, followed as it changes: on this page, on another page, and in another tab of this browser. */
export function useTechnicalDetails(): [boolean, (on: boolean) => void] {
  const [on, setOn] = useState<boolean>(readTechnicalDetails);
  useLayoutEffect(() => {
    const changed = () => setOn(readTechnicalDetails());
    const stored = (e: StorageEvent) => { if (e.key === TECHNICAL_DETAILS_KEY) changed(); };
    window.addEventListener(CHANGED, changed);
    window.addEventListener('storage', stored);
    changed();
    return () => { window.removeEventListener(CHANGED, changed); window.removeEventListener('storage', stored); };
  }, []);
  return [on, setTechnicalDetails];
}

/** The one switch, in the header of every page. */
export const TechnicalDetailsToggle: React.FC = () => {
  const [on, set] = useTechnicalDetails();
  return (
    <button type="button" role="switch" aria-checked={on} aria-label="Show technical details"
      data-testid="technical-details-toggle" onClick={() => set(!on)}
      title={on ? 'Technical details are shown. Turn this off to see plain words only.'
                : 'Technical details are hidden. Turn this on to see the technical labels beside the plain words.'}
      className={`flex items-center gap-2 py-2 px-2.5 rounded-xl border transition-all ${on ? 'bg-slate-800 border-aura/40 text-aura' : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-white'}`}>
      <span aria-hidden="true" className={`relative w-7 h-4 rounded-full transition-colors ${on ? 'bg-aura/60' : 'bg-slate-700'}`}>
        <span className={`absolute top-0.5 w-3 h-3 rounded-full bg-white transition-all ${on ? 'left-3.5' : 'left-0.5'}`} />
      </span>
      <span className="text-[9px] font-black uppercase tracking-widest hidden lg:inline">Show technical details</span>
    </button>
  );
};

/** A technical label: hidden in the plain view, shown when "Show technical details" is on. */
export const Technical: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [on] = useTechnicalDetails();
  return on ? <>{children}</> : null;
};

/** A lens heading in plain words; the lens's own name is shown beside it only with technical details on. */
export const LensName: React.FC<{ heading: string; lens: string }> = ({ heading, lens }) => (
  <>
    {LENS_GLOSS[lens] ?? heading}
    <Technical><span className="ml-2 text-[10px] font-mono font-bold text-slate-500">· {heading.trim()}</span></Technical>
  </>
);
