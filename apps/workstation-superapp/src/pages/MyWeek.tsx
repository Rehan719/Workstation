// W1802 (merged round M18; P5.8 clause 3) - a person's own record of their week: what they choose to write is theirs
// alone, shared only with the one account they name, never scored and never read by a model. Held from the public
// (hold H07): while the route answers 423 the page shows the route's held sentence and nothing else. Open (sign-in on,
// and the Owner's dated release or a review account), it writes an entry, lists the person's own and shares one.
// A failed read or write is said in the server's words, never as an empty list.
import React, { useCallback, useEffect, useState } from 'react';
import { HoldMark } from '../components/HoldMark';   // G81 - this section names its hold
import { apiJson, ApiError, errorMessage } from '../lib/api';
import { AskPerson } from '../components/AskPerson';   // G58 (FU-2703) - a delete asked by its words typed back
import { ENTRY_WORDS } from '../lib/deleteWords';

type Entry = { id: string; week: string; text: string; written_at: string; shared_with?: string | null; shared_by?: string };
type Mine = { entries: Entry[]; count: number; form_says: string };

export const MyWeek: React.FC = () => {
  const [held, setHeld] = useState<string | null>(null);
  const [mine, setMine] = useState<Mine | null>(null);
  const [shared, setShared] = useState<Entry[]>([]);
  const [readErr, setReadErr] = useState<string | null>(null);
  const [said, setSaid] = useState<string | null>(null);
  const [actErr, setActErr] = useState<string | null>(null);
  const [week, setWeek] = useState('');
  const [text, setText] = useState('');
  const [shareTo, setShareTo] = useState<Record<string, string>>({});
  const [asking, setAsking] = useState<string | null>(null);   // G58 (FU-2703) - the entry whose delete is asked

  const load = useCallback(() => apiJson<Mine>('/api/v1/wellbeing/entries').then(d => {
    setMine(d); setHeld(null); setReadErr(null);
    return apiJson<{ entries: Entry[] }>('/api/v1/wellbeing/shared-with-me').then(s => setShared(s.entries),
      e => setReadErr(errorMessage(e)));
  }, e => {
    if (e instanceof ApiError && e.status === 423) { setHeld(e.detail); setMine(null); return; }
    setReadErr(errorMessage(e));
  }), []);
  useEffect(() => { load(); }, [load]);

  const act = (p: Promise<{ said: string }>) => {
    setActErr(null);
    p.then(d => { setSaid(d.said); return load(); }, e => setActErr(errorMessage(e)));
  };

  if (held) {
    return <div className="p-6"><h1 className="text-lg font-bold">My week</h1><p data-testid="myweek-held" className="text-sm">{held}</p></div>;
  }
  if (readErr) {
    return <div className="p-6"><h1 className="text-lg font-bold">My week</h1><p data-testid="myweek-read-failed" className="text-sm text-warn">{readErr}</p></div>;
  }
  if (!mine) return <div className="p-6"><p data-testid="myweek-loading">Reading your week...</p></div>;
  return (
    <div className="p-6 space-y-3">
      <h1 className="text-lg font-bold">My week</h1>
      <HoldMark id="H07" />
      <p data-testid="myweek-form-says" className="text-xs text-ink-muted">{mine.form_says}</p>
      <form data-testid="myweek-form" onSubmit={ev => {
        ev.preventDefault();
        act(apiJson('/api/v1/wellbeing/entries', { method: 'POST', body: { week, text } }));
      }}>
        <input data-testid="myweek-week" aria-label="Week" placeholder="2026-W48" value={week} onChange={e => setWeek(e.target.value)} />
        <textarea data-testid="myweek-text" aria-label="Your week" value={text} onChange={e => setText(e.target.value)} />
        <button data-testid="myweek-save" type="submit">Keep it</button>
      </form>
      {said && <p data-testid="myweek-said" className="text-xs text-ok">{said}</p>}
      {actErr && <p data-testid="myweek-act-failed" className="text-xs text-warn">{actErr}</p>}
      {mine.entries.length === 0
        ? <p data-testid="myweek-empty" className="text-xs">You have kept nothing here yet.</p>
        : (
          <ul>
            {mine.entries.map(e => (
              <li key={e.id} data-testid="myweek-entry" className="text-xs">
                <span>{e.week}: {e.text}</span>{' '}
                <span>{e.shared_with ? `shared with ${e.shared_with}` : 'shared with nobody'}</span>{' '}
                <input data-testid="myweek-share-to" aria-label="Share with one account" value={shareTo[e.id] || ''}
                  onChange={ev => setShareTo({ ...shareTo, [e.id]: ev.target.value })} />
                <button data-testid="myweek-share" onClick={() => act(apiJson(`/api/v1/wellbeing/entries/${encodeURIComponent(e.id)}/share`,
                  { method: 'POST', body: { account_id: shareTo[e.id] || '' } }))}>Share this one</button>{' '}
                <button data-testid="myweek-delete" onClick={() => setAsking(e.id)}>Delete</button>
                {asking === e.id && (
                  <AskPerson question="Delete this week entry and its share?" kind="confirmation"
                    options={[
                      { id: 'delete', label: 'Delete it', differs: 'the entry and its share are removed from this platform',
                        undo: 'it cannot be undone: nothing is kept to restore it' },
                      { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
                    ]}
                    typeBack={{ optionId: 'delete', text: ENTRY_WORDS, label: `Type "${ENTRY_WORDS}" to delete it` }}
                    onChoose={id => { setAsking(null); if (id === 'delete') act(apiJson(`/api/v1/wellbeing/entries/${encodeURIComponent(e.id)}?confirm=${encodeURIComponent(ENTRY_WORDS)}`, { method: 'DELETE' })); }} />
                )}
              </li>
            ))}
          </ul>
        )}
      {shared.length > 0 && (
        <ul>
          {shared.map(e => <li key={e.id} data-testid="myweek-shared" className="text-xs">{e.week}: {e.text} (shared by {e.shared_by})</li>)}
        </ul>
      )}
    </div>
  );
};

export default MyWeek;
