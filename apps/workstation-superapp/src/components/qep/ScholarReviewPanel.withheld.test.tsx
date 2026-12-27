// W1706 — the scholar review tab with sign-in on, rendered against its routes' own answers to each reader.
//
// With sign-in on, W1698 lists the review queue's items to a scholar on the roster and to an administrator only: a
// person who is neither is answered no item, with the queue's reason (items_basis), while the gate's status counts
// the whole store's items for everyone. The tab said "Nothing has been composed and submitted for review." over a
// store that held items. This mounts the real panel, the real approval pack inside it, against what the status, the
// queue and the pack answered each reader on one store (../../pages/Withheld.fixture.json, captured by
// w1706_capture.py: made-up accounts - an administrator, a scholar on the roster, a person who is neither - and two
// made-up items queued through the store's writer; nothing approved; the pack's own words replaced by made-up ones).
// An empty list over a store that holds items is said as items withheld from the reader, in the route's words.
// Capture (W1769): Withheld.fixture.json - captured again by g168_capture.py; how it was first captured: Capture
// Withheld.fixture.json from the app's own routes, on a fresh isolated store with sign-in ON and self-serve signup
// on, in this process only (usage: w1706_capture.py TREE OUT). Nothing is written into the tree but OUT. Its script
// (w1706_capture.py) is not kept in the tree: it gives a switch a value in its own process (sign-in or sign-up turned
// on or off), which no tracked file may do; the tree's tests set one only through monkeypatch.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from '../../pages/Withheld.fixture.json';
import ScholarReviewPanel from './ScholarReviewPanel';

type Answer = { status: number; body: unknown };
const STATUS = '/api/v1/scholar-review/status';
const QUEUE = '/api/v1/scholar-review/queue';
const PACK = '/api/v1/scholar-review/pack';
const NOTHING = 'Nothing has been composed and submitted for review.';
const unread: Answer = { status: 500, body: { detail: 'W1706 made up: the status could not be read' } };

//  each route as it answered this reader
function serve(plan: { status: Answer; queue: Answer; pack: Answer }) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    let a: Answer;
    if (method === 'GET' && url === STATUS) a = plan.status;
    else if (method === 'GET' && url === QUEUE) a = plan.queue;
    else if (method === 'GET' && url === PACK) a = plan.pack;
    else a = { status: 404, body: { detail: `not served here: ${method} ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
}

describe('ScholarReviewPanel with sign-in on, rendered against the answers each reader is given', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('tells a person who is neither a scholar nor an administrator that the store\'s items are withheld from them, never that nothing was submitted', async () => {
    serve({ status: captured.status, queue: captured.queue_person, pack: captured.pack_person });
    render(<ScholarReviewPanel />);
    const basis = captured.queue_person.body.items_basis;
    await waitFor(() => expect(screen.getByTestId('scholar-queue-empty').textContent).toBe(
      `The review store holds ${captured.status.body.items} item(s), withheld from you. Listed for you: ${basis}.`));
    expect(captured.queue_person.body.items).toEqual([]);
    expect(captured.status.body.items).toBe(2);
    expect(screen.queryByText(NOTHING)).toBeNull();
    expect(screen.queryAllByTestId('scholar-item')).toHaveLength(0);
    //  ...and the pack beside it says its learner texts are withheld, in the route's words
    await waitFor(() => expect(screen.getByTestId('pack-learner-basis').textContent).toBe(
      `Learner texts: ${captured.pack_person.body.learner_content_basis}.`));
  });

  it('with the status unread, an empty list is said as none listed for the reader, never as nothing submitted', async () => {
    serve({ status: unread, queue: captured.queue_person, pack: captured.pack_person });
    render(<ScholarReviewPanel />);
    await waitFor(() => expect(screen.getByTestId('scholar-status-unread').textContent).toContain(
      'W1706 made up: the status could not be read'));
    await waitFor(() => expect(screen.getByTestId('scholar-queue-empty').textContent).toBe(
      `No item is listed for you. Listed for you: ${captured.queue_person.body.items_basis}.`));
    expect(screen.queryByText(NOTHING)).toBeNull();
  });

  it('the scholar and the administrator read every item, and are told whose the list is', async () => {
    const readers = [{ queue: captured.queue_scholar, pack: captured.pack_scholar },
                     { queue: captured.queue_admin, pack: captured.pack_admin }];
    for (const { queue, pack } of readers) {
      serve({ status: captured.status, queue, pack });
      const view = render(<ScholarReviewPanel />);
      await waitFor(() => expect(screen.getByTestId('scholar-queue-basis').textContent).toBe(
        `Listed for you: ${queue.body.items_basis}.`));
      expect(screen.getAllByTestId('scholar-item')).toHaveLength(queue.body.items.length);
      expect(queue.body.items.map(i => i.body)).toEqual(
        ['W1706 made up: a queued item\'s text 1', 'W1706 made up: a queued item\'s text 2']);
      //  W1813 - the card above the queue draws the pack's learner texts too: each is found among the queue's items
      for (const i of queue.body.items) expect(screen.getAllByTestId('scholar-item').some(el => el.textContent?.includes(i.body))).toBe(true);
      expect(screen.queryByTestId('scholar-queue-empty')).toBeNull();
      view.unmount();
      vi.unstubAllGlobals();
    }
  });
});
