// G70 (FU-2894) - the translator's page, rendered against the translation routes' answers in their shape
// (agentic_core/religious_domain/translations.py coverage, work, propose, review). A translator proposes a string in
// their own words; a reviewer approves, or returns with a note; a held answer is said in the server's words; an account
// that is no named translator is told so. Made-up stand-ins only.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { TranslatorWork } from './TranslatorWork';

const T = '/api/v1/qep/translations';
const COV = (mine: { locale: string; as: string }[]) => ({
  locales: [{ locale: 'ur', name: 'Urdu (made-up row)', said: 'G70 stand-in: 3 of 10 strings shipped.', workflow: true, approved_here: 1 }],
  mine, source_strings: 10, made_by: 'G70 stand-in: made by people, never a model.', sacred_text: 'G70 stand-in: sacred text is never translated here.' });
const WORK = (as: string) => ({ locale: 'ur', as, made_by: 'G70 stand-in: made by people.',
  strings: [{ key: 'nav.home', english: 'Home', approved: null }],
  proposals: [{ id: 'tp-1', key: 'nav.home', text: 'made-up words', by: 'g70-translator', status: 'proposed' }] });

function serve(table: Record<string, { status: number; body: unknown }>) {
  const calls: { method: string; url: string; body?: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    calls.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const r = table[`${method} ${url}`] ?? { status: 404, body: { detail: `not served: ${method} ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body } as unknown as Response;
  }));
  return calls;
}

describe('TranslatorWork (G70, FU-2894)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it("says the hold in the server's words", async () => {
    serve({ [`GET ${T}`]: { status: 423, body: { detail: 'G70 stand-in: the translator workflow is held (H60).' } } });
    render(<TranslatorWork signedIn />);
    await waitFor(() => expect(screen.getByRole('alert').textContent).toBe('G70 stand-in: the translator workflow is held (H60).'));
  });

  it('a translator proposes a string in their own words', async () => {
    const calls = serve({ [`GET ${T}`]: { status: 200, body: COV([{ locale: 'ur', as: 'translator' }]) },
      [`GET ${T}/ur/work`]: { status: 200, body: WORK('translator') },
      [`POST ${T}/ur/proposals`]: { status: 200, body: { proposal: { id: 'tp-2' } } } });
    render(<TranslatorWork signedIn />);
    await waitFor(() => expect(screen.getByText('G70 stand-in: 3 of 10 strings shipped.', { exact: false })).toBeTruthy());
    await waitFor(() => expect(screen.getByLabelText('String')).toBeTruthy());
    fireEvent.change(screen.getByLabelText('String'), { target: { value: 'nav.home' } });
    fireEvent.change(screen.getByLabelText('Your translation'), { target: { value: 'my made-up words' } });
    fireEvent.click(screen.getByRole('button', { name: 'Propose' }));
    await waitFor(() => expect(calls.some(c => c.method === 'POST')).toBe(true));
    expect(calls.find(c => c.method === 'POST')).toEqual({ method: 'POST', url: `${T}/ur/proposals`, body: { key: 'nav.home', text: 'my made-up words' } });
    expect(screen.queryByRole('button', { name: 'Approve' })).toBeNull();
  });

  it('a reviewer returns a proposal with a note', async () => {
    const calls = serve({ [`GET ${T}`]: { status: 200, body: COV([{ locale: 'ur', as: 'reviewer' }]) },
      [`GET ${T}/ur/work`]: { status: 200, body: WORK('reviewer') },
      [`POST ${T}/ur/proposals/tp-1/review`]: { status: 200, body: { proposal: { id: 'tp-1', status: 'returned' } } } });
    render(<TranslatorWork signedIn />);
    await waitFor(() => expect(screen.getByTestId('translation-proposal').textContent).toContain('made-up words'));
    fireEvent.change(screen.getByLabelText('Note for tp-1'), { target: { value: 'a made-up note' } });
    fireEvent.click(screen.getByRole('button', { name: 'Return with the note' }));
    await waitFor(() => expect(calls.some(c => c.url.endsWith('/review'))).toBe(true));
    expect(calls.find(c => c.url.endsWith('/review'))?.body).toEqual({ decision: 'return', note: 'a made-up note' });
  });

  it('an account that is no named translator is told so', async () => {
    serve({ [`GET ${T}`]: { status: 200, body: COV([]) } });
    render(<TranslatorWork signedIn />);
    await waitFor(() => expect(screen.getByTestId('translator-none')).toBeTruthy());
  });
});
