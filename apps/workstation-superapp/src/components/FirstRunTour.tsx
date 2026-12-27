import React, { useCallback, useEffect, useRef, useState } from 'react';
import Joyride, { type CallBackProps, type Step } from 'react-joyride';
import { silenceIsRight } from './ReadFailures';   // W961 (FU-1181)
import { openPage } from '../lib/auth';   // G185

// §2/§9 (W-tour) - the first-run onboarding: it runs once for a new visitor (the browser's flag, try/caught), and
// Settings' "Take the tour" starts it again (the ws:start-tour event).
//
// W2407 first-impression pass (2026-12-05; the Owner's check, E) - THE TOUR STAYS CLEAR OF THE TOP BAR. It opened on a
// page with no element of its first step's class, and its tooltip and overlay lay over the top bar, the Appearance
// button among them, until it was closed. Now its welcome is a centred card, no overlay covers the page (the top bar's
// controls take a click while it runs), the step on the audit button opens below that button, Escape closes the tour
// at any step (marked seen, as Skip does), and focus goes back to where it was when the tour began. Its words name
// the Owner's sections and the palette (lib/navRegistry.ts), as the sidebar now draws them; App.tsx writes them.
//
// W2701 (an adviser demo; the Owner, 5 Dec 2026) - THE TOUR CLOSES ON ITS FIRST DISMISSAL. The tooltip's close button
// moved to the next step (the library's continuous tour), so a person who dismissed the welcome met two more cards;
// it now ends the tour, marked seen, as Skip and Escape do. No tooltip flips from the side its step names, so the
// step on the audit button stays below the top bar and never over the Appearance button beside it.
export const TOUR_SEEN = 'ws_tour_seen_v1';

//  Review 1 (2026-12-05): on a narrow or short window (a phone, a small laptop window) a step anchored to a control
//  was drawn half off the screen (at 320 and 375 px the audit button's step ran past the right edge, its Next and close
//  out of view) or, on a short window, over the top bar. There every step is a centred card, and every card is at most
//  the window's height less a top bar's room above and below it (it scrolls inside itself), so it never covers the top
//  bar and its buttons stay in view.
export const NARROW_TOUR = '(max-width: 767px), (max-height: 559px)';
export const TOUR_CARD = { maxHeight: 'calc(100vh - 192px)', overflowY: 'auto' as const };
//  after W2702 (2026-12-06) - the tour's Next button wore the tour library's default red under white text (3.94:1, under
//  4.5:1; PR 473's appearance check); it wears the design system's accent and its own ink instead
export const TOUR_NEXT = { backgroundColor: 'rgb(var(--ws-accent))', color: 'rgb(var(--ws-accent-ink))' };
//  G62b (FU-2240) - THE TOUR IN THE TOKEN COLOURS. The card was the library's white in both themes, its Back button and
//  the arrow in the library's red (under 4.5:1 on the white card: W2403's appearance smoke). The card is the surface,
//  its words the ink, Back the ink, the arrow the surface and the library's primary the accent, in either theme.
export const TOUR_THEME = { backgroundColor: 'rgb(var(--ws-surface))', textColor: 'rgb(var(--ws-ink))',
  arrowColor: 'rgb(var(--ws-surface))', primaryColor: 'rgb(var(--ws-accent))' };
export const TOUR_BACK = { color: 'rgb(var(--ws-ink))' };
const narrowNow = (): boolean => {
  try { return typeof window.matchMedia === 'function' && window.matchMedia(NARROW_TOUR).matches; } catch { return false; }
};

//  G176 (FU-3489) - a stranger who comes to complain about their data, and is shown a key once, meets no welcome card over
//  it. The tour is not marked seen: another page still starts it.
//  review 2: nor on the sign-in page, where a stranger is sent first: on a phone the card lay over the link to that page.
const plain = (at: string): string => at.replace(/\/+$/, '').toLowerCase();
export const atDataComplaint = (at: string): boolean => plain(at) === '/data-complaint';
export const noTourHere = (): boolean =>
  openPage(window.location.pathname) || atDataComplaint(window.location.pathname) || plain(window.location.pathname) === '/login';

export const FirstRunTour: React.FC<{ steps: Step[] }> = ({ steps }) => {
  const [run, setRun] = useState(false);
  const before = useRef<HTMLElement | null>(null);

  const start = useCallback(() => {
    before.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setRun(true);
  }, []);
  const finish = useCallback(() => {
    setRun(false);
    try { localStorage.setItem('ws_tour_seen_v1', '1'); } catch { silenceIsRight('with no browser storage the tour may show again on a later load, and nothing else is affected')(); }
    const el = before.current;
    before.current = null;
    if (el && el.isConnected) el.focus();
  }, []);

  useEffect(() => {
    try {
      //  G185 - on the two pages open without an account the tour never starts by itself: it covered the form a person
      //  reports a barrier with. It waits for the next load of another page
      if (!localStorage.getItem('ws_tour_seen_v1') && !noTourHere()) start();
    } catch { silenceIsRight('with no browser storage the tour is skipped rather than shown on every load')(); }
    window.addEventListener('ws:start-tour', start);
    return () => window.removeEventListener('ws:start-tour', start);
  }, [start]);

  useEffect(() => {
    if (!run) return undefined;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.preventDefault(); finish(); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [run, finish]);

  const shown: Step[] = run && narrowNow() ? steps.map(s => ({ ...s, placement: 'center' as const })) : steps;

  const onTour = (data: CallBackProps) => {
    if (data.status === 'finished' || data.status === 'skipped' || data.action === 'close') finish();   // W2701
  };

  return (
    <Joyride steps={shown} run={run} callback={onTour} continuous showProgress showSkipButton disableOverlay
      disableCloseOnEsc floaterProps={{ disableFlip: true }} styles={{ options: TOUR_THEME, tooltip: TOUR_CARD, buttonNext: TOUR_NEXT, buttonBack: TOUR_BACK }} />
  );
};

export default FirstRunTour;
