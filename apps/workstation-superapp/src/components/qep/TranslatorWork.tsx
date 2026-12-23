// G70 (FU-2894; P6.5 clauses 4-5, G48's W1904) - THE TRANSLATOR'S PAGE, HELD (H60). Each locale's coverage as the server
// states it (GET /api/v1/qep/translations), and, for a locale the caller is a named translator or reviewer of, its work
// (GET /{locale}/work): the interface's English strings with what is approved, a translator's own proposals, and the
// proposals a reviewer decides (approve, or return with a note). A translation is a person's own words: no model writes
// or checks one, and sacred text is never offered for translation (the server refuses it). Every answer and refusal is
// said in the server's words; a held answer is shown as it comes.
import React, { useCallback, useEffect, useState } from 'react';
import { ApiError, apiJson, errorMessage } from '../../lib/api';

type Locale = { locale: string; name?: string; keys?: number; of?: number; percent?: number; said?: string; approved_here?: number; workflow?: boolean };
type Coverage = { locales: Locale[]; mine: { locale: string; as: string }[]; source_strings: number; made_by: string; sacred_text: string };
type Str = { key: string; english: string; approved: string | null };
type Proposal = { id: string; key: string; text: string; by: string; on?: string; status: string; reviewed_by?: string | null; note?: string | null };
type Work = { locale: string; as: string; strings: Str[]; proposals: Proposal[]; made_by: string };

const head = 'text-[10px] font-black uppercase tracking-widest text-highlight';
const small = 'text-[11px] text-ink-muted leading-relaxed';
const act = 'text-[10px] font-bold text-accent underline disabled:text-ink-muted disabled:no-underline';
const field = 'bg-transparent border border-subtle rounded px-1 text-xs text-ink';

const LocaleWork: React.FC<{ locale: string }> = ({ locale }) => {
  const [work, setWork] = useState<Work | null>(null);
  const [said, setSaid] = useState('');
  const [key, setKey] = useState('');
  const [text, setText] = useState('');
  const [notes, setNotes] = useState<Record<string, string>>({});
  const base = `/api/v1/qep/translations/${encodeURIComponent(locale)}`;
  const load = useCallback(() => {
    apiJson<Work>(`${base}/work`).then(setWork).catch(e => setSaid(errorMessage(e)));
  }, [base]);
  useEffect(load, [load]);
  if (!work) return <p role="status" className={small}>{said}</p>;
  const propose = (ev: React.FormEvent) => {
    ev.preventDefault();
    if (!key || !text.trim()) return;
    apiJson(`${base}/proposals`, { method: 'POST', body: { key, text } })
      .then(() => { setText(''); setSaid('Proposed for the locale\'s named reviewer.'); load(); }).catch(e => setSaid(errorMessage(e)));
  };
  const decide = (id: string, decision: string) => apiJson(`${base}/proposals/${encodeURIComponent(id)}/review`, {
    method: 'POST', body: { decision, note: notes[id] || null } }).then(() => { setSaid(`Decided: ${decision}.`); load(); })
    .catch(e => setSaid(errorMessage(e)));
  return (
    <section aria-label={`Translation work for ${locale}`} className="space-y-2" data-testid="translator-work">
      <p className={head}>{locale}: you are its {work.as}</p>
      <p className={small}>{work.made_by}</p>
      {work.as === 'translator' && (
        <form className="flex flex-wrap gap-2 items-end" onSubmit={propose} aria-label="Propose a translation">
          <label className="text-[11px] text-ink">String
            <select aria-label="String" value={key} onChange={e => setKey(e.target.value)} className={`${field} block`}>
              <option value="">Choose a string</option>
              {work.strings.map(s => <option key={s.key} value={s.key}>{s.english}</option>)}
            </select>
          </label>
          <label className="text-[11px] text-ink">Your translation
            <input aria-label="Your translation" value={text} maxLength={300} onChange={e => setText(e.target.value)} className={`${field} block`} />
          </label>
          <button type="submit" className={act} disabled={!key || !text.trim()}>Propose</button>
        </form>
      )}
      <ul className="space-y-1">
        {work.proposals.map(p => (
          <li key={p.id} className="text-[11px] text-ink" data-testid="translation-proposal">
            {p.key}: <bdi dir="auto">{p.text}</bdi> · by {p.by} · {p.status}{p.note ? ` · note: ${p.note}` : ''}
            {work.as === 'reviewer' && p.status === 'proposed' && (
              <span className="ms-2 inline-flex gap-2 items-center">
                <button type="button" className={act} onClick={() => { void decide(p.id, 'approve'); }}>Approve</button>
                <input aria-label={`Note for ${p.id}`} value={notes[p.id] ?? ''} maxLength={300}
                  onChange={e => setNotes({ ...notes, [p.id]: e.target.value })} className={field} />
                <button type="button" className={act} onClick={() => { void decide(p.id, 'return'); }}>Return with the note</button>
              </span>
            )}
          </li>
        ))}
      </ul>
      <details>
        <summary className={small}>The interface's English strings ({work.strings.length})</summary>
        <ul>{work.strings.map(s => <li key={s.key} className={small}>{s.english} → {s.approved ?? 'not approved yet'}</li>)}</ul>
      </details>
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </section>
  );
};

export const TranslatorWork: React.FC<{ signedIn: boolean }> = ({ signedIn }) => {
  const [cov, setCov] = useState<Coverage | null>(null);
  const [refused, setRefused] = useState('');
  useEffect(() => {
    if (!signedIn) return;
    apiJson<Coverage>('/api/v1/qep/translations').then(setCov)
      .catch(e => setRefused(e instanceof ApiError ? e.detail : errorMessage(e)));   // the server's own words
  }, [signedIn]);
  if (!signedIn) return null;
  if (refused) return <section aria-label="Translations"><p className={head}>Translations</p><p role="alert" className="text-xs text-ink">{refused}</p></section>;
  if (!cov) return null;
  return (
    <section aria-label="Translations" className="space-y-2" data-testid="translations">
      <p className={head}>Translations</p>
      <p className={small}>{cov.made_by} {cov.sacred_text}</p>
      <ul>
        {cov.locales.map(l => (
          <li key={l.locale} className={small}>{l.name ?? l.locale}: {l.said ?? `${l.keys ?? 0} of ${l.of ?? cov.source_strings}`}
            {l.workflow ? ` · approved here: ${l.approved_here ?? 0}` : ''}</li>
        ))}
      </ul>
      {cov.mine.length === 0 && <p className={small} data-testid="translator-none">You are not a named translator or reviewer of any locale.</p>}
      {cov.mine.map(m => <LocaleWork key={`${m.locale}-${m.as}`} locale={m.locale} />)}
    </section>
  );
};

export default TranslatorWork;
