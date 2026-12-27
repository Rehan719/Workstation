// G184 - the five places that draw the Uthmani text, given what their routes answer while the Owner's file is pinned: each
// says who is credited, that a scholar has yet to confirm the edition, and (but on a child's page) links to the publisher's
// page; the studio lists chapters by number when no names are here, and names no other source of the text. Without the
// file's fields nothing of this is drawn. The verses are the fixtures' placeholders; the credit is a made-up copy of the
// shape test_g184_pinned_quran.py reads from the routes.
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import studio from '../QEPStudio.fixture.json';
import kids from '../../pages/children/ChildrenScreens.fixture.json';
import hub from '../../pages/domains/QEPReligionHub.fixture.json';
import { MemorisationPractice } from '../../pages/children/MemorisationPractice';
import { TeachingAids } from '../../pages/children/TeachingAids';
import { QEPReligionHub } from '../../pages/domains/QEPReligionHub';
import hifz from '../HifzPractice.fixture.json';
import { HifzPractice } from '../HifzPractice';
import { QEPStudio } from '../QEPStudio';
import { HELD_STILL } from './PinnedTextNote';
import { NOT_CONFIRMED, QuotedText } from './QuotedText';

vi.mock('./QEPIntelligence', () => ({ default: () => <p>stand-in</p> }));
vi.mock('../QepDonorStatement', () => ({ default: () => <p>stand-in</p> }));
vi.mock('./ScholarReviewPanel', () => ({ default: () => <p>stand-in</p> }));

const PAGE = 'https://tanzil.net/docs/text_license';
const NOTE = 'A scholar has yet to confirm this edition for this platform.';
const FILED = {
  source: "the Tanzil Project's text, from the file kept with this platform", source_link: PAGE, edition_confirmed: false,
  edition_note: NOTE, names_basis: 'made-up: the names are from elsewhere',
  credit: `Tanzil Project (${PAGE})\nmade-up notice; A scholar has yet to confirm this edition for this platform`,
};
const UID = studio.uid;

function serve(answers: Record<string, unknown>) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const body = answers[url];
    const status = body === undefined ? 404 : 200;
    return { ok: status === 200, status, statusText: '', json: async () => body ?? { detail: `not served here: ${url}` } } as unknown as Response;
  }));
}

function studioAnswers(filed: boolean) {
  return {
    '/api/v1/auth/me': studio.me.body, '/api/v1/qep/status': studio.status.body,
    '/api/v1/qep/translation/status': studio.translation_status.body,
    [`/api/v1/qep/hifz/progress/${UID}`]: studio.progress_after.body, [`/api/v1/qep/gamification/${UID}`]: studio.gamification.body,
    '/api/v1/qep/suwar': filed ? {
      suwar: [1, 2].map(number => ({ number, name_arabic: null, name_transliteration: null, name_english: null, ayah_count: 7, revelation_type: '' })),
      total: 2, source: null, names_basis: 'made-up: no names are kept', arabic_from: FILED.source } : studio.suwar.body,
    '/api/v1/qep/surah/1': filed ? { ...studio.surah_1.body, ...FILED } : studio.surah_1.body,
  };
}

const one = (text: string) => expect(document.body.textContent?.split(text).length).toBe(2);
const linked = () => expect(screen.getByRole('link', { name: PAGE }).getAttribute('href')).toBe(PAGE);

describe('G184: the text from the pinned file is credited, linked and said not yet confirmed', () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

  it('the studio: its source line, the chapters by number, the credit once, the link', async () => {
    serve(studioAnswers(true));
    render(<QEPStudio />);
    await waitFor(() => expect(screen.getByTestId('reader-arabic-from').textContent).toContain('made-up: no names are kept'));
    expect(screen.getAllByRole('option').map(o => o.textContent)).toEqual(expect.arrayContaining(['Surah 1 (7 ayaat)', 'Surah 2 (7 ayaat)']));
    expect(document.body.textContent).not.toMatch(/null|Arabic text from alquran/);
    fireEvent.click(screen.getByRole('button', { name: 'Read' }));
    await waitFor(() => expect(screen.getByTestId('reader-credit').textContent).toBe(FILED.credit));
    expect(screen.getByTestId('pinned-text-note').textContent).toContain(FILED.names_basis);
    linked();
  });

  it('the studio without the file: as it was', async () => {
    serve(studioAnswers(false));
    render(<QEPStudio />);
    await waitFor(() => expect(screen.getByRole('option', { name: '1. Placeholder One (7 ayaat)' })).toBeTruthy());
    expect(document.body.textContent).toContain('Arabic text from alquran.cloud (constitutional source) — never AI-generated.');
    fireEvent.click(screen.getByRole('button', { name: 'Read' }));
    await waitFor(() => expect(screen.getByTestId('reader-credit')).toBeTruthy());
    expect(screen.queryByTestId('pinned-text-note')).toBeNull();
    expect(screen.queryByTestId('reader-arabic-from')).toBeNull();
  });

  it('the hub: the credit, the names\' source and the link', async () => {
    serve({ '/api/v1/qep/ayah/2/1': { ...(hub.verse.body as object), ...FILED } });
    render(<MemoryRouter initialEntries={['/qep']}><QEPReligionHub /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('coach-credit').textContent).toBe(FILED.credit));
    expect(screen.getByTestId('pinned-text-note').textContent).toContain(FILED.names_basis);
    linked();
  });

  it('the hidden-verse practice: the credit and the link', async () => {
    serve({ [`/api/v1/qep/hifz/portions/${hifz.uid}`]: hifz.plan.body, '/api/v1/qep/hifz/practice/1/1': { ...hifz.hidden_1_1.body, ...FILED } });
    render(<HifzPractice uid={hifz.uid} />);
    fireEvent.click(screen.getByRole('button', { name: 'Begin' }));
    await waitFor(() => expect(screen.getByTestId('hifz-hidden-credit').textContent).toBe(FILED.credit));
    linked();
  });

  it('a child\'s practice and the sheet: the credit with the note once, no link out', async () => {
    serve({ [kids.open.memorisation.url]: { ...kids.open.memorisation.body, ...FILED } });
    render(<MemoryRouter initialEntries={['/children/memorisation-practice?surah=1&ayah=2']}><MemorisationPractice /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('pinned-text-note').textContent).toContain('made-up notice'));
    one('A scholar has yet to confirm');
    expect(screen.queryByRole('link', { name: PAGE })).toBeNull();
    cleanup();
    serve({ [kids.open.sheet.url]: { ...kids.open.sheet.body, ...FILED } });
    render(<MemoryRouter initialEntries={['/children/teaching-aids?surah=1&from=2&to=3']}><TeachingAids /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('pinned-text-note').textContent).toContain('made-up notice'));
    one('A scholar has yet to confirm');
    expect(screen.queryByRole('link', { name: PAGE })).toBeNull();
  });

  // The text here and not shown to this reader: a 423 with the server's one sentence (pinned_text.HELD, which
  // test_g184_pinned_quran.py reads from the same routes). Each page says it once, as the server says it, and says neither
  // that something failed nor that the text could not be read, and draws no Arabic.
  const HELD = 'The Arabic is here but is not shown until a scholar has confirmed this edition.';
  function hold(urls: string[], answers: Record<string, unknown> = {}) {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const held = urls.includes(url);
      const body = held ? { detail: HELD } : answers[url];
      const status = held ? 423 : body === undefined ? 404 : 200;
      return { ok: status === 200, status, statusText: '', json: async () => body ?? { detail: `not served here: ${url}` } } as unknown as Response;
    }));
  }
  const plainly = (at: Element | null | undefined) => {
    expect(at?.textContent).toBe(HELD);
    expect(document.body.textContent).not.toMatch(/HTTP 423|could not be (read|retrieved)|was not read|unavailable\b.*verse|verse unavailable/i);
  };

  it('held: the studio says it in the reader, and its list names no source of a text not shown', async () => {
    hold(['/api/v1/qep/surah/1'], { ...studioAnswers(false),
      '/api/v1/qep/suwar': { ...(studio.suwar.body as object), names_basis: 'made-up', arabic_held: HELD } });
    render(<QEPStudio />);
    await waitFor(() => expect(screen.getByTestId('reader-arabic-held').textContent).toBe(HELD));
    expect(document.body.textContent).not.toMatch(/Arabic text(:| from)/);
    fireEvent.click(screen.getByRole('button', { name: 'Read' }));
    await waitFor(() => expect(document.body.textContent?.split(HELD).length).toBe(3));   // under the heading, and where the verses would be
    expect(document.body.textContent).not.toMatch(/HTTP 423|was not read/);
    expect(screen.queryByTestId('reader-credit')).toBeNull();
  });

  it('held: the hub says it where the verse would be', async () => {
    hold(['/api/v1/qep/ayah/2/1']);
    render(<MemoryRouter initialEntries={['/qep']}><QEPReligionHub /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('coach-no-verse').textContent).toBe(HELD));
    plainly(screen.getByTestId('coach-no-verse'));
    expect(screen.getByText('verse not shown')).toBeTruthy();
    expect(screen.queryByTestId('coach-credit')).toBeNull();
  });

  it('held: the hidden-verse practice says it', async () => {
    hold(['/api/v1/qep/hifz/practice/1/1'], { [`/api/v1/qep/hifz/portions/${hifz.uid}`]: hifz.plan.body });
    render(<HifzPractice uid={hifz.uid} />);
    fireEvent.click(screen.getByRole('button', { name: 'Begin' }));
    plainly(await screen.findByText(HELD));
  });

  it('held: a child\'s practice and the sheet say it, and draw nothing else of the tool', async () => {
    hold([kids.open.memorisation.url]);
    render(<MemoryRouter initialEntries={['/children/memorisation-practice?surah=1&ayah=2']}><MemorisationPractice /></MemoryRouter>);
    await waitFor(() => one(HELD));
    expect(screen.queryByTestId('memorisation-shown')).toBeNull();
    cleanup();
    hold([kids.open.sheet.url]);
    render(<MemoryRouter initialEntries={['/children/teaching-aids?surah=1&from=2&to=3']}><TeachingAids /></MemoryRouter>);
    await waitFor(() => one(HELD));
    expect(screen.queryByTestId('sheet-verse')).toBeNull();
  });

  //  review 2 - the words shared by two verses are the file's words too, and were drawn with no source beside them
  it('similar verses: the credit and the link stand with the pairs', async () => {
    serve({ [`/api/v1/qep/hifz/portions/${hifz.uid}`]: hifz.plan.body, '/api/v1/qep/hifz/similar?surahs=112': { ...hifz.similar_112.body, ...FILED } });
    render(<HifzPractice uid={hifz.uid} />);
    fireEvent.change(screen.getByLabelText('Surahs to compare'), { target: { value: '112' } });
    fireEvent.click(screen.getByRole('button', { name: 'Compare' }));
    await waitFor(() => expect(screen.getByTestId('hifz-similar').textContent).toContain('made-up notice'));
    linked();
  });

  //  review 2 - a due verse of a learner the text is not shown to: they had no way to record a review of it
  it('held: a due verse can still be reviewed from the learner\'s own copy, and the page says what is still theirs', async () => {
    const due = { ...studio.progress_after.body, due_today: 1, due_refs: ['1:2'] };
    const sent: string[] = [];
    const done = { new_interval_days: 1, next_review_date: '2026-12-28', xp_awarded: 0 };
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      if (init?.method === 'POST') sent.push(`${url} ${init.body}`);
      const held = url === '/api/v1/qep/ayah/1/2' || url === '/api/v1/qep/surah/1';
      const body = held ? { detail: HELD } : { ...studioAnswers(false), [`/api/v1/qep/hifz/progress/${UID}`]: due,
        '/api/v1/qep/hifz/review': done }[url];
      const status = held ? 423 : body === undefined ? 404 : 200;
      return { ok: status === 200, status, statusText: '', json: async () => body ?? { detail: `not served here: ${url}` } } as unknown as Response;
    }));
    render(<QEPStudio />);
    fireEvent.click(await screen.findByRole('button', { name: '1:2' }));
    const card = await screen.findByTestId('review-held');
    expect(card.textContent).toContain(HELD_STILL);
    expect(card.querySelector('[lang="ar"]')).toBeNull();
    fireEvent.click(within(card).getByRole('button', { name: '4' }));
    await waitFor(() => expect(card.textContent).toContain('next review in 1 day(s)'));
    expect(sent).toEqual([expect.stringContaining('/api/v1/qep/hifz/review {')]);
    expect(JSON.parse(sent[0].slice(sent[0].indexOf('{')))).toMatchObject({ ayah_ref: '1:2', quality: 4 });
    fireEvent.click(screen.getByRole('button', { name: 'Read' }));
    await waitFor(() => expect(screen.getAllByTestId('held-still').length).toBe(2));
  });

  it('no source of the text is named before the list of surahs is read, nor when it is refused', async () => {
    let answer: (v: unknown) => void = () => undefined;
    const waits = new Promise(r => { answer = r; });
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (url !== '/api/v1/qep/suwar') return { ok: false, status: 404, statusText: '', json: async () => ({ detail: 'not here' }) } as unknown as Response;
      await waits;
      return { ok: false, status: 423, statusText: '', json: async () => ({ detail: HELD }), text: async () => JSON.stringify({ detail: HELD }) } as unknown as Response;
    }));
    render(<QEPStudio />);
    await screen.findByText('Reading where the Arabic text is from…');
    expect(document.body.textContent).not.toContain('Arabic text from alquran.cloud');
    answer(null);
    await screen.findByText(/The list of surahs was not read, so the source/);
    expect(document.body.textContent).not.toContain('Arabic text from alquran.cloud');
  });
});

//  the scholar's one dated act is said beside an AI's quote too; no sentence at all is drawn as not confirmed
describe('a quote says who confirmed the text', () => {
  const DATED = 'A scholar confirmed this edition for this platform on 2026-12-28.';
  it.each([[{ not_confirmed: null, confirmed: DATED }, DATED], [{ not_confirmed: null, confirmed: null }, NOT_CONFIRMED]])('%o', async (said, drawn) => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: '', json: async () => ({
      quotes: [{ reference: '1:1:1-2', surah: 1, ayah: 1, first_word: 1, last_word: 2, arabic: 'made-up words', withheld: null }],
      dataset_pinned: true, source: null, ...said }) }) as unknown as Response));
    render(<QuotedText text={'See {{quran:1:1:1-2}}.'} />);
    await waitFor(() => expect(screen.getByTestId('qep-quote-not-confirmed').textContent).toBe(` [${drawn}]`));
  });
});
