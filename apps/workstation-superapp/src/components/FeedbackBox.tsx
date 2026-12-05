// W1672 - feedback, from the page it is left on. A person signed in (an invited reviewer above all), or the one person
// with sign-in off, writes a few words and sends them: the platform keeps them under their account with the page's
// address, a reviewer's marked as a reviewer's (POST /api/v200/contribute/feedback). What the route answered is said:
// kept, with the page it was kept with, or the reason it was not.
// W1674 - THE FORM FOR THE CALLER'S OWN ROLE. On opening, the box reads the caller's form (GET .../feedback/form): a
// tester's role's questions, or the general form, and how much it mattered. Each answer and the choice are sent only
// when given, so a few words alone are sent as before. After sending, an AI tester is shown the AI-simulated label the
// route answered with: their item is never a person's evidence. A form that cannot be read leaves the few words.
import React, { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { MessageSquare } from 'lucide-react';
import { apiJson, errorMessage } from '../lib/api';

type Kept = { status: string; feedback_id: string; page: string; ai_simulated?: boolean; label?: string };
type Form = {
  form: string; role: string | null; role_label: string | null; ai_simulated: boolean; label?: string;
  questions: { id: string; question: string }[]; how_much: string[];
};

//  W959's rule: the silence is named. No form read: the few words alone are asked, as before W1674.
const formNotRead = (): undefined => undefined;

export const FeedbackBox: React.FC = () => {
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState('');
  const [form, setForm] = useState<Form | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [howMuch, setHowMuch] = useState('');
  const [sending, setSending] = useState(false);
  const [said, setSaid] = useState<{ kept: boolean; text: string; label?: string } | null>(null);

  useEffect(() => {
    if (!open) return undefined;
    let live = true;
    apiJson<Form>('/api/v200/contribute/feedback/form')
      .then(f => { if (live && f && Array.isArray(f.questions)) setForm(f); })
      .catch(formNotRead);
    return () => { live = false; };
  }, [open]);

  const send = async () => {
    setSending(true);
    setSaid(null);
    const given = Object.fromEntries(Object.entries(answers).filter(([, v]) => v.trim()));
    try {
      const r = await apiJson<Kept>('/api/v200/contribute/feedback', { method: 'POST', body: {
        text, page: pathname,
        ...(Object.keys(given).length ? { answers: given } : {}),
        ...(howMuch ? { how_much: howMuch } : {}),
      } });
      setText('');
      setAnswers({});
      setHowMuch('');
      setSaid({ kept: true, text: `Kept, with the page ${r.page || 'not named'}. Thank you.`,
        label: r.ai_simulated ? r.label : undefined });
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
      {form && (
        <div data-testid="feedback-form" className="space-y-1.5">
          {form.role_label && (
            <p data-testid="feedback-form-role" className="text-[9px] text-slate-500">The {form.role_label} tester's form</p>
          )}
          {form.ai_simulated && form.label && (
            <p data-testid="feedback-form-label" className="text-[9px] text-amber-400">{form.label}</p>
          )}
          {form.questions.map(q => (
            <div key={q.id}>
              <label htmlFor={`ws-feedback-q-${q.id}`} className="block text-[9px] text-slate-400">{q.question}</label>
              <textarea id={`ws-feedback-q-${q.id}`} data-testid={`feedback-question-${q.id}`} rows={2} maxLength={1000}
                value={answers[q.id] || ''} onChange={e => setAnswers(a => ({ ...a, [q.id]: e.target.value }))}
                className="w-full rounded-lg bg-slate-900 border border-slate-800 p-1.5 text-[10px] text-slate-200" />
            </div>
          ))}
          <label htmlFor="ws-feedback-how-much" className="block text-[9px] text-slate-400">How much did it matter?</label>
          <select id="ws-feedback-how-much" data-testid="feedback-how-much" value={howMuch}
            onChange={e => setHowMuch(e.target.value)}
            className="w-full rounded-lg bg-slate-900 border border-slate-800 p-1 text-[10px] text-slate-200">
            <option value="">(not said)</option>
            {form.how_much.map(h => <option key={h} value={h}>{h}</option>)}
          </select>
        </div>
      )}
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
      {said?.label && (
        <p data-testid="feedback-label" className="text-[10px] break-words text-amber-400">{said.label}</p>
      )}
    </div>
  );
};
