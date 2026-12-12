// W2211 (merged round G28 (R06); P9.11) - A VIRTUAL HEADQUARTERS IN TWO DIMENSIONS: a plan of the entity's rooms, each
// a link to a page the app serves or the words "not built". The list view is always drawn beside the plan, every room is
// reached by the keyboard (Tab, then Enter) and read by a screen reader by its name; reduced motion is honoured (nothing
// moves when the person asked their system for less motion). The library room is a spatial index over the entity's
// knowledge records (navigation only: their titles, read through the records' own route, which shows a member only what
// they may read). Semantic tokens only, no raw colour: reads in light and in dark.
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiJson } from '../../lib/api';
import { Annotation, ModelViewer } from '../immersive/ModelViewer';

export interface Room { id: string; name: string; to: string | null; col: number; row: number }

//  each room: a route App.tsx serves, or null - "not built" (test_g28_org2.py reads every `to` against App.tsx)
export const ROOMS: Room[] = [
  { id: 'chief', name: 'Chief’s office', to: '/ceo', col: 1, row: 1 },
  { id: 'board', name: 'Boardroom', to: '/board', col: 2, row: 1 },
  { id: 'operations', name: 'Operations', to: '/operations', col: 3, row: 1 },
  { id: 'departments', name: 'Departments', to: '/vsb-cockpit', col: 1, row: 2 },
  { id: 'academy', name: 'Academy', to: null, col: 2, row: 2 },
  { id: 'library', name: 'Library', to: null, col: 3, row: 2 },
  { id: 'labs', name: 'Labs', to: '/science', col: 1, row: 3 },
  { id: 'studios', name: 'Studios', to: null, col: 2, row: 3 },
  { id: 'quality', name: 'Quality', to: '/change-control', col: 3, row: 3 },
  { id: 'bto', name: 'Build to order', to: '/bto', col: 2, row: 4 },
];
export const NOT_BUILT = 'not built';
const WHY: Record<string, string> = {
  academy: 'not built: the entity’s pathways are listed in this tab (Pathways), not in a room of their own',
  library: 'the entity’s knowledge records, below: navigation only',
  studios: 'the equipment and procedures viewer, below: simulated, not training certification',
};

const head = 'text-xs font-semibold text-highlight';
const small = 'text-xs text-ink-muted leading-relaxed';
//  W959's rule: a silence is named with its reason. A linked record the member may not read now is left out of the
//  texts: its part shows its title only, which is what that member may see
const titleOnly = (): undefined => undefined;
const roomCls = 'block rounded-lg border border-subtle bg-surface p-2 text-xs text-ink focus:outline focus:outline-2 focus:outline-accent';

function reducedMotion(): boolean {
  try {
    return typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  } catch {
    return false;
  }
}

function linkedSops(rows: { record_id: string; title: string; kind: string }[]) {
  return rows.filter(r => r.kind === 'sop').slice(0, 7);
}

//  review 2 of G28: each part carries its SOP record's text (read through the record's own route, so a member sees only
//  what they may read), so the 2D fallback where WebGL is absent shows the SOP text, not only its title (P9.12 clause 2)
function sops(rows: { record_id: string; title: string; kind: string }[], texts: Record<string, string>): Annotation[] {
  const linked = linkedSops(rows);
  const parts = ['The bench', ...linked.map((_, i) => `Part ${i + 1}`)];
  return parts.map((label, i) => ({ id: `part-${i}`, label, sop_record_id: i === 0 ? null : linked[i - 1].record_id,
    sop_title: i === 0 ? '' : linked[i - 1].title, sop_text: i === 0 ? undefined : texts[linked[i - 1].record_id] }));
}

const RoomBody: React.FC<{ r: Room }> = ({ r }) => r.to
  ? <Link to={r.to} className="text-accent underline" data-room={r.id}>{r.name}</Link>
  : <span data-room={r.id}>{r.name} <span className="text-ink-muted">({WHY[r.id] ?? NOT_BUILT})</span></span>;

export const Headquarters: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [reduced] = useState(reducedMotion);
  const [shelf, setShelf] = useState<{ record_id: string; title: string; kind: string }[] | null>(null);
  const [shelfSaid, setShelfSaid] = useState('');
  const [texts, setTexts] = useState<Record<string, string>>({});
  useEffect(() => {
    apiJson<{ records: { record_id: string; title: string; kind: string }[] }>(`/api/v1/org/${encodeURIComponent(vsbId)}/knowledge`)
      .then(r => setShelf(r.records)).catch(() => { setShelf([]); setShelfSaid('The library could not be read for you now.'); });
  }, [vsbId]);
  useEffect(() => {
    let gone = false;
    for (const k of linkedSops(shelf ?? [])) {
      apiJson<{ body?: string }>(`/api/v1/org/${encodeURIComponent(vsbId)}/knowledge/${encodeURIComponent(k.record_id)}`)
        .then(r => { if (!gone && typeof r.body === 'string') setTexts(t => ({ ...t, [k.record_id]: r.body as string })); })
        .catch(titleOnly);
    }
    return () => { gone = true; };
  }, [vsbId, shelf]);
  return (
    <section aria-labelledby="hq-head" className="space-y-3 mt-6" data-testid="headquarters" data-motion={reduced ? 'reduced' : 'full'}>
      <h3 id="hq-head" className={head}>Headquarters</h3>
      <p className={small}>A plan of this entity’s rooms. Each opens a page, or says it is not built. The list below says the same.</p>
      <nav aria-label="Headquarters plan" className="grid grid-cols-3 gap-2" data-testid="hq-plan">
        {ROOMS.map(r => (
          <div key={r.id} className={`${roomCls} ${reduced ? '' : 'motion-safe:transition-colors'}`}
            style={{ gridColumn: r.col, gridRow: r.row }}>
            <RoomBody r={r} />
          </div>
        ))}
      </nav>
      <ul aria-label="Headquarters rooms, as a list" className="space-y-1" data-testid="hq-list">
        {ROOMS.map(r => <li key={r.id} className="text-xs text-ink"><RoomBody r={r} /></li>)}
      </ul>
      <div aria-label="The library: the entity’s knowledge records" role="region" className="space-y-1" data-testid="hq-library">
        <p className={small}>The library: the entity’s knowledge records you may read (navigation only).</p>
        {shelf && shelf.length === 0 && <p className={small}>{shelfSaid || 'No records on the shelves yet.'}</p>}
        <ul className="grid grid-cols-2 gap-1">
          {(shelf ?? []).map(k => <li key={k.record_id} className="text-xs text-ink">{k.title} <span className="text-ink-muted">({k.kind})</span></li>)}
        </ul>
      </div>
      <div role="region" aria-label="Studios: equipment and procedures" data-testid="hq-studios" className="space-y-1">
        <p className={small}>Studios: equipment and procedures. Each part names one of the entity’s SOP records.</p>
        <ModelViewer modelId="equipment-placeholder" annotations={sops(shelf ?? [], texts)} />
      </div>
    </section>
  );
};

export default Headquarters;
