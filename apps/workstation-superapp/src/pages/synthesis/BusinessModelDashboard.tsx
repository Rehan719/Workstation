import React from 'react';
// P2.2 (W511) — this is a props CHILD, not a page: it makes no fetch by design, and its parent
// SynthesisStudio already carries provenance. W1019 — that provenance is the RESULT's: `data` is the simulation
// parsed from the result's content, which never carries served_by, so the badge is read from the result's own
// served_by and is_external, handed in beside it, and never composed here.
//
// G155 (FU-8800) — NO FIGURE NOBODY STATED. This page charted revenue for years 1, 3 and 5 and showed a gain, a
// multiplier and a market share, all written by the model because the prompt asked for them. No model can know them, so
// the route no longer asks (agentic_core/synthesis/api.py) and drops any it is given. The page shows what the route
// asks for now: a summary in words, the assumptions a person must fill in, and scenarios in words. A simulation saved
// before then still opens: its summary is shown and its figures are not.
import { provenanceBadge } from '../../lib/api';
import { Card } from '@workstation/ui';
import { ListChecks, Shuffle } from 'lucide-react';

const rows = (v: unknown): any[] => (Array.isArray(v) ? v.filter(r => r && typeof r === 'object') : []);
const words = (v: unknown): string => (typeof v === 'string' || typeof v === 'number' ? String(v).trim() : '');

export const BusinessModelDashboard: React.FC<{ data: any; servedBy?: string | null; isExternal?: boolean }> = (
  { data, servedBy, isExternal }) => {
  const assumptions = rows(data?.assumptions);
  const scenarios = rows(data?.scenarios);
  // P2.2 (W511) — read from the SERVER's field, so a model result and a floor-composed one are distinguishable. W1019 —
  // the result's field, handed in: a served_by in the simulation's JSON would be the model naming its own server.
  const prov = provenanceBadge(servedBy, isExternal);
  const notes = data?.generated === false ? [data?.detail] : [data?.figures_note, data?.assumptions_note];
  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-700">
      <div className="flex items-center gap-2">
        <span data-testid="model-provenance" title={prov.title}
              className={`text-xs font-black uppercase px-2 py-0.5 rounded ${prov.cls}`}>
          {prov.label}
        </span>
      </div>
      {notes.some(Boolean) && (
        <p role="status" className="text-xs font-bold text-warn leading-relaxed">{notes.filter(Boolean).join(' ')}</p>
      )}
      <Card className="p-8 bg-accent/5 border-accent/20">
        <h3 className="text-sm font-semibold text-ink mb-4">Market Summary</h3>
        {data?.market_summary ? (
          <p className="text-sm text-ink-secondary leading-relaxed">{data.market_summary}</p>
        ) : (
          <p className="text-xs text-ink-muted font-bold leading-relaxed" data-testid="no-market-strategy">
            The model returned no market summary, so none is shown.
          </p>
        )}
      </Card>
      <Card className="p-8 border-subtle bg-overlay/40">
        <h3 className="text-sm font-semibold text-ink mb-2 flex items-center gap-3">
          <ListChecks size={18} className="text-accent" />
          What You Need To Fill In
        </h3>
        <p className="text-xs text-ink-muted mb-4 leading-relaxed">
          No revenue, market size or return is given here: nobody can know them yet. These are the figures the plan rests on.
        </p>
        {assumptions.length ? (
          <table className="w-full text-xs text-left" data-testid="assumptions">
            <thead><tr className="text-ink-muted">
              <th scope="col" className="py-2 pr-4">Assumption</th><th scope="col" className="py-2 pr-4">Why it matters</th>
              <th scope="col" className="py-2">Your figure</th>
            </tr></thead>
            <tbody>
              {assumptions.map((a, i) => (
                <tr key={i} className="border-t border-subtle text-ink-secondary align-top">
                  <td className="py-2 pr-4">{words(a.assumption)}</td><td className="py-2 pr-4">{words(a.why_it_matters)}</td>
                  <td className="py-2">{words(a.stated) || 'not stated'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="text-xs text-ink-muted font-bold leading-relaxed" data-testid="no-assumptions">
            None were listed, so none are shown.
          </p>
        )}
      </Card>
      <Card className="p-8 border-subtle bg-overlay/20">
        <h3 className="text-sm font-semibold text-ink mb-4 flex items-center gap-3">
          <Shuffle size={18} className="text-accent" />
          Scenarios
        </h3>
        {scenarios.length ? (
          <ul className="space-y-4" data-testid="scenarios">
            {scenarios.map((s, i) => (
              <li key={i} className="text-xs text-ink-secondary leading-relaxed">
                <p className="text-sm font-semibold text-ink">{words(s.name)}</p>
                <p>{words(s.what_changes)}</p>
                {words(s.what_to_watch) && <p className="text-ink-muted">What to watch: {words(s.what_to_watch)}</p>}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-xs text-ink-muted font-bold leading-relaxed" data-testid="no-scenarios">
            None were described, so none are shown.
          </p>
        )}
      </Card>
    </div>
  );
};
