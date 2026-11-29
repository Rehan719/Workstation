// W1674 - the administrator's feedback inbox, against what the routes answered on a fresh store with sign-in on
// (FeedbackInbox.fixture.json, captured by w1674_capture.py: a synthetic AI tester in the teacher role and a made-up
// person in the law-reviewer role each filed an item; the inbox read before and after the person's item was triaged
// as a row drafted). Each AI tester's item is shown with the AI-simulated label, its run and steps and the sentence
// that its row comes from its tester pass once it reproduces on replay; the triage form offers "row drafted" for a
// person's item only; people's and AI-simulated counts are shown apart.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './FeedbackInbox.fixture.json';
import { FeedbackInbox } from './FeedbackInbox';

type Answer = { status: number; body: any };
const INBOX = '/api/v200/contribute/feedback/inbox';
const answer = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });

function serve(first: Answer = captured.inbox, then: Answer = captured.inbox_after) {
  const posted: { url: string; body: any }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url.startsWith(INBOX)) return answer(posted.length ? then : first);
    if (init?.method === 'POST' && url.endsWith('/triage')) {
      posted.push({ url, body: JSON.parse(String(init.body)) });
      return answer(captured.triage);
    }
    return { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) };
  }));
  return posted;
}

const items = () => screen.getAllByTestId('inbox-item');
const aiItem = () => items().find(el => within(el).queryByTestId('inbox-item-label'))!;
const personItem = () => items().find(el => !within(el).queryByTestId('inbox-item-label'))!;

describe('FeedbackInbox (W1674)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('labels an AI tester\'s item, with its run, its steps and the replay sentence, and a person\'s not', async () => {
    serve();
    render(<FeedbackInbox />);
    await waitFor(() => expect(items().length).toBe(2));
    const tester = captured.kept_tester.body;
    await waitFor(() => expect(within(aiItem()).getByTestId('inbox-item-label').textContent).toBe(tester.label));
    expect(within(aiItem()).getByTestId('inbox-item-run').textContent).toBe(`Run ${tester.run} · steps 2, 3`);
    expect(within(aiItem()).getByTestId('inbox-item-replay').textContent).toBe(captured.inbox.body.row_from);
    expect(within(personItem()).queryByTestId('inbox-item-run')).toBeNull();
  });

  it('shows people\'s and AI-simulated counts apart, and no figure that adds them', async () => {
    serve();
    render(<FeedbackInbox />);
    await waitFor(() => expect(screen.getByTestId('inbox-count-people').textContent).toBe('People: 1'));
    expect(screen.getByTestId('inbox-count-ai').textContent).toBe("AI-simulated (not a person's evidence): 1");
    expect(screen.getByTestId('inbox-counts').textContent).not.toMatch(/(: | )2(?!\d)/);
  });

  it('offers "row drafted" for a person\'s item only', async () => {
    serve();
    render(<FeedbackInbox />);
    await waitFor(() => expect(items().length).toBe(2));
    const offered = (el: HTMLElement) => Array.from(within(el).getByTestId('inbox-triage-state').querySelectorAll('option'))
      .map(o => o.textContent);
    expect(offered(aiItem())).not.toContain('row drafted');
    expect(offered(aiItem())).toEqual(['duplicate', 'not a defect', 'for the Owner']);
    expect(offered(personItem())).toContain('row drafted');
  });

  it('triages a person\'s item as a row drafted with the administrator\'s own draft', async () => {
    const posted = serve();
    render(<FeedbackInbox />);
    await waitFor(() => expect(items().length).toBe(2));
    const el = personItem();
    fireEvent.change(within(el).getByLabelText('Row title'), { target: { value: 'W1674 made-up title' } });
    fireEvent.change(within(el).getByLabelText('Row why, in your own words'), { target: { value: 'W1674 made-up why' } });
    fireEvent.click(within(el).getByRole('button', { name: 'Triage' }));
    await waitFor(() => expect(posted.length).toBe(1));
    expect(posted[0].body).toEqual({ state: 'row drafted', note: '',
      draft: { title: 'W1674 made-up title', why: 'W1674 made-up why', severity: 'medium' } });
    await waitFor(() => expect(screen.getAllByTestId('inbox-item-state').map(s => s.textContent))
      .toContain('State: row drafted'));
  });
});
