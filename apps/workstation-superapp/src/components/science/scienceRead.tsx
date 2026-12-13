// G15 (W2311, P10.11 clause 5) - WHAT EVERY SCIENCE HUB TAB SHARES: one read of a tab's route that tells a held
// panel (423: the hold's own sentence, for an account that is not a review account) from a refusal (said in the
// server's words) and from an answer. A tab draws only what its route answered; nothing here is typed in its place.
import React from 'react';

import { ApiError, apiJson, errorMessage } from '../../lib/api';

export type Read<T> =
  | { state: 'reading' }
  | { state: 'held'; said: string }
  | { state: 'refused'; said: string }
  | { state: 'ok'; data: T };

export async function readTab<T>(url: string): Promise<Read<T>> {
  try {
    return { state: 'ok', data: await apiJson<T>(url) };
  } catch (e) {
    if (e instanceof ApiError && e.status === 423) return { state: 'held', said: e.detail };
    return { state: 'refused', said: errorMessage(e) };
  }
}

// a tab that is held, or whose read was refused, says so in the server's words and draws nothing else
export const TabState: React.FC<{ tab: string; read: Read<unknown> }> = ({ tab, read }) => {
  if (read.state === 'reading') {
    return <p data-testid={`science-reading-${tab}`} className="text-xs text-slate-400">Reading…</p>;
  }
  if (read.state === 'held') {
    return (
      <p data-testid={`science-held-${tab}`} className="text-xs text-amber-400 border border-amber-500/30 rounded-lg p-3">
        This tab is held: {read.said}.
      </p>
    );
  }
  if (read.state === 'refused') {
    return <p data-testid={`science-refused-${tab}`} className="text-xs text-amber-400">{read.said}</p>;
  }
  return null;
};

// one level of verification as the server said it, in words (never a grade)
export const LevelWords: React.FC<{ words?: unknown }> = ({ words }) => (
  Array.isArray(words) && words.length > 0 ? (
    <ul className="text-[11px] text-slate-400 list-disc pl-4">
      {words.map((w, i) => <li key={i}>{String(w)}</li>)}
    </ul>
  ) : <p className="text-[11px] text-slate-500">no level was computed</p>
);
