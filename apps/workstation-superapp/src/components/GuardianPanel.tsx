// W1958 (P6.19; W1958 and W1959 as one round) - THE GUARDIAN'S PAGE, on the adult review account that is a made-up
// child's guardian (drawn by ReviewBand under the guardian's notices). For each child: the consent record (who, what
// for, when, how it was verified), what the guardian was told at sign-up of each AI feature (what it does, that it is
// AI-generated and not checked by a teacher or scholar, how it is calibrated, and whether it is coming), a switch for
// each feature and for keeping recordings, and withdrawal (the child's display name typed again). Below, the UK
// Children's Code's fifteen standards as headings, each with what is built and its test, and no claim that they are met.
// An answer not in this shape (no children list) draws nothing.
import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';

type Notice = { feature: string; name: string; does: string; ai?: string; calibrated?: string; now?: string; switch: string; on: boolean };
type Child = {
  child: string; display_name: string; age_band: string; who: string; when: string; how_verified: string;
  what_for: string[]; notice: Notice[]; withdrawn_at?: string | null;
};
type Heading = { n: number; heading: string; built: string; test: string };
type Page = { children: Child[]; headings: Heading[]; no_ranking: string; privacy: string };

function pageOf(d: any): Page | null {
  return d && Array.isArray(d.children) && Array.isArray(d.headings) ? d : null;
}

export function GuardianPanel() {
  const [page, setPage] = useState<Page | null>(null);
  const [said, setSaid] = useState('');
  const [typed, setTyped] = useState<Record<string, string>>({});
  const load = useCallback(async () => {
    try { setPage(pageOf(await apiJson('/api/v1/child-mode/guardian'))); } catch { setPage(null); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  if (!page || page.children.length === 0) return null;
  const act = async (url: string, body: unknown) => {
    try { await apiJson(url, { method: 'POST', body }); setSaid(''); await load(); } catch (e) { setSaid(errorMessage(e)); }
  };
  return (
    <div data-testid="guardian-panel" className="mt-3 space-y-4 text-slate-200">
      {page.children.map(c => (
        <section key={c.child} data-testid="guardian-child" className="p-3 rounded-lg border border-slate-700 space-y-2">
          <p className="font-bold">{c.display_name} (a made-up child, age band {c.age_band})</p>
          <p data-testid="guardian-consent">Consent recorded by {c.who} on {String(c.when).slice(0, 10)}; verified by {c.how_verified}. For: {c.what_for.join('; ')}.</p>
          {c.notice.map(n => (
            <div key={n.feature} data-testid="guardian-feature" className="pl-2 border-l border-amber-500/40">
              <p className="font-semibold">{n.name}: {n.on ? 'on' : 'off'} for this child</p>
              <p>{n.does}</p>
              {n.ai && <p data-testid="guardian-feature-ai">{n.ai}</p>}
              {n.calibrated && <p>{n.calibrated}</p>}
              {n.now && n.now !== 'built' && <p data-testid="guardian-feature-coming">{n.now}</p>}
              <p className="text-slate-400">{n.switch}</p>
              <button type="button" data-testid="guardian-switch"
                onClick={() => { void act(n.feature === 'keep_recordings'
                  ? `/api/v1/child-mode/guardian/${encodeURIComponent(c.child)}/keep-recordings`
                  : `/api/v1/child-mode/guardian/${encodeURIComponent(c.child)}/feature/${n.feature}`, { on: !n.on }); }}
                className="mt-1 px-2 py-1 rounded bg-slate-800 text-sky-300">{n.on ? 'Switch off' : 'Switch on'}</button>
            </div>
          ))}
          <div className="flex gap-2 items-center">
            <input data-testid="guardian-withdraw-name" value={typed[c.child] || ''} aria-label="Type the child's display name to withdraw consent"
              onChange={e => setTyped(m => ({ ...m, [c.child]: e.target.value }))} className="px-2 py-1 rounded text-slate-900" />
            <button type="button" data-testid="guardian-withdraw"
              onClick={() => { void act(`/api/v1/child-mode/guardian/${encodeURIComponent(c.child)}/withdraw`, { display_name: typed[c.child] || '' }); }}
              className="px-2 py-1 rounded bg-red-900 text-white">Withdraw consent and erase</button>
          </div>
        </section>
      ))}
      {said && <p role="alert" data-testid="guardian-said">{said}</p>}
      <p>{page.no_ranking} {page.privacy}</p>
      <table data-testid="childrens-code-headings" className="text-[11px] w-full">
        <thead><tr><th className="text-left">The Children's Code: the fifteen standards, as headings</th><th className="text-left">What is built</th><th className="text-left">Test</th></tr></thead>
        <tbody>
          {page.headings.map(h => (
            <tr key={h.n}><td>{h.n}. {h.heading}</td><td>{h.built}</td><td>{h.test}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default GuardianPanel;
