// G52 (W1917, P6.8 clause 2; reused by an organisation's meeting, FU-2718) - A ROOM'S WHITEBOARD. Drawn and read by
// the people in the room only, through the room's own routes ({base}/board, agentic_core/live/share_routes.py), each
// behind its domain's gate. Strokes and one-line notes only; the server checks every field and says why it refuses.
// Nothing is recorded or sent to a model; the board ends with the room. Colours are the theme's semantic tokens, so it
// reads in light and dark. Every note is listed under the board with the server's label (who typed it, by role, and
// "not verified": G52 review 2, FU-2897): a note is its writer's own words, never shown as Qur'an text.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

interface Item { seq: number; kind: 'stroke' | 'text'; points?: number[][]; text?: string; at?: number[]; colour: string; width?: number; label?: string }
interface Board { page: number; seq: number; items: Item[]; said: string }

const COLOUR: Record<string, string> = { ink: 'currentColor', accent: 'var(--color-aura, currentColor)', highlight: 'var(--color-highlight, currentColor)', vital: 'var(--color-vital, currentColor)' };
const small = 'text-[11px] text-slate-400 leading-relaxed';
const act = 'text-[10px] font-bold text-aura underline disabled:text-slate-600 disabled:no-underline';

/** base: the room's live routes; query: "" or "?room=breakout"; leads: the person leading may start a new page. */
export const Whiteboard: React.FC<{ base: string; query?: string; leads?: boolean }> = ({ base, query = '', leads = false }) => {
  const [board, setBoard] = useState<Board | null>(null);
  const [said, setSaid] = useState('');
  const [note, setNote] = useState('');
  const drawing = useRef<number[][]>([]);
  const svg = useRef<SVGSVGElement | null>(null);
  const url = `${base}/board${query}`;

  const load = useCallback(() => {
    apiJson<Board>(url).then(b => setBoard(b && Array.isArray(b.items) ? b : null)).catch(e => setSaid(errorMessage(e)));
  }, [url]);
  useEffect(() => { load(); const t = window.setInterval(load, 2000); return () => window.clearInterval(t); }, [load]);

  const point = (ev: React.PointerEvent<SVGSVGElement>): number[] => {
    const r = svg.current?.getBoundingClientRect();
    if (!r || !r.width || !r.height) return [0, 0];
    const c = (v: number) => Math.min(1, Math.max(0, Number(v.toFixed(4))));
    return [c((ev.clientX - r.left) / r.width), c((ev.clientY - r.top) / r.height)];
  };
  const send = (item: Record<string, unknown>) =>
    apiJson(url, { method: 'POST', body: { item } }).then(load).catch(e => setSaid(errorMessage(e)));

  return (
    <div className="space-y-1" aria-label="Whiteboard">
      <p className={small} data-testid="whiteboard-said">{board?.said ?? ''}</p>
      <svg ref={svg} role="img" aria-label={`Whiteboard page ${board?.page ?? 1}`} viewBox="0 0 100 60"
        className="w-full h-40 rounded border border-slate-600 bg-transparent text-slate-200 touch-none"
        onPointerDown={ev => { drawing.current = [point(ev)]; }}
        onPointerMove={ev => { if (drawing.current.length && drawing.current.length < 400) drawing.current.push(point(ev)); }}
        onPointerUp={() => { const pts = drawing.current; drawing.current = []; if (pts.length >= 2) void send({ kind: 'stroke', points: pts, colour: 'ink', width: 2 }); }}>
        {(board?.items ?? []).map(i => i.kind === 'stroke' ? (
          <polyline key={i.seq} fill="none" stroke={COLOUR[i.colour] ?? 'currentColor'} strokeWidth={(i.width ?? 2) / 4}
            points={(i.points ?? []).map(p => `${p[0] * 100},${p[1] * 60}`).join(' ')} />
        ) : (
          <text key={i.seq} x={(i.at?.[0] ?? 0) * 100} y={(i.at?.[1] ?? 0) * 60} fontSize="3" fill={COLOUR[i.colour] ?? 'currentColor'}><title>{i.label ?? ''}</title>{i.text}</text>
        ))}
      </svg>
      <ul aria-label="Notes on this page" className="space-y-0.5">
        {(board?.items ?? []).filter(i => i.kind === 'text').map(i => (
          <li key={i.seq} className={small} data-testid="whiteboard-note"><bdi dir="auto">{i.text}</bdi> · {i.label ?? ''}</li>
        ))}
      </ul>
      <form className="flex gap-2 items-center" onSubmit={ev => { ev.preventDefault(); if (note.trim()) { void send({ kind: 'text', text: note, at: [0.05, 0.1] }); setNote(''); } }}>
        <label className="text-xs text-slate-300">Note <input value={note} maxLength={200} onChange={e => setNote(e.target.value)} className="bg-transparent border border-slate-600 rounded px-1" /></label>
        <button type="submit" className={act}>Add to the board</button>
        {leads && <button type="button" className={act} onClick={() => apiJson(`${base}/board/page${query}`, { method: 'POST' }).then(load).catch(e => setSaid(errorMessage(e)))}>New page</button>}
      </form>
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </div>
  );
};

export default Whiteboard;
