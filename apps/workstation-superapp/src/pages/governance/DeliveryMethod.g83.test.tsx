// G83 (FU-3028; P5.14, the 2026-11-21 critic's A16) - the method page's NOT ASSESSABLE state: when how current the
// method is cannot be read, the page says so in its own sentence and the server's basis, and draws no figure.
// Capture (W1769): DeliveryMethod.g83.fixture.json - its capture script is not kept; how it was captured:
// integration_tests/test_g83_records.py::test_g83_p514_a16_ (G83, FU-3028, A16) captures the currency block of GET
// /api/v1/method/learning with the history unreadable, and compares the fixture with it on every run (G83_CAPTURE=1
// writes it again).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './DeliveryMethod.fixture.json';
import g83 from './DeliveryMethod.g83.fixture.json';
import { DeliveryMethod } from './DeliveryMethod';

function serve(learning: unknown) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const body = url === '/api/v1/method' ? captured.method
      : url === '/api/v1/method/defect-classes' ? captured.classes
      : url === '/api/v1/method/forecast' ? captured.forecast
      : url === '/api/v1/method/learning' ? learning : null;
    return { ok: body !== null, status: body !== null ? 200 : 404, statusText: '',
      json: async () => body ?? { detail: `not served in this test: ${url}` } };
  }));
}

describe('the method page when its currency cannot be read (A16)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('says it could not be read, with the basis, and draws no round figure', async () => {
    serve({ ...captured.learning_none, currency: g83.currency_not_assessable });
    render(<DeliveryMethod />);
    fireEvent.click(await screen.findByRole('button', { name: 'Which rules have been broken' }));
    await waitFor(() => expect(screen.getByTestId('learning-currency').textContent).toContain(
      'How current the method is could not be read here.'));
    const said = screen.getByTestId('learning-currency').textContent ?? '';
    expect(g83.currency_not_assessable.state).toBe('NOT_ASSESSABLE');
    expect(said).toContain(g83.currency_not_assessable.basis);
    expect(said).not.toMatch(/The latest round a lesson cites|round ids later|W\d{3,4}/);
  });
});
