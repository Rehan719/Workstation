// W1976 (found-row round F06, part 4) - the regulated-advice box, rendered on its own against the box the law research
// route answered (pages/domains/LawHub.fixture.json's research_boundary, captured by the Law page's kept capture script
// named in scripts/round_tools/captures/INDEX.json). The Law page draws this box inside its answer; here it is drawn
// whole from the captured boundary, nothing edited, and each quoted sentence is read with the page the route named for it.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { describe, expect, it } from 'vitest';

import captured from '../pages/domains/LawHub.fixture.json';
import RegulatedBoundary, { Boundary } from './RegulatedBoundary';

const b = captured.research_boundary.boundary as unknown as Boundary;

describe('RegulatedBoundary, the box the law research route answered', () => {
  it('each quoted sentence of a regulated subject says the page it is from, once the box has settled', async () => {
    render(<RegulatedBoundary b={b} />);
    await waitFor(() => expect(screen.getByTestId('boundary-subject').textContent).toBe(
      `${b.subject}: regulated advice, not answered here`));
    await waitFor(() => expect(screen.getAllByTestId('boundary-words').map(e => e.textContent)).toEqual(b.words));
    //  each quote's own item carries the page the route named for it, by the source's name
    const said = screen.getAllByTestId('boundary-words').map(w => w.parentElement?.querySelector('[data-testid="boundary-words-from"]')?.textContent ?? null);
    expect(said).toEqual(b.words.map((_, i) => {
      const s = b.sources.find(x => x.id === b.words_from?.[i]);
      return s ? ` (${s.name ?? s.id})` : null;
    }));
    await waitFor(() => expect(screen.getAllByTestId('boundary-words-from')).toHaveLength(b.words.length));
    expect(screen.getAllByTestId('boundary-words-from')[0].textContent).toMatch(/^ \(.+\)$/);
  });
});
