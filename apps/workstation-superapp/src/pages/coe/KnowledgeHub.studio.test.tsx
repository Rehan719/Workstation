// W1256 - the Centers of Excellence page's button says what it does.
//
// On the live site "Generate Insight" only opened the Synthesis Studio. Nothing on the server generates an insight on
// request: GET /api/v1/intelligence/insights works each one out from the projects every time it is read, and the
// button only navigated to /synthesis. So the button is named for what it does, "Open the Synthesis Studio", and the
// page says that the insights are worked out from the projects. This mounts the real page against the route's
// healthy answer (as KnowledgeHub.test.tsx serves it) and follows the button.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { KnowledgeHub } from './KnowledgeHub';

const ANSWER = {
  insights: [{ id: 'i-1', type: 'Portfolio', title: '2 project(s) across 1 realm(s) - 2 idle', detail: 'W1256 made up: a detail.',
    score: 0.6, score_basis: 'salience weight: 0.5 rising 0.05 per project of any status (capped at 1.0)' }],
  computed_at: 1, total_projects: 2, error: null,
};

function Where() {
  return <p>at: {useLocation().pathname}</p>;
}

function mount() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={['/coe']}>
        <KnowledgeHub />
        <Where />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('KnowledgeHub, a button named for what it does', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('offers to open the Synthesis Studio, says the insights are worked out from the projects, and opens the studio', async () => {
    vi.spyOn(axios, 'get').mockResolvedValue({ data: ANSWER } as never);
    mount();
    await waitFor(() => expect(screen.getByTestId('insights-provenance').textContent).toBe('Derived from 2 projects'));
    expect(screen.queryByText(/Generate Insight/i)).toBeNull();
    expect(screen.getByTestId('coe-insights-how').textContent).toBe(
      'The insights below are worked out from your projects each time this page opens, so there is nothing to generate '
      + 'here. To make a report or another output from your own files, open the Synthesis Studio.');
    fireEvent.click(screen.getByRole('button', { name: /Open the Synthesis Studio/ }));
    await waitFor(() => expect(screen.getByText(/^at: /).textContent).toBe('at: /synthesis'));
  });
});
