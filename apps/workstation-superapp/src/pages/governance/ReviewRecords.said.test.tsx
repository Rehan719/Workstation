// W1976f (F06, part 6) - a review recorded on the governance page's form says what the tool now says, in the server's
// words (W922), rendered against what the review routes answered on a fresh store (ReviewRecords.said.fixture.json,
// captured by w1976f_review_capture.py: no record on opening; one made-up rule check recorded for a tool as the form
// sends it; the records read again). The form is filled as the capture asked and the page's own button sends it.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ReviewRecords.said.fixture.json';
import { ReviewRecords } from './ReviewRecords';

type Answer = { status: number; body: any; request?: Record<string, string> };
const c = captured as unknown as Record<string, Answer>;

function serve() {
  const sent: unknown[] = [];
  let recorded = false;
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = String(init?.method ?? 'GET').toUpperCase();
    let a: Answer | undefined;
    if (method === 'POST' && url === '/api/v1/review/record') { sent.push(JSON.parse(String(init?.body))); recorded = true; a = c.recorded; }
    else if (method === 'GET' && url === '/api/v1/review/records') a = recorded ? c.records_after : c.records;
    a = a ?? { status: 404, body: { detail: `not served here: ${method} ${url}` } };
    return new Response(JSON.stringify(a.body), { status: a.status, headers: { 'Content-Type': 'application/json' } });
  }));
  return sent;
}

describe('ReviewRecords: a recorded review says what the tool now says (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('a rule check recorded on the form says the tool\'s tier and its basis in the server\'s words', async () => {
    const sent = serve();
    render(<ReviewRecords />);
    await screen.findByTestId('review-records-none');
    const ask = c.recorded.request!;
    fireEvent.change(screen.getByLabelText('Tier'), { target: { value: ask.tier } });
    fireEvent.change(screen.getByLabelText('Tool'), { target: { value: ask.tool } });
    fireEvent.change(screen.getByLabelText('Date'), { target: { value: ask.date } });
    fireEvent.change(screen.getByLabelText('The rule'), { target: { value: ask.rule } });
    fireEvent.change(screen.getByLabelText('The test that runs it'), { target: { value: ask.test } });
    fireEvent.click(screen.getByText('Record'));
    const now = c.recorded.body.tool_now_says;
    await waitFor(() => expect(screen.getByTestId('review-record-said').textContent).toBe(`Recorded. ${now.label} — ${now.basis}`));
    expect(c.recorded.body.kept_basis).toBeNull();
    expect(sent).toEqual([ask]);
    expect(screen.queryByTestId('review-record-refused')).toBeNull();
  });
});
