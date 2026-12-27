// W2205 (merged round R04; P9.5 clauses 3-8) - THE NOTIFICATION CENTRE: the signed-in person's own notices, newest
// first, each a fact with its link; read and acknowledge (only where the kind asks); the person's own settings below.
// Everything is read from /api/v1/notifications and said as it says it: a refusal (423 for the hold or with sign-in
// off) in the server's own words with nothing drawn. A notice is shown in the platform only: nothing is sent outside.
// No count of anyone else, no streak, no urgency. Keyboard: every control is a button or a link; the list is a list.
import React, { useCallback, useEffect, useState } from 'react';
import { HoldMark } from '../components/HoldMark';   // G81 - this section names its hold
import { Link } from 'react-router-dom';
import { apiJson, errorMessage } from '../lib/api';
import { OutsideTasks } from '../components/a2ui/OutsideTasks';   // G168 (FU-3060)
import { NotificationPreferencesForm } from '../components/NotificationPreferences';

export interface NoticeRow {
  notice_id: string; kind: string; text: string; link: string | null; generated_at: string; state: string;
  asks_ack: boolean; items?: { text: string; link: string | null; kind: string }[];
}
interface ListAnswer { notices: NoticeRow[]; in_app_only: string }

const head = 'text-xs font-semibold text-accent-2';
const small = 'text-xs text-ink-muted leading-relaxed';

export const Notifications: React.FC = () => {
  const [answer, setAnswer] = useState<ListAnswer | null>(null);
  const [refused, setRefused] = useState('');
  const [said, setSaid] = useState('');

  const load = useCallback(() => {
    apiJson<ListAnswer>('/api/v1/notifications').then(setAnswer).catch(e => setRefused(errorMessage(e)));
  }, []);
  useEffect(load, [load]);

  const act = (n: NoticeRow, what: 'read' | 'ack') => {
    setSaid('');
    apiJson<NoticeRow>(`/api/v1/notifications/${encodeURIComponent(n.notice_id)}/${what}`,
      { method: what === 'read' ? 'PUT' : 'POST' })
      .then(r => setAnswer(a => a && { ...a, notices: a.notices.map(x => x.notice_id === r.notice_id ? r : x) }))
      .catch(e => setSaid(errorMessage(e)));
  };

  return (
    <div className="max-w-3xl mx-auto p-6 space-y-6">
      <HoldMark id="H45" />
      <h1 className="text-xl font-black text-ink">Notices</h1>
      {refused && <p role="alert" className="text-xs text-danger">{refused}</p>}
      <OutsideTasks />
      {answer && (
        <>
          <p className={small}>{answer.in_app_only}</p>
          <section aria-labelledby="notices-list">
            <h2 id="notices-list" className={head}>Your notices</h2>
            {answer.notices.length === 0 && <p className={small}>No notices. Kinds you switch on below are shown here.</p>}
            <ul className="mt-2 space-y-2">
              {answer.notices.map(n => (
                <li key={n.notice_id} className="rounded-xl border border-subtle bg-overlay p-3">
                  <p className={`text-xs ${n.state === 'read' || n.state === 'acknowledged' ? 'text-ink-muted' : 'text-ink font-bold'}`}>
                    {n.link ? <Link to={n.link} className="underline">{n.text}</Link> : n.text}
                  </p>
                  {n.items && n.items.length > 0 && (
                    <ul className="mt-1 ml-4 list-disc">
                      {n.items.map((it, i) => (
                        <li key={i} className={small}>{it.link ? <Link to={it.link} className="underline">{it.text}</Link> : it.text}</li>
                      ))}
                    </ul>
                  )}
                  <p className="text-xs text-ink-muted mt-1">{n.generated_at} · {n.state}</p>
                  <div className="flex gap-3 mt-1">
                    {(n.state === 'delivered' || n.state === 'stored') && (
                      <button type="button" className="text-xs font-bold text-accent underline" onClick={() => act(n, 'read')}>
                        Mark read
                      </button>
                    )}
                    {n.asks_ack && n.state !== 'acknowledged' && (
                      <button type="button" className="text-xs font-bold text-accent underline" onClick={() => act(n, 'ack')}>
                        Acknowledge
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </section>
          {said && <p role="status" className={small}>{said}</p>}
          <section className="rounded-xl border border-subtle bg-overlay p-4">
            <NotificationPreferencesForm />
          </section>
        </>
      )}
    </div>
  );
};

export default Notifications;
