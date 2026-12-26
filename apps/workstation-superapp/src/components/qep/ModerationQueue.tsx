// G48 (W1902 + X11, P6.2 clause 2; W1910, P6.5 clause 4) - THE MODERATION QUEUE AND THE PLATFORM'S COUNTS, in the
// administrator's console. The queue is the signed-in moderator's own (agentic_core/religious_domain/moderation.py):
// each case a person reported or the flag-only assist flagged, and each appeal given to them; a decision is made here
// under the moderator's own name, with their reasons, and the server refuses anyone not on the roster. The assist only
// flags: a flagged case says so, and nothing here hides or removes anything. The counts are the platform's, of people
// who gave permission, never fewer than the minimum group size ("too few to show"), never naming anyone.
import React, { useCallback, useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { apiJson, errorMessage } from '../../lib/api';
import { useT } from '../../lib/i18n';

type Case = {
  id: string; kind: string; ref: string; reason: string; opened_by: 'person' | 'assist' | 'words'; opened_on: string;
  words?: string | null; reporter?: string | null; child?: boolean; flag?: { said: string } | null;
  the_post?: { title: string | null; text: string; author: string; on: string } | null;   // a post that waits (G150)
};
type Appeal = { id: string; words: string; by: string; on: string; decision: { outcome: string; by: string; words: string }; case: Case };
type Queue = { moderator: string; cases: Case[]; appeals: Appeal[]; waiting_unassigned: number; outcomes: string[]; appeal_outcomes: string[] };
type Summary = { moderation: { moderators: { account: string; named_on: string; ended_on: string | null }[]; open_cases: number; open_appeals: number; waiting_unassigned: number; takedowns_standing: number; command: string } | null; you_moderate?: boolean };
type Count = { shown: boolean; count: number | null; said: string };
type Counts = { counts: null | { min_group: number; basis: string; [k: string]: unknown } };

const COUNT_LABELS: Record<string, string> = {
  people_counted: 'People counted',
  people_in_a_circle: 'People in a circle',
  people_in_an_institution: 'People in an institution',
  people_with_an_assignment_done: 'People with an assignment done',
};

export const PlatformCounts: React.FC = () => {
  const { t } = useT();
  const [data, setData] = useState<Counts | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    apiJson<Counts>('/api/v1/qep/admin/counts').then(setData).catch(e => setError(errorMessage(e)));
  }, []);
  if (error) return <p data-testid="counts-read-failed" className="text-xs text-ink-muted break-words">The counts could not be read: {error}</p>;
  if (!data || !data.counts) return null;
  const c = data.counts;
  return (
    <section data-testid="platform-counts" className="space-y-2">
      <h2 className="text-sm font-black text-ink uppercase tracking-wide">{t('counts.title', 'Counts')}</h2>
      <ul className="space-y-1">
        {Object.entries(COUNT_LABELS).map(([k, label]) => {
          const v = c[k] as Count | undefined;
          return (
            <li key={k} className="text-xs text-ink">
              {label}: <span data-testid={`count-${k}`} className="font-bold">{v && v.shown ? v.said : t('counts.tooFew', 'too few to show')}</span>
            </li>
          );
        })}
      </ul>
      <p className="text-xs text-ink-muted break-words">{c.basis}</p>
    </section>
  );
};

export const ModerationQueue: React.FC = () => {
  const { t } = useT();
  const [summary, setSummary] = useState<Summary | null>(null);
  const [queue, setQueue] = useState<Queue | null>(null);
  const [error, setError] = useState('');
  const [why, setWhy] = useState<Record<string, string>>({});
  const [result, setResult] = useState<{ done: boolean; text: string } | null>(null);

  const read = useCallback(() => {
    apiJson<Summary>('/api/v1/qep/admin/moderation').then(s => {
      setSummary(s);
      if (s.you_moderate) {
        apiJson<Queue>('/api/v1/qep/moderation/queue').then(setQueue).catch(e => setError(errorMessage(e)));
      }
    }).catch(e => setError(errorMessage(e)));
  }, []);
  useEffect(() => { read(); }, [read]);

  const decide = async (path: string, outcome: string, key: string) => {
    try {
      await apiJson(path, { method: 'POST', body: { outcome, words: why[key] || '' } });
      setResult({ done: true, text: `Decided (${outcome}) under your name.` });
      read();
    } catch (e) {
      setResult({ done: false, text: `Not done: ${errorMessage(e)}` });
    }
  };

  if (error) return <p data-testid="moderation-read-failed" className="text-xs text-ink-muted break-words">Moderation could not be read: {error}</p>;
  if (!summary || !summary.moderation) return null;
  const m = summary.moderation;
  return (
    <section data-testid="moderation" className="space-y-3">
      <HoldMark id="H58" />
      <h2 className="text-sm font-black text-ink uppercase tracking-wide">{t('moderation.title', 'Moderation queue')}</h2>
      <p className="text-xs text-ink-muted">
        Moderators: {m.moderators.filter(x => !x.ended_on).map(x => x.account).join(', ') || 'none rostered (the Owner rosters one on the machine)'}.
        {' '}{m.open_cases} open case(s), {m.open_appeals} open appeal(s), {m.waiting_unassigned} waiting for a moderator, {m.takedowns_standing} takedown(s) standing (each kept, never deleted).
      </p>
      {result && <p data-testid="moderation-result" className="text-xs text-ink break-words">{result.text}</p>}
      {summary.you_moderate && queue && (
        queue.cases.length + queue.appeals.length === 0 ? (
          <p data-testid="moderation-empty" className="text-xs text-ink-muted">{t('moderation.empty', 'No case or appeal waits for you.')}</p>
        ) : (
          <ul className="space-y-3">
            {queue.cases.map(c => (
              <li key={c.id} data-testid={`case-${c.id}`} className="space-y-2 p-3 rounded border border-subtle">
                <p className="text-xs font-bold text-ink break-words">{c.kind}: {c.ref} ({c.reason}), opened {c.opened_on}</p>
                <p className="text-xs text-ink-muted break-words">
                  {c.opened_by === 'words' ? `Held by the board's word check (${c.flag?.said ?? 'for a person\'s decision'}). No action puts it on the board; takedown keeps it off. It is not yours to answer: a ruling is a scholar's.` : c.opened_by === 'assist' ? `Flagged by the flag-only assist (${c.flag?.said ?? 'for a person\'s decision'}): you decide.` : `Reported by ${c.reporter ?? '-'}${c.child ? ' (a child told someone; no model read it)' : ''}.`}
                  {c.words ? ` Their words: ${c.words}` : ''}
                </p>
                {c.opened_by === 'words' && (c.the_post
                  ? <p data-testid="case-waiting-post" className="text-xs text-ink break-words">{c.the_post.author}, {c.the_post.on}: {c.the_post.title ? `${c.the_post.title}. ` : ''}<bdi dir="auto">{c.the_post.text}</bdi></p>
                  : <p data-testid="case-waiting-post-unread" className="text-xs text-ink break-words">The post could not be read, so it still waits.</p>)}
                <label className="block text-xs text-ink">Your reasons
                  <input aria-label={`Reasons for ${c.id}`} value={why[c.id] || ''} onChange={e => setWhy({ ...why, [c.id]: e.target.value })}
                    className="block w-full mt-1 rounded border border-subtle bg-transparent p-1.5 text-xs text-ink" />
                </label>
                <div className="flex flex-wrap gap-3">
                  {queue.outcomes.map(o => (
                    <button key={o} type="button" disabled={!(why[c.id] || '').trim()} onClick={() => decide(`/api/v1/qep/moderation/cases/${c.id}/decision`, o, c.id)}
                      className="text-[10px] font-black uppercase tracking-[0.2em] text-ink">{t('moderation.decide', 'Decide')}: {o.replace('_', ' ')}</button>
                  ))}
                </div>
              </li>
            ))}
            {queue.appeals.map(a => (
              <li key={a.id} data-testid={`appeal-${a.id}`} className="space-y-2 p-3 rounded border border-subtle">
                <p className="text-xs font-bold text-ink break-words">Appeal by {a.by} on {a.on} of {a.decision.by}'s decision ({a.decision.outcome})</p>
                <p className="text-xs text-ink-muted break-words">{a.words}</p>
                <label className="block text-xs text-ink">Your reasons
                  <input aria-label={`Reasons for ${a.id}`} value={why[a.id] || ''} onChange={e => setWhy({ ...why, [a.id]: e.target.value })}
                    className="block w-full mt-1 rounded border border-subtle bg-transparent p-1.5 text-xs text-ink" />
                </label>
                <div className="flex flex-wrap gap-3">
                  {queue.appeal_outcomes.map(o => (
                    <button key={o} type="button" disabled={!(why[a.id] || '').trim()} onClick={() => decide(`/api/v1/qep/moderation/appeals/${a.id}/decision`, o, a.id)}
                      className="text-[10px] font-black uppercase tracking-[0.2em] text-ink">{t('moderation.decide', 'Decide')}: {o}</button>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        )
      )}
    </section>
  );
};
