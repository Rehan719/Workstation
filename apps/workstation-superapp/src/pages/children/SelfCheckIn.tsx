import React, { useState } from 'react';
import { ChildrenToolScreen, Screened, useTool } from './ChildrenToolScreen';

// W1813 (P5.21 clause 4) - the check-in the child answers, its screen held behind the gate. Open, it draws the route's
// own questions, each with its answers to choose from and the route's own Skip, and shows what was chosen back on the
// screen. Nothing chosen is sent: no route takes an answer, and closing the screen leaves nothing.
interface CheckIn extends Screened {
  questions: { id: string; question: string; answers: string[] }[];
}

export const SelfCheckIn: React.FC = () => {
  const [read] = useTool<CheckIn>('/api/v1/qep/children/check-in/questions');
  const [chosen, setChosen] = useState<Record<string, string | null>>({});
  return (
    <ChildrenToolScreen read={read}>
      {(c) => {
        const w = c.screen.wording;
        return (<>
          <p className="text-sm text-white">{w[0]}</p>
          <p className="text-xs text-slate-400">{w[1]}</p>
          {c.questions.map(q => (
            <div key={q.id} data-testid="checkin-question" className="space-y-1">
              <p className="text-sm text-white">{q.question}</p>
              <div className="flex flex-wrap gap-2">
                {q.answers.map(a => (
                  <button key={a} type="button" onClick={() => setChosen(m => ({ ...m, [q.id]: a }))}
                    className="text-xs px-2 py-1 rounded bg-slate-900 text-slate-200">{a}</button>
                ))}
                <button type="button" onClick={() => setChosen(m => ({ ...m, [q.id]: null }))}
                  className="text-xs px-2 py-1 rounded text-slate-500">{w[2]}</button>
              </div>
              {typeof chosen[q.id] === 'string' && <p data-testid="checkin-chosen" className="text-xs text-aura">{chosen[q.id]}</p>}
            </div>
          ))}
        </>);
      }}
    </ChildrenToolScreen>
  );
};
