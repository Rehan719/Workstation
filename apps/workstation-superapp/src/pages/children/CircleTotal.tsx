import React from 'react';
//  G81 - this section names its hold (a comment of its own line: test_w1815_ reads the page's code for the words it never says)
import { HoldMark } from '../../components/HoldMark';
import { ChildrenToolScreen, Screened, emptyWhenNotFound, useTool } from './ChildrenToolScreen';

// W1815 (merged round M36; P5.21 clause 4, tool 6) - A CIRCLE'S SHARED TOTAL, its screen held behind the gate and hold
// H03. Open, it draws the route's own sentences (the pack's templates with the circle's counts in them) and the
// circle's own earlier weeks: never one child's count, a rank, a name or a comparison of children, because the route
// keeps and answers none. No word of the tool is typed here: each is the route's.
interface Total extends Screened {
  circle: { id: string; made_on: string; size: number };
  this_week: number; earlier_weeks: { week_starting: string; portions: number }[];
}

export const CircleTotal: React.FC = () => {
  const [asked] = useTool<Total>('/api/v1/qep/children/circle/total');
  //  W2407 (the page audit's B9) - "You keep no children's circle yet" (404) is the empty state, said plainly
  const read = emptyWhenNotFound(asked);
  return (
    <ChildrenToolScreen read={read}>
      {(t) => (<>
        {(t.screen.sentences || []).map((s, i) => (
          <p key={i} data-testid="circle-total-sentence" className="text-sm text-ink">{s}</p>
        ))}
        <HoldMark id="H03" />
        <ul data-testid="circle-total-earlier-weeks" className="text-xs text-ink-muted">
          {t.earlier_weeks.map(w => <li key={w.week_starting}>{w.week_starting}: {w.portions}</li>)}
        </ul>
      </>)}
    </ChildrenToolScreen>
  );
};
