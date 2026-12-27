import React from 'react';

import { ApiError, errorMessage } from '../../lib/api';

// G184 - what stands beside the credit while the Qur'an's text comes from the Owner's pinned file: where a chapter's name is
// from (the file holds none) and the publisher's page. The credit itself says that a scholar has yet to confirm the edition;
// `credit` draws it on a page that did not. Every word and the address are the server's; an answer from any other source
// carries no edition_note, and nothing is drawn.
export interface PinnedText { edition_note?: string; names_basis?: string; source_link?: string | null; credit?: string }

export const PinnedTextNote: React.FC<{ answer: PinnedText | null | undefined; credit?: boolean; link?: boolean }> = ({ answer, credit, link = true }) => {
  if (!answer?.edition_note) return null;
  return (
    <span data-testid="pinned-text-note" className="block text-xs text-ink-muted mb-2">
      {credit && answer.credit ? <span className="block whitespace-pre-line">{answer.credit}</span> : null}
      {answer.names_basis ? <span className="block">{answer.names_basis}</span> : null}
      {link && answer.source_link ? <a href={answer.source_link} target="_blank" rel="noopener noreferrer" className="underline">{answer.source_link}</a> : null}
    </span>
  );
};

// G184 - a 423 is the text here and not shown to this reader: the server's plain sentence stands alone, with no "failed" and no
// other reason before it. Any other failure is said as before.
export const isHeld = (e: unknown): e is ApiError => e instanceof ApiError && e.status === 423;
// G184 review 2 - under that sentence, where a learner keeps something: what is still theirs and still works without the text
export const HELD_STILL = 'What you saved here (your plan, your cards and your record) is kept and still works. Read from your own printed copy, and go on with your plan and reviews here.';
export const HeldStill: React.FC = () => <p data-testid="held-still" className="text-xs text-ink-secondary mb-2">{HELD_STILL}</p>;
export const saidOf = (e: unknown): string => (isHeld(e) ? e.detail : errorMessage(e));
