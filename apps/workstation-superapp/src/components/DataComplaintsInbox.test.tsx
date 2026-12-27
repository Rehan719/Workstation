// G176 (FU-3489) - the administrators' side, rendered against its routes' answers.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { DataComplaintsInbox } from './DataComplaintsInbox';

const AT = '/api/v1/support/data-complaints';
const REFERENCE = 'DC-AAAAA-BBBBB-CCCCC';
const WORDS = '<script>alert(1)</script> you kept my address';
const ONE = { reference: REFERENCE, received_at: '2026-12-26T10:00:00Z', words: WORDS, contact: null, state: 'received', turn: 1,
  steps: [{ did: 'received', at: '2026-12-26T10:00:00Z', by: 'the person who complained' }], answers: [] };
const LIST = { complaints: [ONE], waiting: 1, finished: 0, more_not_shown: 0, offset: 0, kept: 1, kept_most: 1000,
  outcomes: { agreed: 'We agree with your complaint.' }, first: ['If anyone is in immediate danger, call 999 now.', 'Whose it is.'] };

function serve(list: { status: number; body: unknown } = { status: 200, body: LIST }, done: object = ONE, status = 200) {
  const calls: { url: string; body: any }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const post = (init?.method ?? 'GET') === 'POST';
    if (post) calls.push({ url, body: JSON.parse(String(init!.body)) });
    const r = post ? { status, body: done } : list;
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return calls;
}

describe('the administrators\' side of a data complaint', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('a child\'s: no act and no word to anyone but the lead, who is told whose it is; and people turned away are said (G194)', async () => {
    const away = 'made-up: this page turned people away 3 times';
    serve({ status: 200, body: { ...LIST, turned_away: [away], complaints: [{ ...ONE, words: null, from_a_child: true, for_the_lead: 'made-up: only the lead reads it' }] } });
    const first = render(<DataComplaintsInbox />);
    await waitFor(() => expect(screen.getByTestId('data-complaint-for-the-lead').textContent).toBe('made-up: only the lead reads it'));
    expect(screen.queryByRole('button', { name: 'Record the answer' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Remove what it said' })).toBeNull();
    expect(screen.getByTestId('data-complaints-turned-away').textContent).toBe(away);
    first.unmount();
    serve({ status: 200, body: { ...LIST, complaints: [{ ...ONE, from_a_child: true }] } });
    render(<DataComplaintsInbox />);
    await waitFor(() => expect(screen.getByTestId('data-complaint-from-a-child').textContent).toContain('A child wrote this'));
    expect(screen.getByRole('button', { name: 'Record the answer' })).toBeTruthy();
  });

  it('draws a stranger\'s words as text', async () => {
    serve();
    render(<DataComplaintsInbox />);
    await waitFor(() => expect(screen.getByTestId('data-complaint-item-words').textContent).toBe(WORDS));
    expect(document.querySelector('script')).toBeNull();
    const first = screen.getByTestId('data-complaints-first');
    expect(first.textContent).toContain('call 999 now');
    expect(first.compareDocumentPosition(screen.getByTestId('data-complaint-item')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('answers only with an outcome and words, at the turn it was read at', async () => {
    const calls = serve();
    render(<DataComplaintsInbox />);
    const go = await screen.findByRole('button', { name: 'Record the answer' }) as HTMLButtonElement;
    expect(go.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('Outcome'), { target: { value: 'agreed' } });
    fireEvent.change(screen.getByLabelText(/^Answer/), { target: { value: 'We removed it.' } });
    fireEvent.click(go);
    await waitFor(() => expect(calls).toEqual([{ url: `${AT}/${REFERENCE}/answer`, body: { turn: 1, outcome: 'agreed', answer: 'We removed it.' } }]));
    await waitFor(() => expect(document.activeElement?.textContent).toBe(`${REFERENCE}: answered. The person reads it with their reference and key.`));
  });

  it('removes only once the reference is typed back', async () => {
    const calls = serve();
    render(<DataComplaintsInbox />);
    fireEvent.click(await screen.findByRole('button', { name: 'Remove what it said' }));
    const remove = screen.getByRole('button', { name: 'Remove it' }) as HTMLButtonElement;
    expect(remove.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText(`Type ${REFERENCE} to remove it`), { target: { value: REFERENCE } });
    fireEvent.change(screen.getByLabelText(/^Why it is removed/), { target: { value: 'made-up: they asked' } });   // G194 (FU-3593)
    fireEvent.click(remove);
    await waitFor(() => expect(calls).toEqual([{ url: `${AT}/${REFERENCE}/remove`, body: { confirm_reference: REFERENCE, why: 'made-up: they asked' } }]));
  });

  it('says on the complaint itself that a step was refused, and keeps the answer that was typed', async () => {
    serve(undefined, { detail: 'someone else acted on it first: read it again' }, 409);
    render(<DataComplaintsInbox />);
    fireEvent.change(await screen.findByLabelText('Outcome'), { target: { value: 'agreed' } });
    fireEvent.change(screen.getByLabelText(/^Answer/), { target: { value: 'We removed it.' } });
    fireEvent.click(screen.getByRole('button', { name: 'Record the answer' }));
    await waitFor(() => expect(screen.getByTestId('data-complaint-item-error').textContent).toContain('someone else acted on it first'));
    expect(screen.getByDisplayValue('We removed it.')).toBeTruthy();
  });

  it('says when a restored backup would bring the words back', async () => {
    serve(undefined, { ...ONE, journal: 'NOT journalled (OSError): a restore would bring these records back' });
    render(<DataComplaintsInbox />);
    fireEvent.click(await screen.findByRole('button', { name: 'Remove what it said' }));
    fireEvent.change(screen.getByLabelText(`Type ${REFERENCE} to remove it`), { target: { value: REFERENCE } });
    fireEvent.click(screen.getByRole('button', { name: 'Remove it' }));
    await screen.findByText(/Backups: NOT journalled/);
  });

  it('says a failed read, and never that there are none', async () => {
    serve({ status: 503, body: { detail: 'the store could not be read' } });
    render(<DataComplaintsInbox />);
    await waitFor(() => expect(screen.getByTestId('data-complaints-failed').textContent).toBe('The complaints could not be read: Failed (HTTP 503): the store could not be read'));
    expect(screen.queryByText('None here.')).toBeNull();
  });
});
