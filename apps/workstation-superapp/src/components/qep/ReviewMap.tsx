import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

//  W1908 (P6.4 clause 1) - THE MAP OF THE LEARNER'S OWN REVIEWS: how many reviews the learner recorded, by surah (a
//  grid of the 114 surahs, moved through with the arrow keys, Home and End) and by the source's page, with the same
//  counts as a table. It is a count and says so in the server's sentence: never a certification, never how well. The
//  route answers for the signed-in caller's own record only.
type MapAnswer = {
  said: string; reviews_counted: number; by_surah: { surah: number; reviews: number }[];
  by_page: { page: number; reviews: number }[]; page_not_known: number; counts_basis: string; page_basis: string;
};
const SURAHS = Array.from({ length: 114 }, (_, i) => i + 1);
const ROW = 10;

export const ReviewMap: React.FC<{ uid: string }> = ({ uid }) => {
  const [map, setMap] = useState<MapAnswer | null>(null);
  const [err, setErr] = useState('');
  const [asTable, setAsTable] = useState(false);
  const [at, setAt] = useState(0);
  const cells = useRef<(HTMLDivElement | null)[]>([]);
  useEffect(() => {
    let live = true;
    setMap(null); setErr('');
    apiJson<MapAnswer>(`/api/v1/qep/memorisation/map/${encodeURIComponent(uid)}`)
      .then(m => { if (live) setMap(m); }).catch(e => { if (live) setErr(errorMessage(e)); });
    return () => { live = false; };
  }, [uid]);
  if (err) return <p role="alert" data-testid="review-map-error" className="text-[10px] text-amber-300/90">{err}</p>;
  if (!map) return null;
  const count = new Map(map.by_surah.map(r => [r.surah, r.reviews]));
  const move = (to: number) => { const i = Math.max(0, Math.min(SURAHS.length - 1, to)); setAt(i); cells.current[i]?.focus(); };
  const onKey = (e: React.KeyboardEvent) => {
    const step: Record<string, number> = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: ROW, ArrowUp: -ROW };
    if (e.key in step) { e.preventDefault(); move(at + step[e.key]); }
    else if (e.key === 'Home') { e.preventDefault(); move(0); }
    else if (e.key === 'End') { e.preventDefault(); move(SURAHS.length - 1); }
  };
  const rows = Array.from({ length: Math.ceil(SURAHS.length / ROW) }, (_, r) => SURAHS.slice(r * ROW, r * ROW + ROW));
  return (
    <section data-testid="review-map" aria-label="Your reviews by surah and page" className="mt-2">
      <p data-testid="review-map-said" className="text-[10px] text-amber-200/90 font-bold">{map.said}</p>
      <p data-testid="review-map-total" className="text-[9px] text-slate-400 mt-1">
        {map.reviews_counted} review(s) counted · {map.page_not_known} with no page known
      </p>
      <button type="button" data-testid="review-map-as-table" aria-pressed={asTable} onClick={() => setAsTable(v => !v)}
        className="text-[9px] text-sky-400 underline mt-1">{asTable ? 'Show as a grid' : 'Show as a table'}</button>
      {!asTable && (
        <div role="grid" aria-label="Reviews by surah" data-testid="review-map-grid" onKeyDown={onKey} className="mt-1 inline-block">
          {rows.map((r, ri) => (
            <div role="row" key={ri} className="flex gap-0.5 mb-0.5">
              {r.map(s => {
                const i = s - 1;
                const n = count.get(s) ?? 0;
                return (
                  <div role="gridcell" key={s} ref={el => { cells.current[i] = el; }} tabIndex={i === at ? 0 : -1}
                    aria-label={`Surah ${s}: ${n} review(s)`} data-testid="review-map-cell" onFocus={() => setAt(i)}
                    className={`w-6 h-6 text-[8px] flex items-center justify-center rounded ${n ? 'bg-sky-900 text-sky-100' : 'bg-slate-900 text-slate-600'}`}>
                    {n || ''}
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      )}
      {asTable && (
        <div data-testid="review-map-tables" className="mt-1 flex gap-4">
          <table className="text-[9px] text-slate-300">
            <caption className="text-left text-slate-500">Reviews by surah</caption>
            <thead><tr><th scope="col">Surah</th><th scope="col">Reviews</th></tr></thead>
            <tbody>{map.by_surah.map(r => <tr key={r.surah}><td>{r.surah}</td><td>{r.reviews}</td></tr>)}</tbody>
          </table>
          <table className="text-[9px] text-slate-300">
            <caption className="text-left text-slate-500">Reviews by page</caption>
            <thead><tr><th scope="col">Page</th><th scope="col">Reviews</th></tr></thead>
            <tbody>{map.by_page.map(r => <tr key={r.page}><td>{r.page}</td><td>{r.reviews}</td></tr>)}</tbody>
          </table>
        </div>
      )}
      <p data-testid="review-map-basis" className="text-[8px] text-slate-500 mt-1">{map.counts_basis} {map.page_basis}</p>
    </section>
  );
};
