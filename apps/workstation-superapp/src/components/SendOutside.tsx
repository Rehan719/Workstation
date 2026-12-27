import React, { useEffect, useRef, useState } from 'react';
import { dropBox, holdBox, outcomeOf, providerName, useSendState, type Box } from '../lib/sendOutside';

// G181 (FU-9752) - THE ONE TICK BOX. The Owner's ruling of 27 December 2026: asked "Should text that people type go to an
// outside AI only when they tick that request as OK to send?", they said "Yes, tick each request".
//
// It stands beside the button that sends the request. It is not there at all unless an outside AI is turned on and a tick
// could send something (lib/sendOutside.ts, read from the server); a child's account is never told that it could. It
// starts unticked, and unticks as its request goes, so each request is asked about on its own. After the answer it says
// whether anything left. The server holds the rule: a page without this box sends nothing outside.
export const tickLabel = (to: string): string =>
  `OK to send this request to ${to}, an AI service outside this platform`;
export const unticked = (to: string): string =>
  `Not ticked: the platform answers this itself, and nothing you type here goes to ${to}. If you tick it, what you type `
  + 'here is sent, with your saved profile and any saved work this page adds to it. What you asked before is not sent. '
  + 'Please leave out other people\'s details.';
export const ticked = (to: string): string =>
  `Ticked for this one request: it may be sent to ${to}, more than once if it takes several steps. The next request asks `
  + 'again. Some things stay here even so, such as anything about health, religion, children or a named person.';
//  the same, for the message box that stands at the foot of every page, where a phone has little room
export const untickedShort = (to: string): string =>
  `Not ticked: it is answered here and nothing goes to ${to}. Ticked: this message is sent, with your saved profile. Leave out `
  + 'other people\'s details.';
export const tickedShort = (to: string): string =>
  `Ticked for this one message: it may be sent to ${to}, with your saved profile. Some things stay here even so.`;
export const NOT_TICKED_AFTER = 'Nothing you typed in that request left the platform: it was not ticked.';
export const wentSaid = (to: string[]): string =>
  `That request was sent outside the platform, to ${to.map(providerName).join(' and ')}, because you ticked it.`;
export const stayedSaid = (why: string | null): string =>
  `Nothing of that request left the platform, though you ticked it${why ? `: ${why.replace(/^not sent: /, '')}` : ''}.`;
export const NOT_KNOWN = 'You ticked that request. Whether it was sent could not be read, so take it that it may have been.';

export const SendOutside: React.FC<{
  /** the routes this form's request goes to, as the server writes them ("/api/v1/projects/{project_id}/run") */
  doors: string[];
  testId?: string;
  /** given where another form for the same route can stand on the page: its request carries fromBox(name) */
  name?: string;
  /** where there is little room: the shorter words */
  short?: boolean;
  /** Education: the same one tick also says this (components/AdultLearnersConfirm.tsx) */
  alsoSays?: string;
  /** Education: its own words about the tick, said with the others */
  more?: (ticked: boolean) => string;
  /** Education: the form's own copy of the tick. The form clears it as its request goes; the box follows */
  held?: boolean;
  /** what a form reads to put the tick in its own body too; the box unticks itself as the request goes */
  onChange?: (ticked: boolean) => void;
}> = ({ doors, testId = 'send-outside', name, short, alsoSays, more, held, onChange }) => {
  const now = useSendState();
  const mine = doors.filter(d => now.doors.includes(`POST ${d}`));
  const doorsKey = mine.join(' ');
  const [on, setOn] = useState(false);
  const [after, setAfter] = useState('');
  const key = useRef(Symbol('send-outside'));
  const box = useRef<Box | null>(null);
  const tell = useRef(onChange);
  tell.current = onChange;
  const shown = now.possible && mine.length > 0;

  useEffect(() => {
    const k = key.current;
    let gone = false;
    setOn(false);
    tell.current?.(false);
    if (!shown) { dropBox(k); return undefined; }
    let turn = 0;
    const b: Box = {
      name, doors: doorsKey.split(' '), ticked: false,
      taken: mark => {
        turn += 1;
        const mineNow = turn;
        setOn(false);
        tell.current?.(false);
        setAfter(mark ? '' : NOT_TICKED_AFTER);
        if (mark) {
          void outcomeOf(mark, () => gone || mineNow !== turn).then(o => {
            if (gone || mineNow !== turn) return;
            setAfter(!o ? NOT_KNOWN : o.sent_to.length ? wentSaid(o.sent_to) : stayedSaid(o.why));
          });
        }
      },
    };
    box.current = b;
    holdBox(k, b);
    return () => { gone = true; box.current = null; dropBox(k); };
  }, [shown, doorsKey, name, alsoSays]);

  //  the form gave its copy up: the request has gone (this waits until it has, so the request keeps its tick)
  useEffect(() => {
    if (held !== false || !on) return undefined;
    const t = setTimeout(() => { if (box.current) box.current.ticked = false; setOn(false); }, 0);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [held]);

  if (!shown) return null;
  const to = providerName(now.to);
  const change = (v: boolean): void => {
    if (box.current) box.current.ticked = v;
    setOn(v);
    onChange?.(v);
  };
  return (
    <div data-testid={testId} className="w-full rounded-xl border border-subtle bg-overlay/60 p-3 space-y-1 max-w-2xl text-left">
      <label className="flex items-start gap-2 cursor-pointer select-none">
        <input type="checkbox" checked={on} onChange={e => change(e.target.checked)}
          data-testid={`${testId}-box`} aria-describedby={`${testId}-said`} className="accent-highlight w-4 h-4 mt-0.5 shrink-0" />
        <span className="text-xs font-bold text-ink-secondary leading-relaxed">
          {tickLabel(to)}{alsoSays && <>. <span data-testid={`${testId}-also`}>{alsoSays}</span></>}
        </span>
      </label>
      <p id={`${testId}-said`} data-testid={`${testId}-said`} className="text-xs text-ink-muted leading-relaxed">
        {short ? (on ? tickedShort(to) : untickedShort(to)) : on ? ticked(to) : unticked(to)}{more && ` ${more(on)}`}
      </p>
      <p role="status" data-testid={`${testId}-after`} className="text-xs font-bold text-ink-secondary leading-relaxed empty:hidden">{after}</p>
    </div>
  );
};
