// FU-3774 (W3544) - THE ONE PIECE THAT SAYS WHY AN ANSWER WAS NOT SENT TO AN OUTSIDE AI MODEL (lib/whyStayed.ts). The shell
// draws WhyStayedHere once, under whatever page is open; a page whose answers stand one by one (a conversation, a tool's
// form) can put WhyStayed beside one of them, and the shell then leaves that sentence to it.
import React, { useEffect, useSyncExternalStore } from 'react';
import { useLocation } from 'react-router-dom';

import { useSendState } from '../lib/sendOutside';
import { forgetWhys, useWhys, whysOf } from '../lib/whyStayed';

export const LEAD = 'Not sent to an outside AI model: ';

//  the sentences a page shows beside its own answer now
let beside: readonly string[] = [];
const readers = new Set<() => void>();
const setBeside = (next: readonly string[]): void => { beside = next; readers.forEach(r => r()); };

/** Beside one answer: `reply` is the answer, or the part of it that holds the reason. */
export const WhyStayed: React.FC<{ reply: unknown; testid: string; className?: string }> = ({ reply, testid, className }) => {
  const { on } = useSendState();
  const said = on ? whysOf(reply).join('; ') : '';
  useEffect(() => {
    if (!said) return undefined;
    const mine = said.split('; ');
    setBeside([...beside, ...mine]);
    return () => {
      const left = [...beside];
      mine.forEach(w => { const i = left.indexOf(w); if (i >= 0) left.splice(i, 1); });
      setBeside(left);
    };
  }, [said]);
  return said ? <p data-testid={testid} className={className ?? 'text-xs text-ink-muted px-1'}>{LEAD}{said}.</p> : null;
};

/** Drawn by the shell, at the foot of the page's own scrolling part, so it is in sight wherever the answer stands. */
export const WhyStayedHere: React.FC = () => {
  const { pathname } = useLocation();
  const whys = useWhys(pathname);
  const shown = useSyncExternalStore(cb => { readers.add(cb); return () => { readers.delete(cb); }; }, () => beside, () => beside);
  useEffect(() => forgetWhys, [pathname]);
  const left = whys.filter(w => !shown.includes(w));
  return (
    <div role="status" className="sticky bottom-0 z-10">
      {left.length > 0 && (
        <div data-testid="why-stayed" className="mt-4 flex items-start gap-3 rounded-lg border border-subtle bg-surface p-3">
          <div className="min-w-0 flex-1 text-sm text-ink-secondary">
            <p className="font-semibold">An answer on this page came from this platform. {LEAD.trim()}</p>
            <ul className="list-disc pl-5">{left.map(w => <li key={w}>{w}.</li>)}</ul>
          </div>
          <button type="button" data-testid="why-stayed-close" onClick={forgetWhys}
            className="min-h-6 shrink-0 text-sm text-accent underline">Close</button>
        </div>
      )}
    </div>
  );
};
