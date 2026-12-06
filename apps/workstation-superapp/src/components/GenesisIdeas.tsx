// W2704 (an adviser demo, walked on 6 Dec) - YOUR IDEAS SO FAR, on the Genesis page. An idea Genesis had already turned
// into an enterprise was not reachable from /genesis: on a fresh browser the page was empty, and the example lived only
// in the cockpit. Each enterprise the person may read (GET /api/v1/vsb, which answers only their own; an administrator
// all) is listed with a link to its plan and its documents in the cockpit, and to its rendered website where one is kept
// (has_website: no route is asked that would answer 404), opened through the authenticated fetch (openExport), never a
// raw link, which carries no sign-in. A list that cannot be read is said, never shown as none.
import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiJson, errorMessage } from '../lib/api';
import { openExport } from '../lib/download';

type Idea = { vsb_id: string; name?: string; domain?: string; has_website?: boolean };

export const GenesisIdeas: React.FC = () => {
  const [ideas, setIdeas] = useState<Idea[] | null>(null);
  const [err, setErr] = useState('');
  const [siteErr, setSiteErr] = useState('');

  useEffect(() => {
    let live = true;
    apiJson<{ entities?: Idea[] }>('/api/v1/vsb')
      .then(d => { if (live) { setIdeas(Array.isArray(d?.entities) ? d.entities : []); setErr(''); } })
      .catch(e => { if (live) { setIdeas(null); setErr(errorMessage(e)); } });
    return () => { live = false; };
  }, []);

  if (err) {
    return <p data-testid="genesis-ideas-unread" className="text-[10px] text-amber-300">Your ideas so far could not be read ({err}), so none is listed here.</p>;
  }
  if (!ideas || ideas.length === 0) return null;
  return (
    <section data-testid="genesis-ideas" aria-label="Your ideas so far" className="space-y-2 rounded-xl border border-slate-800 p-4">
      <h2 className="text-xs font-black uppercase tracking-widest text-highlight">Your ideas so far</h2>
      <ul className="space-y-2">
        {ideas.map(i => {
          const id = encodeURIComponent(i.vsb_id);
          return (
            <li key={i.vsb_id} data-testid="genesis-idea" className="text-[11px] text-slate-300 flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <span data-testid="genesis-idea-name" className="font-bold text-white">{i.name || i.vsb_id}</span>
              <Link data-testid="genesis-idea-plan" to={`/vsb-cockpit?vsb=${id}&tab=plan`} className="underline text-highlight">Its plan</Link>
              <Link data-testid="genesis-idea-documents" to={`/vsb-cockpit?vsb=${id}&tab=deliverables`} className="underline text-highlight">Its documents</Link>
              {i.has_website ? (
                <button type="button" data-testid="genesis-idea-website" className="underline text-highlight"
                  onClick={() => { setSiteErr(''); openExport(`/api/v1/vsb/${id}/website/page/index`).catch(e => setSiteErr(errorMessage(e))); }}>
                  Its website (a new tab)
                </button>
              ) : (
                <span data-testid="genesis-idea-no-website" className="text-slate-500">no website made yet</span>
              )}
            </li>
          );
        })}
      </ul>
      {siteErr && <p role="alert" data-testid="genesis-idea-website-error" className="text-[10px] text-amber-300">The website could not be opened: {siteErr}</p>}
    </section>
  );
};
