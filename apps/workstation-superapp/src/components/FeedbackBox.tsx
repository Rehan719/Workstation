// W1672 - feedback, from the page it is left on. A person signed in (an invited reviewer above all), or the one person
// with sign-in off, writes a few words and sends them: the platform keeps them under their account with the page's
// address, a reviewer's marked as a reviewer's (POST /api/v200/contribute/feedback). What the route answered is said:
// kept, with the page it was kept with, or the reason it was not.
import React, { useState } from 'react';
import { useLocation } from 'react-router-dom';
import { MessageSquare } from 'lucide-react';
import { apiJson, errorMessage } from '../lib/api';

type Kept = { status: string; feedback_id: string; page: string };

export const FeedbackBox: React.FC = () => {
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const [said, setSaid] = useState<{ kept: boolean; text: string } | null>(null);

  const send = async () => {
    setSending(true);
    setSaid(null);
    try {
      const r = await apiJson<Kept>('/api/v200/contribute/feedback', { method: 'POST', body: { text, page: pathname } });
      setText('');
      setSaid({ kept: true, text: `Kept, with the page ${r.page || 'not named'}. Thank you.` });
    } catch (e) {
      setSaid({ kept: false, text: `Not kept: ${errorMessage(e)}` });
    } finally {
      setSending(false);
    }
  };

  if (!open) {
    return (
      <div className="shrink-0 px-2 pt-2">
        <button type="button" onClick={() => { setOpen(true); setSaid(null); }}
          className="flex items-center gap-1.5 text-[9px] font-black uppercase tracking-[0.2em] text-aura/70 hover:text-aura">
          <MessageSquare size={11} /> Leave feedback
        </button>
      </div>
    );
  }
  return (
    <div data-testid="feedback-box" className="shrink-0 px-2 pt-2 space-y-1.5">
      <label htmlFor="ws-feedback-text" className="block text-[9px] font-black uppercase tracking-[0.15em] text-slate-500">
        Feedback on this page ({pathname})
      </label>
      <textarea id="ws-feedback-text" value={text} onChange={e => setText(e.target.value)} rows={3} maxLength={4000}
        className="w-full rounded-lg bg-slate-900 border border-slate-800 p-2 text-[11px] text-slate-200" />
      <div className="flex gap-2">
        <button type="button" onClick={send} disabled={sending || !text.trim()}
          className="text-[9px] font-black uppercase tracking-[0.2em] text-aura disabled:opacity-40">
          {sending ? 'Sending…' : 'Send'}
        </button>
        <button type="button" onClick={() => setOpen(false)}
          className="text-[9px] font-black uppercase tracking-[0.2em] text-slate-500 hover:text-slate-300">
          Close
        </button>
      </div>
      {said && (
        <p data-testid="feedback-said" className={`text-[10px] break-words ${said.kept ? 'text-emerald-400' : 'text-amber-400'}`}>
          {said.text}
        </p>
      )}
    </div>
  );
};
