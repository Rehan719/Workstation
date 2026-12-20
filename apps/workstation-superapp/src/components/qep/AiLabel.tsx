import React from 'react';

//  W1953 (P6.16 clause 4; merged round G53) - THE ONE AI-GENERATED LABEL. Every surface that shows an AI-made result
//  (recitation scoring's findings, the child's tips, an entrant's own practice check; P6.17's answers reuse it) draws
//  the server's label block through this component and no other: the label itself ("AI-generated, not reviewed by a
//  teacher/scholar"), its scope (what is assessed, and everything not assessed), its confidence (rule by rule, whether
//  it is calibrated) and its sources. The words are the server's (agentic_core/religious_domain/recitation_scoring/
//  label.py); none is typed here. A block not in this shape draws a refusal in place of the label, and a caller draws
//  no result without a block (aiLabelOf below): the page fails closed. Never a rank or a comparison. The child's form
//  draws child_label above, in a child's words. Colours are the app's palette classes, which the design tokens
//  draw for the light theme (the default) and the dark one alike.
export type AiLabelBlock = {
  label: string;
  child_label?: string;
  spot_check: string;
  never: string;
  scope: { version: number; assessed: string[]; not_assessed_said: string };
  confidence: { said: string; rules: { rule: string; label: string; calibrated: boolean; said: string }[] };
  sources: { id: string; said: string }[];
};

/** The block, when the answer carries one whole; null otherwise (the caller then draws no result). */
export function aiLabelOf(d: unknown): AiLabelBlock | null {
  const b = (d as { ai_label?: unknown } | null)?.ai_label as AiLabelBlock | undefined;
  return b && typeof b.label === 'string' && b.label.length > 0 && b.scope && Array.isArray(b.scope.assessed)
    && b.confidence && Array.isArray(b.confidence.rules) && Array.isArray(b.sources) && b.sources.length > 0 ? b : null;
}

export const NO_LABEL = 'Not shown: this result came without its AI-generated label, so nothing of it is drawn.';

export const AiLabel: React.FC<{ block: AiLabelBlock | null; child?: boolean }> = ({ block, child }) => {
  if (!block) return <p role="alert" data-testid="ai-label-missing" className="text-[10px] text-amber-300">{NO_LABEL}</p>;
  return (
    <section data-testid="ai-label" aria-label={block.label}
      className="mt-1 p-2 rounded border border-amber-500/40 bg-slate-950/60 text-slate-200">
      {child && block.child_label && <p data-testid="ai-label-child" className="text-sm font-bold">{block.child_label}</p>}
      <p data-testid="ai-label-text" className="text-[10px] font-black uppercase tracking-widest text-amber-300">{block.label}</p>
      <p data-testid="ai-label-spot-check" className="text-[10px]">{block.spot_check}</p>
      <p data-testid="ai-label-scope" className="text-[10px]">Scope (version {block.scope.version}): {block.scope.assessed.join('; ') || 'nothing shown'}. {block.scope.not_assessed_said}</p>
      <div data-testid="ai-label-confidence" className="text-[10px]">
        <p>{block.confidence.said}</p>
        <ul>
          {block.confidence.rules.map(r => <li key={r.rule}>{r.label}: {r.said}</li>)}
        </ul>
      </div>
      <div data-testid="ai-label-sources" className="text-[10px]">
        <p className="font-semibold">Sources</p>
        <ul>{block.sources.map(s => <li key={s.id}>{s.id}: {s.said}</li>)}</ul>
      </div>
      <p className="text-[10px] text-slate-400">{block.never}</p>
    </section>
  );
};

export default AiLabel;
