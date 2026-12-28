// G185 (FU-3514) - ACCESSIBILITY: what has been checked, what is known to be hard to use, and how to tell the Owner, for
// anyone, with or without an account (lib/auth.ts OPEN_PAGES). The two lists are written from the checks' own files
// (agentic_core/accessibility_page.py); the page says no standard is met. The form asks for no account and keeps a report
// for the Owner with a dated receipt (agentic_core/api/accessibility.py, which bounds it). An administrator reads the
// reports at the end of this page.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { CHECKED, KNOWN_HARD } from '../lib/accessibility.generated';
import { AskPerson } from '../components/AskPerson';
import { apiJson, errorMessage } from '../lib/api';
import { seesAdminPages } from '../lib/roles';
import { useIdentity } from '../lib/useIdentity';

const REPORTS = '/api/v1/support/accessibility-reports';
const field = 'w-full rounded-lg bg-surface border border-subtle p-3 text-sm text-ink';
type Receipt = { receipt: string; kept_at: string; said: string; reply_said: string };
type Report = { id: string; about: string; words: string; page: string; reply_to: string; left_at: string; state: string; answered_at?: string; words_removed_at?: string; from_a_child?: boolean; for_the_lead?: string };
const day = (iso: string) => new Date(iso).toLocaleString('en-GB', { dateStyle: 'long', timeStyle: 'short', timeZone: 'UTC' }) + ' (UTC)';

//  review 1 - another way, always shown and true when the form is closed: nothing here needs the form or a network
const saveWords = (about: string, words: string, page: string) => {
  const text = [about === 'format' ? 'I need something in another format' : 'Something is hard or impossible for me to use',
    words.trim(), page.trim() ? `Page or document: ${page.trim()}` : ''].filter(Boolean).join('\n\n') + '\n';
  const url = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url; a.download = 'what-is-hard-to-use.txt';
  document.body.appendChild(a); a.click(); a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
};

//  review 2 - what stops a report from being sent, said under the field it is about. Nothing typed or pasted is cut short
//  without a word (a field's maxLength does that), and the buttons are never dead: a dead button is passed over by the
//  Tab key and says nothing of why. The server holds the same limits (agentic_core/api/accessibility.py)
const MOST = { words: 2000, page: 200, reply: 200 };
type Field = keyof typeof MOST;
type Wrong = Partial<Record<Field, string>>;
const FIELD_ID: Record<Field, string> = { words: 'ax-words', page: 'ax-page', reply: 'ax-reply' };
function wrongIn(typed: Record<Field, string>): Wrong {
  const wrong: Wrong = {};
  for (const f of Object.keys(MOST) as Field[]) {
    const n = Array.from(typed[f].trim()).length;
    if (n > MOST[f]) wrong[f] = `This is ${n.toLocaleString('en-GB')} characters long. At most ${MOST[f].toLocaleString('en-GB')} are kept, so nothing was sent. Please make it shorter.`;
  }
  if (typed.words.trim().length < 3) wrong.words = 'Please write a few words here. Nothing was sent.';
  return wrong;
}
const WrongSaid: React.FC<{ of: Field; wrong: Wrong }> = ({ of, wrong }) => (wrong[of]
  ? <p id={`${FIELD_ID[of]}-wrong`} data-testid={`${FIELD_ID[of]}-wrong`} className="text-sm font-semibold text-danger">{wrong[of]}</p> : null);

const TellUs: React.FC<{ signedIn: boolean; signInOff: boolean }> = ({ signedIn, signInOff }) => {
  const [about, setAbout] = useState('barrier');
  const [words, setWords] = useState('');
  const [page, setPage] = useState('');
  const [replyTo, setReplyTo] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [wrong, setWrong] = useState<Wrong>({});
  const answer = useRef<HTMLDivElement>(null);
  //  the answer is under the button; on a small or enlarged screen it is brought into view, the keyboard left where it is
  useEffect(() => { if (error || receipt) answer.current?.scrollIntoView?.({ block: 'nearest' }); }, [error, receipt]);
  /** Whether the fields can be used as they are; if not, each says why and the keyboard goes to the first. */
  const allRight = (only?: Field[]): boolean => {
    const all = wrongIn({ words, page, reply: replyTo });
    const found: Wrong = {};
    for (const f of only ?? (Object.keys(MOST) as Field[])) if (all[f]) found[f] = all[f];
    setWrong(found);
    const first = (Object.keys(MOST) as Field[]).find(f => found[f]);
    if (first) document.getElementById(FIELD_ID[first])?.focus();
    return !first;
  };
  const tied = (f: Field, help?: string) => ({ 'aria-invalid': wrong[f] ? true : undefined,
    'aria-describedby': [help, wrong[f] && `${FIELD_ID[f]}-wrong`].filter(Boolean).join(' ') || undefined });
  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setError(''); setReceipt(null);
    if (!allRight()) return;
    setBusy(true);
    try {
      setReceipt(await apiJson<Receipt>(REPORTS, { method: 'POST', body: { about, words, page, reply_to: replyTo } }));
      setWords(''); setPage(''); setReplyTo('');
    } catch (err) { setError(errorMessage(err)); }
    setBusy(false);
  };
  return (
    <Card className="p-5 space-y-4">
      <h2 id="tell-us" className="text-lg font-black text-ink">Tell us, or ask for another format</h2>
      <p className="text-sm text-ink-secondary">You need no account. What you write is kept for the Owner of this platform. {signInOff
          ? 'Sign-in is turned off here, so anyone who can open this platform can read it.'
          : 'Only the Owner and other administrators can read it.'} It is not sent anywhere else, and no name or address is kept with it
        unless you write one.</p>
      <p data-testid="ax-kept" className="text-sm text-ink-secondary">No end date has been set for how long it is kept. Your account is not on it, even if you are
        signed in, so it is not in the copy of your data that you download, and deleting your account does not remove it. To
        have your words removed, send another report with the number on your receipt.</p>
      <form onSubmit={send} noValidate className="space-y-4" aria-labelledby="tell-us">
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
          <p id="ax-words-help" className="text-xs text-ink-muted">Up to 2,000 characters. Please leave out private details, such as your health, unless we need them to help. Leave out other people's names and details.</p>
          <textarea id="ax-words" required {...tied('words', 'ax-words-help')} rows={5} value={words} onChange={e => setWords(e.target.value)} className={field} />
          <WrongSaid of="words" wrong={wrong} />
        </div>
        <div className="space-y-1">
          <label htmlFor="ax-page" className="block text-sm font-bold text-ink">Which page or document? (if you know)</label>
          <input id="ax-page" {...tied('page')} value={page} onChange={e => setPage(e.target.value)} className={field} />
          <WrongSaid of="page" wrong={wrong} />
        </div>
        <div className="space-y-1">
          <label htmlFor="ax-reply" className="block text-sm font-bold text-ink">How can we reply? (only if you want an answer)</label>
          <p id="ax-reply-help" className="text-xs text-ink-muted">An email address, a phone number, or another way that suits you. It is removed once a person has answered you.</p>
          <input id="ax-reply" {...tied('reply', 'ax-reply-help')} value={replyTo} onChange={e => setReplyTo(e.target.value)} className={field} />
          <WrongSaid of="reply" wrong={wrong} />
        </div>
        <Button type="submit" data-testid="ax-send" aria-disabled={busy} className="bg-accent text-accent-ink text-sm">{busy ? 'Sending' : 'Send it to the Owner'}</Button>
      </form>
      <div ref={answer} className="space-y-4">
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
      </div>
      <div data-testid="ax-other-way" className="rounded-xl border border-subtle bg-surface p-4 space-y-2 text-sm text-ink-secondary">
        <h3 className="font-bold text-ink">If the form does not take it</h3>
        <p>It takes a few reports a day from each place, and stops for the day when it is full. What you wrote stays in the
          form.{signedIn || signInOff ? ' You can also use Leave feedback in the side menu. The same administrators read it.' + (signedIn ? ' It is kept under your account.' : '') : ''} You
          can also save your words as a file, and give it to the person who gave you this address or your account. Ask them
          to pass it to the Owner.</p>
        <Button type="button" data-testid="ax-save" onClick={() => { if (allRight(['words'])) saveWords(about, words, page); }} className="bg-surface-raised text-ink text-sm">Save my words as a file</Button>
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
  const [removing, setRemoving] = useState('');
  const removeWords = async (id: string, choice: string) => {
    setRemoving('');
    if (choice !== 'remove') return;
    try { await apiJson(`${REPORTS}/${id}/answered`, { method: 'POST', body: { remove_words: id } }); read(); } catch (e) { setError(errorMessage(e)); }
  };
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
            {r.for_the_lead ? <p data-testid="ax-for-the-lead">{r.for_the_lead}</p> : r.from_a_child && <p className="font-bold">A child wrote this. Only you, the safeguarding lead, can read it. Read it first for danger.</p>}
            <p className="whitespace-pre-wrap">{r.words_removed_at ? `What was written was removed on ${day(r.words_removed_at)}.` : r.words}</p>
            {r.reply_to && <p>Reply to: {r.reply_to}</p>}
            {r.state !== 'answered' && !r.for_the_lead && <Button type="button" aria-label={`A person has answered ${r.id}`} onClick={() => { void answered(r.id); }} className="bg-surface-raised text-ink text-xs">A person has answered it</Button>}
            {!r.words_removed_at && !r.for_the_lead && removing !== r.id && <Button type="button" aria-label={`Remove the words of ${r.id}`} onClick={() => setRemoving(r.id)} className="bg-surface-raised text-ink text-xs">Remove its words</Button>}
            {removing === r.id && <AskPerson question={`Remove what was written in ${r.id}?`} kind="confirmation"
              options={[
                { id: 'keep', label: 'Keep it', differs: 'Nothing changes.', undo: 'Nothing to undo.', recommended: true },
                { id: 'remove', label: 'Remove it', differs: 'The words, the page named and any way to reply go, and the report counts as answered. Its number and its times stay.',
                  undo: 'It cannot be undone.' }]}
              typeBack={{ optionId: 'remove', text: r.id, label: `Type "${r.id}" to remove it` }} onChoose={c => { void removeWords(r.id, c); }} />}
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
      <TellUs signedIn={identity?.mode === 'authenticated'} signInOff={identity?.mode === 'auth-off'} />
      {seesAdminPages(identity) && <Reports />}
    </div>
  );
};
