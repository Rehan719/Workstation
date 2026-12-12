// G15 (W2318, P10.20) - THE COMPUTATIONS' ENVELOPES AND WHAT A RERUN IS, in the Investigate tab: the declared table
// of each profile's limits as the server reads it (GET /api/v1/science/runs/envelopes, docs/SCIENCE_ENVELOPES.json),
// and the server's label for a rerun: "rerun on this platform; not an independent replication". CPU only.
import React, { useEffect, useState } from 'react';

import { Read, TabState, readTab } from './scienceRead';

export const ENVELOPES_URL = '/api/v1/science/runs/envelopes';

interface Envelopes {
  envelopes: { profiles: Record<string, { said: string }>; not_offered: string[] };
  rerun_said: string;
}

export const ScienceRuns: React.FC = () => {
  const [read, setRead] = useState<Read<Envelopes>>({ state: 'reading' });
  useEffect(() => {
    let alive = true;
    readTab<Envelopes>(ENVELOPES_URL).then(r => { if (alive) setRead(r); });
    return () => { alive = false; };
  }, []);
  if (read.state !== 'ok') return <TabState tab="runs" read={read} />;
  const e = read.data.envelopes;
  return (
    <section data-testid="science-runs" className="space-y-2">
      <h4 className="text-[10px] font-black uppercase tracking-widest text-highlight">Computations: manifests and envelopes</h4>
      <ul className="text-[11px] text-slate-400 list-disc pl-4">
        {Object.entries(e.profiles || {}).map(([k, p]) => <li key={k} data-testid="science-envelope">{k}: {p.said}</li>)}
      </ul>
      <p className="text-[11px] text-slate-500">Not offered: {(e.not_offered || []).join(', ')}.</p>
      <p data-testid="science-rerun-label" className="text-[11px] text-amber-400">A rerun is labelled: {read.data.rerun_said}.</p>
    </section>
  );
};

export default ScienceRuns;
