// W1767 (merged round M31, P5.1) - AN ENTITY'S PENDING SECTIONS, AND WHAT EACH WAITS ON.
//
// An entity established while every stage was floor-served keeps only the founder's own words, its body pending
// (W1242b). This panel draws, for each section, the server's own answer (GET /api/v1/vsb/{id}/body/compose): its
// state, what it waits on, and what the founder may do. "Compose with the model" is offered only where the server says
// a model serves the section (the one per-domain rule decides which: religion and care stay on the platform's own
// model), and it is the founder's click (POST /api/v1/vsb/{id}/body/{section}/compose); "Write it yourself" is the
// existing door (the Cockpit's own box, or a link to it from Genesis). No door repeats the journey, nothing here
// says a section is written that the server does not, and every sentence shown is the server's.
import React, { useEffect, useRef, useState } from 'react';
import { HoldMark } from './HoldMark';   // G81 - this section names its hold
import { bodyOrNull } from '../lib/api';
import { SendOutside } from './SendOutside';   // FU-3771 - the one tick, for each press

type Row = { section: string; state: string; said: string; offers: string[]; waits_on: string | null };
type Offer = { vsb_id: string; composer: { serves: boolean; who: string | null; said: string }; basis: string; sections: Row[] };

async function said(r: Response): Promise<string> {
  try {
    const b = await r.json();
    const d = b?.detail;
    return typeof d === 'string' ? d : `the server answered ${r.status} with no reason`;
  } catch {
    return `the server answered ${r.status} with no reason`;
  }
}

export const PendingSections: React.FC<{
  vsbId: string;
  onWrite?: (section: string) => void;   // the Cockpit: its own box for that section
  writeHref?: string;                    // Genesis: the Cockpit, where the box is
  onComposed?: () => void;               // the page re-reads its entity
}> = ({ vsbId, onWrite, writeHref, onComposed }) => {
  const [offer, setOffer] = useState<Offer | null>(null);
  const [unread, setUnread] = useState('');
  const [busy, setBusy] = useState('');
  const [msg, setMsg] = useState('');
  const asked = useRef(vsbId);
  asked.current = vsbId;

  const read = async (id: string) => {
    try {
      const r = await fetch(`/api/v1/vsb/${encodeURIComponent(id)}/body/compose`);
      if (asked.current !== id) return;
      if (!r.ok) { setOffer(null); setUnread(await said(r)); return; }
      //  an answer without its list of sections is said as not read, never drawn (nor allowed to stop the page)
      //  (the status is checked above; bodyOrNull is the one place a body that is not JSON reads as none, W959)
      const b = await bodyOrNull<Offer>(r);
      if (asked.current !== id) return;
      if (b === null) { setOffer(null); setUnread('The sections could not be read: the server\'s answer was not JSON.'); return; }
      if (!Array.isArray(b?.sections)) { setOffer(null); setUnread('The sections could not be read: the server\'s answer listed none.'); return; }
      setOffer(b); setUnread('');
    } catch {
      if (asked.current === id) { setOffer(null); setUnread('The sections could not be read: the backend did not answer.'); }
    }
  };
  useEffect(() => { setOffer(null); setUnread(''); setMsg(''); setBusy(''); if (vsbId) read(vsbId); }, [vsbId]);

  const compose = async (section: string) => {
    const id = vsbId;
    setBusy(section); setMsg('');
    try {
      const r = await fetch(`/api/v1/vsb/${encodeURIComponent(id)}/body/${encodeURIComponent(section)}/compose`, { method: 'POST' });
      if (asked.current !== id) return;
      if (!r.ok) { setMsg(`${section}: not composed. ${await said(r)}`); setBusy(''); return; }
      const b = await r.json();
      setMsg(`${section}: composed by ${String(b?.provenance?.who ?? 'a server that was not named')}. The entity now reads "${String(b?.status ?? 'status not returned')}".`);
      onComposed?.();
      await read(id);
    } catch {
      if (asked.current === id) setMsg(`${section}: not composed. The backend did not answer.`);
    }
    if (asked.current === id) setBusy('');
  };

  if (unread) return <p role="status" data-testid="pending-sections-unread" className="text-xs text-warn leading-relaxed">{unread}</p>;
  if (!offer) return null;
  const open = offer.sections.filter(s => Array.isArray(s?.offers) && s.offers.length > 0);
  return (
    <div data-testid="pending-sections" className="space-y-2">
      <HoldMark id="H33" />
      <p data-testid="pending-sections-composer" className="text-xs text-ink-muted leading-relaxed">{offer.composer?.said}</p>
      {open.some(s => s.offers.includes('compose')) && (
        <SendOutside key={vsbId} testId="pending-send-outside" doors={['/api/v1/vsb/{vsb_id}/body/{section}/compose']}
          without="nothing is composed, because this platform's own model is not running"
          alsoSays="Composing sends the problem you stated and the other sections you wrote yourself" />
      )}
      {open.map(s => (
        <div key={s.section} data-testid={`pending-section-${s.section}`} className="space-y-1">
          <p className="text-xs font-bold text-ink-secondary">{s.section} <span className="font-normal text-ink-muted">— {s.said}</span></p>
          {s.waits_on && <p className="text-xs text-ink-muted" data-testid={`pending-waits-${s.section}`}>Waits on: {s.waits_on}</p>}
          <div className="flex flex-wrap items-center gap-2">
            {s.offers.includes('compose') && (
              <button type="button" data-testid={`pending-compose-${s.section}`} disabled={!!busy}
                onClick={() => compose(s.section)} className="text-xs px-3 py-1 rounded-lg bg-surface-raised text-accent-2 font-bold">
                {busy === s.section ? 'Composing…' : 'Compose with the model'}
              </button>
            )}
            {s.offers.includes('write') && (writeHref
              ? <a data-testid={`pending-write-${s.section}`} href={writeHref} className="text-xs underline text-accent-2">Write it yourself</a>
              : <button type="button" data-testid={`pending-write-${s.section}`} onClick={() => onWrite?.(s.section)}
                  className="text-xs px-3 py-1 rounded-lg border border-subtle text-ink-secondary">Write it yourself</button>)}
          </div>
        </div>
      ))}
      {msg && <p role="status" data-testid="pending-sections-message" className="text-xs text-warn font-bold">{msg}</p>}
    </div>
  );
};
