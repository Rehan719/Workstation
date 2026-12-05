// W1809 (merged round M40: W1809, W1826; P5.20 clause 8) — the scholar's page draws the automated screen beside each
// withheld item, labelled automated and never as a review. Rendered against the routes' own answers
// (ScholarReviewPanel.fixture.json, captured by its kept script: one item whose text is a made-up placeholder), the
// queue's answer given the screen as the server builds it where its hold opens (religious_domain/screening.py: a
// made-up variant here, with the server's own sentences as test_w1809 reads them). The page shows the stated order, the
// screen's sentence that it is not a scholar's review, each flag's rule with "automated" and what it could not check,
// and each source with its register rows; the decision is still the scholar's choice and button; and where the answer
// carries no screen (the hold shut), nothing of one is drawn.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ScholarReviewPanel.fixture.json';
import ScholarReviewPanel from './ScholarReviewPanel';

vi.mock('./ChildrenApprovalPack', () => ({ ChildrenApprovalPack: () => <p>pack stand-in</p> }));

type Answer = { status: number; body: any };
const ITEM = captured.queue_one.body.items[0];
const AUTOMATED = "automated by Workstation's rules; it does not approve, release or change anything";
const COULD_NOT = ('This rule could not check the text\'s meaning, its correctness, the tradition it belongs to or its '
  + 'suitability for a learner: each of those is a scholar\'s to judge.');
const NOT_A_REVIEW = 'This screen is automated by Workstation\'s rules. It is not a scholar\'s review and not a judgment of meaning.';
const ORDER = 'Items awaiting a scholar come first: those with an automated flag before those with none, each oldest first.';
const SCREEN = {
  content_key: ITEM.content_key, automated: AUTOMATED, not_a_review: NOT_A_REVIEW, could_not_check_said: COULD_NOT,
  could_not_check: ['meaning', 'correctness', 'tradition', 'suitability'],
  flags: [{ rule: 'passage_unresolved', rule_says: 'A passage this item names does not resolve to a verse of an edition the platform serves (W1725\'s passage ids).',
    found: '2:300', automated: AUTOMATED, could_not_check: ['meaning'], could_not_check_said: COULD_NOT }],
  sources: [{ kind: 'passage', ref: '1:2', passage_id: 'quran-uthmani/hafs-an-asim/1:2', edition: 'quran-uthmani',
    basis: 'a reference this item names, read as the practice edition\'s passage',
    register_rows: [{ id: 'tanzil-text-licence', held: true, status: 'current', permits: ['verbatim reuse'] }] }],
};
const SCREENING = { automated: AUTOMATED, not_a_review: NOT_A_REVIEW, order_rule: ORDER, held_text: 'built, held from the public, ON for review-access accounts' };

function serve(queue: Answer) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const a: Answer = url === '/api/v1/scholar-review/status' ? captured.status_one
      : url === '/api/v1/scholar-review/queue' ? queue : { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
}

describe('ScholarReviewPanel: the automated screen is drawn beside an item, never as a review (W1809)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('draws the order, the screen\'s own sentence, each flag with its automated words and each source', async () => {
    serve({ status: 200, body: { ...captured.queue_one.body, screens: { [ITEM.content_key]: SCREEN }, screening: SCREENING } });
    render(<ScholarReviewPanel />);
    await waitFor(() => expect(screen.getByTestId('scholar-item-screen')).toBeTruthy());
    expect(screen.getByTestId('scholar-queue-order').textContent).toBe(`Order: ${ORDER} ${NOT_A_REVIEW}`);
    const box = screen.getByTestId('scholar-item-screen');
    expect(box.textContent).toContain('Automated screen, not a review');
    expect(box.textContent).toContain(NOT_A_REVIEW);
    expect(screen.getByTestId('scholar-item-flag').textContent).toBe(
      `Automated flag: ${SCREEN.flags[0].rule_says} Found: 2:300. ${AUTOMATED}. ${COULD_NOT}`);
    expect(screen.getByTestId('scholar-item-source').textContent).toBe(
      `Source attached: quran-uthmani/hafs-an-asim/1:2 · ${SCREEN.sources[0].basis} · tanzil-text-licence (current: permits verbatim reuse)`);
    //  nothing on the page says the item was approved, reviewed or cleared by the screen
    expect(box.textContent).not.toMatch(/\b(approved|cleared|passed|verified)\b/i);
    //  the item's text is drawn as the queue holds it, and the decision is still the scholar's button
    expect(screen.getByTestId('scholar-item').textContent).toContain(ITEM.body);
    expect(screen.getByRole('button', { name: 'Approve' })).toBeTruthy();
  });

  it('says no flag was raised without saying the item is sound', async () => {
    serve({ status: 200, body: { ...captured.queue_one.body, screens: { [ITEM.content_key]: { ...SCREEN, flags: [] } }, screening: SCREENING } });
    render(<ScholarReviewPanel />);
    await waitFor(() => expect(screen.getByTestId('scholar-item-no-flag')).toBeTruthy());
    expect(screen.getByTestId('scholar-item-no-flag').textContent).toBe(`No automated flag was raised; ${AUTOMATED}.`);
  });

  it('draws nothing of a screen when the answer carries none (the hold shut)', async () => {
    serve(captured.queue_one);
    render(<ScholarReviewPanel />);
    await waitFor(() => expect(screen.getByTestId('scholar-item')).toBeTruthy());
    expect(screen.queryByTestId('scholar-item-screen')).toBeNull();
    expect(screen.queryByTestId('scholar-queue-order')).toBeNull();
  });
});
