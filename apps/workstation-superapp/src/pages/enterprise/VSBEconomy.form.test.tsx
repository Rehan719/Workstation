// W1757 (merged round M19; FU-1868) — where the Economy page offers a legal / economic form, it draws the server's one
// sentence that no company is formed (GET /api/v1/economy/entity-types' no_company_formed, recaptured into
// VSBEconomy.fixture.json by S/w1736_capture.py), and the two template descriptions say what each template models.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './VSBEconomy.fixture.json';
import { VSBEconomy } from './VSBEconomy';

type Answer = { status: number; body: unknown };
const answers = captured.answers as Record<string, Answer>;
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const types = answers['/api/v1/economy/entity-types'].body as any;

function serve() {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const a = answers[url];
    if (!a) return { ok: false, status: 404, statusText: 'Not Found', json: async () => ({ detail: `not served here: ${url}` }) };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body };
  }));
}

describe('VSBEconomy says, beside the forms, that choosing one forms no company (W1757)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('draws the server\'s sentence and the descriptions as served', async () => {
    serve();
    render(<MemoryRouter><VSBEconomy /></MemoryRouter>);
    expect(types.no_company_formed).toContain('forms no company');
    await waitFor(() => expect(screen.getByTestId('economy-no-company-formed').textContent).toBe(types.no_company_formed));
    await waitFor(() => expect(screen.getByTestId(`form-card-${'ltd'}`).textContent).toContain(
      "A template modelled on a private limited company's profit split"));
    expect(screen.getByTestId(`form-card-${'charity'}`).textContent).toContain(
      "A template modelled on a charity's allocation: maximal charitable allocation");
    expect(document.body.textContent).not.toContain('Default commercial company');
  });
});
