// G136c (P18.5; FU-3129) - THE COCKPIT'S ONE CONTROL FOR THE OWNER'S MAKE ACT (G111). The entity's identity state is
// read from GET /api/v1/org/{vsb_id}/view alone (its service_identities, each said as the server says it: "service
// identity: entity" or "service identity: ivva", revoked or live; never a seat, never a person). The one control files
// exactly the existing make act - POST /api/v1/org/{vsb_id}/service-identity with the kind and the entity's id typed
// back - and nothing else: no revoke, no key, no machine. The server is the guard: only the entity's owner, a person at
// their own session, may make it; a machine, a service identity or an issued key (an administrator's included) is
// refused there, and its refusal is said in its own words. The control waits for the id typed back.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

export interface IdentityRow { said: string; kind?: string; revoked?: boolean; seat?: boolean; counted_as_person?: boolean }
interface ViewAnswer { service_identities: IdentityRow[]; basis: Record<string, string> }

//  the two kinds an entity's owner makes (G111's route takes these two words only)
export const MAKE_KINDS: { kind: 'entity' | 'ivva'; stored: string; label: string }[] = [
  { kind: 'entity', stored: 'entity_service', label: "the entity's service identity" },
  { kind: 'ivva', stored: 'ivva_service', label: 'its ivva identity (grants that only read)' },
];

const field = 'w-full p-2 rounded-xl border border-subtle bg-surface text-xs text-ink focus-visible:ring-2 focus-visible:ring-focus';
const go = 'px-3 py-1 rounded-xl text-xs font-semibold bg-accent text-accent-ink disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-focus';

export const ServiceIdentityPanel: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [rows, setRows] = useState<IdentityRow[] | null>(null);
  const [basis, setBasis] = useState('');
  const [readError, setReadError] = useState('');
  const [kind, setKind] = useState<'entity' | 'ivva'>('entity');
  const [typed, setTyped] = useState('');
  const [said, setSaid] = useState('');
  const [refused, setRefused] = useState('');
  const [busy, setBusy] = useState(false);
  const url = `/api/v1/org/${encodeURIComponent(vsbId)}/view`;
  const urlRef = useRef(url);
  urlRef.current = url;

  const read = async (issuedFor: string) => {
    try {
      const r = await apiJson<ViewAnswer>(issuedFor);
      if (issuedFor !== urlRef.current) return;
      setRows((r.service_identities ?? []).filter(x => MAKE_KINDS.some(k => k.stored === x.kind)));
      setBasis(r.basis?.service_identities ?? ''); setReadError('');
    } catch (e) {
      if (issuedFor === urlRef.current) { setRows(null); setReadError(errorMessage(e)); }
    }
  };

  useEffect(() => {
    setRows(null); setReadError(''); setTyped(''); setSaid(''); setRefused(''); setBusy(false);
    void read(url);
  }, [url]);

  const make = async () => {
    if (typed !== vsbId || busy) return;
    const issuedFor = url;
    setBusy(true); setSaid(''); setRefused('');
    try {
      const r = await apiJson<{ said: string }>(`/api/v1/org/${encodeURIComponent(vsbId)}/service-identity`, {
        method: 'POST', body: { kind, typed } });
      if (issuedFor !== urlRef.current) return;
      setSaid(r.said); setTyped('');
      await read(issuedFor);
    } catch (e) {
      if (issuedFor === urlRef.current) setRefused(errorMessage(e));
    } finally {
      if (issuedFor === urlRef.current) setBusy(false);
    }
  };

  const held = (stored: string) => (rows ?? []).find(r => r.kind === stored && !r.revoked);
  return (
    <section aria-labelledby="service-identity-h" data-testid="service-identity" className="space-y-3">
      <h4 id="service-identity-h" className="text-xs font-semibold text-accent-2">This entity's service identity</h4>
      {readError ? (
        <p data-testid="service-identity-unread" role="alert" className="text-xs font-bold text-warn leading-relaxed">
          Could not read this entity's service identities — {readError}
        </p>
      ) : rows === null ? (
        <p role="status" className="text-xs text-ink-muted">Reading this entity's service identities…</p>
      ) : (
        <>
          <ul data-testid="service-identity-state" aria-label="Its service identities now" className="text-xs text-ink-secondary list-disc pl-4">
            {MAKE_KINDS.map(k => {
              const rs = rows.filter(r => r.kind === k.stored);
              return (
                <li key={k.kind} data-testid={`service-identity-${k.kind}`}>
                  {rs.length === 0 ? `${k.label}: none made` : rs.map(r => `${r.said}${r.revoked ? ' (revoked)' : ' (live)'}`).join('; ')}
                </li>
              );
            })}
          </ul>
          {basis && <p data-testid="service-identity-basis" className="text-xs text-ink-muted leading-relaxed">{basis}</p>}
          <form aria-label="Make this entity's service identity" onSubmit={e => { e.preventDefault(); void make(); }} className="space-y-2">
            <fieldset className="space-y-1">
              <legend className="text-xs text-ink-secondary">Which identity</legend>
              {MAKE_KINDS.map(k => (
                <label key={k.kind} className="flex items-center gap-2 text-xs text-ink">
                  <input type="radio" name="service-identity-kind" value={k.kind} checked={kind === k.kind}
                    disabled={!!held(k.stored)} onChange={() => setKind(k.kind)} />
                  {k.label}{held(k.stored) ? ' (made)' : ''}
                </label>
              ))}
            </fieldset>
            <label htmlFor="service-identity-typed" className="block text-xs text-ink-secondary">
              Type the entity's id, {vsbId}, to confirm
            </label>
            <input id="service-identity-typed" data-testid="service-identity-typed" value={typed} autoComplete="off"
              onChange={e => setTyped(e.target.value)} className={field} />
            <button type="submit" data-testid="service-identity-make" disabled={typed !== vsbId || busy || !!held(MAKE_KINDS.find(k => k.kind === kind)!.stored)} className={go}>
              Make it
            </button>
          </form>
          {said && <p data-testid="service-identity-said" role="status" className="text-xs text-ink-secondary">{said}</p>}
          {refused && <p data-testid="service-identity-refused" role="alert" className="text-xs font-bold text-warn">Refused — {refused}</p>}
        </>
      )}
    </section>
  );
};
