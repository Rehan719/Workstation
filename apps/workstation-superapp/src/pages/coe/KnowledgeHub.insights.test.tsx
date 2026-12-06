// W1976g (F06, part 7) - the Centers of Excellence page's button says what it does: it opens the Synthesis Studio, and
// the page says the insights are worked out from the projects each time it opens, so nothing is generated here
// (W1505, finding 10). Rendered against the insights route's own answer on a fresh store with two made-up projects
// (KnowledgeHub.insights.fixture.json, captured by w1976g_insights_capture.py), and the button followed.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './KnowledgeHub.insights.fixture.json';
import { KnowledgeHub } from './KnowledgeHub';

function Where() {
  return <p>at: {useLocation().pathname}</p>;
}

describe('KnowledgeHub: the insights are worked out from the projects, and the button opens the studio (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); });

  it('says the insights come from the projects, offers no "Generate Insight", and its button opens the Synthesis Studio', async () => {
    vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
      if (url !== '/api/v1/intelligence/insights') throw new Error(`not served in this test: ${url}`);
      return { status: captured.insights.status, data: captured.insights.body } as never;
    });
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={['/coe']}><KnowledgeHub /><Where /></MemoryRouter></QueryClientProvider>);
    const b = captured.insights.body;
    await waitFor(() => expect(screen.getByTestId('insights-provenance').textContent).toBe(`Derived from ${b.total_projects} projects`));
    for (const i of b.insights) expect(screen.getAllByText(i.title).length).toBeGreaterThan(0);
    expect(screen.getByTestId('coe-insights-how').textContent).toBe(
      'The insights below are worked out from your projects each time this page opens, so there is nothing to generate '
      + 'here. To make a report or another output from your own files, open the Synthesis Studio.');
    expect(screen.queryByText(/Generate Insight/i)).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: /Open the Synthesis Studio/ }));
    await waitFor(() => expect(screen.getByText(/^at: /).textContent).toBe('at: /synthesis'));
  });
});
