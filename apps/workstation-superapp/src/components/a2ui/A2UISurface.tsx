// Merged round G22 (W3318, W3319, W3320; P17.18-P17.20) - AN A2UI SURFACE, DRAWN ONLY FROM THE CATALOGUE.
//
// The surface is validated here again (packages/ui/src/catalogue.ts: the same rules file as the server's validator,
// the trusted-surface guard over the COMPOSED result), and again whenever its data model changes; anything refused
// draws the page's own static fallback instead. Each component is drawn below as the rules' `primitive` names it: by
// a packages/ui primitive (Button, and since G73, FU-2912, TextBlock, Heading, Picture, ItemList, Panel, Row, Column,
// Tabs (its panels TabPanel), TextField, CheckBox, SelectField, DateField, Divider: packages/ui/src/primitives.tsx), and the
// chart by the app's ChartFrame, from tokens; nothing is drawn from markup, no script runs, no outside address is loaded (an image is this origin's own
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
import React, { useLayoutEffect, useMemo, useRef, useState } from 'react';
import {
  Button, CheckBox, Column, DateField, Divider, Heading, ItemList, Panel, Picture, Row, SelectField, Tabs, TARGET,
  TextBlock, TextField,
} from '@workstation/ui';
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

/** every interactive control: at least 24 by 24 CSS pixels (WCAG 2.2 2.5.8), and the global focus ring is never removed
 *  (packages/ui's TARGET, which its primitives draw with) */
export { TARGET };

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

function Node({ id, byId, dm, onAction, dir }: {
  id: string; byId: Map<string, A2UINode>; dm: Record<string, unknown>; onAction: (a: string) => void; dir: 'ltr' | 'rtl';
}): React.ReactElement | null {
  const node = byId.get(id);
  if (!node) return null;
  const draw = (k: string) => <Node key={k} id={k} byId={byId} dm={dm} onAction={onAction} dir={dir} />;
  const kids = (node.children ?? []).map(draw);
  const p = node as Record<string, unknown>;
  switch (node.component) {
    case 'Text':
      return <TextBlock data-a2ui="Text" tone={String(p.tone ?? 'body')}>{text(p.text, dm)}</TextBlock>;
    case 'Heading':
      return <Heading data-a2ui="Heading" level={String(p.level ?? '3') as '2' | '3' | '4'}>{text(p.text, dm)}</Heading>;
    case 'Image': {
      const img = RULES.images[String(p.dataId)];
      return img ? <Picture data-a2ui="Image" file={img.file} alt={String(p.alt ?? '')} /> : null;
    }
    case 'List':
      return <ItemList data-a2ui="List" ordered={Boolean(p.ordered)} items={(node.children ?? []).map(draw)} />;
    case 'Card':
      return <Panel data-a2ui="Card" title={p.title !== undefined ? text(p.title, dm) : undefined}>{kids}</Panel>;
    case 'Row':
      return <Row data-a2ui="Row" gap={String(p.gap ?? 'small')}>{kids}</Row>;
    case 'Column':
      return <Column data-a2ui="Column" gap={String(p.gap ?? 'medium')}>{kids}</Column>;
    case 'Tabs': {
      const tabs = (node.children ?? []).map(k => byId.get(k)).filter((t): t is A2UINode => Boolean(t))
        .map(t => ({ key: t.id, title: String(t.title ?? ''), body: (t.children ?? []).map(draw) }));
      return <Tabs data-a2ui="Tabs" tabs={tabs} dir={dir} control="Tabs" />;
    }
    case 'Tab':
      return null;                                  // drawn by its Tabs (packages/ui's Tabs, each panel a TabPanel)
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
    case 'TextField':
      return <TextField data-a2ui="TextField" caption={text(p.caption, dm)} name={String(p.name)}
        defaultValue={text(p.value, dm)} multiline={Boolean(p.multiline)} control="TextField" />;
    case 'CheckBox':
      return <CheckBox data-a2ui="CheckBox" caption={text(p.caption, dm)} name={String(p.name)}
        defaultChecked={p.checked === true} control="CheckBox" />;
    case 'Select':
      return <SelectField data-a2ui="Select" caption={text(p.caption, dm)} name={String(p.name)}
        options={(Array.isArray(p.options) ? p.options : []).map(o => String(o))} control="Select" />;
    case 'DateField':
      return <DateField data-a2ui="DateField" caption={text(p.caption, dm)} name={String(p.name)} control="DateField" />;
    case 'Divider':
      return <Divider data-a2ui="Divider" />;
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
