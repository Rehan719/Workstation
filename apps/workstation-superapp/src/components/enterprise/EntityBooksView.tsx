// G30 (M42: W1805, W1806; P5.9 clauses 4 to 6, the Owner's ruling of 2026-10-12) - AN ENTITY'S BOOKS, ON ITS PAGE: the
// figures with their labels (BooksFiguresPanel, read only), what is owed and when (ObligationsPanel) and what has been
// asked for (FundingPanel). Each panel reads its own route and draws the server's sentences; a panel that could not
// read says so and the others still draw. Nothing here computes tax, files, sends, applies for or pays anything.
import React from 'react';
import { BooksFiguresPanel } from './BooksFiguresPanel';
import { FundingPanel } from './FundingPanel';
import { ObligationsPanel } from './ObligationsPanel';

export const EntityBooksView: React.FC<{ vsbId: string }> = ({ vsbId }) => (
  <div data-testid="entity-books" className="space-y-6">
    <h3 className="text-sm font-semibold text-ink">Books</h3>
    <BooksFiguresPanel vsbId={vsbId} />
    <ObligationsPanel vsbId={vsbId} />
    <FundingPanel vsbId={vsbId} />
  </div>
);

export default EntityBooksView;
