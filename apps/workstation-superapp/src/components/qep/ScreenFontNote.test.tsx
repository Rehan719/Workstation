// G184 (FU-3541) - the line on what a device may leave out of a verse: beside a verse whatever the answer says of a scholar's
// confirmation, not where nothing is drawn, and above a scholar's decision on the edition, with what that act is of. The verses
// are placeholders; the review panel is given its fixture's own answers, the item's key changed.
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { MemorisationPractice } from '../../pages/children/MemorisationPractice';
import kids from '../../pages/children/ChildrenScreens.fixture.json';
import { MemoryRouter } from 'react-router-dom';
import { QuotedText } from './QuotedText';
import { CONFIRMS_THE_FILE, CONFIRMS_THE_SIGNS, EDITION_CHOICES, EDITION_FILE, EDITION_KEY, FONT_NOTE, SIGNS_KEY } from './ScreenFontNote';
import captured from './ScholarReviewPanel.fixture.json';
import ScholarReviewPanel from './ScholarReviewPanel';

const saved = vi.hoisted(() => vi.fn());
vi.mock('../../lib/download', () => ({ downloadExport: saved }));
vi.mock('./ChildrenApprovalPack', () => ({ ChildrenApprovalPack: () => <p>stand-in</p> }));

function serve(answers: Record<string, unknown>) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const k = Object.keys(answers).find(a => url.startsWith(a));
    return { ok: !!k, status: k ? 200 : 404, statusText: '', json: async () => (k ? answers[k] : { detail: 'not served here' }) } as unknown as Response;
  }));
}
const quote = (arabic: string | null, more = {}) => ({ '/api/v1/quran/quotes': { quotes: [{ reference: '1:1:1-2', surah: 1, ayah: 1,
  first_word: 1, last_word: 2, arabic, withheld: arabic ? null : 'made-up: withheld' }], dataset_pinned: true, source: null, ...more } });

describe('the line on what this device may leave out', () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

  it('stands beside a quote, confirmed by a scholar or not, and not where the quote is withheld', async () => {
    for (const more of [{}, { not_confirmed: null, confirmed: 'A scholar confirmed this edition (made up).' }]) {
      serve(quote('made-up words', more));
      render(<QuotedText text={'See {{quran:1:1:1-2}}.'} />);
      await waitFor(() => expect(screen.getByTestId('screen-font-note').textContent).toBe(FONT_NOTE));
      cleanup();
    }
    serve(quote(null));
    render(<QuotedText text={'See {{quran:1:1:1-2}}.'} />);
    await screen.findByTestId('qep-quote-withheld');
    expect(screen.queryByTestId('screen-font-note')).toBeNull();
  });

  it('stands under the verse on a child\'s page', async () => {
    serve({ [kids.open.memorisation.url]: kids.open.memorisation.body });
    render(<MemoryRouter initialEntries={['/children/memorisation-practice?surah=1&ayah=2']}><MemorisationPractice /></MemoryRouter>);
    await screen.findByTestId('memorisation-shown');
    expect(screen.getByTestId('screen-font-note').textContent).toBe(FONT_NOTE);
  });

  it('stands above a scholar\'s decision on the edition, with what is confirmed, and not on another item', async () => {
    const item = captured.queue_one.body.items[0];
    serve({ '/api/v1/scholar-review/status': captured.status_one.body, '/api/v1/scholar-review/queue': { ...captured.queue_one.body,
      items: [item, { ...item, content_key: `${EDITION_KEY}made-up` }] } });
    render(<ScholarReviewPanel />);
    await waitFor(() => expect(screen.getAllByTestId('scholar-item').length).toBe(2));
    const [other, edition] = screen.getAllByTestId('scholar-item');
    expect(other.querySelector('[data-testid="edition-act-note"]')).toBeNull();
    const note = edition.querySelector('[data-testid="edition-act-note"]') as HTMLElement;
    expect(note.textContent).toBe(FONT_NOTE + CONFIRMS_THE_FILE);
    //  review 2 - the whole file to read, a refusal said, and how a yes is taken back
    expect(edition.textContent).toContain(EDITION_CHOICES);
    expect(other.querySelector('[data-testid="edition-file"]')).toBeNull();
    saved.mockRejectedValueOnce(new Error('made-up refusal'));
    fireEvent.click(screen.getByRole('button', { name: /Download the whole file, with its publisher/ }));
    await waitFor(() => expect(screen.getByTestId('edition-file-refused').textContent).toContain('made-up refusal'));
    expect(saved.mock.calls[0][0]).toBe(EDITION_FILE);
    for (const b of Array.from(edition.querySelectorAll('button'))) {
      expect(note.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
  });

  //  review 2 - room for a second question (how the signs are drawn), which is neither the file's nor opens it
  it('says of a question on how the signs are drawn that it is that, and not the file', async () => {
    const item = captured.queue_one.body.items[0];
    const screened = { flags: [], sources: [], automated: 'made up', not_a_review: 'made up' };
    serve({ '/api/v1/scholar-review/status': captured.status_one.body, '/api/v1/scholar-review/queue': { ...captured.queue_one.body,
      items: [item, { ...item, content_key: SIGNS_KEY }, { ...item, content_key: `${EDITION_KEY}made-up` }],
      screens: { [item.content_key]: screened, [`${EDITION_KEY}made-up`]: screened } } });
    render(<ScholarReviewPanel />);
    await waitFor(() => expect(screen.getAllByTestId('edition-act-note').length).toBe(2));
    const [other, signs, file] = screen.getAllByTestId('scholar-item');
    expect(signs.querySelector('[data-testid="edition-act-note"]')?.textContent).toBe(FONT_NOTE + CONFIRMS_THE_SIGNS);
    expect(signs.querySelector('[data-testid="edition-file"]')).toBeNull();
    expect(file.querySelector('[data-testid="edition-file"]')).toBeTruthy();
    expect(other.textContent).toContain('No source is named by this item.');       // the edition's statement names its own
    expect(file.textContent).not.toContain('No source is named by this item.');
  });
});
