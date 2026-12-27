import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';

//  W1820 (P5.12 clause 8; the Owner's ruling of 2026-10-12) - EDUCATION'S ROUTES OUT. Funding and student finance,
//  whether a qualification is regulated, admissions and providers are each a row of the register of sources: the
//  official page, its nation, the date it was read and by whom, and "not recently checked" once ninety days have
//  passed since. Nothing here is composed, and no figure, eligibility, deadline or availability is drawn: the official
//  page says those for the reader's own case. A failed read is said, and nothing is shown in its place.
type RouteOut = {
  id?: string; source_row: string; subject: string; what_the_page_is: string; not_read?: string; page: string | null; read: boolean;
  read_on: string | null; nation?: string[] | null; recently_checked: boolean | null; status_said: string;
  //  G174 (FU-2062) - the level the page is for, where the route says one, and a second page of the same route
  level?: string; beside?: RouteOut[];
};

//  one official page: what it is, its nation and level, the day it was read, and what was not read
const Page: React.FC<{ r: RouteOut }> = ({ r }) => (
  <>
    {r.page
      ? <p><a href={r.page} target="_blank" rel="noopener noreferrer" className="text-accent-2 underline">{r.what_the_page_is}</a> · for {nations(r.nation)}{r.level ? ` · level: ${r.level}` : ''}</p>
      : <p className="text-warn">No page is named: {r.status_said}</p>}
    {r.page && <p data-testid="education-route-out-read" className={r.recently_checked === false ? 'text-warn' : 'text-ink-muted'}>{r.recently_checked === false ? 'Not recently checked: ' : 'Read: '}{r.status_said}.</p>}
    {r.not_read && <p className="text-ink-muted">Not read here: {r.not_read}.</p>}
  </>
);

const nations = (n?: string[] | null) => (Array.isArray(n) && n.length ? n.join(', ') : 'no nation said');

export const EducationRoutesOut: React.FC = () => {
  const [routes, setRoutes] = useState<RouteOut[] | null>(null);
  const [note, setNote] = useState('');
  useEffect(() => {
    let alive = true;
    apiJson<any>('/api/v1/education/routes-out')
      .then(d => {
        if (!alive) return;
        if (!Array.isArray(d?.routes)) { setRoutes(null); setNote('The routes out could not be read (the answer held no list), so none is shown.'); return; }
        setRoutes(d.routes); setNote(d.routes.length ? '' : 'The server lists no routes out.');
      })
      .catch(e => { if (alive) { setRoutes(null); setNote(`The routes out could not be read (${errorMessage(e)}), so none is shown.`); } });
    return () => { alive = false; };
  }, []);
  return (
    <section data-testid="education-routes-out" className="space-y-3">
      <h4 className="text-lg font-black text-ink">Where to go for funding, qualifications, admissions and providers</h4>
      <p className="text-sm text-ink-muted">Each is the official page, with the nation it is for and the day it was read here. Nothing is worked out for you: the page says what applies to your own case.</p>
      {note && <p data-testid="education-routes-out-note" className="text-warn text-sm">{note}</p>}
      {(routes || []).map(r => (
        <div key={r.id} data-testid="education-route-out" className="text-sm space-y-1">
          <p className="font-bold text-ink">{r.subject}</p>
          <Page r={r} />
          {(r.beside || []).map(b => (
            <div key={b.source_row} data-testid="education-route-out-beside" className="space-y-1">
              <p className="font-bold text-ink">{b.subject}</p>
              <Page r={b} />
            </div>
          ))}
        </div>
      ))}
    </section>
  );
};

export default EducationRoutesOut;
