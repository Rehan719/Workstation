// W953 (P5.20 clause 6) — THE ONE PAGE OF WHERE HELP IS, on the support page: how to find a qualified scholar, where
// regulated and free legal help is, and how to complain about an answer (GET /api/v1/support/where-help-is). The Law
// page's help is built on the server from the same source. Below the four headings, every sentence is the server's;
// links open the services' own pages and nothing of theirs is copied. A failed read is said, never drawn as no help.
import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';
import { Place, placeSaid } from '../lib/directory';
import UrgentRoutes, { UrgentRoute } from './UrgentRoutes';   // W1166 (P5.11 clause 4)

export interface WhereHelp {
  urgent: UrgentRoute[];
  urgent_basis: string;
  a_qualified_scholar: { heading: string; steps: string[]; names_none_because: string; this_platform: string };
  regulated_and_free_help: Place[];
  this_platform_is_not: string[];
  to_complain: string;
  basis: string;
}

export const WhereHelpIs: React.FC = () => {
  const [help, setHelp] = useState<WhereHelp | null>(null);
  const [readError, setReadError] = useState('');

  useEffect(() => {
    let live = true;
    apiJson<WhereHelp>('/api/v1/support/where-help-is')
      .then(h => { if (live) setHelp(h); })
      .catch(e => { if (live) setReadError(errorMessage(e)); });
    return () => { live = false; };
  }, []);

  //  a page that sent the person here by this section's address brings it into view once it is drawn
  useEffect(() => {
    if (help && typeof window !== 'undefined' && window.location.hash === '#where-help-is') {
      document.getElementById('where-help-is')?.scrollIntoView?.();
    }
  }, [help]);

  const h3 = 'text-sm font-black uppercase tracking-wider text-ink-secondary';
  return (
    <section id="where-help-is" data-testid="where-help-is" className="border border-subtle rounded-2xl p-6 bg-surface/40 space-y-4">
      <h2 className="text-xl font-black uppercase tracking-wider text-ink-secondary">Where help from a person is</h2>
      {readError && (
        <p role="alert" data-testid="where-help-refusal" className="text-danger font-bold">
          Where help is could not be read: {readError}
        </p>
      )}
      {!readError && !help && <p className="text-ink-muted font-bold animate-pulse">Reading…</p>}
      {help && (
        <>
          {/* W1166 (P5.11 clause 4) - the urgent routes, before anything else */}
          <div data-testid="where-help-urgent"><UrgentRoutes routes={help.urgent} basis={help.urgent_basis} /></div>
          <div data-testid="where-help-scholar" className="space-y-2">
            <h3 className={h3}>{help.a_qualified_scholar.heading}</h3>
            <ol className="list-decimal ml-5 space-y-1 text-sm text-ink-secondary">
              {help.a_qualified_scholar.steps.map(s => <li key={s}>{s}</li>)}
            </ol>
            <p data-testid="where-help-scholar-none" className="text-xs text-ink-muted">{help.a_qualified_scholar.names_none_because}</p>
            <p data-testid="where-help-scholar-platform" className="text-xs text-ink-muted">{help.a_qualified_scholar.this_platform}</p>
          </div>
          <div data-testid="where-help-legal" className="space-y-2">
            <h3 className={h3}>Regulated and free legal help</h3>
            <ul className="space-y-1 text-sm text-ink-secondary">
              {help.regulated_and_free_help.map(e => (
                <li key={e.link} data-testid="where-help-legal-entry">
                  <span><a href={e.link} target="_blank" rel="noreferrer" className="underline text-info">{e.name}</a> — {e.for_what}</span>
                  {/* W1163 (P5.11 clause 3) - for whom, and when the page that says so was read: NOT RECENTLY CHECKED ninety days on */}
                  <span data-testid="where-help-legal-checked" className="block text-xs text-ink-muted">{placeSaid(e)}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="space-y-1">
            <h3 className={h3}>What this platform is not</h3>
            <ul data-testid="where-help-not" className="text-xs text-ink-muted list-disc ml-5">
              {help.this_platform_is_not.map(s => <li key={s}>{s}</li>)}
            </ul>
          </div>
          <div className="space-y-1">
            <h3 className={h3}>How to complain about an answer</h3>
            <p data-testid="where-help-complain" className="text-sm text-ink-secondary">{help.to_complain}</p>
          </div>
          <p data-testid="where-help-basis" className="text-xs text-ink-muted">{help.basis}</p>
        </>
      )}
    </section>
  );
};

export default WhereHelpIs;
