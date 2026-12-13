// G50 (W1913; P6.6 clauses 5-6) - worship tools and guidance, rendered against made-up answers in the routes' shapes:
// the prayer times are calculated on this device from the method chosen and the place typed, and nothing about the
// place is sent (every request the page makes is read here); the deeds log is sent as the day and the words only; the
// duas' source is said as the server says it; a held answer draws only its sentence.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Worship } from './Worship';

const TIMES = { methods: [{ method_id: 'mwl', name: 'Muslim World League', fajr_angle: 18, isha_angle: 17, isha_minutes: null }],
  asr_rules: [{ rule_id: 'standard', name: 'made-up standard rule', factor: 1 }], calculated: 'made-up on device',
  reminders: 'made-up reminders', not_calculable: 'made-up not calculable', choice: 'made-up choice', confirmed: 'made-up confirmed' };
const DEEDS = { deeds: [{ entry_id: 'd-0123456789abcdef', day: '2026-12-14', words: 'made-up deed' }], never: 'made-up never',
  kept_here: true, sign_in: null };
const DUAS = { topics: [], ayat: [], said: 'made-up no topics', quoted: 'made-up quoted', duas: [], duas_said: 'made-up no licensed source' };
const GUIDANCE = { topics: [], texts: [], said: 'made-up no guidance' };

function serve(held: boolean) {
  const sent: { url: string; method: string; body?: string }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = String(init?.method ?? 'GET');
    sent.push({ url, method, body: init?.body as string | undefined });
    let status = 200;
    let body: object = { said: 'made-up kept' };
    if (held && method === 'GET') { status = 423; body = { detail: 'Held: made-up held sentence.' }; }
    else if (url === '/api/v1/qep/worship/prayer-times') body = TIMES;
    else if (url === '/api/v1/qep/worship/deeds' && method === 'GET') body = DEEDS;
    else if (url.startsWith('/api/v1/qep/worship/duas')) body = DUAS;
    else if (url.startsWith('/api/v1/qep/worship/guidance')) body = GUIDANCE;
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return sent;
}

describe('Worship (G50, W1913)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('calculates the times on this device and sends nothing about the place', async () => {
    const sent = serve(false);
    render(<Worship signedIn />);
    await waitFor(() => expect(screen.getByTestId('worship-on-device').textContent).toBe('made-up on device'));
    fireEvent.change(screen.getByTestId('worship-method'), { target: { value: 'mwl' } });
    fireEvent.change(screen.getByTestId('worship-lat'), { target: { value: '21.4225' } });
    fireEvent.change(screen.getByTestId('worship-lng'), { target: { value: '39.8262' } });
    fireEvent.change(screen.getByTestId('worship-offset'), { target: { value: '3' } });
    const before = sent.length;
    fireEvent.click(screen.getByTestId('worship-calculate'));
    await waitFor(() => expect(screen.getByTestId('worship-time-dhuhr').textContent).toMatch(/^Dhuhr: \d{2}:\d{2}$/));
    expect(sent.length).toBe(before);
    expect(sent.some(s => /21\.4|39\.8/.test(s.url + (s.body ?? '')))).toBe(false);
  });

  it('says an untyped or out-of-range place and calculates nothing', async () => {
    serve(false);
    render(<Worship signedIn />);
    await waitFor(() => expect(screen.getByTestId('worship-method')).toBeTruthy());
    fireEvent.change(screen.getByTestId('worship-method'), { target: { value: 'mwl' } });
    fireEvent.change(screen.getByTestId('worship-lat'), { target: { value: '95' } });
    fireEvent.click(screen.getByTestId('worship-calculate'));
    await waitFor(() => expect(screen.getByTestId('worship-place-said').textContent).toContain('latitude'));
    expect(screen.queryByTestId('worship-times')).toBeNull();
  });

  it('keeps a deed as its day and words only, and says the duas\' source as the server does', async () => {
    const sent = serve(false);
    render(<Worship signedIn />);
    await waitFor(() => expect(screen.getByTestId('deed-entry').textContent).toContain('made-up deed'));
    expect(screen.getByTestId('worship-duas-source').textContent).toBe('made-up no licensed source');
    fireEvent.change(screen.getByTestId('deed-day'), { target: { value: '2026-12-14' } });
    fireEvent.change(screen.getByTestId('deed-words'), { target: { value: 'made-up new deed' } });
    fireEvent.click(screen.getByTestId('deed-keep'));
    await waitFor(() => expect(sent.some(s => s.method === 'POST')).toBe(true));
    const post = sent.find(s => s.method === 'POST');
    expect(JSON.parse(post?.body ?? '{}')).toEqual({ day: '2026-12-14', words: 'made-up new deed' });
  });

  it('draws only the held sentence when held', async () => {
    serve(true);
    render(<Worship signedIn />);
    await waitFor(() => expect(screen.getByTestId('worship-times-held').textContent).toContain('made-up held sentence'));
    expect(screen.queryByTestId('worship-method')).toBeNull();
  });
});
