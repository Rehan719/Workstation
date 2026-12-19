// Merged round G22 (W3318-W3320; P17.18-P17.20) - COMPOSED VIEWS: A2UI surfaces the platform composes for a page
// section, drawn by components/a2ui/A2UISurface.tsx inside the page's frame.
//
// The person chooses what to see; the server answers by its cascade (POST /api/v1/a2ui/surface): a link to the page
// that already serves it, a reviewed template, a composition of catalogue components, or, when the person asks, a
// layout proposed by the platform's own local model (never an outside one), validated and labelled AI-generated; else
// the static fallback. A button opens the page the server names for its action (POST /api/v1/a2ui/action): nothing
// is done from a surface. Every control is a native one; the page reads in light and dark and in either direction.
import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { apiJson, errorMessage } from '../lib/api';
import { A2UIFallback, A2UISurface, TARGET } from '../components/a2ui/A2UISurface';
import type { A2UISurfaceSpec } from '@workstation/ui/catalogue';

export interface SurfaceAnswer {
  source: 'page' | 'template' | 'generated' | 'composition' | 'fallback';
  surface: A2UISurfaceSpec | null;
  link: string | null;
  generated: boolean;
  said: string | null;
  why?: string;
  direction: 'ltr' | 'rtl';
}

const INTENTS: Array<[string, string]> = [
  ['start_here', 'Where to begin'], ['help', 'Help'], ['week_glance', 'Your week'], ['overview', 'Overview'],
  ['projects', 'Projects'],
];
const SOURCE: Record<SurfaceAnswer['source'], string> = {
  page: 'An existing page serves this', template: 'From a reviewed template', generated: 'Proposed by the local model',
  composition: 'Composed from the catalogue', fallback: 'The static view',
};
const small = 'text-xs text-ink-muted leading-relaxed';

export const ComposedViews: React.FC = () => {
  const navigate = useNavigate();
  const [intent, setIntent] = useState('start_here');
  const [direction, setDirection] = useState<'ltr' | 'rtl'>('ltr');
  const [generate, setGenerate] = useState(false);
  const [answer, setAnswer] = useState<SurfaceAnswer | null>(null);
  const [refused, setRefused] = useState('');

  const load = useCallback(() => {
    setRefused('');
    apiJson<SurfaceAnswer>('/api/v1/a2ui/surface', { method: 'POST', body: { page: '/composed', intent, direction, generate } })
      .then(setAnswer).catch(e => { setAnswer(null); setRefused(errorMessage(e)); });
  }, [intent, direction, generate]);
  useEffect(load, [load]);

  const onAction = (action: string) => {
    setRefused('');
    apiJson<{ ok: boolean; page?: string; refusal?: string }>('/api/v1/a2ui/action', { method: 'POST', body: { action } })
      .then(r => (r.ok && r.page ? navigate(r.page) : setRefused(r.refusal ?? 'That button leads nowhere.')))
      .catch(e => setRefused(errorMessage(e)));
  };

  return (
    <div className="max-w-3xl mx-auto p-6 space-y-6">
      <h1 className="text-xl font-black text-ink">Composed views</h1>
      <p className={small}>
        Views the platform puts together from its own catalogue of components. Each is checked against the same rules
        before it is drawn; buttons only open pages, and nothing is done from here.
      </p>
      <form className="flex flex-wrap items-end gap-4" onSubmit={e => e.preventDefault()}>
        <div className="flex flex-col gap-1">
          <label htmlFor="composed-intent" className="text-sm text-ink-secondary">View</label>
          <select id="composed-intent" value={intent} onChange={e => setIntent(e.target.value)}
            className={`${TARGET} rounded-lg border border-strong bg-surface-raised px-3 py-1 text-sm text-ink`}>
            {INTENTS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="composed-direction" className="text-sm text-ink-secondary">Direction</label>
          <select id="composed-direction" value={direction} onChange={e => setDirection(e.target.value === 'rtl' ? 'rtl' : 'ltr')}
            className={`${TARGET} rounded-lg border border-strong bg-surface-raised px-3 py-1 text-sm text-ink`}>
            <option value="ltr">Left to right</option>
            <option value="rtl">Right to left</option>
          </select>
        </div>
        <div className="flex items-center gap-2">
          <input id="composed-generate" type="checkbox" checked={generate} onChange={e => setGenerate(e.target.checked)}
            className={`${TARGET} border border-strong`} />
          <label htmlFor="composed-generate" className="text-sm text-ink">
            Ask the platform's own model to propose a layout when no template fits
          </label>
        </div>
      </form>
      {refused && <p role="alert" className="text-xs text-danger">{refused}</p>}
      {answer && (
        <section aria-labelledby="composed-answer" className="space-y-3">
          <h2 id="composed-answer" className="text-xs font-semibold text-ink-secondary">{SOURCE[answer.source]}</h2>
          {answer.source === 'page' && answer.link && (
            <p className="text-sm text-ink">This is already a page: <Link to={answer.link} className="underline text-info">open it</Link>.</p>
          )}
          {answer.source === 'fallback' && <A2UIFallback why={answer.why ?? ''} />}
          {answer.surface && (
            <A2UISurface surface={answer.surface} generated={answer.generated} direction={answer.direction}
              route="/composed" onAction={onAction} />
          )}
        </section>
      )}
    </div>
  );
};

export default ComposedViews;
