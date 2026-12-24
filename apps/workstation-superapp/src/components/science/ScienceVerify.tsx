// G15 (W2311, P10.11 clause 5; P10.9 on what is pasted) - THE VERIFY TAB: paste a reference list or a text, and each
// DOI and PMID in it comes back with the levels that could be computed, in the server's words (never "verified", never
// a grade); a text comes back with every reference that did not resolve withheld wherever it appeared. Behind the hold
// of scholarly retrieval (HS-1): the tab reads the hold first (GET /api/v1/science/enquiry/modes) and, held, says so.
import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold

import { apiJson, errorMessage } from '../../lib/api';
import { MODES_URL } from './ScienceDiscover';
import { LevelWords, Read, TabState, readTab } from './scienceRead';

export const VERIFY_URL = '/api/v1/science/verify';

export const ScienceVerify: React.FC = () => {
  const [hold, setHold] = useState<Read<unknown>>({ state: 'reading' });
  const [text, setText] = useState('');
  const [got, setGot] = useState<any>(null);
  const [said, setSaid] = useState('');

  useEffect(() => {
    let alive = true;
    readTab(MODES_URL).then(r => { if (alive) setHold(r); });
    return () => { alive = false; };
  }, []);
  if (hold.state !== 'ok') return <TabState tab="verify" read={hold} />;

  const check = async () => {
    setGot(null);
    try {
      setGot(await apiJson(VERIFY_URL, { method: 'POST', body: { text } }));
      setSaid('');
    } catch (e) {
      setSaid(errorMessage(e));
    }
  };

  return (
    <div data-testid="science-verify" className="space-y-4">
      <HoldMark id="H46" />
      <label className="text-xs text-ink-muted flex flex-col gap-1">A reference list or a text
        <textarea value={text} onChange={e => setText(e.target.value)} rows={5} className="bg-surface border border-subtle rounded-lg p-2 text-sm text-ink" />
      </label>
      <button type="button" onClick={check} disabled={!text.trim()} className="px-4 py-2 rounded-xl text-xs font-black bg-surface-raised text-highlight">Check the references</button>
      {said && <p data-testid="science-verify-said" className="text-xs text-warn">{said}</p>}
      {got && (
        <div className="space-y-3">
          <p className="text-xs text-ink-muted">{String(got.what_this_is ?? '')}</p>
          <ul className="space-y-2">
            {(got.references || []).map((r: any, i: number) => (
              <li key={i} data-testid="science-verify-ref" className="text-xs text-ink-secondary">
                <p className="font-bold">{String(r.reference?.doi ?? r.reference?.pmid ?? 'a reference')}</p>
                <LevelWords words={r.words} />
              </li>
            ))}
          </ul>
          {got.text && (
            <div data-testid="science-verify-text" className="text-xs text-ink-secondary whitespace-pre-wrap">
              {String(got.text.text ?? '')}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default ScienceVerify;
