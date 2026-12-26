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
//  G65: a topic of duas from the kept selection, and one dua in made-up placeholder words (no real dua text anywhere)
const DUA_TOPICS = [{ topic_id: 'mu-topic', topic: 'made-up topic of duas', scholar: 'A Made-up Scholar' }];
const ONE_DUA = { dua_id: 'hisn:7', arabic: 'made-up placeholder text', english: null, source: 'Sunnah.com',
  reference: 'Hisn al-Muslim 7 (hisn:7)', credit: 'Sunnah.com', link: 'https://made-up.example/hisn:7' };
let duasBody: object = DUAS;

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
    else if (url.startsWith('/api/v1/qep/worship/duas')) body = url.includes('dua_topic=mu-topic')
      ? { ...duasBody, duas: [ONE_DUA] } : duasBody;
    else if (url.startsWith('/api/v1/qep/worship/guidance')) body = GUIDANCE;
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return sent;
}

describe('Worship (G50, W1913)', () => {
  afterEach(() => { vi.unstubAllGlobals(); duasBody = DUAS; });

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

  it('G158 (FU-2857) shows the published figures read beside ours, says where they differ, and calculates with ours only', async () => {
    const had = TIMES.methods[0];
    const read = (applies: string, isha: number, said: string) => ({ whose: 'made-up page', own_page: false, read_on: '2026-12-23', read_by: 'made-up reader', applies, isha_minutes: isha, said });
    TIMES.methods[0] = { ...had, published: { row: 'made-up-row', said: 'made-up not read', own_page_read: false,
      read: [read('all year', 90, 'made-up same'), read('made-up month', 120, 'made-up different')] } } as typeof had;
    try {
      serve(false);
      render(<Worship signedIn />);
      await waitFor(() => expect(screen.getByTestId('worship-on-device')).toBeTruthy());
      expect(screen.queryByTestId('worship-published')).toBeNull();
      fireEvent.change(screen.getByTestId('worship-method'), { target: { value: 'mwl' } });
      const said = screen.getByTestId('worship-published').textContent ?? '';
      expect(said).toContain('made-up not read');
      expect(said).toContain('made-up month: Isha 120 minutes after Maghrib (made-up page, read on 2026-12-23 by made-up reader): made-up different');
      expect(screen.getByTestId('worship-method').textContent).not.toMatch(/120/);
    } finally { TIMES.methods[0] = had; }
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

  it('G65: shows a chosen topic\'s dua word for word with its reference, credit and link, the English held back', async () => {
    const sent = serve(false);
    duasBody = { ...DUAS, duas_said: 'made-up ready', dua_topics: DUA_TOPICS, english_said: 'made-up english held', dua_drafts: [] };
    render(<Worship signedIn />);
    await waitFor(() => expect(screen.getByTestId('worship-dua-topic')).toBeTruthy());
    fireEvent.change(screen.getByTestId('worship-dua-topic'), { target: { value: 'mu-topic' } });
    await waitFor(() => expect(screen.getByTestId('worship-dua').textContent).toContain('made-up placeholder text'));
    expect(sent.some(s => s.url.includes('dua_topic=mu-topic'))).toBe(true);
    expect(screen.getByTestId('worship-dua-credit').textContent).toBe('Hisn al-Muslim 7 (hisn:7), from Sunnah.com');
    expect(screen.getByTestId('worship-dua-credit').querySelector('a')?.getAttribute('href')).toBe('https://made-up.example/hisn:7');
    expect(screen.getByTestId('worship-duas-english').textContent).toBe('made-up english held');
  });

  it('G65 rider: a review account sees a dua awaiting scholar approval, labelled, with the English beside the Arabic as sent', async () => {
    serve(false);
    duasBody = { ...DUAS, duas_said: 'made-up no approved topic', english_said: 'made-up english for review accounts only',
      dua_topics: [{ topic_id: 'mu-topic', topic: 'made-up topic of duas', scholar: '', awaiting: 'awaiting scholar approval' }], dua_drafts: [] };
    const awaitingDua = { ...ONE_DUA, english: 'made-up english placeholder', awaiting: 'awaiting scholar approval' };
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      let body: object = {};
      if (url === '/api/v1/qep/worship/prayer-times') body = TIMES;
      else if (url === '/api/v1/qep/worship/deeds') body = DEEDS;
      else if (url.startsWith('/api/v1/qep/worship/duas')) body = url.includes('dua_topic=mu-topic') ? { ...duasBody, duas: [awaitingDua] } : duasBody;
      else if (url.startsWith('/api/v1/qep/worship/guidance')) body = GUIDANCE;
      return { ok: true, status: 200, statusText: '', json: async () => body } as unknown as Response;
    }));
    render(<Worship signedIn />);
    await waitFor(() => expect(screen.getByTestId('worship-dua-topic')).toBeTruthy());
    expect(screen.getByTestId('worship-dua-topic').textContent).toContain('made-up topic of duas, awaiting scholar approval');
    fireEvent.change(screen.getByTestId('worship-dua-topic'), { target: { value: 'mu-topic' } });
    await waitFor(() => expect(screen.getByTestId('worship-dua-awaiting').textContent).toBe('awaiting scholar approval'));
    expect(screen.getByTestId('worship-dua').textContent).toContain('made-up placeholder text');
    expect(screen.getByTestId('worship-dua-english').textContent).toBe('made-up english placeholder');
    expect(screen.getByTestId('worship-duas-english').textContent).toBe('made-up english for review accounts only');
  });

  it('draws only the held sentence when held', async () => {
    serve(true);
    render(<Worship signedIn />);
    await waitFor(() => expect(screen.getByTestId('worship-times-held').textContent).toContain('made-up held sentence'));
    expect(screen.queryByTestId('worship-method')).toBeNull();
  });
});
