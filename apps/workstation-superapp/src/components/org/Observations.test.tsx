// W2215 (merged round G17; P9.13) - the AI CEO's observations: counts only, a proposal for a person to decide, and
// nothing drawn for a reader the server answers as for nothing.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Observations } from './Observations';

describe('the AI CEO observations (W2215)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W2215 shows counts and files a proposal for a person to decide', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => ({ ok: true, status: 200, statusText: '',
      json: async () => (init?.method === 'POST' ? { commission_id: 'cm-aaaaaaaaaaaa' } : { by: 'the AI CEO (observations, counts only)',
        observations: [{ kind: 'assignments_overdue', count: 1, said: '1 open assignment(s) are past their due date', may_propose: true },
          { kind: 'seats_ending_soon', count: 'not measured', said: 'not measured: no seat carries an end date', may_propose: false }],
        never: ['hires anyone', 'changes pay'] }) }) as unknown as Response));
    render(<Observations vsbId="vsb-a" />);
    expect(await screen.findByText(/1 open assignment\(s\) are past their due date/)).toBeTruthy();
    expect(screen.getAllByRole('button', { name: 'Propose work' }).length).toBe(1);
    fireEvent.click(screen.getByRole('button', { name: 'Propose work' }));
    await waitFor(() => expect(screen.getByRole('status').textContent).toContain('for a person to decide'));
  });

  it('W2215 draws nothing for a reader answered as for nothing', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, statusText: '', json: async () => ({ detail: 'Nothing of that id is open to you for this, so nothing was read or changed.' }) }) as unknown as Response));
    const { container } = render(<Observations vsbId="vsb-b" />);
    await new Promise(r => setTimeout(r, 20));
    expect(container.textContent).toBe('');
  });

  it('FU-2945 shows the latest scheduled reading, dated, beside the counts read now', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: '', json: async () => ({ by: 'the AI CEO (observations, counts only)',
      observations: [{ kind: 'vacant_seats', count: 2, said: '2 seat(s) are vacant', may_propose: false }], never: ['hires anyone'],
      scheduled: { kept: true, at: '2026-12-21T03:00:00Z', counts: { vacant_seats: 1 },
        said: 'The latest scheduled reading, taken 2026-12-21T03:00:00Z (UTC); the counts above are read now.' } }) }) as unknown as Response));
    render(<Observations vsbId="vsb-a" />);
    const box = await screen.findByTestId('observations-scheduled');
    expect(box.textContent).toContain('2026-12-21T03:00:00Z');
    expect(box.textContent).toContain('vacant seats: 1');
    expect(screen.getByText(/2 seat\(s\) are vacant/)).toBeTruthy();
  });
});
