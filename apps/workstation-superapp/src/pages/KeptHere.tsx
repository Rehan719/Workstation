// G185 (FU-3513) - WHAT THIS BROWSER KEEPS, for anyone, with or without an account (lib/auth.ts OPEN_PAGES). Every item
// is drawn from the measured facts (agentic_core/kept_here.py writes lib/keptHere.generated.ts from
// docs/PRIVACY_FACTS.json), in plain words: what it is, what it is for and when it goes. One button clears all of it.
// The page asks the server for nothing, and says nothing of what any law asks.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { AskPerson } from '../components/AskPerson';
import { KeepRecents } from '../components/KeepRecents';
import { clearKept, holdsNow } from '../lib/clearKept';
import { KEPT_HERE } from '../lib/keptHere.generated';

export const CLEAR_WORDS = 'clear it';
type Held = Record<string, boolean | null>;
const names = (items: { name: string }[]) => items.map(i => i.name).join('; ');

export const KeptHere: React.FC = () => {
  const [held, setHeld] = useState<Held>({});
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [said, setSaid] = useState('');
  const read = useCallback(async () => {
    const now: Held = {};
    for (const i of KEPT_HERE) now[i.key] = await holdsNow(i);
    setHeld(now);
  }, []);
  useEffect(() => {
    void read();
    const again = () => { void read(); };
    window.addEventListener('ws:user-prefs', again);
    window.addEventListener('ws:identity', again);
    return () => { window.removeEventListener('ws:user-prefs', again); window.removeEventListener('ws:identity', again); };
  }, [read]);

  //  review 2 - the button and the question replace each other: the keyboard goes with them, or it is lost at the top
  const box = useRef<HTMLDivElement>(null);
  const moved = useRef(false);
  useEffect(() => {
    if (!moved.current || busy) return;
    moved.current = false;
    const to = box.current?.querySelector<HTMLElement>(asking ? '[role="dialog"]' : '[data-testid="kept-clear"]');
    if (asking) to?.setAttribute('tabindex', '-1');       // the question itself, so that it is read out before its buttons
    to?.focus();
  }, [asking, busy]);

  const choose = async (id: string) => {
    moved.current = true;
    setAsking(false);
    if (id !== 'clear') return;
    setBusy(true); setSaid('');
    const { left, unread } = await clearKept();
    await read();
    setBusy(false);
    setSaid([left.length ? `Still here, and not cleared: ${names(left)}. Your browser's own settings can clear them.`
                         : 'Cleared. If you were signed in, you are signed out in this browser.',
             unread.length ? `Asked to go, but this browser does not let the page check: ${names(unread)}.` : ''].filter(Boolean).join(' '));
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6 pb-24">
      <header className="space-y-3">
        <h1 className="text-2xl md:text-3xl font-black tracking-tight text-ink">What this browser keeps</h1>
        <p className="text-sm text-ink-secondary">While you use this platform, it keeps a few things in this browser, on this
          device. This page lists every one of them. You can read it without an account.</p>
      </header>

      <Card className="p-5 space-y-3">
        <h2 className="text-lg font-black text-ink">Clear it all</h2>
        <p className="text-sm text-ink-secondary">This clears everything on the list from this browser, except the one
          cookie, which goes by itself. It does not delete
          your account, or what the platform keeps for your account.</p>
        <div ref={box}>{asking
          ? <AskPerson question="Clear everything this platform keeps in this browser?" kind="confirmation"
              options={[
                { id: 'keep', label: 'Keep it', differs: 'Nothing changes.', undo: 'Nothing to undo.', recommended: true },
                { id: 'clear', label: 'Clear it', differs: 'You are signed out here, and everything on the list goes, except the one cookie, which goes by itself. Words you are typing, and learning progress you marked offline that has not been sent, go too.',
                  undo: 'It cannot be undone.' }]}
              typeBack={{ optionId: 'clear', text: CLEAR_WORDS, label: `Type "${CLEAR_WORDS}" to clear it` }} onChoose={id => { void choose(id); }} />
          : <Button type="button" data-testid="kept-clear" disabled={busy} onClick={() => { setSaid(''); moved.current = true; setAsking(true); }}
              className="bg-accent text-accent-ink text-sm">{busy ? 'Clearing' : 'Clear what is kept here'}</Button>}</div>
        <p role="status" data-testid="kept-said" className="text-sm font-semibold text-ink">{said}</p>
      </Card>

      <Card className="p-5 space-y-3">
        <h2 className="text-lg font-black text-ink">A choice that is yours</h2>
        <KeepRecents />
      </Card>

      <section aria-labelledby="kept-list" className="space-y-3">
        <h2 id="kept-list" className="text-lg font-black text-ink">The list</h2>
        <ul className="space-y-3">
          {KEPT_HERE.map(i => (
            <li key={`${i.kind}:${i.key}`} data-testid="kept-item" data-kept={i.key}
              className="rounded-xl border border-subtle bg-surface p-4 space-y-1">
              <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                <h3 className="text-base font-bold text-ink">{i.name}</h3>
                <span data-testid="kept-now" className="text-xs text-ink-muted">
                  {!(i.key in held) ? 'Checking' : held[i.key] === null ? 'This page cannot see whether it is here'
                    : held[i.key] ? 'Here now' : 'Not here now'}</span>
              </div>
              <p className="text-sm text-ink-secondary">{i.what}</p>
              <p className="text-sm text-ink-secondary">{i.goes}</p>
            </li>
          ))}
        </ul>
      </section>

      <p className="text-sm text-ink-secondary">Your browser also keeps its own copies of pages and pictures to open them
        faster. Its settings can clear those.</p>
    </div>
  );
};
