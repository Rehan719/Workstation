// W1798 (merged round G14; P5.14 clause 6) - THE DECISION CARD: a decision that is a person's own, put in the one
// shape (AskPerson). "Every question the platform puts to a person states what differs between the options, what it
// costs to undo, which is recommended, and whether it is a confirmation or a decision." On a vote, a review gate, a
// scholar's approval or the children's pack the platform recommends nothing, and the card says so and why: no AI
// approves, decides or ratifies. The card only carries the person's choice to the route, which records it as theirs
// (who decided and when); "Not now" records nothing and leaves the decision open.
import React from 'react';
import { AskPerson, type AskOption } from './AskPerson';

export const NOT_NOW = 'later';

export const DECIDED_BY_A_PERSON =
  'this decision is yours, and the platform does not make it or lean on it; what each option does is said below';

export interface DecisionCardProps {
  question: string;
  // the choices that record a decision; each says what it does and what undoing it costs
  options: Omit<AskOption, 'recommended'>[];
  // why nothing is recommended, when the page has more to say than the standing sentence
  why?: string;
  onChoose: (optionId: string) => void;
  onNotNow: () => void;
}

export const DecisionCard: React.FC<DecisionCardProps> = ({ question, options, why, onChoose, onNotNow }) => (
  <div data-testid="decision-card">
    <AskPerson question={question} kind="decision" noneRecommended={why ?? DECIDED_BY_A_PERSON}
      options={[...options, { id: NOT_NOW, label: 'Not now', differs: 'nothing is recorded, and the decision stays open',
                              undo: 'there is nothing to undo' }]}
      onChoose={id => (id === NOT_NOW ? onNotNow() : onChoose(id))} />
  </div>
);
