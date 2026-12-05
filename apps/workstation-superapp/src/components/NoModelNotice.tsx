// W1975 (F05) - WHEN NO MODEL ANSWERED, SAID FIRST, IN PLAIN WORDS. Genesis says so since W1242/W1242b (its route's
// no_model notice, the fallback's frames folded, the technical labels in a details disclosure); the Synthesis Studio,
// the Forge pipeline and the domain tool form said nothing of it, and showed the fallback's frames under a badge. Each
// now reads its route's own signal - what served each call (served_by, a server's name or a count map) - and when the
// platform's fallback served EVERY call it records, it says so first, folds what the fallback produced behind a toggle
// (shown only when asked for, never removed) and keeps what served each call in a closed disclosure. One call answered
// by anything else (a model, or a call that failed), or none recorded, and nothing is said: the notice never claims
// that no model answered when one did.
import React, { useState } from 'react';

export type ServedBy = string | Record<string, number> | null | undefined;

// the servers that are the platform's fallback (lib/api.ts provenanceBadge names the same two "structured floor")
const FALLBACK = ['native', 'template'];

/** How many calls the fallback served when it served every call recorded in these answers' served_by; 0 when any
 *  call was served by anything else, or when an answer records no server at all. */
export function everyCallFloorServed(served: ServedBy[]): number {
  let floor = 0;
  if (served.length === 0) return 0;
  for (const sb of served) {
    if (sb === null || sb === undefined || sb === '') return 0;
    const m: Record<string, number> = typeof sb === 'string' ? { [sb]: 1 } : sb;
    if (typeof m !== 'object') return 0;
    for (const [k, n] of Object.entries(m)) {
      if (!n) continue;
      if (!FALLBACK.includes(k)) return 0;
      floor += Number(n) || 0;
    }
  }
  return floor;
}

/** The notice, said before anything the fallback produced: that no model answered, what is shown, how one is added. */
export const NoModelNotice: React.FC<{ calls: number; what: string }> = ({ calls, what }) => (
  <div role="status" data-testid="no-model-notice" className="p-4 rounded-xl border border-amber-500/40 bg-amber-500/5 space-y-1.5">
    <p data-testid="no-model-said" className="text-sm font-bold text-amber-300 leading-relaxed">
      {`No AI model answered: ${what} made ${calls} call${calls === 1 ? '' : 's'}, and the platform's fallback served every one, so nothing here was written by a model.`}
    </p>
    <p data-testid="no-model-shown" className="text-xs text-slate-300 leading-relaxed">
      What the fallback produced arranges the words it was given under its headings. It is folded below; what served each call is in the details.
    </p>
    <p data-testid="no-model-how" className="text-xs text-slate-300 leading-relaxed">
      Adding a model is the Owner's decision. A local model run on this server is used first whenever one is up.
    </p>
  </div>
);

/** What the fallback produced, behind a toggle that starts closed (kept in the page, never removed). */
export const FallbackFold: React.FC<{ fold: boolean; children: React.ReactNode }> = ({ fold, children }) => {
  const [shown, setShown] = useState(false);
  if (!fold) return <>{children}</>;
  return (
    <div className="space-y-2">
      <button type="button" data-testid="no-model-fold-toggle" aria-expanded={shown} onClick={() => setShown(s => !s)}
        className="text-[10px] font-black uppercase tracking-widest text-slate-400 hover:text-white underline underline-offset-2">
        {shown ? 'Hide what the fallback produced' : 'Show what the fallback produced'}
      </button>
      <div data-testid="no-model-fold" hidden={!shown}>{children}</div>
    </div>
  );
};

/** The technical labels (what served each call), in a closed disclosure when the fallback served every call. */
export const NoModelDetails: React.FC<{ fold: boolean; children: React.ReactNode }> = ({ fold, children }) => {
  if (!fold) return <>{children}</>;
  return (
    <details data-testid="no-model-details" className="inline-block">
      <summary className="text-[9px] font-black uppercase tracking-widest text-slate-500 cursor-pointer select-none">Details: what served each call</summary>
      {children}
    </details>
  );
};
