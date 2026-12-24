// G83 (FU-2820, P10.25 clause 1) - THE GMP PANEL (HS-7; held, the holds register's H69, numbered at G83's landing), in
// the Science hub's Manage tab. It reads GET /api/v1/science/gmp/panel: the QA roster (each signatory id, its name, its
// role, the account it is bound to or that it is bound to none) and the records within the reader's reach (each id,
// kind, state, maker, dates and who signed it; never a record's text). Its readers are the administrator and the
// accounts bound to a QA signatory id: every other account is answered as a path that does not exist, and the panel
// then draws NOTHING. A reader the hold keeps back reads its sentence. The signing is the existing POST
// /api/v1/science/gmp/records/{record_id}/sign, offered only to an account bound to a signatory id, and only on a
// record awaiting sign-off; the server's own refusal is said in its words. Nothing on the panel is a regulatory
// determination; it says the records' states as kept.
import React, { useEffect, useState } from 'react';

import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { HoldMark } from '../HoldMark';   // batch 3 landing: G81's hold marks (FU-2966) reach G83's panel, H69

export const GMP_PANEL_URL = '/api/v1/science/gmp/panel';

type Panel = {
  roster: Array<{ signatory_id: string; name?: string; role?: string; account?: string | null; bound: boolean;
                  added_at?: string; earlier_bindings?: number }>;
  records: Array<{ record_id: string; kind?: string; state?: string; owner?: string | null; submitted_at?: string;
                   signatory_id?: string | null; signed_at?: string | null; signed_by_account?: string | null;
                   text_changed_after_signing?: boolean }>;
  reader: { administrator: boolean; signs_as: string[] };
  engaged: boolean;
  said: string;
};

type State = { state: 'reading' } | { state: 'nothing' } | { state: 'held'; said: string }
  | { state: 'refused'; said: string } | { state: 'ok'; data: Panel };

const STATE_WORDS: Record<string, string> = {
  pending_qa: 'awaiting sign-off', signed: 'signed', rejected: 'rejected by the signatory',
};

export const ScienceGmp: React.FC = () => {
  const [read, setRead] = useState<State>({ state: 'reading' });
  const [said, setSaid] = useState('');
  const [as, setAs] = useState('');
  const load = async () => {
    try {
      const data = await apiJson<Panel>(GMP_PANEL_URL);
      setRead({ state: 'ok', data });
      setAs(a => a || (data.reader?.signs_as?.[0] ?? ''));
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) setRead({ state: 'nothing' });
      else if (e instanceof ApiError && e.status === 423) setRead({ state: 'held', said: e.detail });
      else setRead({ state: 'refused', said: errorMessage(e) });
    }
  };
  useEffect(() => { load(); }, []);

  if (read.state === 'reading' || read.state === 'nothing') return null;   // another account sees nothing
  if (read.state === 'held') {
    return <p data-testid="science-gmp-held" className="text-xs text-warn border border-amber-500/30 rounded-lg p-3"><HoldMark id="H69" />The GMP panel is held: {read.said}.</p>;
  }
  if (read.state === 'refused') return <p data-testid="science-gmp-refused" className="text-xs text-warn">{read.said}</p>;
  const p = read.data;
  const signs = p.reader?.signs_as ?? [];
  const sign = async (recordId: string, approve: boolean) => {
    try {
      await apiJson(`/api/v1/science/gmp/records/${encodeURIComponent(recordId)}/sign`,
        { method: 'POST', body: { signatory_id: as, approve, note: '' } });
      setSaid('');
      await load();
    } catch (e) {
      setSaid(errorMessage(e));
    }
  };
  return (
    <section data-testid="science-gmp-panel" className="space-y-3">
      <HoldMark id="H69" />
      <h4 className="text-xs font-semibold text-highlight">The GMP records and their signing</h4>
      <p data-testid="science-gmp-said" className="text-xs text-ink-muted">{p.said}</p>
      {!p.engaged && <p data-testid="science-gmp-none-engaged" className="text-xs text-warn">No QA signatory is on the roster, so no record is released.</p>}
      <table data-testid="science-gmp-roster" className="text-xs text-ink-secondary w-full">
        <caption className="text-left text-xs text-ink-muted pb-1">The QA roster</caption>
        <tbody>
          {p.roster.map(r => (
            <tr key={r.signatory_id} data-testid="science-gmp-signatory">
              <th scope="row" className="text-left pr-3 text-ink">{r.signatory_id}</th>
              <td className="pr-3">{String(r.name ?? '')}, {String(r.role ?? '')}</td>
              <td>{r.bound ? `bound to the account ${String(r.account)}` : 'bound to no account, so it cannot sign'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <ul data-testid="science-gmp-records" className="space-y-2">
        {p.records.length === 0 && <li className="text-xs text-ink-muted">No record is within your reach.</li>}
        {p.records.map(r => (
          <li key={`${r.owner ?? ''}/${r.record_id}`} data-testid="science-gmp-record" className="text-xs text-ink-secondary">
            <span className="font-semibold text-ink">{r.record_id}</span> ({String(r.kind ?? '')}) by {r.owner ? String(r.owner) : 'no named maker'}:{' '}
            {STATE_WORDS[String(r.state)] ?? String(r.state ?? '')}
            {r.signatory_id ? `, by ${r.signatory_id} on ${String(r.signed_at ?? '').slice(0, 10)}` : ''}
            {r.text_changed_after_signing ? ' - its text changed after signing, so it is withheld again' : ''}
            {signs.length > 0 && r.state === 'pending_qa' && (
              <span className="ml-2 inline-flex gap-2">
                <button type="button" data-testid="science-gmp-sign" onClick={() => sign(r.record_id, true)} className="px-2 py-1 rounded-lg bg-surface-raised text-highlight">Sign as {as}</button>
                <button type="button" data-testid="science-gmp-reject" onClick={() => sign(r.record_id, false)} className="px-2 py-1 rounded-lg bg-surface-raised text-ink">Reject as {as}</button>
              </span>
            )}
          </li>
        ))}
      </ul>
      {signs.length > 1 && (
        <label className="text-xs text-ink-muted flex flex-col gap-1">Sign as
          <select value={as} onChange={e => setAs(e.target.value)} className="bg-surface border border-subtle rounded-lg p-2 text-sm text-ink">
            {signs.map(s => <option key={s} value={s}>{s}</option>)}
          </select>
        </label>
      )}
      {signs.length === 0 && <p data-testid="science-gmp-not-a-signer" className="text-xs text-ink-muted">You are bound to no signatory id, so you read the records and do not sign them.</p>}
      {said && <p data-testid="science-gmp-sign-said" className="text-xs text-warn">{said}</p>}
    </section>
  );
};

export default ScienceGmp;
