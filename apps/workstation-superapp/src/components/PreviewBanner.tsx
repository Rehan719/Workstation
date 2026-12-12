// W3400 (G01; P6.21) - THE PREVIEW BANNER. The Owner's local preview (python -m agentic_core.preview on, typed by
// the Owner at their own terminal) serves GET /api/v1/preview/status; nothing else does. When it answers, every page carries
// this banner: the band, who the Owner is looking as, a switcher between the views (the Owner, an adult learner, a
// made-up child with the Owner as guardian, and the public with every hold closed), and the held features this view
// shows with what the public is still waiting for. The switcher asks POST /api/v1/preview/view, whose answer sets the
// view cookie the preview reads per request; the cookie never turns preview on, and this page writes no cookie.
// Without preview (404, an error, or any other answer) nothing is drawn: the page is as before.
// PR 479's smoke: STATUS is asked only on a page the preview served, which carries PREVIEW_MARK in its head (web.py
// MARK). A page served without preview asks nothing, so it makes no failing request; the platform serves no STATUS.
// In the child's view the made-up child's own screens (pages/children/ChildMode) are drawn under the banner.
import React, { useEffect, useState } from 'react';
import { ChildMode } from '../pages/children/ChildMode';

export const PREVIEW_STATUS = '/api/v1/preview/status';
export const PREVIEW_VIEW = '/api/v1/preview/view';
export const PREVIEW_MARK = 'meta[name="workstation-preview"][content="on"]';

//  whether this page was served by the Owner's local preview (its door marks every page it serves)
export const servedByPreview = (): boolean =>
  typeof document !== 'undefined' && document.querySelector(PREVIEW_MARK) !== null;

type View = { id: string; said: string };
type Held = { id: string; what: string; public_waits_for?: string | null };
type Status = { preview: true; view: string; view_said: string; band: string; said: string; views: View[];
  held_shown: Held[]; recording?: string };

export function statusOf(d: any): Status | null {
  return d && d.preview === true && typeof d.band === 'string' && typeof d.view === 'string' && Array.isArray(d.views)
    ? { ...d, held_shown: Array.isArray(d.held_shown) ? d.held_shown : [] } : null;
}

//  W959's rule: the silence is named. No preview, or an answer that could not be read, draws nothing.
const noPreviewRead = (): undefined => undefined;

//  the preview's own answer sets the view (its cookie is set by the server, never by this page); then the page reloads
export function lookAs(view: string) {
  fetch(PREVIEW_VIEW, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ as: view }) })
    .then(r => { if (r.ok) window.location.reload(); })
    .catch(noPreviewRead);
}

export function PreviewBanner() {
  const [st, setSt] = useState<Status | null>(null);
  useEffect(() => {
    if (!servedByPreview()) return undefined;
    let live = true;
    fetch(PREVIEW_STATUS)
      .then(r => (r.ok ? r.json() : null))
      .then(d => { if (live) setSt(statusOf(d)); })
      .catch(noPreviewRead);
    return () => { live = false; };
  }, []);
  if (!st) return null;
  return (
    <div data-testid="preview-banner" role="note"
      className="mb-4 rounded-lg border-2 border-fuchsia-500/60 bg-fuchsia-500/10 px-4 py-3 text-xs text-fuchsia-300">
      <p data-testid="preview-band" className="font-black uppercase tracking-widest">{st.band}</p>
      <p data-testid="preview-view">Looking as {st.view_said}.</p>
      <div className="mt-2 flex flex-wrap gap-2" role="group" aria-label="Look as">
        {st.views.map(v => (
          <button key={v.id} type="button" data-testid={`preview-as-${v.id}`} aria-pressed={v.id === st.view}
            onClick={() => lookAs(v.id)} title={v.said}
            className={`px-2 py-1 rounded border text-[10px] font-bold uppercase ${v.id === st.view ? 'border-fuchsia-300 bg-fuchsia-500/30' : 'border-fuchsia-500/40'}`}>
            {v.id}
          </button>
        ))}
      </div>
      <details className="mt-2">
        <summary data-testid="preview-held-count">
          {st.held_shown.length} held feature(s) shown here, none released to the public
        </summary>
        <ul data-testid="preview-held">
          {st.held_shown.map(h => (
            <li key={h.id}><b>{h.id}</b> {h.what}{h.public_waits_for ? ` (the public waits for: ${h.public_waits_for})` : ''}</li>
          ))}
        </ul>
      </details>
      {st.view === 'child' && (
        <div data-testid="preview-child-screens" className="mt-3 rounded bg-slate-950/60 p-2">
          <ChildMode />
        </div>
      )}
    </div>
  );
}

export default PreviewBanner;
