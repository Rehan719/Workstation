// W2702 - the companion delivered for review: the page says the server's one plain line (holds.delivered_line) above
// what the companion says, and a held answer (a production machine with sign-in off) draws only its sentence.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { QuranCompanion } from './QuranCompanion';

const LINE = 'Made-up: delivered for review: a scholar reviews this before it is released to the public.';
const ABOUT = { says: 'made-up: I point to approved material', never: 'made-up: never composes', kept: 'nothing', links: [],
  search_so_far: null, delivered: LINE };

function serve(held: boolean) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const [status, body] = url === '/api/v1/qep/quran-companion'
      ? (held ? [423, { detail: 'Held: made-up held sentence.' }] : [200, ABOUT])
      : [404, { detail: 'Not Found' }];
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('QuranCompanion delivered for review (W2702)', () => {
  it('says the delivered line from the answer', async () => {
    serve(false);
    render(<QuranCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('quran-companion-delivered').textContent).toBe(LINE));
    expect(screen.getByTestId('quran-companion-says').textContent).toBe('made-up: I point to approved material');
  });

  it('draws no delivered line when held', async () => {
    serve(true);
    render(<QuranCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('quran-companion-held').textContent).toBe('Held: made-up held sentence.'));
    expect(screen.queryByTestId('quran-companion-delivered')).toBeNull();
  });
});
