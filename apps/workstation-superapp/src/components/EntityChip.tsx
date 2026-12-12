// W2411 (merged round G14; P11.20) - WITHIN WORKSTATION AN ENTITY SHOWS ITS IDENTITY, NEVER AT THE COST OF THE
// PLATFORM'S STATES. The entity's name, mark and accent are drawn on this chip and nowhere else: (1) the accent is the
// one GET /api/v1/vsb/{id}/design decided (the entity's own only where it clears its floors, else the platform's,
// with the reason); (2) every state the platform draws - danger, warning, simulated, held, unavailable, permission -
// keeps the system tokens whatever the accent, so the accent only edges this chip and is never a state's colour;
// (3) a change of entity reads the chip again and drops a late answer for the entity before, so no earlier entity's
// accent remains. The accent reaches the page as a CSS variable on the chip alone (no colour is typed here).
import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';
import { useThemeIfProvided } from '../theme/ThemeContext';

type Scheme = 'light' | 'dark';
export interface EntityDesign {
  vsb_id: string;
  name: string;
  mark: string;
  accent: Record<Scheme, { accent: string; own: boolean; why: string }>;
}

export const ENTITY_ACCENT_VAR = '--entity-accent';

export const EntityChip: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const theme = useThemeIfProvided();
  const scheme: Scheme = theme?.resolved === 'light' ? 'light' : 'dark';
  const [design, setDesign] = useState<EntityDesign | null>(null);
  const [err, setErr] = useState('');

  useEffect(() => {
    let current = true;                 // P11.20 clause 3: an answer for the entity before is set aside
    setDesign(null); setErr('');
    if (!vsbId) return () => { current = false; };
    apiJson<EntityDesign>(`/api/v1/vsb/${encodeURIComponent(vsbId)}/design`)
      .then(d => { if (current) setDesign(d); })
      .catch(e => { if (current) setErr(errorMessage(e)); });
    return () => { current = false; };
  }, [vsbId]);

  if (!vsbId) return null;
  if (err) return <p data-testid="entity-chip-unread" className="text-[10px] text-ink-muted">The entity's identity could not be read. {err}</p>;
  if (!design) return null;
  const a = design.accent[scheme];
  //  the accent edges the chip and its mark only, through one CSS variable set here (no arbitrary colour class)
  const edge = { borderColor: `var(${ENTITY_ACCENT_VAR})` } as React.CSSProperties;
  const style = { [ENTITY_ACCENT_VAR]: a.accent, ...edge } as React.CSSProperties;
  return (
    <span data-testid="entity-chip" data-entity={design.vsb_id} data-accent={a.accent} data-accent-own={a.own ? 'yes' : 'no'}
      title={a.why} style={style}
      className="inline-flex items-center gap-2 rounded-full border-2 bg-surface px-3 py-1 text-xs font-bold text-ink">
      <span aria-hidden="true" data-testid="entity-chip-mark" style={edge}
        className="inline-flex h-5 w-5 items-center justify-center rounded-full border text-[10px] font-black text-ink">
        {design.mark}
      </span>
      <span data-testid="entity-chip-name">{design.name}</span>
      <span className="sr-only">{a.own ? 'the entity\'s own accent' : 'the platform\'s accent'}</span>
    </span>
  );
};
