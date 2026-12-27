// G145 (P18.7; FU-3255) - AN ORGANISATION AT WORK, on one page: Workstation's own (an administrator's) or an entity's (its
// owner's). Drawn from GET /api/v1/org/{scope}/duties and /assignments alone: each role's standing duties (due, filed,
// waiting with why), the standing order its owner may give in person, each assignment with its draft and the person's
// check, the roles' work counted (never a person), the open role proposals with the Change Control record each needs, and
// IVVA's findings with the role that owns each. Every act is a person's click on the organisation's own records: file a
// duty, open a draft's work, accept or return a draft, give or withdraw the order, ask for a proposal's record and apply
// it once decided, give a finding to its role. Nothing applies itself, nothing here is IVVA's to receive, and a refusal
// is said in the server's words.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

interface Duty { seat_id: string; title: string; duty_key: string; duty: string; every: string; period: string; state: string; why?: string;
  review_seat: string; review_for?: string }
interface Proposal { proposal_id: string; seat_id: string; propose: string; duty_key: string | null; why: string;
  needs: { change_type: string; names: string; decided_by: string } }
interface Finding { key: string; title: string; check: string; state: string; to_role: string | null; assignment_id: string | null; closes_it: string }
interface CardRow { seat_id: string; waiting_for_a_check: number; open: number; overdue: number; accepted: number; returned: number; failed: number;
  independently_verified: number }
export interface AtWork {
  duties: Duty[]; switch: { on: boolean; said: string };
  standing_order: { standing: boolean; until: string | null; max_days: number; said: string };
  scorecard: { seats: CardRow[]; said: string }; ivva_findings: Finding[]; proposals: Proposal[];
}
interface Work {
  assignment_id: string; objective: string; state: string; responsible: { seat: string; holder: string; label: string };
  human_review: { label: string }; acceptance_criterion: string; from_duty: { uses?: string[] } | null;
  run: { said: string; job_state: string | null } | null; output: { text: string; label: string } | null; you_review: boolean;
}

const head = 'text-xs font-semibold text-accent-2';
const small = 'text-xs text-ink-muted leading-relaxed';
const text = 'text-xs text-ink-secondary leading-relaxed';
const field = 'w-full p-2 rounded-xl border border-subtle bg-surface text-xs text-ink focus-visible:ring-2 focus-visible:ring-focus';
const go = 'px-3 py-1 rounded-xl text-xs font-semibold bg-accent text-accent-ink disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-focus';
const quiet = 'px-3 py-1 rounded-xl text-xs font-semibold border border-subtle text-ink-secondary hover:bg-surface-raised disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-focus';
const DUTY_TOKENS = 8000;

/** One proposal's two steps, each behind the seat's id typed back: ask for its record, then apply the record a person decided. */
const ProposalActs: React.FC<{ scope: string; p: Proposal; onApplied: () => void }> = ({ scope, p, onApplied }) => {
  const platform = scope === 'platform';
  const mandate = p.propose === 'mandate';
  const [typed, setTyped] = useState('');
  const [words, setWords] = useState('');
  const [record, setRecord] = useState('');
  const [said, setSaid] = useState('');
  const [refused, setRefused] = useState('');
  const [busy, setBusy] = useState(false);
  const ready = typed === p.seat_id && !busy && (!mandate || words.trim().length >= 20);
  const id = `proposal-${p.proposal_id}`;
  const act = async (f: () => Promise<string>) => {
    setBusy(true); setSaid(''); setRefused('');
    try { setSaid(await f()); } catch (e) { setRefused(errorMessage(e)); }
    setBusy(false);
  };
  const file = () => act(async () => {
    const r = await apiJson<{ cca_id: string; status: string }>('/api/v1/cca/submit', { method: 'POST', body: {
      title: `${p.seat_id}: ${p.propose} (${p.proposal_id})`, change_type: p.needs.change_type,
      description: mandate ? words.trim() : p.why, rationale: p.why, affected_systems: [p.needs.names],
      ...(platform ? {} : { vsb_id: scope }) } });
    setRecord(r.cca_id);
    return `Filed: Change Control record ${r.cca_id}, ${r.status}. Nothing has changed: a person decides it in Change Control.`;
  });
  const apply = () => act(async () => {
    const [what, to] = p.propose.split(':');
    const terms = mandate ? { value: words.trim() } : to ? { value: to, duty_key: p.duty_key } : {};
    const common = { typed, cca_id: record.trim(), proposal_id: p.proposal_id, ...terms };
    if (platform) await apiJson(`/api/v1/org/platform/roster/${encodeURIComponent(p.seat_id)}`, { method: 'POST', body: { op: what, ...common } });
    else await apiJson(`/api/v1/org/${encodeURIComponent(scope)}/design/roles/${encodeURIComponent(p.seat_id)}`, { method: 'POST',
      body: { to: what, reason: `The proposal ${p.proposal_id}`, ...common } });
    onApplied();
    return `Applied with record ${record.trim()}.`;
  });
  return (
    <div className="space-y-2">
      {mandate && (
        <label className="block text-xs text-ink-secondary">Your wording of the mandate (20 to 300 characters)
          <textarea className={field} rows={2} maxLength={300} value={words} data-testid={`${id}-words`} onChange={e => setWords(e.target.value)} />
        </label>
      )}
      <label className="block text-xs text-ink-secondary">Type the seat's id, {p.seat_id}, to confirm
        <input className={field} autoComplete="off" value={typed} data-testid={`${id}-typed`} onChange={e => setTyped(e.target.value)} />
      </label>
      <button type="button" className={go} disabled={!ready} data-testid={`${id}-file`} onClick={() => { void file(); }}>File the Change Control request</button>
      <label className="block text-xs text-ink-secondary">Once it is decided ({p.needs.decided_by}): the record's id
        <input className={field} autoComplete="off" value={record} data-testid={`${id}-record`} onChange={e => setRecord(e.target.value)} />
      </label>
      <button type="button" className={go} disabled={!ready || !record.trim()} data-testid={`${id}-apply`} onClick={() => { void apply(); }}>Apply the decided record</button>
      {said && <p role="status" className={text}>{said}</p>}
      {refused && <p role="alert" className="text-xs font-bold text-warn">Refused — {refused}</p>}
    </div>
  );
};

export const OrganisationAtWork: React.FC<{ scope: string }> = ({ scope }) => {
  const base = `/api/v1/org/${encodeURIComponent(scope)}`;
  const [page, setPage] = useState<AtWork | null>(null);
  const [work, setWork] = useState<Work[]>([]);
  const [unread, setUnread] = useState('');
  const [said, setSaid] = useState('');
  const [refused, setRefused] = useState('');
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<Record<string, string>>({});
  const [typed, setTyped] = useState('');
  const [days, setDays] = useState('31');
  const baseRef = useRef(base);
  baseRef.current = base;

  const load = useCallback(async () => {
    const issuedFor = base;
    try {
      const [d, a] = await Promise.all([apiJson<AtWork>(`${base}/duties`), apiJson<{ assignments: Work[] }>(`${base}/assignments`)]);
      if (issuedFor !== baseRef.current) return;
      setPage(d); setWork(a.assignments); setUnread('');
    } catch (e) { if (issuedFor === baseRef.current) setUnread(errorMessage(e)); }
  }, [base]);
  useEffect(() => { setPage(null); setWork([]); setSaid(''); setRefused(''); setTyped(''); void load(); }, [load]);

  const act = async (path: string, body: unknown, done: string) => {
    setBusy(true); setSaid(''); setRefused('');
    try { await apiJson(`${base}${path}`, { method: 'POST', body }); setSaid(done); await load(); } catch (e) { setRefused(errorMessage(e)); }
    setBusy(false);
  };

  if (unread) return <p role="alert" data-testid="at-work-unread" className="text-xs font-bold text-warn">Could not read the organisation at work — {unread}</p>;
  if (!page) return <p role="status" className={small}>Reading the organisation at work…</p>;
  const order = page.standing_order;
  const due = page.duties.filter(d => d.state !== 'not active');
  const n = Number(days);
  return (
    <div data-testid="organisation-at-work" className="space-y-6">
      <p role="status" aria-live="polite" data-testid="at-work-said" className={text}>{said}</p>
      {refused && <p role="alert" data-testid="at-work-refused" className="text-xs font-bold text-warn">Refused — {refused}</p>}

      <section aria-labelledby="work-order-h" className="space-y-2">
        <h4 id="work-order-h" className={head}>Your standing order for its duties</h4>
        <p data-testid="order-said" className={text}>{order.said}</p>
        <p className={small}>The Owner's switch is {page.switch.said}. An order opens standing duties only; you, or the person named, still accept or return every draft.</p>
        <form aria-label="Your standing order" className="flex flex-wrap gap-2 items-end" onSubmit={e => {
          e.preventDefault();
          void act('/duties/standing-order', order.standing ? { given: false, typed } : { given: true, typed, days: n },
            order.standing ? 'Your standing order is withdrawn.' : 'Your standing order is given.');
          setTyped('');
        }}>
          <label className="text-xs text-ink-secondary">Type {scope} to confirm
            <input className={field} autoComplete="off" value={typed} data-testid="order-typed" onChange={e => setTyped(e.target.value)} />
          </label>
          {!order.standing && (
            <label className="text-xs text-ink-secondary">For how many days (1 to {order.max_days})
              <input className={field} type="number" min={1} max={order.max_days} value={days} data-testid="order-days" onChange={e => setDays(e.target.value)} />
            </label>
          )}
          <button type="submit" className={go} data-testid="order-act"
            disabled={busy || typed !== scope || (!order.standing && !(Number.isInteger(n) && n >= 1 && n <= order.max_days))}>
            {order.standing ? 'Withdraw the order' : 'Give the order'}
          </button>
        </form>
      </section>

      <section aria-labelledby="work-duties-h" className="space-y-2">
        <h4 id="work-duties-h" className={head}>Its roles' standing duties</h4>
        <ul data-testid="at-work-duties" className="space-y-2">
          {due.map(d => (
            <li key={d.duty_key} data-testid={`duty-${d.duty_key}`} className="rounded-xl border border-subtle p-2 space-y-1">
              <p className="text-xs text-ink">{d.title}: {d.duty} ({d.every}, {d.period})</p>
              <p className={small}>{d.state}{d.why ? ` — ${d.why}` : ''}. Checked by {d.review_seat}{d.review_for ? `, for ${d.review_for}, which no person holds` : ''}.</p>
              {d.state === 'due' && (
                <button type="button" className={quiet} disabled={busy} aria-label={`File it: ${d.title}'s duty`}
                  onClick={() => { void act('/duties/file', { duty_key: d.duty_key }, `Filed ${d.title}'s duty: it waits for you to open it.`); }}>File it</button>
              )}
            </li>
          ))}
        </ul>
        {due.length === 0 && <p className={text}>No active role has a standing duty here.</p>}
      </section>

      <section aria-labelledby="work-assignments-h" className="space-y-2">
        <h4 id="work-assignments-h" className={head}>Its assignments</h4>
        {work.length === 0 && <p data-testid="at-work-none" className={text}>No assignment yet.</p>}
        <ul className="space-y-2">
          {work.map(a => {
            const uses = a.from_duty?.uses;
            return (
              <li key={a.assignment_id} data-testid={`work-${a.assignment_id}`} className="rounded-xl border border-subtle p-2 space-y-1">
                <p className="text-xs text-ink">{a.objective} ({a.state})</p>
                <p className={small}>{a.responsible.label}. Checked by {a.human_review.label} against: {a.acceptance_criterion}</p>
                <p className={small}>{a.run ? a.run.said : 'not opened'}</p>
                {a.state === 'open' && a.responsible.holder === 'ai' && !a.run && uses && (
                  <button type="button" className={quiet} disabled={busy} aria-label={`Open its work: ${a.objective}`}
                    onClick={() => { void act(`/assignments/${a.assignment_id}/run`, { act: 'draft', uses, budget_tokens: DUTY_TOKENS }, 'Opened: its run is queued.'); }}>Open its work</button>
                )}
                {a.output && (
                  <details>
                    <summary className="text-xs text-accent-2 cursor-pointer">{a.output.label}</summary>
                    <p className="text-xs text-ink-secondary whitespace-pre-wrap break-words">{a.output.text}</p>
                  </details>
                )}
                {a.state === 'delivered' && a.you_review && (
                  <div className="flex flex-wrap gap-2 items-end">
                    <label className="text-xs text-ink-secondary flex-1">Your check against the criterion
                      <input className={field} value={note[a.assignment_id] ?? ''} maxLength={400}
                        onChange={e => setNote({ ...note, [a.assignment_id]: e.target.value })} />
                    </label>
                    {([[true, 'Met: accept'], [false, 'Not met: send back']] as const).map(([met, label]) => (
                      <button key={label} type="button" className={met ? go : quiet} disabled={busy || !(note[a.assignment_id] ?? '').trim()}
                        onClick={() => { void act(`/assignments/${a.assignment_id}/check`, { met, note: note[a.assignment_id] }, met ? 'Accepted.' : 'Sent back, with your reason.'); }}>{label}</button>
                    ))}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </section>

      <section aria-labelledby="work-proposals-h" className="space-y-2">
        <h4 id="work-proposals-h" className={head}>Role changes proposed</h4>
        <p className={small}>A proposal applies nothing: a person decides its Change Control record, and then you apply it here.</p>
        {page.proposals.length === 0 && <p data-testid="at-work-no-proposals" className={text}>No role change is proposed.</p>}
        <ul className="space-y-2">
          {page.proposals.map(p => (
            <li key={p.proposal_id} data-testid={`proposal-${p.proposal_id}`} className="rounded-xl border border-subtle p-2 space-y-2">
              <p className="text-xs text-ink">{p.seat_id}: {p.propose}</p>
              <p className={text}>{p.why}</p>
              <p className={small}>Needs a {p.needs.change_type} record naming {p.needs.names}.</p>
              <ProposalActs scope={scope} p={p} onApplied={() => { void load(); }} />
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="work-findings-h" className="space-y-2">
        <h4 id="work-findings-h" className={head}>Findings of its independent assurance, and the role that owns each</h4>
        <p className={small}>Read only: the owning role drafts a remedy and never closes the finding; only a later run of the same check says it is gone.</p>
        {page.ivva_findings.length === 0 && <p data-testid="at-work-no-findings" className={text}>No finding is recorded.</p>}
        <ul className="space-y-2">
          {page.ivva_findings.map(f => (
            <li key={f.key} data-testid={`finding-${f.key}`} className="rounded-xl border border-subtle p-2 space-y-1">
              <p className="text-xs text-ink">{f.title} ({f.state})</p>
              <p className={small}>{f.check}. {f.to_role ? `Owned by ${f.to_role}` : 'No role here holds it now'}{f.assignment_id ? `: its work ${f.assignment_id}` : ''}.</p>
              {f.state === 'stands' && !f.assignment_id && f.to_role && (
                <button type="button" className={quiet} disabled={busy} aria-label={`Give it to its role, ${f.to_role}: ${f.title}`}
                  onClick={() => { void act('/duties/ivva-finding', { key: f.key }, `Given to ${f.to_role} as work.`); }}>Give it to its role</button>
              )}
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="work-card-h" className="space-y-2">
        <h4 id="work-card-h" className={head}>Its roles' work, counted</h4>
        <p className={small}>{page.scorecard.said}</p>
        {page.scorecard.seats.length > 0 && (
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="The roles' work, counted">
            <table data-testid="at-work-card" className="w-full border border-subtle">
              <caption className="sr-only">Each role's work over the window: counts, never a person and never a score</caption>
              <thead>
                <tr className="text-left text-xs text-ink-muted">
                  {['Role', 'To check', 'Open', 'Overdue', 'Accepted', 'Sent back', 'Failed', 'Verified by IVVA'].map(h => <th key={h} scope="col" className="p-2">{h}</th>)}
                </tr>
              </thead>
              <tbody>
                {page.scorecard.seats.map(r => (
                  <tr key={r.seat_id} className="border-t border-subtle text-xs text-ink-secondary">
                    <th scope="row" className="p-2 text-left font-normal text-ink">{r.seat_id}</th>
                    {[r.waiting_for_a_check, r.open, r.overdue, r.accepted, r.returned, r.failed, r.independently_verified].map((v, i) => <td key={i} className="p-2">{v}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
