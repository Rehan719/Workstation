// G190 (FU-3610) - THE ONE PLACE THE HELP IS DRAWN, over every page of the app, a child's too (App.tsx mounts it once,
// outside everything else). Words heard plainly open it as a dialog: focus moves to it, a screen reader says it, and it closes
// on its button or Escape. Words that may be about something else, and a search still being typed, get the same help as a panel
// at the top that takes no focus and is announced. Every number and step is the server's (the reviewed route's); the text is
// at the page's ordinary size, and it scrolls inside itself at 320 px and at 200% text.
import React, { useEffect, useRef, useState } from 'react';
import { closeHelp, helpNow, onHelp, type Help } from '../lib/helpFirst';
import { urgentPlaceSaid, urgentSourceSaid } from './UrgentRoutes';
import { Dialog } from './ui/Dialog';

const button = 'min-h-11 px-4 py-2 rounded-lg border border-strong bg-surface-raised text-ink text-base font-semibold';

function Words({ help, first }: { help: Help; first?: React.Ref<HTMLDivElement> }) {
  return (
    <div ref={first} tabIndex={-1} data-testid="help-first-words" className="space-y-3 text-base text-ink break-words focus:outline-none">
      {help.first.map(s => <p key={s} data-testid="help-first-step" className="font-bold">{s}</p>)}
      {help.route && <p data-testid="help-first-route">{help.route.route}</p>}
      {help.statement && <p data-testid="help-first-statement">{help.statement}</p>}
      {help.said.map(s => <p key={s}>{s}</p>)}
      {help.routes.map(r => (
        <div key={r.id} className="space-y-1">
          <ul className="list-disc ml-5 space-y-1">
            {r.places.filter(p => (p.number || p.link) && p.name !== p.number).map(p => (
              <li key={`${p.nation}|${p.name}`} data-testid="help-first-place">
                {p.link ? <a href={p.link} target="_blank" rel="noreferrer" className="underline text-info">{urgentPlaceSaid(p)}</a>
                  : urgentPlaceSaid(p)}
              </li>
            ))}
            {r.northern_ireland?.first && <li data-testid="help-first-ni">Northern Ireland: {r.northern_ireland.first.text}</li>}
          </ul>
          {r.steps_for && <p>{r.steps_for}</p>}
          {r.not_read_said && <p className="text-ink-secondary">Not read: {r.not_read_said}.</p>}
          <p className="text-ink-secondary">Read: {r.sources.map(urgentSourceSaid).join('; ')}.</p>
        </div>
      ))}
      {help.nobody_told && <p>{help.nobody_told}</p>}
      {help.awaiting && <p data-testid="help-first-awaiting" className="text-ink-secondary">{help.awaiting}</p>}
    </div>
  );
}

export function HelpFirst() {
  const [now, setNow] = useState(helpNow());
  const words = useRef<HTMLDivElement>(null);
  useEffect(() => onHelp(() => setNow(helpNow())), []);
  //  the next person at this device is never shown that the last one was given help (lib/auth.ts says who is signed in changed)
  useEffect(() => { window.addEventListener('ws:identity', closeHelp); return () => window.removeEventListener('ws:identity', closeHelp); }, []);
  const plain = !!now && now.help.level === 'first' && !now.typing;
  //  a browser opens a dialog with its first control focused, and Dialog keeps that; here focus goes to the words
  useEffect(() => { if (plain) words.current?.focus(); }, [plain, now]);
  //  the region is on the page before it says anything: a screen reader says what is put into it, not a region that arrives
  const said = <p role="status" className="sr-only" data-testid="help-first-said">
    {now && !plain ? [`${now.help.heading}.`, ...now.help.first].join(' ') : ''}</p>;
  if (!now) return said;
  const { help } = now;
  if (plain) {
    return (
      <Dialog open onClose={closeHelp} title={help.heading} hideTitle initialFocusRef={words} data-testid="help-first"
        panelClassName="w-full max-w-2xl max-h-[85vh] !mt-4 rounded-xl border border-danger bg-surface">
        <div className="overflow-y-auto p-4 sm:p-6 space-y-4">
          <p aria-hidden="true" className="text-lg font-bold text-danger">{help.heading}</p>
          <Words help={help} first={words} />
          <button type="button" data-testid="help-first-close" onClick={closeHelp} className={button}>Close and go back to the page</button>
        </div>
      </Dialog>
    );
  }
  return (<>
    {said}
    <section data-testid="help-first-beside" aria-label={help.heading}
      className="fixed top-0 inset-x-0 z-[120] mx-auto w-full max-w-2xl max-h-[45vh] overflow-y-auto rounded-b-xl border border-danger bg-surface p-4 space-y-3 shadow-lg">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-bold text-danger">{help.heading}</h2>
        <button type="button" data-testid="help-first-beside-close" onClick={closeHelp} className={button}>Close</button>
      </div>
      <Words help={help} />
    </section>
  </>);
}

export default HelpFirst;
