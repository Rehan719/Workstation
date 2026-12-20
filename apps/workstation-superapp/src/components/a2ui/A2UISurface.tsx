// Merged round G22 (W3318, W3319, W3320; P17.18-P17.20) - AN A2UI SURFACE, DRAWN ONLY FROM THE CATALOGUE.
//
// The surface is validated here again (packages/ui/src/catalogue.ts: the same rules file as the server's validator,
// the trusted-surface guard over the COMPOSED result), and again whenever its data model changes; anything refused
// draws the page's own static fallback instead. Each component is drawn below as the rules' `primitive` names it (the
// button by packages/ui's Button, the chart by ChartFrame, the rest by native semantic elements; FU-2912), from
// tokens; nothing is drawn from markup, no script runs, no outside address is loaded (an image is this origin's own
// file, by its id, with no referrer), and a button's words are the action registry's fixed label (a generated hint is
// only secondary text). Pressing a button asks the server where it leads (POST /api/v1/a2ui/action) and opens that
// page: nothing is executed from a surface.
//
// THE FRAME is the page's, outside the A2UI tree: a fixed band, "Generated content" (and "AI-generated" with its
// sentence when the local model proposed it), that nothing inside can cover (no position, overlay, modal or
// full-screen prop exists). THE RUNTIME CHECK: on a trusted page (the rules' static list of the approval, payment,
// sign-in and decision pages) or inside a page's trusted shell (data-trusted-shell, which no component can draw), the
// surface is never drawn. Light and dark read alike (semantic tokens); the frame carries the direction (ltr or rtl), and
// every interactive control is a native one with the focus ring, at least 24 by 24 pixels.
import React, { useId, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Button } from '@workstation/ui';
import {
  RULES, isBinding, isTrustedPage, resolve, validate, type A2UINode, type A2UISurfaceSpec, type Verdict,
} from '@workstation/ui/catalogue';
import { ChartFrame, chartColour } from '../ChartFrame';

export interface A2UISurfaceProps {
  surface: A2UISurfaceSpec | null | undefined;
  /** a data-model update: the composed surface is validated again before it is drawn */
  dataModel?: Record<string, unknown>;
  /** the local model proposed it: the frame says so */
  generated?: boolean;
  direction?: 'ltr' | 'rtl';
  /** the route the surface sits on (the runtime check); the window's path when not given */
  route?: string;
  /** the page's own static view, drawn when the surface is refused */
  fallback?: React.ReactNode;
  onAction?: (actionId: string) => void;
}

/** every interactive control: at least 24 by 24 CSS pixels (WCAG 2.2 2.5.8), and the global focus ring is never removed */
export const TARGET = 'min-h-[24px] min-w-[24px]';

const GAP: Record<string, string> = { small: 'gap-2', medium: 'gap-4', large: 'gap-6' };
const TONE: Record<string, string> = { body: 'text-ink', muted: 'text-ink-muted', secondary: 'text-ink-secondary' };

export const A2UIFallback = ({ why, children }: { why: string; children?: React.ReactNode }) => (
  <div data-a2ui-fallback="" className="rounded-xl border border-subtle bg-surface p-4 text-sm text-ink-secondary">
    <p>{RULES.fallback.said}</p>
    <p className="text-xs text-ink-muted" data-testid="a2ui-fallback-why">{why}</p>
    {children}
  </div>
);

function text(v: unknown, dm: Record<string, unknown>): string {
  if (isBinding(v)) {
    const [found, got] = resolve(dm, v.path);
    return found && (typeof got === 'string' || typeof got === 'number') ? String(got) : '';
  }
  return typeof v === 'string' ? v : '';
}

const Tabs = ({ node, byId, draw, dir }: {
  node: A2UINode; byId: Map<string, A2UINode>; draw: (id: string) => React.ReactNode; dir: 'ltr' | 'rtl';
}) => {
  const [at, setAt] = useState(0);
  const base = useId();
  const tabs = (node.children ?? []).map(id => byId.get(id)).filter((t): t is A2UINode => Boolean(t));
  const refs = useRef<Array<HTMLButtonElement | null>>([]);
  const move = (e: React.KeyboardEvent, i: number) => {
    const forward = dir === 'rtl' ? 'ArrowLeft' : 'ArrowRight';
    const back = dir === 'rtl' ? 'ArrowRight' : 'ArrowLeft';
    let n = i;
    if (e.key === forward) n = (i + 1) % tabs.length;
    else if (e.key === back) n = (i - 1 + tabs.length) % tabs.length;
    else if (e.key === 'Home') n = 0;
    else if (e.key === 'End') n = tabs.length - 1;
    else return;
    e.preventDefault();
    setAt(n);
    refs.current[n]?.focus();
  };
  return (
    <div className="space-y-3">
      <div role="tablist" className="flex flex-wrap gap-2 border-b border-subtle">
        {tabs.map((t, i) => (
          <button key={t.id} type="button" role="tab" id={`${base}-${t.id}`} aria-selected={i === at}
            aria-controls={`${base}-${t.id}-panel`} tabIndex={i === at ? 0 : -1}
            ref={el => { refs.current[i] = el; }} onClick={() => setAt(i)} onKeyDown={e => move(e, i)}
            data-a2ui-control="Tabs"
            className={`${TARGET} px-3 py-1 text-sm font-semibold ${i === at ? 'text-ink border-b-2 border-strong' : 'text-ink-muted'}`}>
            {String(t.title ?? '')}
          </button>
        ))}
      </div>
      {tabs.map((t, i) => (
        <div key={t.id} role="tabpanel" id={`${base}-${t.id}-panel`} aria-labelledby={`${base}-${t.id}`} hidden={i !== at}
          className="space-y-2">
          {(t.children ?? []).map(draw)}
        </div>
      ))}
    </div>
  );
};

function Node({ id, byId, dm, onAction, dir }: {
  id: string; byId: Map<string, A2UINode>; dm: Record<string, unknown>; onAction: (a: string) => void; dir: 'ltr' | 'rtl';
}): React.ReactElement | null {
  const fid = useId();
  const node = byId.get(id);
  if (!node) return null;
  const draw = (k: string) => <Node key={k} id={k} byId={byId} dm={dm} onAction={onAction} dir={dir} />;
  const kids = (node.children ?? []).map(draw);
  const p = node as Record<string, unknown>;
  switch (node.component) {
    case 'Text':
      return <p data-a2ui="Text" className={`text-sm ${TONE[String(p.tone ?? 'body')] ?? 'text-ink'}`}>{text(p.text, dm)}</p>;
    case 'Heading': {
      const H = (`h${p.level ?? '3'}`) as 'h2' | 'h3' | 'h4';
      return <H data-a2ui="Heading" className="text-lg font-bold text-ink">{text(p.text, dm)}</H>;
    }
    case 'Image': {
      const img = RULES.images[String(p.dataId)];
      return img ? <img data-a2ui="Image" src={img.file} alt={String(p.alt ?? '')} referrerPolicy="no-referrer" className="max-w-full h-auto" /> : null;
    }
    case 'List': {
      const L = p.ordered ? 'ol' : 'ul';
      return <L data-a2ui="List" className={`${p.ordered ? 'list-decimal' : 'list-disc'} ps-5 space-y-1 text-ink`}>{(node.children ?? []).map(k => <li key={k}>{draw(k)}</li>)}</L>;
    }
    case 'Card':
      return (
        <section data-a2ui="Card" className="rounded-xl bg-surface-raised p-4 space-y-2 text-ink">
          {p.title !== undefined && <h3 className="text-base font-bold text-ink">{text(p.title, dm)}</h3>}
          {kids}
        </section>
      );
    case 'Row':
      return <div data-a2ui="Row" className={`flex flex-row flex-wrap items-center ${GAP[String(p.gap ?? 'small')] ?? 'gap-2'}`}>{kids}</div>;
    case 'Column':
      return <div data-a2ui="Column" className={`flex flex-col ${GAP[String(p.gap ?? 'medium')] ?? 'gap-4'}`}>{kids}</div>;
    case 'Tabs':
      return <div data-a2ui="Tabs"><Tabs node={node} byId={byId} draw={draw} dir={dir} /></div>;
    case 'Tab':
      return null;                                  // drawn by its Tabs
    case 'Button': {
      const act = RULES.actions[String(p.action)];
      if (!act) return null;
      const hint = p.hint !== undefined ? text(p.hint, dm) : '';
      return (
        <span data-a2ui="Button" className="inline-flex flex-col items-start gap-1">
          <Button variant={p.variant === 'secondary' ? 'secondary' : 'primary'} data-a2ui-control="Button"
            data-action={String(p.action)} className={`${TARGET} px-4 py-2 text-sm`} onClick={() => onAction(String(p.action))}>
            {act.label}
          </Button>
          {hint && <span className="text-xs text-ink-muted">{hint}</span>}
        </span>
      );
    }
    case 'TextField': {
      const Field = p.multiline ? 'textarea' : 'input';
      return (
        <div data-a2ui="TextField" className="flex flex-col gap-1">
          <label htmlFor={fid} className="text-sm text-ink-secondary">{text(p.caption, dm)}</label>
          <Field id={fid} name={String(p.name)} defaultValue={text(p.value, dm)} data-a2ui-control="TextField"
            className={`${TARGET} rounded-lg border border-strong bg-surface-raised px-3 py-1 text-sm text-ink`} />
        </div>
      );
    }
    case 'CheckBox':
      return (
        <div data-a2ui="CheckBox" className="flex items-center gap-2">
          <input id={fid} type="checkbox" name={String(p.name)} defaultChecked={p.checked === true} data-a2ui-control="CheckBox"
            className={`${TARGET} border border-strong`} />
          <label htmlFor={fid} className="text-sm text-ink">{text(p.caption, dm)}</label>
        </div>
      );
    case 'Select':
      return (
        <div data-a2ui="Select" className="flex flex-col gap-1">
          <label htmlFor={fid} className="text-sm text-ink-secondary">{text(p.caption, dm)}</label>
          <select id={fid} name={String(p.name)} data-a2ui-control="Select"
            className={`${TARGET} rounded-lg border border-strong bg-surface-raised px-3 py-1 text-sm text-ink`}>
            {(Array.isArray(p.options) ? p.options : []).map((o, i) => <option key={i} value={String(o)}>{String(o)}</option>)}
          </select>
        </div>
      );
    case 'DateField':
      return (
        <div data-a2ui="DateField" className="flex flex-col gap-1">
          <label htmlFor={fid} className="text-sm text-ink-secondary">{text(p.caption, dm)}</label>
          <input id={fid} type="date" name={String(p.name)} data-a2ui-control="DateField"
            className={`${TARGET} rounded-lg border border-strong bg-surface-raised px-3 py-1 text-sm text-ink`} />
        </div>
      );
    case 'Divider':
      return <hr data-a2ui="Divider" className="border-subtle" />;
    case 'Chart': {
      const [found, series] = isBinding(p.series) ? resolve(dm, p.series.path) : [false, undefined];
      const points = found && Array.isArray(series) ? (series as Array<{ label: string; value: number }>) : [];
      const most = Math.max(1, ...points.map(s => s.value));
      const title = text(p.title, dm);
      return (
        <div data-a2ui="Chart">
          <ChartFrame title={title} units="as the surface's data model gives them" basis={null}
            source="the surface's own data model; nothing is fetched for it"
            table={{ columns: ['Label', 'Value'], rows: points.map(s => [s.label, s.value]) }}>
            <svg role="img" aria-label={title} viewBox={`0 0 ${Math.max(1, points.length) * 24} 100`} className="w-full h-32">
              {points.map((s, i) => (
                <rect key={i} x={i * 24 + 4} y={100 - (s.value / most) * 96} width={16} height={(s.value / most) * 96}
                  fill={chartColour(0)} />
              ))}
            </svg>
          </ChartFrame>
        </div>
      );
    }
    default:
      return null;                                  // never reached: the validator refuses an unknown component
  }
}

export const A2UISurface = ({ surface, dataModel, generated = false, direction = 'ltr', route, fallback, onAction }: A2UISurfaceProps) => {
  const frame = useRef<HTMLElement | null>(null);
  const [inShell, setInShell] = useState(false);
  const composed = useMemo(() => (surface && dataModel !== undefined ? { ...surface, dataModel } : surface), [surface, dataModel]);
  const verdict: Verdict = useMemo(() => validate(composed), [composed]);
  const where = route ?? (typeof window !== 'undefined' ? window.location.pathname : '/');
  useLayoutEffect(() => {
    if (frame.current?.parentElement?.closest('[data-trusted-shell]')) setInShell(true);
  }, []);
  const go = onAction ?? (() => undefined);
  if (isTrustedPage(where) || inShell) {
    return <A2UIFallback why="No generated surface is drawn on a trusted page: its controls are the platform's own.">{fallback}</A2UIFallback>;
  }
  if (!composed || !verdict.ok) {
    const n = verdict.refusals.length;
    return (
      <span ref={frame as React.RefObject<HTMLSpanElement>}>
        <A2UIFallback why={`The surface was refused by the rules (${n} ${n === 1 ? 'reason' : 'reasons'}; first: ${verdict.refusals[0]?.why ?? 'none was given'}).`}>{fallback}</A2UIFallback>
      </span>
    );
  }
  const byId = new Map(composed.components.map(c => [c.id, c] as [string, A2UINode]));
  const dm = (composed.dataModel ?? {}) as Record<string, unknown>;
  return (
    <section ref={frame as React.RefObject<HTMLElement>} data-a2ui-frame="" dir={direction} aria-label={RULES.generation.band}
      className="rounded-xl border border-strong bg-surface p-4 space-y-3">
      <div data-a2ui-band="" className="flex flex-wrap items-center gap-2 border-b border-subtle pb-2">
        <span className="text-xs font-bold uppercase tracking-widest text-ink-secondary">{RULES.generation.band}</span>
        {generated && <span data-a2ui-generated="" className="text-xs font-bold text-info">AI-generated</span>}
        {generated && <span className="text-xs text-ink-muted">{RULES.generation.label}</span>}
      </div>
      <div data-a2ui-tree="">
        <Node id={composed.root} byId={byId} dm={dm} onAction={go} dir={direction} />
      </div>
    </section>
  );
};

export default A2UISurface;
