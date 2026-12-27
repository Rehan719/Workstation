// G190 review 1 (FU-3610) - THE WAY TO HELP, ON EVERY PAGE, WAITING FOR NO WORD. The server hears words of distress in English
// only, and misses many, so the Shell draws this one quiet line above every page (the sign-in page too), whatever is typed:
// 999, and a button that opens the reviewed routes (GET /api/v1/support/help-now, public, answered while the platform is
// busy). 999 is written here, so it is read when nothing else can be. A child's own screens have the child's lines instead
// (pages/children/ChildMode.tsx). Nothing is sent, counted or kept when it is opened.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson } from '../lib/api';
import UrgentRoutes, { type UrgentRoute } from './UrgentRoutes';
import { Dialog } from './ui/Dialog';

export const LINE_999 = "If anyone's life is in danger now, call 999.";
export const WAYS = 'Ways to get help';
export const SHORT = 'Get help, 999 first';
interface Ways { routes: UrgentRoute[]; route: { route: string } | null; awaiting: string }

//  short: on a phone the line would take the page's room at large text, so there it is a button in the row of Menu and Output
export function HelpLine({ short = false }: { short?: boolean }) {
  const [open, setOpen] = useState(false);
  const [ways, setWays] = useState<Ways | null>(null);
  const [asking, setAsking] = useState(false);
  const first = useRef<HTMLParagraphElement>(null);
  //  a browser opens a dialog with its first control focused; here the 999 line is read first (as components/HelpFirst.tsx)
  useEffect(() => { if (open) first.current?.focus(); }, [open]);
  const show = () => {
    setOpen(true);
    if (ways || asking) return;
    setAsking(true);
    //  an answer that does not come leaves 999 and the box's own line (UrgentRoutes); it is asked again at the next opening
    apiJson<Ways>('/api/v1/support/help-now').then(setWays).catch(() => setWays(null)).finally(() => setAsking(false));
  };
  return (
    <div data-testid="help-line" lang="en" dir="ltr"
      className={short ? 'contents' : 'shrink-0 border-b border-subtle bg-surface px-3 py-1.5 text-sm text-ink-secondary'}>
      {!short && <>{LINE_999}{' '}</>}
      <button type="button" data-testid="help-line-open" onClick={show} aria-haspopup="dialog"
        className={short ? 'px-3 py-2 rounded-lg border border-strong bg-surface text-xs font-semibold text-ink' : 'underline font-semibold text-ink'}>
        {short ? SHORT : WAYS}</button>
      <Dialog open={open} onClose={() => setOpen(false)} title={WAYS} hideTitle initialFocusRef={first} data-testid="help-line-ways"
        panelClassName="w-full max-w-2xl max-h-[85vh] rounded-xl border border-strong bg-surface">
        <div className="overflow-y-auto p-4 sm:p-6 space-y-4 text-base text-ink break-words">
          <p aria-hidden="true" className="text-lg font-bold">{WAYS}</p>
          <p ref={first} tabIndex={-1} data-testid="help-line-999" className="font-bold focus:outline-none">{LINE_999}</p>
          {ways?.route && <p>{ways.route.route}</p>}
          {asking ? <p role="status">Reading the ways to get help.</p> : <UrgentRoutes routes={ways?.routes} />}
          {ways && <p className="text-ink-secondary">{ways.awaiting}</p>}
          <button type="button" data-testid="help-line-close" onClick={() => setOpen(false)}
            className="min-h-11 px-4 py-2 rounded-lg border border-strong bg-surface-raised text-ink text-base font-semibold">Close and go back to the page</button>
        </div>
      </Dialog>
    </div>
  );
}

export default HelpLine;
