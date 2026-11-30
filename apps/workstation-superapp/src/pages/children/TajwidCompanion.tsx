import React, { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { HearYourself } from '../../components/HearYourself';
import { apiJson, errorMessage } from '../../lib/api';
import { ChildrenToolScreen, Screened, useTool } from './ChildrenToolScreen';

// W1814 (merged round M36; P5.21 clause 4, tool 7) - THE TAJWID COMPANION, its screen held behind the gate and hold H02.
// Open, it draws the rules a scholar on the roster approved, each in the exact words the route gave, with its
// transmission and its example as the route says it (not available, with nothing in its place, until a source's terms
// permit it; then its address only). Beside the chosen rule the learner records and listens back with the
// hear-yourself recorder (W1775): the recording stays in that component's memory and is never sent, kept or marked.
// The teacher's written feedback is the route's, and the teacher writes more here. The numbered child (1 to 9) is the
// adult's choice, in the address (?child=). No word of the tool is typed here: each is the route's.
interface Example { available: boolean; said?: string; register_row?: string; address?: string }
interface Rule {
  content_key: string; name: string; text: string; transmission: string; approved_by: string; approved_at: string;
  example: Example;
}
interface Feedback { text: string; rule: string | null; on: string }
interface Companion extends Screened {
  child: number; rules: Rule[]; not_shown: number; not_shown_basis: string; feedback: Feedback[];
  feedback_basis: string; recorder_said: string;
}

export const TajwidCompanion: React.FC = () => {
  const [q] = useSearchParams();
  const child = Number(q.get('child') || 1);
  const url = `/api/v1/qep/children/companion/${child}`;
  const [read, load] = useTool<Companion>(url);
  const [chosen, setChosen] = useState(0);
  const [draft, setDraft] = useState('');
  const [refusal, setRefusal] = useState('');
  const keep = async (rule: string | null) => {
    setRefusal('');
    try {
      await apiJson(`${url}/feedback`, { method: 'POST', body: { text: draft, rule } });
      setDraft('');
      await load();
    } catch (e) {
      setRefusal(errorMessage(e));
    }
  };
  return (
    <ChildrenToolScreen read={read}>
      {(c) => {
        const w = c.screen.wording;
        const rule = c.rules[chosen] ?? c.rules[0];
        return (<>
          <p className="text-sm text-white">{w[0]}</p>
          {c.rules.length === 0 && <p data-testid="companion-no-rule" className="text-xs text-slate-400">{c.not_shown_basis}</p>}
          <ul className="space-y-2">
            {c.rules.map((r, i) => (
              <li key={r.content_key} data-testid="companion-rule" className="p-2 rounded-lg border border-slate-800">
                <button type="button" onClick={() => setChosen(i)} aria-pressed={i === chosen}
                  data-testid="companion-rule-name" className="text-sm font-bold text-white">{r.name}</button>
                <p className="text-[10px] text-slate-500">{w[3]}</p>
                <p data-testid="companion-rule-text" className="text-xs text-slate-200 whitespace-pre-wrap">{r.text}</p>
                <p data-testid="companion-rule-transmission" className="text-[10px] text-slate-400">{r.transmission}</p>
                <p data-testid="companion-rule-example" className="text-[10px] text-amber-400">
                  {r.example.available ? `${r.example.address} (${r.example.register_row})` : r.example.said}
                </p>
              </li>
            ))}
          </ul>
          {rule && <HearYourself key={rule.content_key} said={c.recorder_said} />}
          <p className="text-xs text-slate-300 mt-2">{w[2]}</p>
          <ul data-testid="companion-feedback" className="text-xs text-slate-200 space-y-1">
            {c.feedback.map((f, i) => <li key={i}>{f.on}: {f.text}</li>)}
          </ul>
          <p data-testid="companion-feedback-basis" className="text-[10px] text-slate-500">{c.feedback_basis}</p>
          <textarea aria-label={w[2]} value={draft} onChange={e => setDraft(e.target.value)} rows={3}
            data-testid="companion-feedback-draft"
            className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-white" />
          <button type="button" data-testid="companion-feedback-keep" disabled={!draft.trim()}
            onClick={() => void keep(rule ? rule.content_key : null)} className="text-xs text-aura font-bold">Keep</button>
          {refusal && <p role="alert" data-testid="companion-feedback-refusal" className="text-[10px] text-vital">{refusal}</p>}
        </>);
      }}
    </ChildrenToolScreen>
  );
};
