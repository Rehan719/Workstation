// G51 (W1915, P6.7 clause 3) - ASK A SCHOLAR BY PEOPLE, HELD (H14). A question goes to the rostered scholars; an
// answer is written by a scholar and shown under their name only once they release that exact version through the
// scholar review's gate. Before then the server says it awaits release (one of the Owner's review accounts sees it
// marked "draft, not approved by a scholar"). The surface says no scholar is verified, in the server's words. No model
// asks, answers or rewrites anything here. A rostered scholar sees the queue (never who asked) and writes answers.
import React, { useCallback, useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { act, box, field, head, Legal, Passage, Passages, passagesOf, PostingLinks, small } from './CommunityLinks';

type Answer = { id: string; version: number; scholar_name: string; verified: boolean; verified_said: string; state: string; text: string | null; label: string | null; passages: Passage[]; said: string };
type Question = { id: string; text: string; label: string; passages: Passage[]; on: string; answer: Answer | null };
type Mine = { questions: Question[]; verified_said: string; roster_said: string | null; legal: Legal };
type Queued = { id: string; text: string; label: string; passages: Passage[]; versions: { version: number; key: string; released: boolean; body_hash: string }[] };

const AnswerView: React.FC<{ a: Answer | null }> = ({ a }) => {
  if (!a) return <p className={small}>No scholar has answered yet.</p>;
  return (
    <div className="space-y-1" data-testid={`answer-${a.state}`}>
      {a.text && <p className="text-xs text-ink break-words"><bdi dir="auto">{a.text}</bdi></p>}
      <p className={small}>{a.said}{a.label && a.state !== 'draft' ? ` · ${a.label}` : ''}</p>
      {a.state === 'published' && <p className={small}>{a.verified_said}</p>}
      <Passages items={a.passages} />
    </div>
  );
};

const ScholarQueue: React.FC = () => {
  const [items, setItems] = useState<Queued[] | null>(null);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [said, setSaid] = useState('');
  const load = useCallback(() => {
    apiJson<{ questions: Queued[] }>('/api/v1/qep/community/scholar/queue').then(r => setItems(Array.isArray(r?.questions) ? r.questions : []))
      .catch(() => setItems(null));   // not a scholar on the roster: no queue is drawn
  }, []);
  useEffect(load, [load]);
  if (!items) return null;
  return (
    <div className="space-y-2" aria-label="Your queue as a scholar">
      <p className={head}>Questions to answer (you never see who asked)</p>
      {items.map(q => (
        <form key={q.id} className={box} onSubmit={ev => {
          ev.preventDefault();
          apiJson<{ answer: { key: string; body_hash: string }; release: string }>(`/api/v1/qep/community/scholar/questions/${encodeURIComponent(q.id)}/answer`, { method: 'POST', body: { text: drafts[q.id] ?? '' } })
            .then(r => { setSaid(`${r.release} (${r.answer.key}, ${r.answer.body_hash})`); load(); }).catch(e => setSaid(errorMessage(e)));
        }}>
          <p className="text-xs text-ink break-words"><bdi dir="auto">{q.text}</bdi></p>
          <p className={small}>{q.label} · {q.versions.length} version(s) written · {q.versions.filter(v => v.released).length} released</p>
          <Passages items={q.passages} />
          <label className="block text-xs text-ink">Your answer, in your own words
            <textarea aria-label="Your answer" value={drafts[q.id] ?? ''} maxLength={4000} onChange={e => setDrafts({ ...drafts, [q.id]: e.target.value })} className={field} />
          </label>
          <button type="submit" className={act}>Write this version (you release it at the scholar review)</button>
        </form>
      ))}
      <p role="status" className={small}>{said}</p>
    </div>
  );
};

export const AskAScholar: React.FC<{ signedIn: boolean }> = ({ signedIn }) => {
  const [mine, setMine] = useState<Mine | null>(null);
  const [refused, setRefused] = useState('');
  const [text, setText] = useState('');
  const [passages, setPassages] = useState('');
  const [mayPublish, setMayPublish] = useState(false);
  const [said, setSaid] = useState('');

  const load = useCallback(() => {
    if (!signedIn) return;
    apiJson<Mine>('/api/v1/qep/community/scholar/questions/mine').then(r => { setMine(r); setRefused(''); })
      .catch(e => setRefused(e instanceof ApiError ? e.detail : errorMessage(e)));
  }, [signedIn]);
  useEffect(load, [load]);

  if (!signedIn) return null;
  if (refused) return <section aria-label="Ask a scholar"><p className={head}>Ask a scholar</p><p role="alert" className="text-xs text-ink">{refused}</p></section>;
  const ask = (ev: React.FormEvent) => {
    ev.preventDefault();
    apiJson('/api/v1/qep/community/scholar/questions', { method: 'POST', body: { text, passages: passagesOf(passages), may_publish: mayPublish } })
      .then(() => { setText(''); setPassages(''); setSaid('Asked: a rostered scholar answers under their own name.'); load(); })
      .catch(e => setSaid(errorMessage(e)));
  };
  return (
    <section className="space-y-3" aria-label="Ask a scholar">
      <HoldMark id="H14" />
      <p className={head}>Ask a scholar</p>
      {mine && <p className={small} data-testid="scholar-verified">{mine.verified_said}</p>}
      {mine?.roster_said && <p className={small}>{mine.roster_said}</p>}
      <ul className="space-y-2">
        {(mine?.questions ?? []).map(q => (
          <li key={q.id} className={box}>
            <p className="text-xs text-ink break-words"><bdi dir="auto">{q.text}</bdi></p>
            <p className={small}>{q.on} · {q.label}</p>
            <AnswerView a={q.answer} />
          </li>
        ))}
      </ul>
      <form className={box} onSubmit={ask} aria-label="Ask a question">
        <label className="block text-xs text-ink">Your question
          <textarea aria-label="Your question" value={text} maxLength={1000} onChange={e => setText(e.target.value)} className={field} />
        </label>
        <label className="block text-xs text-ink">Verses by passage id (surah:ayah, comma separated)
          <input aria-label="Question passages" value={passages} maxLength={60} onChange={e => setPassages(e.target.value)} className={field} />
        </label>
        <label className="block text-xs text-ink">
          <input type="checkbox" checked={mayPublish} onChange={e => setMayPublish(e.target.checked)} className="me-2" />
          Let my question be shown beside its answer (never my name)
        </label>
        <button type="submit" className={act}>Ask</button>
        <PostingLinks legal={mine?.legal} />
      </form>
      <ScholarQueue />
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </section>
  );
};

export default AskAScholar;
