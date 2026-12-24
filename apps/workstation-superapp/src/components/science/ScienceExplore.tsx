// G15 (W2311 with FU-2667, P10.11 clause 5 and P10.21 clause 5) - THE EXPLORE TAB: each recorded Science instrument's
// page, read from GET /api/v1/science/instruments/explore (no route path names an instrument): its status sentence in
// the server's words ("design recorded; not cleared; nothing built" until the Owner's clearance) and its claim ledger's
// rejected and refused rows, each by the wording a surface must use. A refused figure is never on this page: the
// server's view carries none. The evidence atlas (P10.16) is said as not built.
import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold

import { Read, TabState, readTab } from './scienceRead';

export const EXPLORE_URL = '/api/v1/science/instruments/explore';

interface Explore {
  instruments: Array<{ instrument: string; status: string; cleared: boolean;
    rejected_and_refused: Array<{ claim_status: string; wording: string }> }>;
  atlas: string;
}

export const ScienceExplore: React.FC = () => {
  const [read, setRead] = useState<Read<Explore>>({ state: 'reading' });
  useEffect(() => {
    let alive = true;
    readTab<Explore>(EXPLORE_URL).then(r => { if (alive) setRead(r); });
    return () => { alive = false; };
  }, []);
  if (read.state !== 'ok') return <TabState tab="explore" read={read} />;
  return (
    <div data-testid="science-explore" className="space-y-6">
      <HoldMark id="H47" />
      <p data-testid="science-atlas" className="text-xs text-ink-muted">{read.data.atlas}</p>
      {(read.data.instruments || []).map(ins => (
        <section key={ins.instrument} data-testid="science-instrument" className="space-y-2">
          <h4 className="text-sm font-black text-ink">{ins.instrument}</h4>
          <p data-testid="science-instrument-status" className="text-xs text-warn">{ins.status}</p>
          <ul className="text-xs text-ink-muted list-disc pl-4">
            {(ins.rejected_and_refused || []).map((row, i) => (
              <li key={i} data-testid="science-instrument-row">{row.claim_status}: {row.wording}</li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
};

export default ScienceExplore;
