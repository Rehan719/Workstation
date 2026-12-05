// W1033 — the Contribute page, rendered. It reads nothing; what it offers is two links out and a statement of what is
// not connected. Rendering found that it offered a forum and a chat server that do not exist: two buttons whose only
// action was to say "not implemented". It now says there is neither, and opens the repository's discussions, which
// exist.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Contribute } from './Contribute';
import captured from './FeedbackInbox.fixture.json';

const REPO = 'https://github.com/Rehan719/Workstation';

describe('Contribute, rendered', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('says there is no forum and no chat server, and opens the repository\'s discussions', async () => {
    const open = vi.spyOn(window, 'open').mockImplementation(() => null);
    render(<Contribute />);
    await waitFor(() => expect(screen.getByTestId('contribute-no-forum').textContent?.trim())
      .toBe('There is no forum and no chat server. Discussion is on the repository.'));
    fireEvent.click(screen.getByRole('button', { name: "Open the repository's discussions" }));
    expect(open).toHaveBeenCalledWith(`${REPO}/discussions`, '_blank', 'noopener,noreferrer');
    expect(screen.queryByRole('button', { name: /Discourse|Discord/ })).toBeNull();
    expect(document.querySelector('[data-notimpl-toast]')).toBeNull();
  });

  it('opens the repository from the header', () => {
    const open = vi.spyOn(window, 'open').mockImplementation(() => null);
    render(<Contribute />);
    fireEvent.click(screen.getByRole('button', { name: /View Source/ }));
    expect(open).toHaveBeenCalledWith(REPO, '_blank', 'noopener,noreferrer');
  });
});

//  W1674 - the person's own feedback: each item, the AI-simulated label beside an AI tester's, and what became of it in
//  one state word, never the administrator's note. The list is served the inbox's items (which carry the history and
//  its note) to show that the page draws no note even when one is sent
describe('Contribute, the person\'s own feedback (W1674)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });
  const serve = (feedback: unknown[]) => vi.stubGlobal('fetch', vi.fn(async (url: string) => (
    url === '/api/v200/contribute/feedback'
      ? { ok: true, status: 200, statusText: '', json: async () => ({ feedback, total: feedback.length }) }
      : { ok: false, status: 404, statusText: '', json: async () => ({ detail: 'not served' }) })));

  it('shows each item with its state word and the label beside an AI tester\'s, and never the note', async () => {
    serve(captured.inbox_after.body.feedback);
    render(<Contribute />);
    await waitFor(() => expect(screen.getAllByTestId('my-feedback-item').length).toBe(2));
    expect(screen.getAllByTestId('my-feedback-state').map(s => s.textContent).sort())
      .toEqual(['What became of it: for the Owner', 'What became of it: row drafted']);
    expect(screen.getAllByTestId('my-feedback-label').map(s => s.textContent)).toEqual([captured.kept_tester.body.label]);
    expect(document.body.textContent).not.toContain('W1674 made-up note');
  });

  it('says when no feedback was left', async () => {
    serve([]);
    render(<Contribute />);
    await waitFor(() => expect(screen.getByTestId('my-feedback-none').textContent).toBe('You have left no feedback.'));
  });
});
