import React, { useCallback, useEffect, useState } from 'react';
import { HoldMark } from '../../components/HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';

// W1813 (P5.21 clause 4; the 2026-11-21 critic's piece) - THE SCREEN OF ONE CHILDREN'S TOOL, HELD BEHIND THE GATE.
// Every children's tool route asks the one gate (approval_pack.children_tools_open) before it answers. Held, it answers
// 423 with the gate's own sentence, and this screen draws that sentence and nothing else: no wording of the tool, no
// step, no control. Open (only in a test process in this tree), it draws the tool as a child would meet it, in the
// route's own words: who runs it, its steps, its wording, and where any Arabic comes from, all from the answer's
// `screen` (the tool's entry in the pack). Nothing here is typed in a child's place, and no verse is typed: a verse is
// drawn as the route fetched it, with the edition the route names.

export interface ToolScreen {
  tool: string; name: string; wording: string[]; sentences?: string[];
  run_by: string; steps: string[]; arabic_from: string;
}
export interface Screened { screen: ToolScreen }

export type ToolRead<T> =
  | { state: 'reading' }
  | { state: 'held'; said: string }
  | { state: 'refused'; said: string; status?: number; detail?: string }
  | { state: 'empty'; said: string }
  | { state: 'open'; body: T };

//  one read of a children's tool route: held is the 423 and its sentence, as the route said it
export async function readTool<T>(url: string): Promise<ToolRead<T>> {
  try {
    return { state: 'open', body: await apiJson<T>(url) };
  } catch (e) {
    if (e instanceof ApiError && e.status === 423) return { state: 'held', said: e.detail };
    return { state: 'refused', said: errorMessage(e), ...(e instanceof ApiError ? { status: e.status, detail: e.detail } : {}) };
  }
}

export function useTool<T>(url: string): [ToolRead<T>, () => Promise<void>] {
  const [read, setRead] = useState<ToolRead<T>>({ state: 'reading' });
  const load = useCallback(async () => { setRead(await readTool<T>(url)); }, [url]);
  useEffect(() => { void load(); }, [load]);
  return [read, load];
}

//  W2407 first-impression pass (2026-12-05; the page audit's B9) - AN EMPTY STATE IS NOT A FAILURE. A tool whose route
//  answers 404 when there is nothing of the account's to show yet (the circle total: "You keep no children's circle
//  yet ...") reads its answer through emptyWhenNotFound: the 404 is the empty state in the route's own words, never
//  "Failed (HTTP 404)" in an alert; every other refusal is drawn as before
export function emptyWhenNotFound<T>(read: ToolRead<T>): ToolRead<T> {
  return read.state === 'refused' && read.status === 404 ? { state: 'empty', said: read.detail ?? read.said } : read;
}

export function ChildrenToolScreen<T extends Screened>({ read, children }: {
  read: ToolRead<T>; children: (body: T) => React.ReactNode;
}) {
  if (read.state === 'reading') return <div data-testid="children-tool-reading" className="p-6" />;
  if (read.state === 'empty') {
    return (
      <div data-testid="children-tool-empty" className="p-6">
        <p data-testid="children-tool-empty-said" className="text-sm text-ink-secondary">{read.said}</p>
      </div>
    );
  }
  if (read.state === 'held') {
    return (
      <div data-testid="children-tool-held" className="p-6">
        <p data-testid="children-tool-held-said" className="text-sm text-warn font-semibold">{read.said}</p>
      </div>
    );
  }
  if (read.state === 'refused') {
    return <div className="p-6"><p role="alert" data-testid="children-tool-refused" className="text-sm text-danger">{read.said}</p></div>;
  }
  const s = read.body.screen;
  return (
    <div data-testid="children-tool-open" className="p-6 space-y-3 max-w-2xl">
      <HoldMark id="H01" />
      <h2 data-testid="children-tool-name" className="text-lg font-black text-ink">{s.name}</h2>
      <p data-testid="children-tool-run-by" className="text-xs text-ink-muted">{s.run_by}</p>
      <ol data-testid="children-tool-steps" className="list-decimal ml-5 text-xs text-ink-muted">
        {s.steps.map((x, i) => <li key={i}>{x}</li>)}
      </ol>
      <div className="p-4 rounded-xl bg-overlay border border-subtle space-y-2">{children(read.body)}</div>
      <p data-testid="children-tool-arabic-from" className="text-xs text-ink-muted">{s.arabic_from}</p>
    </div>
  );
}
