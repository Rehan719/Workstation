// F02 (W1971; the row W1809 found) - a lesson awaiting a scholar carries the same automated screen beside it where a
// scholar reads it. Rendered against the routes' own answers (ScholarReviewPanel.fixture.json, captured by its kept
// script), the queue's answer given a made-up lesson record awaiting a scholar and its screen as the server builds it
// where its hold opens (religious_domain/screening.py's lessons_beside; a made-up variant with the server's own
// sentences as test_w1971 reads them). The page draws the lesson as its store keeps it, the screen under "Automated
// screen, not a review" with each flag and source and the rule not read for a lesson; no decision button is added for
// it; and where the answer carries no lessons (the hold shut), nothing of them is drawn.
import { render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ScholarReviewPanel.fixture.json';
import ScholarReviewPanel from './ScholarReviewPanel';

vi.mock('./ChildrenApprovalPack', () => ({ ChildrenApprovalPack: () => <p>pack stand-in</p> }));

type Answer = { status: number; body: any };
const AUTOMATED = "automated by Workstation's rules; it does not approve, release or change anything";
const COULD_NOT = ('This rule could not check the text\'s meaning, its correctness, the tradition it belongs to or its '
  + 'suitability for a learner: each of those is a scholar\'s to judge.');
const NOT_A_REVIEW = 'This screen is automated by Workstation\'s rules. It is not a scholar\'s review and not a judgment of meaning.';
const SAID = 'Lesson records put to the scholars rostered for their track wait in their own store, not in the review store.';
const NOT_READ = 'A lesson record carries no fingerprint recorded when it was put to a scholar.';
const KEY = 'qep-lesson:w1971-made-up';
const RECORD = { lesson_id: 'w1971-made-up', version: 1, author_id: 'w1971-author', objective: 'A made-up objective.',
  passage_id: 'quran-uthmani/hafs-an-asim/1:2', tradition: 'a made-up tradition', activity: 'recall',
  example_or_audio: { kind: 'example', register_row: 'tanzil-text-licence', passage_id: 'quran-uthmani/hafs-an-asim/1:2' },
  track: 'w1971-track', state: 'in_review', decisions: [] };
const SCREEN = {
  content_key: KEY, automated: AUTOMATED, not_a_review: NOT_A_REVIEW, could_not_check_said: COULD_NOT,
  could_not_check: ['meaning', 'correctness', 'tradition', 'suitability'],
  flags: [{ rule: 'ruling_shaped', rule_says: 'Words in this item are shaped as a request for a religious ruling.',
    found: 'the phrase gates for a ruling or a proof fired, beside a faith term', automated: AUTOMATED,
    could_not_check: ['meaning'], could_not_check_said: COULD_NOT }],
  sources: [{ kind: 'passage', ref: '1:2', passage_id: 'quran-uthmani/hafs-an-asim/1:2', edition: 'quran-uthmani',
    basis: 'the passage id this item names, resolved against the editions the platform serves',
    register_rows: [{ id: 'tanzil-text-licence', held: true, status: 'current', permits: ['verbatim reuse'] }] }],
  rules_not_read: { text_changed: NOT_READ },
};

function serve(queue: Answer) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const a: Answer = url === '/api/v1/scholar-review/status' ? captured.status_one
      : url === '/api/v1/scholar-review/queue' ? queue : { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
}

describe('ScholarReviewPanel: a lesson awaiting a scholar has the automated screen beside it (F02, W1971)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('draws the lesson as stored, the screen with its flag, source and the rule not read, and no decision of its own', async () => {
    serve({ status: 200, body: { ...captured.queue_one.body, lessons: [{ content_key: KEY, record: RECORD }],
      lesson_screens: { [KEY]: SCREEN }, lessons_said: SAID } });
    render(<ScholarReviewPanel />);
    await waitFor(() => expect(screen.getByTestId('scholar-lesson')).toBeTruthy());
    //  W1976 part 3: the lessons beside the queue are drawn as their own list (test_w1971's scan)
    expect(screen.getByTestId('scholar-lessons').contains(screen.getByTestId('scholar-lesson'))).toBe(true);
    expect(screen.getByTestId('scholar-lessons-said').textContent).toBe(SAID);
    const lesson = screen.getByTestId('scholar-lesson');
    expect(within(lesson).getByTestId('scholar-lesson-key').textContent).toBe(KEY);
    expect(lesson.textContent).toContain('quran-uthmani/hafs-an-asim/1:2');
    expect(lesson.textContent).toContain(`Objective: ${RECORD.objective}`);
    const box = within(lesson).getByTestId('scholar-item-screen');
    expect(box.textContent).toContain('Automated screen, not a review');
    expect(within(box).getByTestId('scholar-item-flag').textContent).toBe(
      `Automated flag: ${SCREEN.flags[0].rule_says} Found: ${SCREEN.flags[0].found}. ${AUTOMATED}. ${COULD_NOT}`);
    expect(within(box).getByTestId('scholar-item-source').textContent).toBe(
      `Source attached: quran-uthmani/hafs-an-asim/1:2 · ${SCREEN.sources[0].basis} · tanzil-text-licence (current: permits verbatim reuse)`);
    expect(within(box).getByTestId('scholar-item-rule-not-read').textContent).toBe(NOT_READ);
    expect(box.textContent).not.toMatch(/\b(approved|cleared|passed|verified)\b/i);
    expect(within(lesson).queryAllByRole('button')).toHaveLength(0);
    // W1976 (F06) - the lesson's own content key, and who composed it, in the panel's words
    await waitFor(() => expect(screen.getByTestId('scholar-item-key').textContent).toBe('qep_curriculum:Quran & Islamic Studies:Intermediate:12'));
    expect(screen.getByTestId('scholar-item-served-by').textContent).toContain('the deterministic floor composed this, not a model');
  });

  it('draws no lesson where the answer carries none (the hold shut)', async () => {
    serve(captured.queue_one);
    render(<ScholarReviewPanel />);
    await waitFor(() => expect(screen.getByTestId('scholar-item')).toBeTruthy());
    expect(screen.queryByTestId('scholar-lessons')).toBeNull();
    expect(screen.queryByTestId('scholar-lesson')).toBeNull();
  });
});
