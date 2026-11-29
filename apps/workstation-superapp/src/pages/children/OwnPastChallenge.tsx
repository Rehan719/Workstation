import React from 'react';
import { useSearchParams } from 'react-router-dom';
import { ChildrenToolScreen, Screened, useTool } from './ChildrenToolScreen';

// W1813 (P5.21 clause 4) - the challenge against the child's own past, its screen held behind the gate. Open, it draws
// the route's own sentences (the pack's templates with this child's counts) and the child's own earlier weeks, and
// nothing of any other child. The numbered child (1 to 9) is the adult's choice, in the address (?child=).
interface Challenge extends Screened {
  child: number; this_week: number; earlier_weeks: { week_starting: string; portions: number }[];
}

export const OwnPastChallenge: React.FC = () => {
  const [q] = useSearchParams();
  const child = Number(q.get('child') || 1);
  const [read] = useTool<Challenge>(`/api/v1/qep/children/challenge/${child}`);
  return (
    <ChildrenToolScreen read={read}>
      {(c) => (<>
        {(c.screen.sentences || []).map((s, i) => (
          <p key={i} data-testid="challenge-sentence" className="text-sm text-white">{s}</p>
        ))}
        <ul data-testid="challenge-earlier-weeks" className="text-[11px] text-slate-400">
          {c.earlier_weeks.map(w => <li key={w.week_starting}>{w.week_starting}: {w.portions}</li>)}
        </ul>
      </>)}
    </ChildrenToolScreen>
  );
};
