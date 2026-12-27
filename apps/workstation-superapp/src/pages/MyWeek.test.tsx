// W1802 (merged round M18; P5.8 clause 3) - My week, rendered against its routes' own answers (MyWeek.fixture.json,
// captured by S/w1744_capture.py on a fresh root with made-up accounts and a made-up week): held, the page shows the
// route's held sentence and nothing else; opened (in the capture's own process only), it writes an entry, reads it
// back and shares that one entry with one account.
// Capture (W1769; G150): MyWeek.fixture.json - captured again by g150_signin_capture.py; how it was first captured: W1744 (merged round M18;
// W1802): MyWeek.fixture.json captured from the app's own routes on a fresh root with made-up accounts and a made-up
// week, sign-in on by monkeypatch only, as a pytest file run after M18's guards: the held answer, then (opened in the
// capture's own process only) the empty list, nothing shared, an entry written and read back, shared with one account,
// and what that account sees. Its script (w1744_capture.py) is not kept in the tree: it names the build machine's
// scratch folder as where it writes the two fixtures, which no tracked file may name (test_w1769's screen of a kept
// script: a machine's path).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './MyWeek.fixture.json';
import { MyWeek } from './MyWeek';

const C: any = captured;
type Answer = { status: number; body: any };

function serve(table: Record<string, Answer[]>) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${(init && init.method) || 'GET'} ${url}`;
    asked.push(init && init.body ? `${key} ${init.body}` : key);
    const list = table[key];
    const a = list ? (list.length > 1 ? list.shift()! : list[0]) : { status: 404, body: { detail: `not served: ${key}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return asked;
}

describe('My week, rendered against its routes\' own answers (a made-up week)', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('held: only the held sentence is shown', async () => {
    serve({ 'GET /api/v1/wellbeing/entries': [C.held] });
    render(<MyWeek />);
    await waitFor(() => expect(screen.getByTestId('myweek-held').textContent).toBe(C.held.body.detail));
    expect(screen.queryByTestId('myweek-form')).toBeNull();
    expect(screen.queryByTestId('myweek-entry')).toBeNull();
  });

  it('opened: writes an entry, reads it back and shares that one', async () => {
    const id = C.written.body.entry.id;
    const asked = serve({
      'GET /api/v1/wellbeing/entries': [C.empty, C.mine, C.mine_shared],
      'GET /api/v1/wellbeing/shared-with-me': [C.shared_none],
      'POST /api/v1/wellbeing/entries': [C.written],
      [`POST /api/v1/wellbeing/entries/${id}/share`]: [C.shared],
    });
    render(<MyWeek />);
    await waitFor(() => expect(screen.getByTestId('myweek-form-says').textContent).toBe(C.empty.body.form_says));
    fireEvent.change(screen.getByTestId('myweek-week'), { target: { value: '2026-W48' } });
    fireEvent.change(screen.getByTestId('myweek-text'), { target: { value: 'A made-up week: two long days.' } });
    fireEvent.click(screen.getByTestId('myweek-save'));
    await waitFor(() => expect(screen.getByTestId('myweek-said').textContent).toBe(C.written.body.said));
    await waitFor(() => expect(screen.getAllByTestId('myweek-entry')).toHaveLength(1));
    fireEvent.change(screen.getByTestId('myweek-share-to'), { target: { value: 'm18-made-up-friend' } });
    fireEvent.click(screen.getByTestId('myweek-share'));
    await waitFor(() => expect(screen.getByTestId('myweek-said').textContent).toBe(C.shared.body.said));
    await waitFor(() => expect(screen.getByTestId('myweek-entry').textContent).toContain('shared with m18-made-up-friend'));
    expect(asked).toContain(`POST /api/v1/wellbeing/entries/${id}/share {"account_id":"m18-made-up-friend"}`);
  });

  it('G168 a week the server refuses to keep is said in its words, and no week is said to be kept', async () => {
    serve({ 'GET /api/v1/wellbeing/entries': [C.empty], 'GET /api/v1/wellbeing/shared-with-me': [C.shared_none],
      'POST /api/v1/wellbeing/entries': [{ status: 422, body: { detail: 'made-up: a week is at most 2000 characters' } }] });
    render(<MyWeek />);
    fireEvent.change(await screen.findByTestId('myweek-text'), { target: { value: 'A made-up week.' } });
    fireEvent.click(screen.getByTestId('myweek-save'));
    await waitFor(() => expect(screen.getByTestId('myweek-act-failed').textContent).toBe('Failed (HTTP 422): made-up: a week is at most 2000 characters'));
    expect(screen.queryByTestId('myweek-said')).toBeNull();
  });
});
