// W2702 - the lists before public release, rendered against made-up answers in the route's shape: the server's sentence,
// each list's items with their status and what is still to be reviewed, and a refusal said as the server's words.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ReleaseLists } from './ReleaseLists';

const GATE = {
  scholar_review: [{ what: 'made-up search', where: 'made-up page', review: 'made-up: a scholar confirms the edition', status: 'awaiting scholar' }],
  before_public_release: [{ what: 'made-up board', where: 'made-up page', condition: 'made-up: the first stage reviewed', status: 'open' }],
  open: 2, not_listed: [], refused: true, said: 'Made-up: public release is refused: 2 items open.', basis: 'made-up basis',
};

function serve(status: number, body: object) {
  const sent: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    sent.push(url);
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return sent;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('ReleaseLists (W2702)', () => {
  it('says the server sentence and each item with its status and what is still to be reviewed', async () => {
    const sent = serve(200, GATE);
    render(<ReleaseLists />);
    await waitFor(() => expect(screen.getByTestId('release-lists-said').textContent).toBe('Made-up: public release is refused: 2 items open.'));
    expect(sent).toEqual(['/api/v1/release-lists']);
    expect(screen.getByTestId('release-lists-scholar').textContent).toContain('made-up search: awaiting scholar');
    expect(screen.getByTestId('release-lists-scholar').textContent).toContain('before release: made-up: a scholar confirms the edition');
    expect(screen.getByTestId('release-lists-other').textContent).toContain('made-up board: open');
    expect(screen.getByTestId('release-lists-other').textContent).toContain('before release: made-up: the first stage reviewed');
  });

  it('says a refusal in the server words and draws no list', async () => {
    serve(403, { detail: 'Made-up: admin access required.' });
    render(<ReleaseLists />);
    await waitFor(() => expect(screen.getByTestId('release-lists-unread').textContent).toContain('Made-up: admin access required.'));
    expect(screen.queryByTestId('release-lists-scholar')).toBeNull();
  });
});
