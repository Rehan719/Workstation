// W1807 (P5.20 clause 1) — OFFICIAL GUIDANCE AND ONE JUDGMENT, WORD FOR WORD, rendered against the routes' own answers.
//
// The Law page's two new panels read one GOV.UK page that is a row of the register of sources, and one judgment by its
// neutral citation, only when asked. This mounts the real panels against what the routes answered with the network
// replaced by hand-made samples in the publishers' shapes (LawSources.fixture.json, captured by w1722's capture and
// held to the routes by test_w1807): each panel draws the publisher, the date fetched and the licence, and each
// refusal is the route's sentence, with no text shown.
// Capture (W1769): LawSources.fixture.json - captured again by g168_capture.py; how it was first captured: W1807 - capture the
// Law panels' answers through a replaced network (the hand-made samples in the publishers' shapes), for
// components/law/LawSources.fixture.json. Run inside the tree with a fresh data root. Its script (w1722_capture.py)
// is not kept in the tree: its code builds an address on an outside host.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './LawSources.fixture.json';
import GuidancePanel, { licenceSaid } from './GuidancePanel';
import JudgmentPanel from './JudgmentPanel';

type Answer = { status: number; body: unknown };

function serve(answers: Record<string, Answer>) {
  const sent: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    sent.push(url);
    const a = answers[url] ?? { status: 599, body: { detail: `the test served nothing for ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body };
  }));
  return sent;
}

const GUIDE = '/api/v1/law/guidance/employment-tribunals';
const NOT_A_ROW = '/api/v1/law/guidance/not-a-row';
const JUDGMENT = `/api/v1/law/judgment/${encodeURIComponent(captured.ask.citation)}?paragraph=1&to=3`;
const SEARCH = '/api/v1/law/judgment/search?paragraph=1';

describe('the Law page\'s guidance and judgment panels, rendered', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('nothing is fetched until asked, and each button waits for what it needs', () => {
    const sent = serve({});
    render(<><GuidancePanel /><JudgmentPanel /></>);
    expect((screen.getByRole('button', { name: 'Read the page' }) as HTMLButtonElement).disabled).toBe(true);
    const quote = screen.getByRole('button', { name: 'Quote it' }) as HTMLButtonElement;
    fireEvent.change(screen.getByLabelText('Neutral citation'), { target: { value: captured.ask.citation } });
    expect(quote.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('Paragraph'), { target: { value: '1' } });
    expect(quote.disabled).toBe(false);
    expect(sent).toEqual([]);
  });

  it('a registered page is drawn word for word, with its publisher, the date fetched, the check and the licence', async () => {
    const g = captured.guidance.body;
    const sent = serve({ [GUIDE]: captured.guidance });
    render(<GuidancePanel />);
    fireEvent.change(screen.getByLabelText('GOV.UK page'), { target: { value: captured.ask.guidance } });
    fireEvent.click(screen.getByRole('button', { name: 'Read the page' }));
    await waitFor(() => expect(screen.getByTestId('law-guidance-licence').textContent).toBe(licenceSaid(g.licence)));
    expect(sent).toEqual([GUIDE]);
    const text = screen.getByTestId('law-guidance-text').textContent ?? '';
    for (const p of g.parts) expect(text).toContain(p.text);
    expect(screen.getByTestId('law-guidance-publisher').textContent).toBe(
      `Publisher: ${g.publisher} · ${g.address} · fetched ${g.fetched_at}`);
    expect(screen.getByTestId('law-guidance-fidelity').textContent).toBe(g.fidelity.basis);
    expect(licenceSaid(g.licence)).toContain(g.licence.name);
    expect(text).toContain(g.not_shown);
    expect(text).toContain(g.kept);
  });

  it('a page that is not a row is refused in the route\'s words, and nothing is drawn', async () => {
    const r = captured.guidance_refused;
    const sent = serve({ [NOT_A_ROW]: r });
    render(<GuidancePanel />);
    fireEvent.change(screen.getByLabelText('GOV.UK page'), { target: { value: captured.ask.not_a_row } });
    fireEvent.click(screen.getByRole('button', { name: 'Read the page' }));
    await waitFor(() => expect(screen.getByTestId('law-guidance-refusal').textContent).toBe(
      `Failed (HTTP ${r.status}): ${r.body.detail}`));
    expect(sent).toEqual([NOT_A_ROW]);
    expect(screen.queryByTestId('law-guidance-text')).toBeNull();
  });

  it('one judgment\'s paragraphs are quoted, with its publisher, the date fetched, the licence and no index', async () => {
    const j = captured.judgment.body;
    const sent = serve({ [JUDGMENT]: captured.judgment });
    render(<JudgmentPanel />);
    fireEvent.change(screen.getByLabelText('Neutral citation'), { target: { value: captured.ask.citation } });
    fireEvent.change(screen.getByLabelText('Paragraph'), { target: { value: captured.ask.paragraph } });
    fireEvent.change(screen.getByLabelText('To paragraph'), { target: { value: captured.ask.to } });
    fireEvent.click(screen.getByRole('button', { name: 'Quote it' }));
    await waitFor(() => expect(screen.getAllByTestId('law-judgment-paragraph').length).toBe(j.quoted.length));
    expect(sent).toEqual([JUDGMENT]);
    expect(screen.getAllByTestId('law-judgment-paragraph').map(e => e.textContent)).toEqual(
      j.quoted.map(q => `${q.paragraph}. ${q.blocks.join('')}`));
    expect(screen.getByTestId('law-judgment-publisher').textContent).toBe(
      `Publisher: ${j.publisher} · ${j.address} · fetched ${j.fetched_at}`);
    //  W1730 (M06's part 2), ON PURPOSE: the Open Justice Licence v2.0 was read on 2026-11-28, so its row is current
    expect(j.licence.licence_text.status).toBe('current');
    expect(screen.getByTestId('law-judgment-licence').textContent).toBe(
      `${licenceSaid(j.licence)} The licence's own text: read (row ${j.licence.licence_text.row}).`);
    expect(screen.getByTestId('law-judgment-fidelity').textContent).toBe(j.fidelity.basis);
    expect(screen.getByTestId('law-judgment-source').textContent).toContain(j.no_index);
  });

  it('a search is refused in the route\'s words, and nothing is quoted', async () => {
    const r = captured.judgment_refused;
    const sent = serve({ [SEARCH]: r });
    render(<JudgmentPanel />);
    fireEvent.change(screen.getByLabelText('Neutral citation'), { target: { value: captured.ask.search } });
    fireEvent.change(screen.getByLabelText('Paragraph'), { target: { value: '1' } });
    fireEvent.click(screen.getByRole('button', { name: 'Quote it' }));
    await waitFor(() => expect(screen.getByTestId('law-judgment-refusal').textContent).toBe(
      `Failed (HTTP ${r.status}): ${r.body.detail}`));
    expect(sent).toEqual([SEARCH]);
    expect(screen.queryByTestId('law-judgment-text')).toBeNull();
  });
});
