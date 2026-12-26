// G185 (FU-3514) - ACCESSIBILITY: what has been checked, what is known to be hard to use, and how to tell the Owner, for
// anyone, with or without an account (lib/auth.ts OPEN_PAGES). The two lists are written from the checks' own files
// (agentic_core/accessibility_page.py); the page says no standard is met. The form asks for no account and keeps a report
// for the Owner with a dated receipt (agentic_core/api/accessibility.py, which bounds it). An administrator reads the
// reports at the end of this page.
import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Card, Button } from '@workstation/ui';
import { CHECKED, KNOWN_HARD } from '../lib/accessibility.generated';
import { apiJson, errorMessage } from '../lib/api';
import { seesAdminPages } from '../lib/roles';
import { useIdentity } from '../lib/useIdentity';

const REPORTS = '/api/v1/support/accessibility-reports';
const field = 'w-full rounded-lg bg-surface border border-subtle p-3 text-sm text-ink';
type Receipt = { receipt: string; kept_at: string; said: string; reply_said: string };
type Report = { id: string; about: string; words: string; page: string; reply_to: string; left_at: string; state: string; answered_at?: string };
const day = (iso: string) => new Date(iso).toLocaleString('en-GB', { dateStyle: 'long', timeStyle: 'short', timeZone: 'UTC' }) + ' (UTC)';

const TellUs: React.FC = () => {
  const [about, setAbout] = useState('barrier');
  const [words, setWords] = useState('');
  const [page, setPage] = useState('');
  const [replyTo, setReplyTo] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true); setError(''); setReceipt(null);
    try {
      setReceipt(await apiJson<Receipt>(REPORTS, { method: 'POST', body: { about, words, page, reply_to: replyTo } }));
      setWords(''); setPage(''); setReplyTo('');
    } catch (err) { setError(errorMessage(err)); }
    setBusy(false);
  };
  return (
    <Card className="p-5 space-y-4">
      <h2 id="tell-us" className="text-lg font-black text-ink">Tell us, or ask for another format</h2>
      <p className="text-sm text-ink-secondary">You need no account. What you write is kept for the Owner of this platform. It
        is not sent anywhere else, and no name or address is kept with it unless you write one.</p>
      <form onSubmit={send} className="space-y-4" aria-labelledby="tell-us">
        <fieldset className="space-y-2">
          <legend className="text-sm font-bold text-ink">What is this about?</legend>
          {[['barrier', 'Something is hard or impossible for me to use'], ['format', 'I need something in another format']].map(([v, l]) => (
            <label key={v} className="flex items-center gap-3 min-h-[2rem] text-sm text-ink">
              <input type="radio" name="about" value={v} checked={about === v} onChange={() => setAbout(v)} className="h-4 w-4 shrink-0 accent-accent" />{l}
            </label>
          ))}
        </fieldset>
        <div className="space-y-1">
          <label htmlFor="ax-words" className="block text-sm font-bold text-ink">What happened, or what do you need?</label>
          <p id="ax-words-help" className="text-xs text-ink-muted">Up to 2,000 characters. Please leave out private details, such as your health, unless we need them to help.</p>
          <textarea id="ax-words" aria-describedby="ax-words-help" required minLength={3} maxLength={2000} rows={5} value={words} onChange={e => setWords(e.target.value)} className={field} />
        </div>
        <div className="space-y-1">
          <label htmlFor="ax-page" className="block text-sm font-bold text-ink">Which page or document? (if you know)</label>
          <input id="ax-page" maxLength={200} value={page} onChange={e => setPage(e.target.value)} className={field} />
        </div>
        <div className="space-y-1">
          <label htmlFor="ax-reply" className="block text-sm font-bold text-ink">How can we reply? (only if you want an answer)</label>
          <p id="ax-reply-help" className="text-xs text-ink-muted">An email address, a phone number, or another way that suits you. It is removed once a person has answered you.</p>
          <input id="ax-reply" aria-describedby="ax-reply-help" maxLength={200} value={replyTo} onChange={e => setReplyTo(e.target.value)} className={field} />
        </div>
        <Button type="submit" data-testid="ax-send" disabled={busy || words.trim().length < 3} className="bg-accent text-accent-ink text-sm">{busy ? 'Sending' : 'Send it to the Owner'}</Button>
      </form>
      {error && <p role="alert" data-testid="ax-refused" className="text-sm font-semibold text-danger">{error}</p>}
      <div role="status">
        {receipt && (
          <div data-testid="ax-receipt" className="rounded-xl border border-ok/40 bg-ok/10 p-4 space-y-1 text-sm text-ink">
            <p className="font-bold">Your receipt: <span className="break-all">{receipt.receipt}</span></p>
            <p>Kept on {day(receipt.kept_at)}.</p>
            <p>{receipt.said}</p>
            <p>{receipt.reply_said}</p>
          </div>
        )}
      </div>
    </Card>
  );
};

const Reports: React.FC = () => {
  const [rows, setRows] = useState<Report[] | null>(null);
  const [error, setError] = useState('');
  const read = useCallback(() => {
    apiJson<{ reports: Report[] }>(REPORTS).then(d => { setRows(d.reports); setError(''); }).catch(e => setError(errorMessage(e)));
  }, []);
  useEffect(read, [read]);
  const answered = async (id: string) => {
    try { await apiJson(`${REPORTS}/${id}/answered`, { method: 'POST' }); read(); } catch (e) { setError(errorMessage(e)); }
  };
  return (
    <section aria-labelledby="ax-reports" data-testid="ax-reports" className="space-y-3">
      <h2 id="ax-reports" className="text-lg font-black text-ink">The reports (administrators only)</h2>
      <p className="text-sm text-ink-secondary">Anyone may have written these. Marking one answered sends nothing: answer the
        person first. It removes their way to reply from the report, which cannot be undone.</p>
      {error && <p role="alert" className="text-sm font-semibold text-danger">{error}</p>}
      {rows && rows.length === 0 && <p className="text-sm text-ink-muted">None has been left.</p>}
      <ul className="space-y-3">
        {(rows ?? []).map(r => (
          <li key={r.id} className="rounded-xl border border-subtle bg-surface p-4 space-y-1 text-sm text-ink break-words">
            <p className="font-bold">{r.id}: {r.about === 'format' ? 'another format' : 'a barrier'}, {r.state}</p>
            <p className="text-xs text-ink-muted">Left {day(r.left_at)}{r.page ? `. Page: ${r.page}` : ''}{r.answered_at ? `. Answered ${day(r.answered_at)}` : ''}</p>
            <p className="whitespace-pre-wrap">{r.words}</p>
            {r.reply_to && <p>Reply to: {r.reply_to}</p>}
            {r.state !== 'answered' && <Button type="button" aria-label={`A person has answered ${r.id}`} onClick={() => { void answered(r.id); }} className="bg-surface-raised text-ink text-xs">A person has answered it</Button>}
          </li>
        ))}
      </ul>
    </section>
  );
};

export const Accessibility: React.FC = () => {
  const identity = useIdentity();
  return (
    <div className="max-w-3xl mx-auto space-y-6 pb-24">
      <header className="space-y-3">
        <h1 className="text-2xl md:text-3xl font-black tracking-tight text-ink">Accessibility</h1>
        <p className="text-sm text-ink-secondary">What has been checked, what we know is hard to use, and how to tell us. We do
          not say that this platform meets any standard. <a href="#tell-us" className="text-accent underline">Go to the form</a>.</p>
      </header>
      <section aria-labelledby="ax-known" className="space-y-3">
        <h2 id="ax-known" className="text-lg font-black text-ink">What is hard to use, or not known</h2>
        <ul className="space-y-3">
          {KNOWN_HARD.map(k => (
            <li key={k.hard} data-testid="ax-known" className="rounded-xl border border-subtle bg-surface p-4 space-y-1 text-sm">
              <p className="text-ink">{k.hard}</p>
              <p className="text-ink-secondary">{k.helps}</p>
            </li>
          ))}
        </ul>
      </section>
      <section aria-labelledby="ax-checked" className="space-y-3">
        <h2 id="ax-checked" className="text-lg font-black text-ink">What has been checked</h2>
        <ul className="list-disc ps-5 space-y-2 text-sm text-ink-secondary">
          {CHECKED.map(c => <li key={c} data-testid="ax-checked">{c}</li>)}
        </ul>
      </section>
      <TellUs />
      {seesAdminPages(identity) && <Reports />}
      <p className="text-sm"><Link to="/kept-in-your-browser" className="text-accent underline">What this browser keeps, and how to clear it</Link></p>
    </div>
  );
};
