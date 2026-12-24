import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { bodyWithCircle, circleAsks, circleFoundNow, useCircleFound, useViewedCircle, withCircle } from './circleFound';   // W2407 first-impression pass (D2)
import { PracticeTake } from './PracticeTake';   // G81 (FU-2939) - the entrant's own practice take, "not assessed" until a model exists
import { AiLabel, aiLabelOf, type AiLabelBlock } from './AiLabel';   // W1953 (P6.16 clause 6) - X2's practice, labelled

//  W1829 (merged round M44; P5.17 clause 5) - COMPETITIONS, FIRST SLICE, on the Quran platform's studio (built, held
//  from the public, ON for the Owner's review accounts). Everything drawn is the server's answer for the account signed
//  in (religious_domain/circle_extras/competitions.py): a personal challenge against the learner's own past (their own
//  practice facts this week beside their own earlier weeks, never anyone else's); the circle's shared total (the
//  circle's sum of portions marked done, never one learner's count); and the judged event, held until a real marking
//  scheme is read, its entrants listed in the order they entered with what the judges entered added up, ranking
//  nobody. Nothing here hears, scores or ranks a recitation, and no child takes part.
//  W1953 (P6.16 clause 6, X2; merged round G53) - an adult practice competition: the organiser may choose practice with
//  recitation scoring and describe the prize in their own words. The event then draws the server's practice sentence
//  and the one AI-generated label (AiLabel), and says that prizes are judged by people (the named judges' marks, never
//  a model). An entrant's own check is the server's, shown to that entrant only and never kept; the page lists nobody
//  by it. The event stays closed until a real marking scheme is read, as every judged event does.
//  G81 (FU-2939): the entrant records and sends a practice take here; and the organiser records which entrant the judges
//  awarded the prize and which judges did, chosen by the organiser's own hand from the server's lists: this page never
//  picks, sorts or suggests one from the marks.
type Week = { week_of: string; count?: number; portions_done?: number | null; said?: string };
//  review 1 (M44): a week whose counts were made with fewer than three learners is said as not shown, never drawn as 0
const portions = (w: Week) => (w.portions_done == null ? (w.said ?? 'not shown') : String(w.portions_done));
type Challenge = { delivered?: string; challenge: null | { fact: string; fact_said: string; against: string; against_said: string; set_on: string };
  this_week?: Week; earlier_weeks?: Week[]; against_count?: number; beaten?: boolean; facts: Record<string, string>;
  against?: Record<string, string> | string; basis: string };
type Total = { shown: boolean; said?: string; this_week?: Week; earlier_weeks?: Week[]; basis: string };
type Sums = { per_criterion: { criterion: string; judges_entered: number; sum: number }[]; sum_of_all: number };
type Ev = { id: string; title: string; criteria: { name: string; most: number }[]; organiser: string; judges: string[];
  open: boolean; said: string; as: 'organiser' | 'judge' | 'learner'; you_take_part?: boolean; yours?: Sums;
  entrants?: ({ account: string; entered_on: string } & Partial<Sums>)[];
  award?: null | { learner?: string; judges?: string[]; recorded_by?: string; recorded_on: string; prize?: string | null; yours: boolean; said: string };
  prize?: string | null; prizes_said?: string; practice_ai?: { on: boolean; said: string; ai_label: AiLabelBlock } };
type Events = { events: Ev[]; scheme_read: boolean; scheme_said: string; basis: string };

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));
const AGAINST: Record<string, string> = { last_week: 'my own last week', best_earlier_week: 'my own best earlier week' };

//  after W2702 (2026-12-06) - circleReads: the circle's total and events are the teaching circle's (H28, which stays held
//  for review accounts), so with sign-in off the studio draws the person's own challenge and never asks them
export const Competitions: React.FC<{ signedIn: boolean; circleReads?: boolean }> = ({ signedIn, circleReads = true }) => {
  const [ch, setCh] = useState<Challenge | null>(null);
  const [held, setHeld] = useState('');
  const [total, setTotal] = useState<Total | null>(null);
  const [events, setEvents] = useState<Events | null>(null);
  const [msg, setMsg] = useState('');
  const [fact, setFact] = useState('verse_opened');
  const [against, setAgainst] = useState('last_week');
  const [title, setTitle] = useState('');
  const [criteria, setCriteria] = useState('');
  const [judges, setJudges] = useState('');
  const [practice, setPractice] = useState(false);   // W1953 - X2: practice with recitation scoring, adults only
  const [prize, setPrize] = useState('');
  const [award, setAward] = useState<{ event: string; learner: string; judges: string[] }>({ event: '', learner: '', judges: [] });
  const [mark, setMark] = useState({ event: '', learner: '', criterion: '0', mark: '0' });

  const load = async () => {
    try { setCh(await apiJson<Challenge>('/api/v1/qep/challenge')); setHeld(''); }
    catch (e) { setCh(null); setHeld(said(e)); }
    //  W2407 (D2) - the circle's total and events only once the circle's read is known, never for an account in no
    //  circle (circleFound.ts); the challenge, the person's own, always
    if (!circleReads) { setTotal(null); setEvents(null); return; }
    if (circleAsks(circleFoundNow())) {
      try { setTotal(await apiJson<Total>(withCircle('/api/v1/qep/circle/total'))); } catch { setTotal(null); }
      try { setEvents(await apiJson<Events>(withCircle('/api/v1/qep/circle/events'))); } catch { setEvents(null); }
    } else { setTotal(null); setEvents(null); }
  };
  const circle = useCircleFound();
  const picked = useViewedCircle();   // G51 (FU-2906, FU-2907) - the circle being viewed
  useEffect(() => { if (signedIn && circleFoundNow() !== 'unread') void load(); }, [signedIn, circle, picked]);

  const act = async (url: string, method: 'POST' | 'DELETE', body?: unknown, done?: string) => {
    setMsg('');
    try { await apiJson(url, { method, body }); if (done) setMsg(done); await load(); }
    catch (e) { setMsg(said(e)); }
  };

  if (!signedIn) return null;
  if (held) return <p data-testid="qep-compete-held" className="text-xs text-ink-muted">{held}</p>;
  const criteriaOf = (text: string) => text.split('\n').map(l => l.trim()).filter(Boolean).map(l => {
    const [name, most] = l.split('|').map(x => x.trim());
    return { name, most: Number(most) };
  });

  return (
    <div data-testid="qep-compete" className="space-y-3">
      <HoldMark id="H32" />
      {ch?.delivered && <p data-testid="qep-compete-delivered" className="text-[10px] text-amber-300">{ch.delivered}</p>}
      {msg && <p role="status" data-testid="qep-compete-msg" className="text-xs text-warn">{msg}</p>}
      {ch && (
        <section data-testid="qep-challenge" className="space-y-1">
          <p className="text-xs font-semibold text-ink-muted">your challenge · against your own past</p>
          <p className="text-xs text-ink-muted">{ch.basis}</p>
          {ch.challenge && ch.this_week && (
            <p data-testid="qep-challenge-said" className="text-xs text-ink">
              {ch.challenge.fact_said}: {ch.this_week.count} this week, against {ch.challenge.against_said} ({ch.against_count})
              {ch.beaten ? ' · you have gone past it' : ''}
            </p>
          )}
          {ch.challenge && (
            <ul data-testid="qep-challenge-weeks">
              {(ch.earlier_weeks ?? []).map(w => <li key={w.week_of} className="text-xs text-ink-muted">week of {w.week_of}: {w.count}</li>)}
            </ul>
          )}
          <select data-testid="qep-challenge-fact" aria-label="what to count" value={fact} onChange={e => setFact(e.target.value)}>
            {Object.entries(ch.facts).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <select data-testid="qep-challenge-against" aria-label="against" value={against} onChange={e => setAgainst(e.target.value)}>
            {Object.entries(AGAINST).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <button data-testid="qep-challenge-set" onClick={() => void act('/api/v1/qep/challenge', 'POST', { fact, against }, 'Your challenge is set.')}>Set my challenge</button>
          {ch.challenge && <button data-testid="qep-challenge-stop" onClick={() => void act('/api/v1/qep/challenge', 'DELETE', undefined, 'Your challenge is stopped.')}>Stop my challenge</button>}
        </section>
      )}
      {total && (
        <section data-testid="qep-circle-total" className="space-y-1">
          <p className="text-xs font-semibold text-ink-muted">your circle's shared total</p>
          <p className="text-xs text-ink-muted">{total.basis}</p>
          {total.shown && total.this_week
            ? <p data-testid="qep-circle-total-said" className="text-xs text-ink">this week, the circle marked portions done: {portions(total.this_week)}; earlier weeks: {(total.earlier_weeks ?? []).map(portions).join(', ')}</p>
            : <p data-testid="qep-circle-total-said" className="text-xs text-ink-muted">{total.said}</p>}
        </section>
      )}
      {events && (
        <section data-testid="qep-events" className="space-y-2">
          <p className="text-xs font-semibold text-ink-muted">judged events · nobody is ranked</p>
          <p data-testid="qep-events-scheme" className="text-xs text-ink-muted">{events.scheme_said}</p>
          <ul>
            {events.events.map(ev => (
              <li key={ev.id} data-testid="qep-event" className="text-xs text-ink space-y-1">
                <span className="block">{ev.title} · organised by {ev.organiser} · judges {ev.judges.join(', ')}</span>
                <span className="block text-ink-muted">{ev.criteria.map(c => `${c.name} (up to ${c.most})`).join(' · ')}</span>
                <span data-testid="qep-event-said" className="block text-warn">{ev.said}</span>
                {ev.prize && <span data-testid="qep-event-prize" className="block">Prize: {ev.prize}</span>}
                {ev.prizes_said && <span data-testid="qep-event-prizes-said" className="block text-ink-muted">{ev.prizes_said}</span>}
                {ev.practice_ai?.on && (
                  <span data-testid="qep-event-practice" className="block">
                    <span className="block text-ink-secondary">{ev.practice_ai.said}</span>
                    <AiLabel block={aiLabelOf(ev.practice_ai)} />
                    {ev.as === 'learner' && ev.open && ev.you_take_part && <PracticeTake eventId={ev.id} label={aiLabelOf(ev.practice_ai)} />}
                  </span>
                )}
                {ev.award && (
                  <span data-testid="qep-event-award" className="block">
                    {ev.award.learner ? `${ev.award.yours ? 'The judges awarded you the prize' : `Prize awarded to ${ev.award.learner}`} (${ev.award.judges?.join(', ')}); recorded by ${ev.award.recorded_by}, ${ev.award.recorded_on}.` : `The judges' prize was recorded on ${ev.award.recorded_on}.`} <span className="text-ink-muted">{ev.award.said}</span>
                  </span>
                )}
                {ev.as === 'organiser' && ev.open && ev.prize && (
                  <span data-testid="qep-award-form" className="block">
                    <select data-testid="qep-award-learner" aria-label="the entrant the judges awarded the prize" value={award.event === ev.id ? award.learner : ''}
                      onChange={e => setAward({ event: ev.id, learner: e.target.value, judges: award.event === ev.id ? award.judges : [] })}>
                      <option value="">the entrant the judges chose</option>
                      {(ev.entrants ?? []).map(x => <option key={x.account} value={x.account}>{x.account}</option>)}
                    </select>
                    {ev.judges.map(j => (
                      <label key={j} className="ml-1"><input type="checkbox" data-testid="qep-award-judge" checked={award.event === ev.id && award.judges.includes(j)}
                        onChange={e => { const had = award.event === ev.id ? award.judges : []; setAward({ event: ev.id, learner: award.event === ev.id ? award.learner : '', judges: e.target.checked ? [...had, j] : had.filter(x => x !== j) }); }} /> {j} awarded it</label>
                    ))}
                    <button data-testid="qep-award-record" disabled={award.event !== ev.id || !award.learner || award.judges.length === 0}
                      onClick={() => void act(`/api/v1/qep/circle/events/${ev.id}/award`, 'POST', { learner: award.learner, judges: award.judges }, 'The judges\' decision is recorded.')}>Record the judges' decision</button>
                  </span>
                )}
                {ev.as === 'organiser' && !ev.open && <button data-testid="qep-event-open" onClick={() => void act(`/api/v1/qep/circle/events/${ev.id}/open`, 'POST', undefined, 'The event is open to learners.')}>Open to learners</button>}
                {ev.as === 'organiser' && (
                  <ul data-testid="qep-event-entrants">
                    {(ev.entrants ?? []).map(x => <li key={x.account}>{x.account} · entered {x.entered_on} · {(x.per_criterion ?? []).map(p => `${p.criterion}: ${p.sum} from ${p.judges_entered} judge(s)`).join(' · ')}</li>)}
                  </ul>
                )}
                {ev.as === 'learner' && ev.open && !ev.you_take_part && <button data-testid="qep-event-enter" onClick={() => void act(`/api/v1/qep/circle/events/${ev.id}/entry`, 'POST', undefined, 'You take part.')}>Take part</button>}
                {ev.as === 'learner' && ev.you_take_part && <button data-testid="qep-event-leave" onClick={() => void act(`/api/v1/qep/circle/events/${ev.id}/entry`, 'DELETE', undefined, 'You left the event.')}>Leave the event</button>}
                {ev.yours && <span data-testid="qep-event-yours" className="block">yours: {ev.yours.per_criterion.map(p => `${p.criterion}: ${p.sum} from ${p.judges_entered} judge(s)`).join(' · ')}</span>}
                {ev.as === 'judge' && ev.open && (
                  <span className="block">
                    <select data-testid="qep-mark-learner" aria-label="the entrant" value={mark.learner} onChange={e => setMark({ ...mark, event: ev.id, learner: e.target.value })}>
                      <option value="">choose an entrant</option>
                      {(ev.entrants ?? []).map(x => <option key={x.account} value={x.account}>{x.account}</option>)}
                    </select>
                    <select data-testid="qep-mark-criterion" aria-label="the criterion" value={mark.criterion} onChange={e => setMark({ ...mark, event: ev.id, criterion: e.target.value })}>
                      {ev.criteria.map((c, i) => <option key={c.name} value={String(i)}>{c.name}</option>)}
                    </select>
                    <input data-testid="qep-mark-value" type="number" min={0} aria-label="your mark" value={mark.mark} onChange={e => setMark({ ...mark, event: ev.id, mark: e.target.value })} />
                    <button data-testid="qep-mark-enter" onClick={() => void act(`/api/v1/qep/circle/events/${ev.id}/marks`, 'POST', { learner: mark.learner, criterion: Number(mark.criterion), mark: Number(mark.mark) }, 'Your mark is kept.')}>Enter my mark</button>
                  </span>
                )}
              </li>
            ))}
          </ul>
          <details>
            <summary className="text-xs text-ink-muted">organise a judged event (the circle's educator)</summary>
            <input data-testid="qep-event-title" aria-label="the event's title" value={title} onChange={e => setTitle(e.target.value)} />
            <textarea data-testid="qep-event-criteria" aria-label="the criteria, one per line: name | most" value={criteria} onChange={e => setCriteria(e.target.value)} />
            <input data-testid="qep-event-judges" aria-label="the judges' accounts, separated by commas" value={judges} onChange={e => setJudges(e.target.value)} />
            <label className="block text-xs text-ink-secondary"><input type="checkbox" data-testid="qep-event-practice-ai" checked={practice} onChange={e => setPractice(e.target.checked)} /> a practice competition: each adult entrant may check their own takes with recitation scoring (AI-generated, shown to them only; prizes judged by people)</label>
            <input data-testid="qep-event-prize-input" aria-label="the prize, in your own words (judged by people)" value={prize} onChange={e => setPrize(e.target.value)} />
            <button data-testid="qep-event-make" onClick={() => void act('/api/v1/qep/circle/events', 'POST', bodyWithCircle({ title, criteria: criteriaOf(criteria), judges: judges.split(',').map(x => x.trim()).filter(Boolean), practice_ai: practice, ...(prize.trim() ? { prize: prize.trim() } : {}) }), 'The event is kept, held until a real marking scheme is read.')}>Keep the event</button>
          </details>
        </section>
      )}
    </div>
  );
};
