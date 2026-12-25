import React, { useState } from 'react';
import { HoldMark } from '../../components/HoldMark';   // G81 - this section names its hold
import { useSearchParams } from 'react-router-dom';
import { HearYourself } from '../../components/HearYourself';
import { apiJson, errorMessage } from '../../lib/api';
import { AskPerson } from '../../components/AskPerson';   // G58 (FU-2703)
import { FEEDBACK_WORDS } from '../../lib/deleteWords';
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
  const [asking, setAsking] = useState(false);   // G58 (FU-2703) - removing the feedback is asked by its words
  const removeAll = async () => {
    setRefusal('');
    try {
      await apiJson(`${url}/feedback?confirm=${encodeURIComponent(FEEDBACK_WORDS)}`, { method: 'DELETE' });
      await load();
    } catch (e) {
      setRefusal(errorMessage(e));
    }
  };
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
          <p className="text-sm text-ink">
            <HoldMark id="H02" />{w[0]}</p>
          {c.rules.length === 0 && <p data-testid="companion-no-rule" className="text-xs text-ink-muted">{c.not_shown_basis}</p>}
          <ul className="space-y-2">
            {c.rules.map((r, i) => (
              <li key={r.content_key} data-testid="companion-rule" className="p-2 rounded-lg border border-subtle">
                <button type="button" onClick={() => setChosen(i)} aria-pressed={i === chosen}
                  data-testid="companion-rule-name" className="text-sm font-bold text-ink">{r.name}</button>
                <p className="text-xs text-ink-muted">{w[3]}</p>
                <p data-testid="companion-rule-text" className="text-xs text-ink-secondary whitespace-pre-wrap">{r.text}</p>
                <p data-testid="companion-rule-transmission" className="text-xs text-ink-muted">{r.transmission}</p>
                <p data-testid="companion-rule-example" className="text-xs text-warn">
                  {r.example.available ? `${r.example.address} (${r.example.register_row})` : r.example.said}
                </p>
              </li>
            ))}
          </ul>
          {rule && <HearYourself key={rule.content_key} said={c.recorder_said} />}
          <p className="text-xs text-ink-secondary mt-2">{w[2]}</p>
          <ul data-testid="companion-feedback" className="text-xs text-ink-secondary space-y-1">
            {c.feedback.map((f, i) => <li key={i}>{f.on}: {f.text}</li>)}
          </ul>
          <p data-testid="companion-feedback-basis" className="text-xs text-ink-muted">{c.feedback_basis}</p>
          {c.feedback.length > 0 && !asking && (
            <button type="button" data-testid="companion-feedback-remove" onClick={() => setAsking(true)}
              className="text-xs text-ink-secondary underline">Remove the feedback for this child</button>
          )}
          {asking && (
            <AskPerson question="Remove your feedback for this child?" kind="confirmation"
              options={[
                { id: 'delete', label: 'Remove it', differs: 'every piece of your written feedback for this child is removed',
                  undo: 'it cannot be undone: nothing of it is kept' },
                { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
              ]}
              typeBack={{ optionId: 'delete', text: FEEDBACK_WORDS, label: `Type "${FEEDBACK_WORDS}" to remove it` }}
              onChoose={id => { setAsking(false); if (id === 'delete') void removeAll(); }} />
          )}
          <textarea aria-label={w[2]} value={draft} onChange={e => setDraft(e.target.value)} rows={3}
            data-testid="companion-feedback-draft"
            className="w-full bg-overlay border border-subtle rounded-lg px-3 py-2 text-xs text-ink" />
          <button type="button" data-testid="companion-feedback-keep" disabled={!draft.trim()}
            onClick={() => void keep(rule ? rule.content_key : null)} className="text-xs text-accent font-bold">Keep</button>
          {refusal && <p role="alert" data-testid="companion-feedback-refusal" className="text-xs text-danger">{refusal}</p>}
        </>);
      }}
    </ChildrenToolScreen>
  );
};
