// G176 (FU-3489) - A COMPLAINT ABOUT HOW A PERSON'S DATA IS USED: open to anyone, with an account or without, signed in
// or not. The page says first where to go if someone is in danger, then takes the complaint, shows its reference and its
// key once, and reads back what happened to it. What it promises is the server's own words (GET
// /api/v1/support/data-complaints/about), so the page and the route cannot say different things. Nothing typed here is
// kept in the browser, the key is never put in an address, and every stored word is drawn as text.
import React, { useEffect, useRef, useState } from 'react';
import { Button, Card } from '@workstation/ui';
import UrgentRoutes, { UrgentRoute } from '../components/UrgentRoutes';
import { ApiError, apiJson, errorMessage } from '../lib/api';

const COMPLAINTS = '/api/v1/support/data-complaints';

type First = { said: string; routes: UrgentRoute[]; a_child: string; a_child_elsewhere: string; if_you_are_a_child: string; from_a_child?: string };
type Regulator = { said: string; page: string | null; name: string | null; read_on: string | null };
type About = {
  first: First; who_reads: string; what_happens: string[]; no_date: string; kept: string; contact_said: string;
  words_said: string; lost_key: string;
  regulator: Regulator; words_least: number; words_most: number; contact_most: number;
};
type Made = {
  reference: string; key: string; first: First; keep_these: string; what_happens: string[]; no_date: string;
  regulator: Regulator;
};
type Read = {
  reference: string; state: string; steps: { did: string; at: string; why?: string }[];
  answers: { at: string; outcome: string; answer: string }[]; no_date: string; regulator: Regulator;
};

const field = 'block w-full mt-1 bg-surface border border-subtle rounded-xl p-3 text-sm text-ink';
const small = 'text-xs text-ink-muted leading-relaxed break-words';
const h2 = 'text-lg font-black text-ink';
//  a refusal in the server's own sentence, without the status number a person cannot use (review 2)
const refusal = (e: unknown) => (e instanceof ApiError && e.detail ? e.detail : errorMessage(e));
export const day = (at: string) => `${at.slice(0, 10)} at ${at.slice(11, 16)} UTC`;

const FirstLines: React.FC<{ first: First }> = ({ first }) => (
  <section data-testid="data-complaint-first" aria-label="If someone is in danger" className="space-y-2">
    <p className="text-sm font-bold text-danger">{first.said}</p>
    <p data-testid="data-complaint-if-a-child" className="text-sm text-ink break-words">{first.if_you_are_a_child}</p>
    <p className="text-sm text-ink break-words">{first.a_child}</p>
    <p className={small}>{first.a_child_elsewhere}</p>
    {first.from_a_child && <p data-testid="data-complaint-from-child-mode" className="text-sm text-ink break-words">{first.from_a_child}</p>}
    <details>
      <summary className="text-sm text-ink underline cursor-pointer">Who to call, and where</summary>
      <div className="pt-2 break-words"><UrgentRoutes routes={first.routes} /></div>
    </details>
  </section>
);

const TheRegulator: React.FC<{ regulator: Regulator }> = ({ regulator }) => (
  <section data-testid="data-complaint-regulator" className="space-y-1">
    <h2 className={h2}>The regulator</h2>
    <p className="text-sm text-ink-secondary">{regulator.said}</p>
    {regulator.page && (
      <p className={small}>
        <a href={regulator.page} target="_blank" rel="noreferrer" className="underline text-info">
          The Information Commissioner's Office: {regulator.name}
        </a> (read on {regulator.read_on})
      </p>
    )}
  </section>
);

export const DataComplaint: React.FC = () => {
  const [about, setAbout] = useState<About | null>(null);
  const [aboutError, setAboutError] = useState('');
  const [words, setWords] = useState('');
  const [contact, setContact] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [made, setMade] = useState<Made | null>(null);
  const [copied, setCopied] = useState('');
  const [reference, setReference] = useState('');
  const [key, setKey] = useState('');
  const [reading, setReading] = useState(false);
  const [readError, setReadError] = useState('');
  const [read, setRead] = useState<Read | null>(null);
  const madeAt = useRef<HTMLHeadingElement>(null);
  const readAt = useRef<HTMLHeadingElement>(null);
  const formAt = useRef<HTMLHeadingElement>(null);
  const again = useRef(false);

  useEffect(() => {
    apiJson<About>(`${COMPLAINTS}/about`).then(setAbout).catch(e => setAboutError(errorMessage(e)));
  }, []);
  //  what changed is where a keyboard or a screen reader is taken
  useEffect(() => {
    if (made) madeAt.current?.focus();
    else if (again.current) { again.current = false; formAt.current?.focus(); }
  }, [made]);
  useEffect(() => { if (read) readAt.current?.focus(); }, [read]);

  const send = async (ev: React.FormEvent) => {
    ev.preventDefault();
    if (busy) return;
    setError('');
    setBusy(true);
    try {
      setMade(await apiJson<Made>(COMPLAINTS, {
        method: 'POST', body: { words, ...(contact.trim() ? { contact } : {}) },
      }));
      setWords(''); setContact(''); setCopied('');
    } catch (e) {
      setError(refusal(e));
    } finally {
      setBusy(false);
    }
  };

  const look = async (ev: React.FormEvent) => {
    ev.preventDefault();
    if (reading) return;
    setReadError(''); setRead(null);
    setReading(true);
    try {
      setRead(await apiJson<Read>(`${COMPLAINTS}/read`, { method: 'POST', body: { reference, key } }));
      setKey('');
    } catch (e) {
      setReadError(refusal(e));
    } finally {
      setReading(false);
    }
  };

  const copy = async () => {
    if (!made) return;
    try {
      await navigator.clipboard.writeText(`Reference: ${made.reference}\nKey: ${made.key}`);
      setCopied('Copied. Paste it somewhere only you can read.');
    } catch {
      setCopied('Your browser did not copy it. Select each one and copy it by hand.');
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-8 pb-24 pt-4 min-w-0">
      <header className="space-y-3">
        <h1 className="text-2xl @[480px]:text-3xl font-black text-ink break-words">Complain about how your data is used</h1>
        <p className="text-sm text-ink-secondary">
          For anyone: you do not need an account. Use it if you think this platform has used information about you wrongly.
        </p>
      </header>
      {aboutError && (
        <p role="alert" data-testid="data-complaint-about-error" className="text-sm text-danger font-bold">
          This page could not be read whole: {aboutError}. If anyone is in immediate danger, call 999 now.
        </p>
      )}
      {!about && !aboutError && <p className={small}>Reading…</p>}

      {made ? (
        <>
          <FirstLines first={made.first} />
          <Card className="p-5 space-y-3" data-testid="data-complaint-made">
            <h2 ref={madeAt} tabIndex={-1} className={h2}>We have your complaint</h2>
            <p className="text-sm font-bold text-warn">{made.keep_these}</p>
            <dl className="text-sm text-ink space-y-2">
              <div><dt className="font-bold">Reference</dt>
                <dd data-testid="data-complaint-reference" className="font-mono break-all">{made.reference}</dd></div>
              <div><dt className="font-bold">Key</dt>
                <dd data-testid="data-complaint-key" className="font-mono break-all">{made.key}</dd></div>
            </dl>
            <Button type="button" onClick={copy} className="bg-surface-raised text-ink text-sm">Copy both</Button>
            <p role="status" className={small}>{copied}</p>
            <h3 className="text-sm font-black text-ink">What happens next</h3>
            <ul className="list-disc ml-5 text-sm text-ink-secondary space-y-1">
              {made.what_happens.map(s => <li key={s}>{s}</li>)}
              <li>{made.no_date}</li>
            </ul>
            <Button type="button" onClick={() => { again.current = true; setMade(null); setCopied(''); }} className="bg-surface-raised text-ink text-sm">
              I have kept both. Make another complaint
            </Button>
          </Card>
          <TheRegulator regulator={made.regulator} />
        </>
      ) : about && (
        <>
          <FirstLines first={about.first} />
          <Card className="p-5 space-y-4">
            <h2 ref={formAt} tabIndex={-1} className={h2}>Make a complaint</h2>
            <p data-testid="data-complaint-who-reads" className="text-sm text-ink">{about.who_reads}</p>
            <form onSubmit={send} className="space-y-4" aria-label="Make a complaint">
              <label className="block text-sm font-bold text-ink">What happened, and what you want put right
                <textarea value={words} onChange={e => setWords(e.target.value)} rows={7} required
                  minLength={about.words_least} maxLength={about.words_most} autoComplete="off" dir="auto"
                  aria-describedby="data-complaint-words-help" className={`${field} font-normal`} />
              </label>
              <p id="data-complaint-words-help" className={small}>
                Up to {about.words_most} characters. {about.words_said}
              </p>
              <label className="block text-sm font-bold text-ink">How to reach you (optional)
                <input value={contact} onChange={e => setContact(e.target.value)} maxLength={about.contact_most}
                  autoComplete="off" dir="auto" aria-describedby="data-complaint-contact-help" className={`${field} font-normal`} />
              </label>
              <p id="data-complaint-contact-help" className={small}>{about.contact_said}</p>
              <Button type="submit" disabled={busy} className="bg-highlight text-accent-ink text-sm max-w-full !px-3">
                {busy ? 'Sending…' : 'Send the complaint'}
              </Button>
              {error && <p role="alert" data-testid="data-complaint-error" className="text-sm text-danger font-bold break-words">{error}</p>}
            </form>
            <h3 className="text-sm font-black text-ink">What happens next</h3>
            <ul data-testid="data-complaint-next" className="list-disc ml-5 text-sm text-ink-secondary space-y-1">
              {about.what_happens.map(s => <li key={s}>{s}</li>)}
              <li>{about.no_date}</li>
            </ul>
            <p data-testid="data-complaint-kept" className={small}>{about.kept}</p>
          </Card>
          <TheRegulator regulator={about.regulator} />
        </>
      )}

      <Card className="p-5 space-y-4">
        <h2 className={h2}>Read what happened to a complaint</h2>
        {about && (
          <details data-testid="data-complaint-lost-key">
            <summary className="text-sm text-ink underline cursor-pointer">I have lost my key</summary>
            <p className="text-sm text-ink-secondary pt-2">{about.lost_key}</p>
          </details>
        )}
        <form onSubmit={look} className="space-y-4" aria-label="Read a complaint">
          <label className="block text-sm font-bold text-ink">Reference
            <input value={reference} onChange={e => setReference(e.target.value)} required autoComplete="off" spellCheck={false}
              maxLength={40} className={`${field} font-mono font-normal`} />
          </label>
          <label className="block text-sm font-bold text-ink">Key
            <input value={key} onChange={e => setKey(e.target.value)} required autoComplete="off" spellCheck={false}
              maxLength={300} className={`${field} font-mono font-normal`} />
          </label>
          <Button type="submit" disabled={reading} className="bg-surface-raised text-ink text-sm">
            {reading ? 'Reading…' : 'Read it'}
          </Button>
          {readError && <p role="alert" data-testid="data-complaint-read-error" className="text-sm text-danger font-bold break-words">{readError}</p>}
        </form>
        {read && (
          <div data-testid="data-complaint-read" className="space-y-3">
            <h3 ref={readAt} tabIndex={-1} className="text-sm font-black text-ink break-words">{read.reference}: {read.state}</h3>
            <ol className="text-sm text-ink-secondary space-y-1">
              {read.steps.map((s, i) => <li key={i}>{day(s.at)}: {s.did}{s.why ? `. Why: ${s.why}` : ''}</li>)}
            </ol>
            {read.answers.map((a, i) => (
              <div key={i} data-testid="data-complaint-answer" className="border-t border-subtle pt-3 space-y-1">
                <p className="text-sm font-bold text-ink">
                  {i < read.answers.length - 1 ? 'An earlier answer, put right by the one below. ' : ''}{a.outcome}
                </p>
                <p dir="auto" className="text-sm text-ink whitespace-pre-wrap break-words">{a.answer}</p>
              </div>
            ))}
            {/* review 2: a removed complaint has no answer to wait for */}
            {read.state === 'removed'
              ? <p data-testid="data-complaint-removed" className="text-sm text-ink-secondary">What this complaint said has been removed, with any answer. No answer will come here.</p>
              : read.answers.length === 0 && <p className="text-sm text-ink-secondary">There is no answer yet. {read.no_date}</p>}
            <TheRegulator regulator={read.regulator} />
          </div>
        )}
      </Card>
    </div>
  );
};

export default DataComplaint;
