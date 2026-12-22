// W2210 (merged round G28 (R06); P9.10 clause 2) - MENTORING, in the Organisation tab. Both parties opt in (the mentee
// asks, the mentor accepts); a mentor's expertise is "declared, not verified"; the plan and notes are the mentee's, who
// chooses what the mentor sees and may remove any; feedback is the mentor's words only - no score, rating or rank is
// asked for or shown. The children's safeguards hold on the server (a child's account never reaches mentoring; a child
// is never alone with one adult in an unrecorded space), and the safeguarding lead is named on every pairing. An AI is
// never a mentor, a mentee or the one who decides. Read from /api/v1/org/{vsb_id}/mentoring and said as the server says
// it. Semantic tokens only: reads in light and dark.
// PATHWAYS (P9.10 clause 4; MQ18) are listed beside it: an ordered list of the entity's records; completion is a fact the
// person holds, shown to the entity's owner only while the person shares it by their own act; no certificate.
import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

interface Offer { offer_id: string; mentor_label: string; expertise: string; expertise_is: string; state: string; yours: boolean }
interface Item { item_id: string; kind: string; text: string | null; removed: string | null; shared: boolean }
interface Pair {
  pair_id: string; you_are: 'mentee' | 'mentor'; state: string; mentor_label: string; mentee_label: string;
  expertise: string; expertise_is: string; opted_in: { mentee: boolean; mentor: boolean }; ended: string | null;
  items: Item[]; feedback: { words: string; at: string }[]; what_the_mentor_sees: string; meets: string;
  safeguarding: { lead: string; said: string };
}
interface Overview { offers: Offer[]; pairs: Pair[]; who_reads: string; meets: string; safeguarding: { lead: string; said: string } }

const head = 'text-xs font-semibold text-highlight';
const small = 'text-xs text-ink-muted leading-relaxed';
const field = 'bg-surface border border-subtle rounded-lg px-2 py-1 text-xs text-ink';
const act = 'text-xs font-bold text-accent underline disabled:text-ink-muted disabled:no-underline';

const PairCard: React.FC<{ p: Pair; acts: (body: Record<string, unknown>) => void }> = ({ p, acts }) => {
  const [text, setText] = useState('');
  const [kind, setKind] = useState('plan');
  const [shared, setShared] = useState(false);
  const [words, setWords] = useState('');
  return (
    <li className="rounded-lg border border-subtle p-2 space-y-1" data-testid="mentoring-pair">
      <p className="text-xs text-ink">
        {p.you_are === 'mentee' ? `Your mentor: ${p.mentor_label}` : `Your mentee: ${p.mentee_label}`} - {p.expertise}{' '}
        <span className="text-ink-muted">({p.expertise_is}; {p.state}{p.ended ? `, ${p.ended}` : ''})</span>
      </p>
      <p className={small}>Opted in: the mentee {p.opted_in.mentee ? 'yes' : 'not yet'}, the mentor {p.opted_in.mentor ? 'yes' : 'not yet'}. The mentor sees {p.what_the_mentor_sees}.</p>
      <ul className="space-y-1" aria-label="Plan and notes">
        {p.items.map(i => (
          <li key={i.item_id} className="text-xs text-ink">
            {i.removed ?? i.text} <span className="text-ink-muted">({i.kind}{p.you_are === 'mentee' && !i.removed ? (i.shared ? ', the mentor sees it' : ', only you see it') : ''})</span>
            {p.you_are === 'mentee' && !i.removed && (
              <>
                <button type="button" className={`${act} ms-2`} onClick={() => acts({ act: i.shared ? 'unshare' : 'share', item_id: i.item_id })}>{i.shared ? 'Take back' : 'Share with the mentor'}</button>
                <button type="button" className={`${act} ms-2`} onClick={() => acts({ act: 'remove', item_id: i.item_id })}>Remove</button>
              </>
            )}
          </li>
        ))}
      </ul>
      <ul className="space-y-1" aria-label="Feedback">
        {p.feedback.map((f, k) => <li key={k} className="text-xs text-ink">{f.words}</li>)}
      </ul>
      {p.state === 'asked' && p.you_are === 'mentor' && <button type="button" className={act} onClick={() => acts({ act: 'accept' })}>Accept (you opt in)</button>}
      {p.state === 'active' && p.you_are === 'mentee' && (
        <form className="flex flex-wrap gap-2 items-end" aria-label="Write to your plan" onSubmit={e => { e.preventDefault(); acts({ act: 'write', kind, text, shared }); setText(''); }}>
          <label className="text-xs text-ink">Kind
            <select className={field} value={kind} onChange={e => setKind(e.target.value)}><option value="plan">plan</option><option value="note">note</option></select>
          </label>
          <label className="text-xs text-ink">Words <input className={field} value={text} onChange={e => setText(e.target.value)} /></label>
          <label className="text-xs text-ink"><input type="checkbox" checked={shared} onChange={e => setShared(e.target.checked)} /> the mentor may see it</label>
          <button type="submit" className={act} disabled={!text.trim()}>Keep it</button>
        </form>
      )}
      {p.state === 'active' && p.you_are === 'mentor' && (
        <form className="flex gap-2 items-end" aria-label="Give feedback in words" onSubmit={e => { e.preventDefault(); acts({ act: 'feedback', words }); setWords(''); }}>
          <label className="text-xs text-ink flex-1">Feedback, in words <input className={`${field} w-full`} value={words} onChange={e => setWords(e.target.value)} /></label>
          <button type="submit" className={act} disabled={!words.trim()}>Give it</button>
        </form>
      )}
      {p.state !== 'ended' && <button type="button" className={act} onClick={() => acts({ act: 'end' })}>End this mentoring</button>}
      <p className={small}>{p.meets}</p>
      <p className={small} data-testid="safeguarding">{p.safeguarding.said}</p>
    </li>
  );
};

export const Mentoring: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const base = `/api/v1/org/${encodeURIComponent(vsbId)}/mentoring`;
  const [data, setData] = useState<Overview | null>(null);
  const [refused, setRefused] = useState('');
  const [said, setSaid] = useState('');
  const [expertise, setExpertise] = useState('');

  const load = useCallback(() => {
    apiJson<Overview>(base).then(setData).catch(e => setRefused(errorMessage(e)));
  }, [base]);
  useEffect(() => load(), [load]);

  const post = (url: string, body: Record<string, unknown> | undefined) => {
    setSaid('');
    apiJson(url, { method: 'POST', body }).then(() => load()).catch(e => setSaid(errorMessage(e)));
  };

  if (refused) return <p role="alert" className="text-xs text-danger">{refused}</p>;
  if (!data) return null;
  return (
    <section aria-labelledby="mentoring-head" className="space-y-3 mt-6">
      <h3 id="mentoring-head" className={head}>Mentoring</h3>
      <p className={small}>{data.who_reads}</p>
      <p className={small} data-testid="safeguarding-lead">{data.safeguarding.said}</p>
      <ul className="space-y-1" aria-label="Offers to mentor">
        {data.offers.map(o => (
          <li key={o.offer_id} className="text-xs text-ink">
            {o.mentor_label}: {o.expertise} <span className="text-ink-muted">({o.expertise_is})</span>
            {o.yours
              ? <button type="button" className={`${act} ms-2`} onClick={() => post(`${base}/offers/${o.offer_id}/withdraw`, undefined)}>Withdraw</button>
              : <button type="button" className={`${act} ms-2`} onClick={() => post(`${base}/pairs`, { offer_id: o.offer_id })}>Ask (you opt in)</button>}
          </li>
        ))}
      </ul>
      <ul className="space-y-2" aria-label="Your mentoring">
        {data.pairs.map(p => <PairCard key={p.pair_id} p={p} acts={body => post(`${base}/pairs/${p.pair_id}/acts`, body)} />)}
      </ul>
      <form className="flex gap-2 items-end" aria-label="Offer to mentor" onSubmit={e => { e.preventDefault(); post(`${base}/offers`, { expertise }); setExpertise(''); }}>
        <label className="text-xs text-ink flex-1">Offer to mentor: your expertise, in your words (declared, not verified)
          <input className={`${field} w-full`} value={expertise} onChange={e => setExpertise(e.target.value)} />
        </label>
        <button type="submit" className={act} disabled={!expertise.trim()}>Offer</button>
      </form>
      <p role="status" aria-live="polite" className={small}>{said}</p>
      <Pathways vsbId={vsbId} />
    </section>
  );
};

interface PathwayRow {
  pathway_id: string; title: string; is: string;
  steps: { step: number; kind: string; opens: boolean; title: string }[];
  yours: { done: number[]; shared_with_owner: boolean };
}

export const Pathways: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const base = `/api/v1/org/${encodeURIComponent(vsbId)}/pathways`;
  const [rows, setRows] = useState<PathwayRow[] | null>(null);
  const [is, setIs] = useState('');
  const [said, setSaid] = useState('');
  const load = useCallback(() => {
    apiJson<{ pathways: PathwayRow[]; is: string }>(base).then(r => { setRows(r.pathways); setIs(r.is); }).catch(e => setSaid(errorMessage(e)));
  }, [base]);
  useEffect(() => load(), [load]);
  const own = (id: string, body: Record<string, unknown>) => {
    setSaid('');
    apiJson(`${base}/${encodeURIComponent(id)}/acts`, { method: 'POST', body }).then(() => load()).catch(e => setSaid(errorMessage(e)));
  };
  return (
    <div className="space-y-2" role="region" aria-label="Pathways">
      <h4 className={head}>Pathways</h4>
      <p className={small}>{is}</p>
      {rows && rows.length === 0 && <p className={small}>No pathways yet.</p>}
      <ul className="space-y-2">
        {(rows ?? []).map(p => (
          <li key={p.pathway_id} className="rounded-lg border border-subtle p-2 space-y-1 text-xs text-ink" data-testid="pathway">
            <p className="font-semibold">{p.title}</p>
            <ol className="space-y-1">
              {p.steps.map(s => (
                <li key={s.step}>{s.title}{' '}
                  {p.yours.done.includes(s.step) ? <span className="text-ink-muted">(you said you completed it)</span>
                    : <button type="button" className={act} onClick={() => own(p.pathway_id, { act: 'done', step: s.step })}>I completed this</button>}
                </li>
              ))}
            </ol>
            <button type="button" className={act} onClick={() => own(p.pathway_id, { act: p.yours.shared_with_owner ? 'unshare' : 'share' })}>
              {p.yours.shared_with_owner ? 'Stop sharing my progress with the entity’s owner' : 'Share my progress with the entity’s owner'}
            </button>
          </li>
        ))}
      </ul>
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </div>
  );
};

export default Mentoring;
