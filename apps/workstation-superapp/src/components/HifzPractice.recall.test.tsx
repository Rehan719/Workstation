// W1723 (merged round M04: W1725, W1726, W1727) — the memorisation practice's new parts, rendered against its routes'
// own answers (HifzPractice.fixture.json, recaptured on the built tree by w1723_capture_hifz.py with made-up
// placeholder words for every verse, so no Quran text is kept). A written recall is tried from the hidden-verse card
// for the verse being practised and the card shows the answer's own sentences; each similar pair holds back where its
// verses continue until the learner asks; the plan offers no "my teacher set this", and a portion saved earlier as a
// teacher's is said as stated and not verified; the hidden-verse card says its credit, its numbering and the source's
// juz and page from the answer. Kept in its own file so W1071's seven cases stay as test_w1071 counts them.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './HifzPractice.fixture.json';
import { HifzPractice } from './HifzPractice';

type Answer = { status: number; body: unknown };
const UID = captured.uid;
const PLAN = `/api/v1/qep/hifz/portions/${UID}`;
const PRACTICE = '/api/v1/qep/hifz/practice/';
const ANALYSE = '/api/v1/qep/tajweed/analyse';

function serve(plans: Answer[] = [captured.plan]) {
  const queue = [...plans];
  const verses: Record<string, Answer> = { '1/1': captured.hidden_1_1, '1/2': captured.hidden_1_2 };
  const asked: { method: string; url: string; body?: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    asked.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    let a: Answer | undefined;
    if (method === 'GET' && url === PLAN) a = queue.length > 1 ? queue.shift() : queue[0];
    else if (method === 'POST' && url === '/api/v1/qep/hifz/portion') a = captured.portion_set;
    else if (method === 'POST' && url === ANALYSE) a = captured.recall_1_1;
    else if (url === '/api/v1/qep/hifz/similar?surahs=112') a = captured.similar_112;
    else if (url.startsWith(PRACTICE)) a = verses[url.slice(PRACTICE.length)];
    a = a ?? { status: 404, body: { detail: `not served here: ${method} ${url}` } };
    const body = a.body;
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return asked;
}

const mount = () => render(<HifzPractice uid={UID} />);
const box = (label: string, value: string | number) => fireEvent.change(screen.getByLabelText(label), { target: { value: String(value) } });
const press = (name: string) => fireEvent.click(screen.getByRole('button', { name }));

describe('HifzPractice: recall, the pair drill, the hidden teacher label and the passage\'s sources (W1723-W1727)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('sends a written recall of the verse being practised and shows the answer\'s own sentences', async () => {
    const asked = serve();
    mount();
    press('Begin');
    await waitFor(() => expect(screen.getByTestId('hifz-hidden')).toBeTruthy());
    box('Ayah', 2);   // the box now names another verse; the one being practised is still 1:1
    box('Your written recall of this verse', captured.recall_ask.recited_text);
    press('Compare my written recall');
    const r = captured.recall_1_1.body;
    await waitFor(() => expect(screen.getByTestId('hifz-recall-not-stored').textContent).toBe(r.stored_basis));
    expect(screen.getByTestId('hifz-recall-measures').textContent).toBe(r.measures);
    expect(screen.getByTestId('hifz-recall-reason').textContent).toBe(r.comparison.reason);
    expect(asked.filter(x => x.url === ANALYSE).map(x => x.body)).toEqual([captured.recall_ask]);
  });

  it('holds back where each similar verse continues until that pair is asked for', async () => {
    serve();
    mount();
    box('Surahs to compare', '112');
    press('Compare');
    const [first, second] = captured.similar_112.body.pairs;
    await waitFor(() => expect(screen.getByTestId('hifz-similar-basis')).toBeTruthy());
    expect(screen.queryByText(first.a_continues as string)).toBeNull();
    expect(screen.queryAllByTestId('hifz-pair-continues')).toHaveLength(0);
    fireEvent.click(screen.getByRole('button', { name: `Show where ${first.a} and ${first.b} each continue` }));
    await waitFor(() => expect(screen.getAllByTestId('hifz-pair-continues')).toHaveLength(1));
    expect(screen.getByText(first.b_continues as string)).toBeTruthy();
    expect(screen.getByRole('button', { name: `Show where ${second.a} and ${second.b} each continue` })).toBeTruthy();
  });

  it('offers no teacher label, sets every portion as the learner\'s, and says an earlier teacher\'s portion as stated', async () => {
    const asked = serve([captured.plan_teacher_earlier]);
    mount();
    const said = captured.plan_teacher_earlier.body.set_by_said;
    await waitFor(() => expect(screen.getAllByTestId('hifz-track-set-by').map(e => e.textContent)).toEqual(
      [`· ${said.new_lesson}`, `· ${said.recent_revision}`]));
    expect(screen.queryByLabelText('Set by')).toBeNull();
    expect(screen.queryByText('my teacher set this')).toBeNull();
    const maps = captured.plan_teacher_earlier.body.portion_mappings;
    expect(screen.getAllByTestId('hifz-track-mapping').map(e => e.textContent)).toEqual(
      [maps.new_lesson?.said, maps.recent_revision?.said]);
    box('From', 3);
    box('To', 4);
    press('Set portion');
    await waitFor(() => expect(asked.some(x => x.method === 'POST')).toBe(true));
    expect(asked.find(x => x.method === 'POST')!.body).toEqual(captured.portion_ask);
  });

  it('says the verse\'s credit, its numbering and the source\'s juz and page from the answer', async () => {
    serve();
    mount();
    press('Begin');
    const h = captured.hidden_1_1.body;
    await waitFor(() => expect(screen.getByTestId('hifz-hidden-credit').textContent).toBe(h.credit));
    const card = within(screen.getByTestId('hifz-hidden'));
    expect(card.getByTestId('hifz-hidden-numbering').textContent).toBe(h.correspondence.numbering.said);
    expect(card.getByTestId('hifz-hidden-juz-page').textContent).toBe(`juz ${h.juz} · page ${h.page} · ${h.juz_page_basis}`);
  });
});
