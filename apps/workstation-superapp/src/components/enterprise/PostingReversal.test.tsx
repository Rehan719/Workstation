// W1803 (P5.9 clause 3) - correction by reversal on the ledger card, rendered against the routes' own answers
// (PostingReversal.fixture.json, captured on a fresh store with a made-up entity): a posting's reversal is asked only
// through AskPerson with the posting's identifier typed back, the reason sent is the one typed, the held and reversed
// answers are drawn in the server's words, and a ledger made before postings carried an identifier says so.
// Capture (W1769): PostingReversal.fixture.json - its capture script is not kept; how it was captured: W1803
// (merged round M28; lane L, P5.9 clause 3): PostingReversal.fixture.json captured from the app's own routes on a
// fresh store with a made-up entity: its ledger read before, a reversal asked and held at Change Control, approved
// by an administrator, asked again and posted, and the ledger read after. Its capture script is not kept in the
// tree: the lane captured it on the Owner's own computer and the script was not carried into the tree at
// integration.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './PostingReversal.fixture.json';
import { PostingReversal } from './PostingReversal';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });

function serve(reads: Reply[], writes: Reply[] = []) {
  const sent: { url: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const post = init?.method === 'POST';
    if (post) sent.push({ url, body: JSON.parse(String(init?.body ?? 'null')) });
    const r = post ? (writes.shift() ?? ok({})) : (reads.length > 1 ? reads.shift()! : reads[0]);
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return sent;
}

describe("PostingReversal, rendered against the ledger and reversal routes' own answers", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('asks only through AskPerson with the identifier typed back, then draws the hold in the server\'s words', async () => {
    const sent = serve([ok(captured.ledger_before), ok(captured.ledger_before)], [ok(captured.held)]);
    render(<PostingReversal vsbId={captured.vsb_id} />);
    const id = captured.posting_id;
    fireEvent.click(await screen.findByTestId(`reverse-${id}`));
    await waitFor(() => expect(screen.getByTestId('ask-question').textContent).toBe(`Reverse posting ${id}?`));
    expect(screen.getByText('Recommended').closest('li')!.textContent).toContain('Keep the posting');
    fireEvent.change(screen.getByTestId('reversal-reason'), { target: { value: captured.reason } });
    const go = screen.getByRole('button', { name: 'Ask for the reversal' }) as HTMLButtonElement;
    expect(go.disabled).toBe(true);
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: id.slice(0, -1) } });
    expect(go.disabled).toBe(true);
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: id } });
    expect(go.disabled).toBe(false);
    fireEvent.click(go);
    await waitFor(() => expect(screen.getByTestId('reversal-answer').textContent).toBe(captured.held.note));
    expect(sent).toEqual([{ url: `/api/v1/economy/${captured.vsb_id}/postings/${id}/reverse`,
      body: { reason: captured.reason } }]);
  });

  it('keeping the posting sends nothing', async () => {
    const sent = serve([ok(captured.ledger_before)]);
    render(<PostingReversal vsbId={captured.vsb_id} />);
    fireEvent.click(await screen.findByTestId(`reverse-${captured.posting_id}`));
    fireEvent.click(await screen.findByRole('button', { name: 'Keep the posting' }));
    await waitFor(() => expect(screen.queryByTestId('ask-person')).toBeNull());
    expect(sent).toEqual([]);
  });

  it('draws a reversal and the posting it answers as the server says, and no second reversal is offered', async () => {
    serve([ok(captured.ledger_after)]);
    render(<PostingReversal vsbId={captured.vsb_id} />);
    const id = captured.posting_id;
    const contra = captured.reversed.reversal.posting_id;
    await waitFor(() => expect(screen.getByTestId(`posting-reversed-by-${id}`).textContent).toBe(`Reversed by ${contra}`));
    expect(screen.getByTestId(`posting-reverses-${contra}`).textContent).toBe(
      `Reverses ${id}: ${captured.reversed.reversal.reason} (asked by ${captured.reversed.reversal.requested_by})`);
    expect(screen.queryByTestId(`reverse-${id}`)).toBeNull();
    expect(screen.queryByTestId(`reverse-${contra}`)).toBeNull();
  });

  it('a refused reversal is said in the server\'s words', async () => {
    serve([ok(captured.ledger_before)], [{ status: 409, body: captured.already_reversed }]);
    render(<PostingReversal vsbId={captured.vsb_id} />);
    const id = captured.posting_id;
    fireEvent.click(await screen.findByTestId(`reverse-${id}`));
    fireEvent.change(await screen.findByTestId('reversal-reason'), { target: { value: captured.reason } });
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: id } });
    fireEvent.click(screen.getByRole('button', { name: 'Ask for the reversal' }));
    await waitFor(() => expect(screen.getByTestId('reversal-refused').textContent).toBe(
      `Failed (HTTP 409): ${(captured.already_reversed as { detail: string }).detail}`));
  });

  it('a ledger whose postings carry no identifier says so, and offers no reversal', async () => {
    serve([ok(captured.ledger_no_ids)]);
    render(<PostingReversal vsbId={captured.no_ids_vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('postings-without-id').textContent).toBe(
      captured.ledger_no_ids.postings.without_id.said));
    expect(document.querySelectorAll('[data-testid^="reverse-"]')).toHaveLength(0);
  });

  it('the question opens in the pressed entry, in view, with the keyboard in it, and gives the keyboard back', async () => {
    serve([ok(captured.ledger_before)]);
    const seen: Element[] = [];
    Element.prototype.scrollIntoView = function (this: Element) { seen.push(this); };
    render(<PostingReversal vsbId={captured.vsb_id} />);
    const button = await screen.findByTestId(`reverse-${captured.posting_id}`);
    button.focus();
    fireEvent.click(button);
    const here = screen.getByTestId('question-here');
    expect(screen.getByTestId(`posting-${captured.posting_id}`).contains(here)).toBe(true);
    expect(here.contains(screen.getByTestId('ask-question'))).toBe(true);
    expect(document.activeElement).toBe(screen.getByTestId('reversal-reason'));
    expect(seen).toEqual([here]);
    //  44 pixels for a finger on a narrow page, 24 on a wide one
    const keep = screen.getAllByRole('button', { name: /^Keep the/ })[0];
    for (const b of [button, keep]) for (const c of ['min-h-[44px]', 'sm:min-h-[24px]']) expect(b.className.split(' ')).toContain(c);
    fireEvent.click(keep);
    expect(screen.queryByTestId('question-here')).toBeNull();
    expect(document.activeElement).toBe(button);
  });
});
