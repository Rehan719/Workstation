// W1771 (merged round M39; FU-399 part 114, P2.40; FU-970's leg) - the Centres of Excellence page lists no centre that
// does not exist, rendered. Ledger v17 R5.16: with no insight the page listed four hard-coded "standing centres". Until
// now only a source scan held it (test_t1_r516); here a person's view of it is read.
//
// The page is mounted against the insights route's own answer on a store with no project (KnowledgeHub.fixture.json,
// captured by w1761_capture.py). Rendering found that the route never answers an empty list: with no project it answers
// one onboarding insight, so what a person sees is that card, named an insight, under the sentence that no centre
// exists; the page's own "Nothing is listed: no centre exists" paragraph is drawn only for an answer holding no insight
// (the same answer with its list emptied, the second case). Nothing hard-coded is listed in either.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './KnowledgeHub.fixture.json';
import { KnowledgeHub } from './KnowledgeHub';

function mount() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <KnowledgeHub />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const HARD_CODED = ['AI Ethics', 'Data Science', 'Security', 'Global Affairs'];

describe('KnowledgeHub, no centre that does not exist (rendered from the insights route\'s answer)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('with no project, shows the route\'s one insight as an insight, under the sentence that no centre exists', async () => {
    const ins = captured.insights;
    expect(ins.total_projects).toBe(0);      // the state this answer is in
    vi.spyOn(axios, 'get').mockResolvedValue({ data: ins } as never);
    mount();
    const first = ins.insights[0];
    await waitFor(() => expect(screen.getAllByText(first.detail).length).toBeGreaterThan(0));
    expect(screen.getByTestId('coe-what-this-is').textContent).toContain(
      'No standing centre of excellence exists on this platform yet.');
    //  the card is named for the insight, never as a centre
    const name = first.title.length <= 30 ? first.title : `${first.type} insight`;
    expect(screen.getByText(name)).toBeTruthy();
    expect(screen.queryByText(/ CoE$/)).toBeNull();
    for (const c of HARD_CODED) expect(screen.queryByText(c)).toBeNull();
    expect(screen.getAllByTestId('coe-score')).toHaveLength(ins.insights.length);
  });

  it('an answer holding no insight: the page says no centre exists, and lists nothing', async () => {
    vi.spyOn(axios, 'get').mockResolvedValue({ data: { ...captured.insights, insights: [] } } as never);
    mount();
    await waitFor(() => expect(screen.getByTestId('coe-none').textContent).toContain('no centre exists'));
    expect(screen.getByTestId('coe-none').textContent).toContain('Nothing is listed');
    for (const c of HARD_CODED) expect(screen.queryByText(c)).toBeNull();
    expect(screen.queryAllByTestId('coe-score')).toHaveLength(0);
  });
});
