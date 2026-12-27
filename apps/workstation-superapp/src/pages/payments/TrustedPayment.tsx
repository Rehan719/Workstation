// W3329 (AP-30, P17.29; merged round G36) - THE TRUSTED PAYMENT SURFACE: a deterministic page, never A2UI.
//
// It shows a person's own requests to sign an AP2 open mandate (simulation only: synthetic, XTS) as the server reads
// them (GET /api/v1/interop/ap2/surface, agentic_core/interop/ap2/flows.py view()): FIXED VOCABULARY PLUS IDS. Every
// word drawn here is one of WORDS below; every value from the server is an id, a status of STATUS_WORDS, an integer
// amount in minor units (formatted by amountText(), the one function), an instant or a digest. No model output, no
// A2UI surface and no text a person, a model or a peer wrote is drawn (the guard test_w3329_ reads this file).
//
// THE DECISION is a W2111 exact approval (ap2.mandate.sign, HIGH):
//   * sign-in on: a person decides here through Change Control's own review route (an administrator's verified
//     override, approved with the Board's ratification asked of another person, or refused);
//   * sign-in off: THE PAGE DECIDES NOTHING. It says the decision is the Owner's at the console and shows the two
//     commands; no decide, refuse, sign or complete control is drawn (G44a, FU-2969: G36 drew "Sign the mandate" with
//     sign-in off too; it is drawn with sign-in on only, so with it off this page acts on nothing).
// Once approved and ratified, the person signs their own open mandate through the trusted surface's signing route
// (POST /api/v1/interop/ap2/mandates/sign), which checks the approval's digest against the claims. The signed mandate is
// kept for them on the server, never shown here; their flow over it (POST /api/v1/interop/ap2/surface/flows, simulation
// only) is asked for by the request's id, completed by themselves or left to the simulated shopping agent.
import React, { useCallback, useEffect, useState } from 'react';
import { Button } from '@workstation/ui';
import { apiJson, errorMessage } from '../../lib/api';

export type RequestView = {
  cca_id: string; status: string; kind: string; merchant: string; person: string; mode: string; currency: string;
  limit_minor: number; items: string[]; payee: string | null; expires_at: number; claims_digest: string;
  payload_sha256: string; claims: Record<string, unknown>;
};
export type SurfaceAnswer = { signin_on: boolean; decides_here: boolean; console: string[]; requests: RequestView[];
  mode: string };

export const WORDS = {
  title: 'Trusted payment surface',
  intro: 'Requests to sign a payment mandate. Simulation only: synthetic money, no real payment.',
  none: 'No requests to sign.',
  loading: 'Reading your requests...',
  console: 'The decision is the Owner\'s, at the console. This page decides nothing while sign-in is off.',
  request: 'Request',
  kind: 'Mandate',
  merchant: 'Merchant',
  person: 'Person',
  limit: 'At most',
  items: 'Items',
  payee: 'Payee',
  expires: 'Expires',
  digest: 'Mandate digest',
  payload: 'Approval digest',
  decide: 'Approve',
  refuse: 'Refuse',
  sign: 'Sign the mandate',
  signed: 'Signed. Simulation only: no real money moves.',
  complete: 'Complete it myself (simulation)',
  agent: 'Let the simulated agent complete it',
  completed: 'Completed once. Simulation only: a synthetic balance was charged, no real money moved.',
  decided: 'Decided.',
  failed: 'Not done:',
} as const;

export const STATUS_WORDS: Record<string, string> = {
  awaiting_decision: 'Waiting for a decision',
  awaiting_ratification: 'Approved; waiting for the Board\'s ratification by another person',
  ready_to_sign: 'Approved and ratified: ready to sign',
  refused: 'Refused',
  used: 'Signed already',
  signed: 'Signed: kept for you, not completed yet',
  completed: 'Completed in simulation: charged once',
  expired: 'Expired',
};

const KIND_WORDS: Record<string, string> = {
  OpenCheckoutMandate: 'Open checkout mandate',
  OpenPaymentMandate: 'Open payment mandate',
};

/** THE ONE FUNCTION that formats an amount: integer minor units, two places, and the currency code. */
export function amountText(minor: number, currency: string): string {
  if (!Number.isInteger(minor) || minor < 0) return '-';
  const whole = Math.floor(minor / 100);
  const part = String(minor % 100).padStart(2, '0');
  return `${whole}.${part} ${currency}`;
}

function instantText(t: number): string {
  return Number.isInteger(t) ? new Date(t * 1000).toISOString().replace('.000Z', 'Z') : '-';
}

const Row: React.FC<{ label: string; value: string }> = ({ label, value }) => (
  <div className="flex flex-wrap gap-2 text-sm">
    <dt className="text-ink-secondary min-w-[9rem]">{label}</dt>
    <dd className="text-ink font-mono break-all">{value}</dd>
  </div>
);

export const TrustedPayment: React.FC = () => {
  const [answer, setAnswer] = useState<SurfaceAnswer | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [done, setDone] = useState<Record<string, string>>({});

  const read = useCallback(() => {
    apiJson<SurfaceAnswer>('/api/v1/interop/ap2/surface').then(a => { setAnswer(a); setFailure(null); },
      e => setFailure(errorMessage(e)));
  }, []);
  useEffect(() => { read(); }, [read]);

  const act = async (id: string, url: string, body: unknown, said: string) => {
    try {
      await apiJson(url, { method: 'POST', body });
      setDone(d => ({ ...d, [id]: said }));
      read();
    } catch (e) {
      setDone(d => ({ ...d, [id]: `${WORDS.failed} ${errorMessage(e)}` }));
    }
  };

  return (
    <div className="max-w-3xl mx-auto pt-8 space-y-4" data-testid="trusted-payment">
      <h1 className="text-2xl font-black text-ink">{WORDS.title}</h1>
      <p className="text-sm text-ink-secondary">{WORDS.intro}</p>
      {failure && <p role="alert" className="text-sm text-danger">{`${WORDS.failed} ${failure}`}</p>}
      {!answer && !failure && <p role="status" className="text-sm text-ink-secondary">{WORDS.loading}</p>}
      {answer && !answer.decides_here && (
        <div className="rounded-xl border border-subtle bg-surface p-4 space-y-2" data-testid="trusted-console">
          <p className="text-sm text-ink">{WORDS.console}</p>
          {answer.console.map(c => <code key={c} className="block text-xs text-ink font-mono">{c}</code>)}
        </div>
      )}
      {answer && answer.requests.length === 0 && <p className="text-sm text-ink-secondary">{WORDS.none}</p>}
      {answer?.requests.map(r => (
        <section key={r.cca_id} className="rounded-xl border border-subtle bg-surface p-4 space-y-3"
          data-testid={`trusted-request-${r.cca_id}`}>
          <h2 className="text-lg font-bold text-ink">{`${WORDS.request} ${r.cca_id}`}</h2>
          <p className="text-sm text-ink" data-testid="trusted-status">{STATUS_WORDS[r.status] ?? '-'}</p>
          <dl className="space-y-1">
            <Row label={WORDS.kind} value={KIND_WORDS[r.kind] ?? '-'} />
            <Row label={WORDS.merchant} value={r.merchant} />
            <Row label={WORDS.person} value={r.person} />
            <div className="flex flex-wrap gap-2 text-sm">
              <dt className="text-ink-secondary min-w-[9rem]">{WORDS.limit}</dt>
              <dd className="text-ink font-mono" data-testid="trusted-amount">{amountText(r.limit_minor, r.currency)}</dd>
            </div>
            {r.items.length > 0 && <Row label={WORDS.items} value={r.items.join(', ')} />}
            {r.payee && <Row label={WORDS.payee} value={r.payee} />}
            <Row label={WORDS.expires} value={instantText(r.expires_at)} />
            <div className="flex flex-wrap gap-2 text-sm">
              <dt className="text-ink-secondary min-w-[9rem]">{WORDS.digest}</dt>
              <dd className="text-ink font-mono break-all" data-testid="trusted-digest">{r.claims_digest}</dd>
            </div>
            <Row label={WORDS.payload} value={r.payload_sha256} />
          </dl>
          <div className="flex flex-wrap gap-2">
            {answer.decides_here && r.status === 'awaiting_decision' && (<>
              <Button onClick={() => act(r.cca_id, `/api/v1/cca/${encodeURIComponent(r.cca_id)}/review`,
                { override_decision: 'approved', board_ratification_requested: true,
                  reviewer_notes: 'decided on the trusted payment surface' }, WORDS.decided)}>{WORDS.decide}</Button>
              <Button variant="outline" onClick={() => act(r.cca_id, `/api/v1/cca/${encodeURIComponent(r.cca_id)}/review`,
                { override_decision: 'rejected', owner_decision_acknowledged: true,
                  reviewer_notes: 'refused on the trusted payment surface' }, WORDS.decided)}>{WORDS.refuse}</Button>
            </>)}
            {answer.decides_here && r.status === 'signed' && ([[true, WORDS.complete], [false, WORDS.agent]] as const).map(
              ([present, word]) => (
                <Button key={word} variant={present ? undefined : 'outline'} onClick={() => act(r.cca_id,
                  '/api/v1/interop/ap2/surface/flows', { approval_id: r.cca_id, idempotency_key: r.cca_id, present },
                  WORDS.completed)}>{word}</Button>
              ))}
            {answer.decides_here && r.status === 'ready_to_sign' && (
              <Button onClick={() => act(r.cca_id, '/api/v1/interop/ap2/mandates/sign',
                { claims: r.claims, approval_id: r.cca_id }, WORDS.signed)}>{WORDS.sign}</Button>
            )}
          </div>
          {done[r.cca_id] && <p role="status" className="text-sm text-ink-secondary">{done[r.cca_id]}</p>}
        </section>
      ))}
    </div>
  );
};

export default TrustedPayment;
