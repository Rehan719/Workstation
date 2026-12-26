// G185 (FU-3514) - the accessibility page: what is hard and what was checked, no standard claimed; a report sent without an
// account and its dated receipt; a refusal said in the server's words with nothing typed lost; the reports for an
// administrator only.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('react-joyride', () => ({ default: (p: Record<string, unknown>) => <p>stub: tour {p.run ? 'running' : 'closed'}</p> }));

import { Accessibility } from './Accessibility';
import { FirstRunTour } from '../components/FirstRunTour';
import { CHECKED, KNOWN_HARD } from '../lib/accessibility.generated';

const REPORTS = '/api/v1/support/accessibility-reports';
const reply = (status: number, body: unknown) => ({ ok: status < 400, status, statusText: '', headers: new Headers(),
  json: async () => body, text: async () => JSON.stringify(body) }) as unknown as Response;
const calls: [string, RequestInit | undefined][] = [];
function serve(me: Response, post: Response, list: unknown = { reports: [] }) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push([url, init]);
    if (url === REPORTS) return init?.method === 'POST' ? post : reply(200, list);
    if (url.startsWith(`${REPORTS}/`)) return reply(200, {});
    return url.includes('/auth/me') ? me : reply(404, { detail: 'not here' });
  }));
}
const mount = async () => { await act(async () => { render(<MemoryRouter><Accessibility /></MemoryRouter>); }); };
const RECEIPT = { receipt: 'AR-0A1B2C3D4E5F', kept_at: '2026-12-26T10:00:00Z', said: 'Kept for the Owner.', reply_said: 'You gave no way to reply.' };

describe('the accessibility page (G185, FU-3514)', () => {
  beforeEach(() => { calls.length = 0; localStorage.clear(); });
  afterEach(() => { vi.unstubAllGlobals(); });

  it('says what is hard and what was checked, and claims no standard', async () => {
    serve(reply(401, { detail: 'Not authenticated' }), reply(201, RECEIPT));
    await mount();
    expect(screen.getAllByTestId('ax-known')).toHaveLength(KNOWN_HARD.length);
    expect(screen.getAllByTestId('ax-checked')).toHaveLength(CHECKED.length);
    const said = document.body.textContent!;
    expect(said).toContain('We do not say that this platform meets any standard');
    expect(said).not.toMatch(/WCAG|complian|conform|fully accessible|accessible to (all|everyone)/i);
    expect(screen.queryByTestId('ax-reports')).toBeNull();
    expect(calls.filter(([u, i]) => u === REPORTS && i?.method !== 'POST')).toHaveLength(0);
  });

  it('sends a report and shows its dated receipt', async () => {
    serve(reply(401, { detail: 'Not authenticated' }), reply(201, RECEIPT));
    await mount();
    expect(screen.getByTestId('ax-send')).toBeDisabled();
    fireEvent.click(screen.getByLabelText('I need something in another format'));
    fireEvent.change(screen.getByLabelText('What happened, or what do you need?'), { target: { value: 'Large print, please' } });
    await act(async () => { fireEvent.click(screen.getByTestId('ax-send')); });
    const sent = calls.find(([, i]) => i?.method === 'POST')![1]!;
    expect(JSON.parse(String(sent.body))).toEqual({ about: 'format', words: 'Large print, please', page: '', reply_to: '' });
    const r = await screen.findByTestId('ax-receipt');
    expect(r.textContent).toContain('AR-0A1B2C3D4E5F');
    expect(r.textContent).toContain('26 December 2026');
  });

  it('says a refusal in the server\'s words and loses nothing typed', async () => {
    serve(reply(401, { detail: 'Not authenticated' }), reply(429, { detail: 'Nothing was kept: try again in about 5 minutes.' }));
    await mount();
    const box = screen.getByLabelText('What happened, or what do you need?') as HTMLTextAreaElement;
    fireEvent.change(box, { target: { value: 'I cannot reach the menu' } });
    await act(async () => { fireEvent.click(screen.getByTestId('ax-send')); });
    await waitFor(() => expect(screen.getByTestId('ax-refused').textContent).toContain('Nothing was kept'));
    expect(box.value).toBe('I cannot reach the menu');
    expect(screen.queryByTestId('ax-receipt')).toBeNull();
  });

  it('says another way that needs no form, and who reads a report, how long, and how to have it removed (review 1)', async () => {
    serve(reply(401, { detail: 'Not authenticated' }), reply(429, { detail: 'Nothing was kept.' }));
    await mount();
    const made: Blob[] = [];
    vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: (b: Blob) => { made.push(b); return 'blob:made-up'; }, revokeObjectURL: () => undefined }));
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    const other = screen.getByTestId('ax-other-way');
    expect(other.textContent).toContain('give it to the person who gave you this address or your account');
    expect(other.textContent).not.toContain('Leave feedback');            // it needs a sign-in, and there is none
    expect(screen.getByTestId('ax-save')).toBeDisabled();
    fireEvent.change(screen.getByLabelText('What happened, or what do you need?'), { target: { value: 'I cannot reach the menu' } });
    fireEvent.change(screen.getByLabelText('How can we reply? (only if you want an answer)'), { target: { value: 'a made-up way' } });
    await act(async () => { fireEvent.click(screen.getByTestId('ax-send')); });
    await waitFor(() => expect(screen.getByTestId('ax-refused')).toBeInTheDocument());
    fireEvent.click(screen.getByTestId('ax-save'));
    expect(click).toHaveBeenCalledTimes(1);
    expect(made).toHaveLength(1);
    expect(made[0].size).toBeGreaterThan('I cannot reach the menu'.length);
    click.mockRestore();
    const kept = document.body.textContent!;
    for (const said of ['administrators can read it', 'No end date has been set', 'deleting your account does not remove it', 'the number on your receipt', "Leave out other people's names"])
      expect(kept).toContain(said);
  });

  it('tells a person signed in of the feedback box, and removes a report\'s words only for its number typed back (review 1)', async () => {
    localStorage.setItem('workstation_token', 'made-up');
    serve(reply(200, { mode: 'authenticated', username: 'admin', role: 'admin' }), reply(201, RECEIPT), { reports: [{ id: 'AR-1', about: 'barrier',
      words: 'made-up words', page: '/law', reply_to: '', left_at: '2026-12-26T10:00:00Z', state: 'answered' }] });
    await mount();
    await waitFor(() => expect(screen.getByTestId('ax-other-way').textContent).toContain('Leave feedback'));
    fireEvent.click(await screen.findByRole('button', { name: 'Remove the words of AR-1' }));
    const go = screen.getByRole('button', { name: /^Remove it/ });
    expect(go).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Type "AR-1" to remove it'), { target: { value: 'AR-1' } });
    await act(async () => { fireEvent.click(go); });
    const sent = calls.find(([u, i]) => u === `${REPORTS}/AR-1/answered` && i?.method === 'POST')!;
    expect(JSON.parse(String(sent[1]!.body))).toEqual({ remove_words: 'AR-1' });
  });

  it('shows the reports to an administrator, as text', async () => {
    localStorage.setItem('workstation_token', 'made-up');
    serve(reply(200, { username: 'admin', role: 'admin' }), reply(201, RECEIPT), { reports: [{ id: 'AR-1', about: 'barrier',
      words: '<b>the menu</b>', page: '/law', reply_to: '', left_at: '2026-12-26T10:00:00Z', state: 'waiting for the Owner' }] });
    await mount();
    expect(await screen.findByText('<b>the menu</b>')).toBeInTheDocument();
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'A person has answered AR-1' })); });
    expect(calls.some(([u, i]) => u === `${REPORTS}/AR-1/answered` && i?.method === 'POST')).toBe(true);
  });

  it('is never covered by the first-run tour, which opens by itself on another page', async () => {
    window.history.pushState({}, '', '/accessibility');
    const { unmount } = render(<FirstRunTour steps={[{ target: 'body', content: 'made up' }]} />);
    expect(await screen.findByText('stub: tour closed')).toBeInTheDocument();
    unmount();
    window.history.pushState({}, '', '/');
    render(<FirstRunTour steps={[{ target: 'body', content: 'made up' }]} />);
    expect(await screen.findByText('stub: tour running')).toBeInTheDocument();
  });
});
