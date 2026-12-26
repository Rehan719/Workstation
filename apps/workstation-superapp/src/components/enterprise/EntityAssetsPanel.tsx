// G136c (P18.20; FU-3141) - AN ENTITY'S PHYSICAL ASSETS AND THEIR RECORDS, drawn from GET /api/v1/assets/entities/{vsb_id}
// alone (G132): each asset as the server lists it (what it is, its kind, how it is held, in use or disposed) with its
// dated records, a figure only as the server says it (virtual WST, or "not stated"), and the answer's own sentences.
// None is needed: an entity with none listed is complete, and the page says the server's sentence, never its own.
// Read only: this panel writes nothing. A refusal is said in the server's own words and nothing is drawn.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

export interface AssetRecord {
  record_id: string; kind: string; on: string; note: string | null; amount_wst: number | string;
  currency: string | null; virtual: boolean; entered_by: string; entered_at: string;
}
export interface EntityAsset {
  asset_id: string; what: string; kind: string; held: string; state: string; entered_by: string; entered_at: string;
  records: AssetRecord[];
}
export interface EntityAssets { vsb_id: string; assets: EntityAsset[]; listed: number; needed: boolean; said: string[]; real_money: boolean }

const recordSaid = (r: AssetRecord) =>
  `${r.kind} on ${r.on}${r.note ? `: ${r.note}` : ''} — ${typeof r.amount_wst === 'number' ? `${r.amount_wst} ${r.currency ?? ''}`.trim() : r.amount_wst}`;

export const EntityAssetsPanel: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [answer, setAnswer] = useState<EntityAssets | null>(null);
  const [readError, setReadError] = useState('');
  const url = `/api/v1/assets/entities/${encodeURIComponent(vsbId)}`;
  const urlRef = useRef(url);
  urlRef.current = url;

  useEffect(() => {
    setAnswer(null); setReadError('');
    const issuedFor = url;
    apiJson<EntityAssets>(issuedFor)
      .then(r => { if (issuedFor === urlRef.current) setAnswer(r); })
      .catch(e => { if (issuedFor === urlRef.current) setReadError(errorMessage(e)); });
  }, [url]);

  return (
    <section aria-labelledby="entity-assets-h" data-testid="entity-assets" className="space-y-3">
      <h4 id="entity-assets-h" className="text-xs font-semibold text-accent-2">This entity's physical assets</h4>
      {readError ? (
        <p data-testid="entity-assets-unread" role="alert" className="text-xs font-bold text-warn leading-relaxed">
          Could not read this entity's assets — {readError}
        </p>
      ) : !answer ? (
        <p role="status" className="text-xs text-ink-muted">Reading this entity's assets…</p>
      ) : (
        <>
          <ul data-testid="entity-assets-said" className="text-xs text-ink-muted leading-relaxed list-disc pl-4">
            {answer.said.map((s, i) => <li key={i}>{s}</li>)}
          </ul>
          <p data-testid="entity-assets-listed" className="text-xs font-semibold text-ink-secondary">Listed: {answer.listed}</p>
          {answer.assets.length > 0 && (
            <ul aria-label="Assets and their records" className="space-y-2">
              {answer.assets.map(a => (
                <li key={a.asset_id} data-testid={`entity-asset-${a.asset_id}`} className="p-3 rounded-xl bg-surface border border-subtle space-y-1">
                  <p className="text-sm font-semibold text-ink">{a.what}</p>
                  <p className="text-xs text-ink-secondary">{a.kind}, {a.held}, {a.state}; entered by the {a.entered_by} on {a.entered_at}</p>
                  {a.records.length > 0 && (
                    <ul data-testid={`entity-asset-records-${a.asset_id}`} className="text-xs text-ink-muted list-disc pl-4">
                      {a.records.map(r => <li key={r.record_id}>{recordSaid(r)}</li>)}
                    </ul>
                  )}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  );
};
