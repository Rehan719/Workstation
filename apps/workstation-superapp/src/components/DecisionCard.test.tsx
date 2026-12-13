// W1798 (merged round G14; P5.14 clause 6) - the decision card, rendered: a person's decision in AskPerson's shape,
// said to be a decision, with nothing recommended and why, each option with what it does and what undoing it costs,
// and Not now, which records nothing. The choice reaches the page's own act; the card decides nothing itself.
import { fireEvent, render, screen } from '@testing-library/react';
import React from 'react';
import { describe, expect, it, vi } from 'vitest';

import { KIND_SAID, NONE_RECOMMENDED_SAID } from './AskPerson';
import { DECIDED_BY_A_PERSON, DecisionCard } from './DecisionCard';

const OPTIONS = [
  { id: 'approve', label: 'Approve', differs: 'the gate stops holding, recorded as decided by you', undo: 'the decision stays recorded' },
  { id: 'reject', label: 'Reject', differs: 'the gate keeps holding, recorded as decided by you', undo: 'the decision stays recorded' },
];

describe('DecisionCard, rendered', () => {
  it('says it is a decision, recommends nothing and says why, and says what each option does and costs to undo', () => {
    render(<DecisionCard question="Decide the W1798 gate?" options={OPTIONS} onChoose={() => {}} onNotNow={() => {}} />);
    expect(screen.getByTestId('ask-kind').textContent).toBe(KIND_SAID.decision);
    expect(screen.getByTestId('ask-none-recommended').textContent).toBe(`${NONE_RECOMMENDED_SAID}: ${DECIDED_BY_A_PERSON}`);
    expect(screen.queryAllByText('Recommended')).toHaveLength(0);
    for (const o of OPTIONS) {
      expect(screen.getByTestId(`ask-option-${o.id}`).textContent).toContain(`What it does: ${o.differs}`);
      expect(screen.getByTestId(`ask-option-${o.id}`).textContent).toContain(`To undo it: ${o.undo}`);
    }
    expect(screen.getByTestId('ask-option-later').textContent).toContain('nothing is recorded, and the decision stays open');
  });

  it('a choice reaches the page, and only the one chosen', () => {
    const chose = vi.fn();
    const later = vi.fn();
    render(<DecisionCard question="Decide?" options={OPTIONS} onChoose={chose} onNotNow={later} />);
    fireEvent.click(screen.getByTestId('ask-choose-reject'));
    expect(chose).toHaveBeenCalledTimes(1);
    expect(chose).toHaveBeenCalledWith('reject');
    expect(later).not.toHaveBeenCalled();
  });

  it('Not now records nothing: the page is told, and no option is chosen', () => {
    const chose = vi.fn();
    const later = vi.fn();
    render(<DecisionCard question="Decide?" options={OPTIONS} why="w1798 a made-up reason" onChoose={chose} onNotNow={later} />);
    expect(screen.getByTestId('ask-none-recommended').textContent).toBe(`${NONE_RECOMMENDED_SAID}: w1798 a made-up reason`);
    fireEvent.click(screen.getByTestId('ask-choose-later'));
    expect(later).toHaveBeenCalledTimes(1);
    expect(chose).not.toHaveBeenCalled();
  });
});
