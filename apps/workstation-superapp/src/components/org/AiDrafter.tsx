// W2206 (merged round G17 (R09); P9.6) - AN AI IN A CHANNEL: A LABELLED DRAFTER THAT CHANGES NOTHING. A member adds the
// AI role (shown as AI, never as a person) or removes it in one act; a reader names messages of this channel and a task;
// the draft comes back to that reader alone, labelled "AI-generated: not a person; not checked by a person", with the
// ids it read; the reader sends it into the channel by their own act, or discards it. The AI holds no tool. Read from
// /api/v1/org/{vsb_id}/channels/{channel_id}/ai and said as the server says it.
import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

interface Role { role_id: string; kind: string; role_key: string; label: string; does: string }
interface Draft { draft_id: string; label: string; text: string | null; withheld: string | null; read: { message_id: string; seq: number }[]; sent: boolean; discarded: boolean }
interface AiAnswer { roles: Role[]; your_drafts: Draft[]; label: string }

const head = 'text-[10px] font-black uppercase tracking-widest text-highlight';
const small = 'text-[11px] text-slate-400 leading-relaxed';
const field = 'bg-slate-900 border border-slate-700 rounded-lg px-2 py-1 text-xs text-white';
const act = 'text-[10px] font-bold text-aura underline disabled:text-slate-600 disabled:no-underline';

export const AiDrafter: React.FC<{ vsbId: string; channelId: string; messageIds: string[]; onSent?: () => void }> = ({ vsbId, channelId, messageIds, onSent }) => {
  const base = `/api/v1/org/${encodeURIComponent(vsbId)}/channels/${encodeURIComponent(channelId)}/ai`;
  const [answer, setAnswer] = useState<AiAnswer | null>(null);
  const [said, setSaid] = useState('');
  const [task, setTask] = useState('');
  const [picked, setPicked] = useState<string[]>([]);

  const load = useCallback(() => {
    apiJson<AiAnswer>(base).then(setAnswer).catch(e => setSaid(errorMessage(e)));
  }, [base]);
  useEffect(load, [load]);
  useEffect(() => setPicked([]), [channelId]);

  const post = (url: string, body?: unknown, then?: () => void) => {
    setSaid('');
    apiJson(url, { method: 'POST', body }).then(() => { load(); if (then) then(); }).catch(e => setSaid(errorMessage(e)));
  };

  if (!answer) return <p className={small}>{said}</p>;
  const role = answer.roles[0];
  return (
    <div className="mt-3 space-y-2 border-t border-slate-800 pt-2" aria-label="AI drafter">
      <p className={head}>AI drafter</p>
      {role ? (
        <p className={small}>{role.label}: {role.does}. <button type="button" className={act} onClick={() => post(`${base}/${role.role_id}/remove`)}>Remove the AI</button></p>
      ) : (
        <button type="button" className={act} onClick={() => post(base, { role_key: 'drafter' })}>Add the AI drafter to this channel</button>
      )}
      {role && (
        <div className="space-y-1">
          <p className={small}>Pick the messages it may read (only these, of this channel):</p>
          <div className="flex flex-wrap gap-2">
            {messageIds.map(id => (
              <label key={id} className="text-[10px] text-slate-300"><input type="checkbox" checked={picked.includes(id)}
                onChange={e => setPicked(e.target.checked ? [...picked, id] : picked.filter(x => x !== id))} /> {id}</label>
            ))}
          </div>
          <label className="text-xs text-slate-300">What the draft is for <input className={field} value={task} onChange={e => setTask(e.target.value)} /></label>
          <button type="button" className={act} disabled={!picked.length || !task.trim()} onClick={() => post(`${base}/ask`, { message_ids: picked, task })}>Ask for a draft</button>
        </div>
      )}
      {answer.your_drafts.filter(d => !d.sent && !d.discarded).map(d => (
        <div key={d.draft_id} className="rounded border border-slate-800 p-2">
          <p className="text-[10px] font-bold text-highlight">{d.label}</p>
          <p className="text-xs text-slate-300 whitespace-pre-wrap">{d.withheld || d.text}</p>
          <p className={small}>Read: {d.read.map(r => `#${r.seq}`).join(', ')}</p>
          <button type="button" className={act} disabled={!!d.withheld} onClick={() => post(`${base}/drafts/${d.draft_id}/send`, undefined, onSent)}>Send it to the channel</button>
          <button type="button" className={`${act} ms-2`} onClick={() => post(`${base}/drafts/${d.draft_id}/discard`)}>Discard</button>
        </div>
      ))}
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </div>
  );
};

export default AiDrafter;
