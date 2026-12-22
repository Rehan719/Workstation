// W2210 (merged round G28 (R06); P9.10 clauses 1 and 3) - COMMUNITIES OF PRACTICE AND CHALLENGES, in the Organisation
// tab. A community is a channel members join and leave by their own act. Every member sees each open community's title
// and whether they joined, nothing more; what is said in one is read by those who joined (the Messages page). Nobody is
// added by another. A challenge states its criteria; named people judge it in their own words; team milestones are
// counts shown only at or above the minimum group; nobody is ranked and no score is asked for or shown.
// Read from /api/v1/org/{vsb_id}/communities and said as the server says it. Semantic tokens only: reads in light and dark.
import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

interface Row { channel_id: string; title: string; joined: boolean }
interface Challenge {
  challenge_id: string; title: string; criteria: string[]; judges: string[]; you_judge: boolean; state: string;
  judgements: { judge: string; words: string }[]; milestones: { team: string; milestone: string; people: number | string }[];
  links: { kind: string; opens: boolean; title: string }[]; ranking: string;
}

const head = 'text-xs font-semibold text-highlight';
const small = 'text-xs text-ink-muted leading-relaxed';
const field = 'bg-surface border border-subtle rounded-lg px-2 py-1 text-xs text-ink';
const act = 'text-xs font-bold text-accent underline disabled:text-ink-muted disabled:no-underline';

export const Community: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const base = `/api/v1/org/${encodeURIComponent(vsbId)}/communities`;
  const [rows, setRows] = useState<Row[] | null>(null);
  const [who, setWho] = useState('');
  const [refused, setRefused] = useState('');
  const [said, setSaid] = useState('');
  const [title, setTitle] = useState('');

  const load = useCallback(() => {
    apiJson<{ communities: Row[]; who: string }>(base)
      .then(r => { setRows(r.communities); setWho(r.who); }).catch(e => setRefused(errorMessage(e)));
  }, [base]);
  useEffect(() => load(), [load]);

  const own = (id: string, what: 'join' | 'leave') => {
    setSaid('');
    apiJson<{ said: string }>(`${base}/${encodeURIComponent(id)}/${what}`, { method: 'POST' })
      .then(r => { setSaid(r.said); load(); }).catch(e => setSaid(errorMessage(e)));
  };

  if (refused) return <p role="alert" className="text-xs text-danger">{refused}</p>;
  if (!rows) return null;
  return (
    <section aria-labelledby="community-head" className="space-y-3 mt-6">
      <h3 id="community-head" className={head}>Communities</h3>
      <p className={small}>{who}</p>
      {rows.length === 0 && <p className={small}>No communities yet.</p>}
      <ul className="space-y-1" aria-label="Communities">
        {rows.map(c => (
          <li key={c.channel_id} className="text-xs text-ink">
            {c.title} <span className="text-ink-muted">({c.joined ? 'you joined' : 'not joined'})</span>
            <button type="button" className={`${act} ms-2`} onClick={() => own(c.channel_id, c.joined ? 'leave' : 'join')}>
              {c.joined ? 'Leave' : 'Join'}
            </button>
          </li>
        ))}
      </ul>
      <form className="flex gap-2 items-end" aria-label="Start a community" onSubmit={e => {
        e.preventDefault(); setSaid('');
        apiJson(base, { method: 'POST', body: { title } }).then(() => { setTitle(''); load(); }).catch(err => setSaid(errorMessage(err)));
      }}>
        <label className="text-xs text-ink">Title <input className={field} value={title} onChange={e => setTitle(e.target.value)} /></label>
        <button type="submit" className={act} disabled={!title.trim()}>Start it (you join it)</button>
      </form>
      <p role="status" aria-live="polite" className={small}>{said}</p>
      <Challenges vsbId={vsbId} />
    </section>
  );
};

export const Challenges: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const base = `/api/v1/org/${encodeURIComponent(vsbId)}/challenges`;
  const [rows, setRows] = useState<Challenge[] | null>(null);
  const [ranking, setRanking] = useState('');
  const [said, setSaid] = useState('');
  const [words, setWords] = useState<Record<string, string>>({});
  const load = useCallback(() => {
    apiJson<{ challenges: Challenge[]; ranking: string }>(base)
      .then(r => { setRows(r.challenges); setRanking(r.ranking); }).catch(e => setSaid(errorMessage(e)));
  }, [base]);
  useEffect(() => load(), [load]);
  const doAct = (id: string, body: Record<string, unknown>) => {
    setSaid('');
    apiJson(`${base}/${encodeURIComponent(id)}/acts`, { method: 'POST', body }).then(() => load()).catch(e => setSaid(errorMessage(e)));
  };
  return (
    <div className="space-y-2" aria-label="Challenges" role="region">
      <h4 className={head}>Challenges</h4>
      <p className={small}>{ranking}</p>
      {rows && rows.length === 0 && <p className={small}>No challenges yet.</p>}
      <ul className="space-y-2">
        {(rows ?? []).map(c => (
          <li key={c.challenge_id} className="rounded-lg border border-subtle p-2 space-y-1 text-xs text-ink" data-testid="challenge">
            <p className="font-semibold">{c.title}</p>
            <p className={small}>Criteria: {c.criteria.join('; ')}. Judged by: {c.judges.join(', ')}.</p>
            <ul aria-label="Judgements">{c.judgements.map((j, k) => <li key={k}>{j.judge}: {j.words}</li>)}</ul>
            <ul aria-label="Team milestones">{c.milestones.map((m, k) => <li key={k}>{m.team}, {m.milestone}: {m.people} people</li>)}</ul>
            {c.you_judge && (
              <form className="flex gap-2 items-end" aria-label="Judge in your own words" onSubmit={e => { e.preventDefault(); doAct(c.challenge_id, { act: 'judge', words: words[c.challenge_id] ?? '' }); }}>
                <label className="text-xs text-ink flex-1">Your judgement, in words
                  <input className={`${field} w-full`} value={words[c.challenge_id] ?? ''} onChange={e => setWords({ ...words, [c.challenge_id]: e.target.value })} />
                </label>
                <button type="submit" className={act}>Write it</button>
              </form>
            )}
          </li>
        ))}
      </ul>
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </div>
  );
};

export default Community;
