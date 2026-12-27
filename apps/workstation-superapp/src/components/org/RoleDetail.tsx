// G113 (P18.7; FU-3214) - ONE ROLE'S PAGE, drawn from GET /api/v1/org/{scope}/roles/{seat_id} alone: its record (remit,
// authority, what it may never do), its state as the tree says it, its holder (an AI seat, or a person by their one
// engagement word only - never a name), its standing duties (G110b), its runs and drafts (G110a: a draft stays a draft
// until the named person checks it), its outcomes and lessons (G112: "not independently verified" unless IVVA says
// otherwise) and the owner's acts (RoleActs: each starts the existing Change Control path; this page activates nothing).
// An IVVA seat's page is read only. A refusal is said in the server's own words.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';
import { RoleActs, type RoleAct } from './RoleActs';
import { StateChip, type TreeNode } from './OrganisationTree';

export interface RoleRun {
  assignment_id: string; objective: string | null; state: string | null; from_duty: boolean;
  run: { said: string | null; job_state: string | null } | null;
  draft: { draft: boolean; label: string; at: string | null } | null;
  checks: { met: boolean | null; at: string | null }[];
  outcomes: { kind: string | null; evidence_class: string | null; at: string | null; independent: string | null }[];
}
export interface RoleAnswer {
  scope: string; seat_id: string; title: string; tier: string; node: TreeNode; state_basis: string;
  record: { remit?: string; inputs?: string[]; outputs?: string[]; authority?: { may?: string[]; never?: string[]; decides?: boolean };
    reporting_line?: string; sponsor?: string | null; segregated_from?: string[]; activation?: string | null; fill?: string };
  human_reserved: string[]; holder: { kind: string; said: string; engagement?: string };
  duties: { rows: Record<string, string | null>[]; basis: string };
  runs: RoleRun[]; runs_basis: string;
  outcomes: { kind: string | null; assignment_id: string | null; evidence_class: string | null; at: string | null; independent: string | null }[];
  lessons: { record_id: string; version: number; text: string }[]; lessons_basis: string;
  scorecard?: { row: Record<string, number | string> | null; said: string };
  terms?: { mandate: string | null; cadence: Record<string, string> };
  acts: RoleAct[]; acts_said: string; read_only: boolean;
}

const head = 'text-xs font-semibold text-accent-2';
const body = 'text-xs text-ink-secondary leading-relaxed';
const basis = 'text-xs text-ink-muted leading-relaxed';

export const RoleDetail: React.FC<{ scope: string; seatId: string; onBack: () => void }> = ({ scope, seatId, onBack }) => {
  const [role, setRole] = useState<RoleAnswer | null>(null);
  const [readError, setReadError] = useState('');
  const [asked, setAsked] = useState(0);
  const url = `/api/v1/org/${encodeURIComponent(scope)}/roles/${encodeURIComponent(seatId)}`;
  const urlRef = useRef(url);
  urlRef.current = url;
  const backRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    setRole(null); setReadError('');
    const issuedFor = url;
    apiJson<RoleAnswer>(issuedFor)
      .then(r => { if (issuedFor === urlRef.current) setRole(r); })
      .catch(e => { if (issuedFor === urlRef.current) setReadError(errorMessage(e)); });
  }, [url, asked]);
  useEffect(() => { backRef.current?.focus(); }, [seatId]);

  return (
    <article aria-labelledby="role-title" data-testid="role-detail" className="space-y-4">
      <button ref={backRef} type="button" data-testid="role-back" onClick={onBack}
        className="px-3 py-1 rounded-xl text-xs font-semibold text-ink-secondary border border-subtle hover:bg-surface-raised focus-visible:ring-2 focus-visible:ring-focus">
        Back to the tree
      </button>
      {readError ? (
        <p data-testid="role-unread" role="alert" className="text-xs font-bold text-warn">Could not read this role — {readError}</p>
      ) : !role ? (
        <p role="status" className="text-xs text-ink-muted">Reading the role…</p>
      ) : (
        <>
          <header className="space-y-1">
            <h4 id="role-title" className="text-sm font-semibold text-ink">{role.title}</h4>
            <p className="flex items-center gap-2 flex-wrap"><StateChip shown={role.node.shown} />
              <span className="text-xs text-ink-muted">{role.node.runs}</span></p>
            {role.node.shown_because && <p className={basis}>{role.node.shown_because}</p>}
            <p className={basis}>{role.state_basis}</p>
          </header>

          <section aria-labelledby="role-record-h" className="space-y-1">
            <h5 id="role-record-h" className={head}>Its remit and authority</h5>
            <p data-testid="role-remit" className={body}>{role.record.remit}</p>
            {role.terms?.mandate && <p data-testid="role-mandate" className={body}>As its owner words it: {role.terms.mandate}</p>}
            <p className={body}>May: {(role.record.authority?.may ?? []).join(', ')}. Decides: {role.record.authority?.decides ? 'yes' : 'no'}.</p>
            <p data-testid="role-reserved" className={body}>Reserved to a person, never this seat: {role.human_reserved.join(', ')}.</p>
          </section>

          <section aria-labelledby="role-holder-h" className="space-y-1">
            <h5 id="role-holder-h" className={head}>Who holds it</h5>
            <p data-testid="role-holder" className={body}>{role.holder.said}</p>
          </section>

          <section aria-labelledby="role-duties-h" className="space-y-1">
            <h5 id="role-duties-h" className={head}>Its standing duties</h5>
            {role.duties.rows.length === 0 ? <p className={body}>No standing duty.</p> : (
              <ul data-testid="role-duties" className="text-xs text-ink-secondary list-disc pl-4 space-y-1">
                {role.duties.rows.map((d, i) => (
                  <li key={d.duty_key ?? i}>{d.duty} ({d.every}): {d.state}{d.why ? ` — ${d.why}` : ''}</li>
                ))}
              </ul>
            )}
            <p className={basis}>{role.duties.basis}</p>
          </section>

          <section aria-labelledby="role-runs-h" className="space-y-1">
            <h5 id="role-runs-h" className={head}>Its runs and drafts</h5>
            {role.runs.length === 0 ? <p data-testid="role-no-runs" className={body}>No run yet.</p> : (
              <table data-testid="role-runs" className="w-full border border-subtle rounded-xl">
                <caption className="sr-only">This role's assignments, each run's status, its draft and its outcomes</caption>
                <thead>
                  <tr className="text-left text-xs uppercase tracking-widest text-ink-muted">
                    <th scope="col" className="p-2">Assignment</th>
                    <th scope="col" className="p-2">Run</th>
                    <th scope="col" className="p-2">Draft</th>
                    <th scope="col" className="p-2">Outcomes</th>
                  </tr>
                </thead>
                <tbody>
                  {role.runs.map(r => (
                    <tr key={r.assignment_id} data-testid={`role-run-${r.assignment_id}`} className="border-t border-subtle">
                      <th scope="row" className="p-2 text-xs text-ink text-left font-normal align-top">{r.objective} ({r.state})</th>
                      <td className="p-2 text-xs text-ink-secondary align-top">{r.run ? r.run.said : 'not opened'}</td>
                      <td className="p-2 text-xs text-ink-secondary align-top">{r.draft ? r.draft.label : 'none yet'}</td>
                      <td className="p-2 text-xs text-ink-secondary align-top">
                        {r.outcomes.length === 0 ? 'none' : r.outcomes.map(o => `${o.kind} (${o.independent ?? 'not stated'})`).join('; ')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <p data-testid="role-runs-basis" className={basis}>{role.runs_basis}</p>
          </section>

          {role.scorecard?.row && (
            <section aria-labelledby="role-card-h" className="space-y-1">
              <h5 id="role-card-h" className={head}>Its work, counted</h5>
              <p data-testid="role-card" className={body}>
                {[['waiting_for_a_check', 'waiting for a check'], ['overdue', 'overdue'], ['accepted', 'accepted'], ['returned', 'sent back'],
                  ['failed', 'failed'], ['not_independently_verified', 'not independently verified']]
                  .map(([k, said]) => `${role.scorecard?.row?.[k] ?? 0} ${said}`).join(', ')}.
              </p>
              <p className={basis}>{role.scorecard.said}</p>
            </section>
          )}

          <section aria-labelledby="role-lessons-h" className="space-y-1">
            <h5 id="role-lessons-h" className={head}>Its lessons</h5>
            {role.lessons.length === 0 ? <p className={body}>No lesson kept.</p> : (
              <ul data-testid="role-lessons" className="text-xs text-ink-secondary list-disc pl-4">
                {role.lessons.map(l => <li key={l.record_id}>{l.text}</li>)}
              </ul>
            )}
            <p className={basis}>{role.lessons_basis}</p>
          </section>

          <section aria-labelledby="role-acts-h" className="space-y-2">
            <h5 id="role-acts-h" className={head}>The owner's acts</h5>
            <p data-testid="role-acts-said" className={basis}>{role.acts_said}</p>
            {!role.read_only && role.acts.length > 0 && (
              <RoleActs scope={role.scope} seatId={role.seat_id} title={role.title} acts={role.acts}
                onApplied={() => setAsked(n => n + 1)} />
            )}
          </section>
        </>
      )}
    </article>
  );
};
