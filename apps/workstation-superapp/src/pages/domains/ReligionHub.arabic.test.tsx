// F02 (W1971; the row W1809 found) - the religion hub's research results show sourced Arabic that a screen reader's
// synthesised voice would read: the tafsir tool's Arabic is aria-hidden, labelled just before with its passage and where
// the human recitation is (the Quran studio, on this hub's QEP Flagship tab), and no Arabic is left anywhere a screen
// reader reads. Rendered with the real hub and tools against the schools route's answer (ReligionHub.fixture.json,
// W1027's capture); the tafsir answer is a made-up one, its Arabic made-up abjad letters built from char codes.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import { holdsArabicScript } from '../../lib/arabicVoice';
import captured from './ReligionHub.fixture.json';
import { ReligionHub } from './ReligionHub';

const AR = (n: number) => String.fromCharCode(0x0628 + (n % 4), 0x062A, 0x062B);   // made-up abjad letters
const WHERE = ' (both in the Quran Education Platform, on this hub\'s QEP Flagship tab)';

function voiced(root: HTMLElement): string[] {
  const out: string[] = [];
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (!n.parentElement?.closest('[aria-hidden="true"]')) out.push(n.textContent ?? '');
  }
  return out;
}

function serve(reference: string) {
  vi.spyOn(axios, 'get').mockImplementation(async () => ({ status: 200, data: captured.schools }) as never);
  vi.spyOn(axios, 'post').mockImplementation(async () => ({ status: 200, data: {
    tafsir: 'Made-up study notes.', reference, arabic_text: `${AR(1)} ${AR(2)}`, arabic_source: 'a made-up source',
  } }) as never);
  vi.stubGlobal('fetch', vi.fn(async (url: string) => (
    { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) })));
}

async function tafsir(reference: string): Promise<{ root: HTMLElement; label: string }> {
  serve(reference);
  const { container } = render(<MemoryRouter initialEntries={['/religion?tab=tafsir']}><AdaptiveUIProvider><ReligionHub /></AdaptiveUIProvider></MemoryRouter>);
  fireEvent.click(screen.getByRole('button', { name: /Generate tafsir/ }));
  await waitFor(() => expect(screen.getByText(`${AR(1)} ${AR(2)}`)).toBeTruthy());
  const nodes = Array.from(container.querySelectorAll('[lang="ar"]'));
  expect(nodes).toHaveLength(1);
  expect(nodes[0].getAttribute('aria-hidden')).toBe('true');
  expect(voiced(container).filter(holdsArabicScript)).toEqual([]);
  const label = nodes[0].previousElementSibling;
  expect(label?.getAttribute('data-testid')).toBe('arabic-label');
  return { root: container, label: label?.textContent ?? '' };
}

describe('ReligionHub: the tafsir\'s sourced Arabic is hidden from a synthesised voice (F02, W1971)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('labels one verse by its passage and points to the human recitation on the QEP Flagship tab', async () => {
    const { label } = await tafsir('Surah 2:1');
    expect(label).toBe('The Arabic of surah 2, ayah 1, from its sourced edition, is not read aloud here by a synthesised '
      + 'voice; to hear it, a human reciter\'s recitation plays with "Listen to a reference recitation", shown with a verse '
      + `opened for review under the Hifz heading or practised under "Hidden verse"${WHERE}.`);
    expect(holdsArabicScript(label)).toBe(false);
  });

  it('labels a range of verses by its first and last ayah', async () => {
    const { label } = await tafsir(`Surah 2:1${String.fromCharCode(0x2013)}3`);
    expect(label.startsWith('The Arabic of surah 2, ayahs 1 to 3, from its sourced edition,')).toBe(true);
    expect(label).toContain('"Listen to a reference recitation"');
  });

  //  G184 review 2 - for a reader the text is not shown to, the page gave a second reason that was not so
  it('says that the Arabic is here and not shown, once, and not that it was not read', async () => {
    const HELD = 'made-up: here and not shown yet';
    serve('Surah 2:1');
    vi.spyOn(axios, 'post').mockImplementation(async () => ({ status: 200, data: {
      tafsir: 'Made-up study notes.', reference: 'Surah 2:1', arabic_text: null, arabic_source: HELD, arabic_held: HELD } }) as never);
    render(<MemoryRouter initialEntries={['/religion?tab=tafsir']}><AdaptiveUIProvider><ReligionHub /></AdaptiveUIProvider></MemoryRouter>);
    fireEvent.click(screen.getByRole('button', { name: /Generate tafsir/ }));
    await waitFor(() => expect(screen.getByTestId('tafsir-arabic-held').textContent).toBe(HELD));
    expect(document.body.textContent?.split(HELD).length).toBe(2);
    expect(document.body.textContent).not.toContain('was not read from its source');
  });
});
