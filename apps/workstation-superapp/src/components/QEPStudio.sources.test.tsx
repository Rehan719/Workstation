// W1723 (merged round M04: W1723, W1725, W1726) — the studio's new lines, rendered against its routes' own answers
// (QEPStudio.fixture.json, recaptured on the built tree by w1723_capture_studio.py; the Quran cache planted with made-up
// placeholders, so no Quran text, surah name or translation is kept). The reader and the review card say the credit
// the register rows give, the review card says the source's juz and page with their basis, and the recall block says
// the figures are shown for this check and not stored - every line in the answer's words. Kept in its own file so
// W1073's nine cases stay as test_w1073 counts them.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './QEPStudio.fixture.json';
import { QEPStudio } from './QEPStudio';

vi.mock('./HifzPractice', () => ({ HifzPractice: () => <p>memorisation practice stand-in</p> }));

type Answer = { status: number; body: unknown };
const UID = captured.uid;

function serve(lesson?: Answer) {
  const fixed: Record<string, Answer> = {
    '/api/v1/auth/me': captured.me,
    '/api/v1/qep/suwar': captured.suwar,
    '/api/v1/qep/status': captured.status,
    '/api/v1/qep/translation/status': captured.translation_status,
    [`/api/v1/qep/hifz/progress/${UID}`]: captured.progress_after,
    [`/api/v1/qep/gamification/${UID}`]: captured.gamification,
    '/api/v1/qep/surah/1': captured.surah_1,
    '/api/v1/qep/ayah/1/2': captured.ayah_1_2,
    '/api/v1/qep/tajweed/analyse': captured.recalled,
    '/api/v1/qep/tajweed/lesson': lesson ?? captured.lesson,
  };
  const sent: { url: string; body?: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const a = fixed[url] ?? { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}

const press = (name: string) => fireEvent.click(screen.getByRole('button', { name }));

describe('QEPStudio: each line about where a verse comes from is the answer\'s (W1723, W1725, W1726)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('says the credit of the surah it read', async () => {
    serve();
    render(<QEPStudio />);
    await waitFor(() => expect(screen.getAllByRole('option').length).toBe(2));
    press('Read');
    await waitFor(() => expect(screen.getByTestId('reader-credit').textContent).toBe(captured.surah_1.body.credit));
  });

  it('says a due verse\'s credit and the source\'s juz and page with their basis', async () => {
    serve();
    render(<QEPStudio />);
    await waitFor(() => expect(screen.getByRole('button', { name: '1:2' })).toBeTruthy());
    press('1:2');
    const a = captured.ayah_1_2.body;
    await waitFor(() => expect(screen.getByTestId('review-credit').textContent).toBe(a.credit));
    expect(screen.getByTestId('review-juz-page').textContent).toBe(`juz ${a.juz} · page ${a.page} · ${a.juz_page_basis}`);
  });

  it('says a compared recollection\'s figures are shown for that check and not stored', async () => {
    const sent = serve();
    const { container } = render(<QEPStudio />);
    await waitFor(() => expect(screen.getByRole('button', { name: '1:2' })).toBeTruthy());
    press('1:2');
    await waitFor(() => expect(screen.getByTestId('review-credit')).toBeTruthy());
    fireEvent.change(container.querySelector('textarea[dir="rtl"]') as HTMLTextAreaElement,
      { target: { value: captured.recall_ask.recited_text } });
    press('Compare with the authentic text');
    await waitFor(() => expect(screen.getByTestId('recall-not-stored').textContent).toBe(captured.recalled.body.stored_basis));
    expect(sent.find(x => x.url === '/api/v1/qep/tajweed/analyse')!.body).toEqual(captured.recall_ask);
  });

  // review 1 (W1723, the Owner's ruling of 2026-11-28): a verse a lesson names is drawn only under a published lesson
  // and only when the server checked it byte for byte. The verse is made-up abjad letters built from char codes.
  it('draws a lesson\'s named verse only once the lesson is approved and only when it was checked', async () => {
    const verse = String.fromCharCode(0x062B, 0x0636, 0x0638);
    const passage = (ref: string, checked: boolean) => ({ ref, passage_id: `quran-uthmani/hafs-an-asim/${ref}`,
      text_arabic: verse + ref, byte_checked: checked, credit: 'the credit the answer gives' });
    const base = captured.lesson.body;
    const withheld = { status: 200, body: { ...base, example_passages: [passage('1:2', true)] } };
    serve(withheld);
    const first = render(<QEPStudio />);
    press('Generate');
    await waitFor(() => expect(screen.getByTestId('qep-lesson-withheld')).toBeTruthy());
    expect(screen.queryAllByTestId('qep-lesson-passage').length).toBe(0);
    first.unmount();
    vi.unstubAllGlobals();
    const approved = { status: 200, body: { ...base, lesson_plan: 'an approved outline naming 1:2 and 1:4',
      review_state: 'approved', scholar_reviewed: true, withheld_note: null,
      example_passages: [passage('1:2', true), passage('1:4', false)] } };
    serve(approved);
    render(<QEPStudio />);
    press('Generate');
    await waitFor(() => expect(screen.getAllByTestId('qep-lesson-passage').length).toBe(1));
    const shown = screen.getByTestId('qep-lesson-passage');
    expect(shown.querySelector('p[dir="rtl"]')!.textContent).toBe(verse + '1:2');
    expect(shown.textContent).toContain('1:2 · the credit the answer gives');
  });
});
