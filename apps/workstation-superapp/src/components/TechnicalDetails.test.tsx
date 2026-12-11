// W1257 - THE PLAIN-LANGUAGE VIEW, rendered. One "Show technical details" setting: off unless the person turns it on,
// remembered in this browser, and followed at once by every <Technical> wrapper wherever it is; a page says the same
// thing in plain words beside it. A lens heading in a reply is said in plain words, its name shown only with the details
// on; the quality bar is said in plain words. Made-up labels stand in for the pages' own (each page's test reads its).
import { act, fireEvent, render, screen } from '@testing-library/react';
import React, { startTransition, useEffect, useLayoutEffect, useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { TECHNICAL_DETAILS_KEY, Technical, TechnicalDetailsToggle, readTechnicalDetails, setTechnicalDetails } from './TechnicalDetails';
import { RichText } from './RichText';
import { LENS_GLOSS, lensOf, qualityBarPlain } from '../lib/plainWords';

const POLLING = 'polling every 10s — live SSE unavailable (auth mode or stream error)';
const FLOOR = 'Deterministic floor active';
const toggle = () => screen.getByRole('switch', { name: 'Show technical details' });

//  two parts of a page, each with its plain words and its technical label
const Page: React.FC = () => (
  <div>
    <TechnicalDetailsToggle />
    <section><p>Updates every 10 seconds.</p><Technical><span>{POLLING}</span></Technical></section>
    <section><p>No AI model is connected yet; answers come from built-in rules.</p><Technical><span>{FLOOR}</span></Technical></section>
  </div>
);

//  W479 - a label drawn after an answer that arrived outside act, as a page draws its status, on a slow machine: drawn
//  in a non-sync lane (a transition, so that no earlier click makes it sync) by a commit that outlasts React's 5 ms
//  slice, so React yields and runs passive effects in a later task. A fast machine runs them in the same task, and
//  the gap the test below needs never opens.
const Late: React.FC = () => {
  const [shown, setShown] = useState(false);
  useEffect(() => { void Promise.resolve().then(() => startTransition(() => setShown(true))); }, []);
  useLayoutEffect(() => { if (shown) { const t = performance.now(); while (performance.now() - t < 20) { /* slow */ } } }, [shown]);
  return shown ? <Technical><span>{FLOOR}</span></Technical> : null;
};

describe('the plain-language view', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    act(() => { setTechnicalDetails(false); });
    window.localStorage.clear();
  });

  it('is what a person sees first: the technical labels are hidden and the plain words are shown', () => {
    render(<Page />);
    expect(readTechnicalDetails()).toBe(false);
    expect(toggle().getAttribute('aria-checked')).toBe('false');
    expect(screen.getByText('Updates every 10 seconds.')).toBeTruthy();
    expect(screen.getByText('No AI model is connected yet; answers come from built-in rules.')).toBeTruthy();
    expect(screen.queryByText(FLOOR)).toBeNull();
    expect(document.body.textContent).not.toContain('SSE');
  });

  it('one switch shows every technical label on the page, beside the plain words, and hides them all again', () => {
    render(<Page />);
    fireEvent.click(toggle());
    expect(toggle().getAttribute('aria-checked')).toBe('true');
    expect(screen.getByText(FLOOR)).toBeTruthy();
    expect(screen.getByText(POLLING)).toBeTruthy();
    expect(screen.getByText('Updates every 10 seconds.')).toBeTruthy();
    fireEvent.click(toggle());
    expect(toggle().getAttribute('aria-checked')).toBe('false');
    expect(screen.queryByText(FLOOR)).toBeNull();
    expect(screen.queryByText(POLLING)).toBeNull();
  });

  it('is one setting for the whole app: the switch in one part moves a label in another part at once', () => {
    render(<TechnicalDetailsToggle />);
    render(<Technical><span>stream connected (SSE)</span></Technical>);
    expect(screen.queryByText('stream connected (SSE)')).toBeNull();
    fireEvent.click(toggle());
    expect(screen.getByText('stream connected (SSE)')).toBeTruthy();
  });

  it('is remembered in this browser, so the next page opens as the person left it', () => {
    const first = render(<Page />);
    fireEvent.click(toggle());
    expect(window.localStorage.getItem(TECHNICAL_DETAILS_KEY)).toBe('on');
    first.unmount();
    render(<Page />);
    expect(toggle().getAttribute('aria-checked')).toBe('true');
    expect(screen.getByText(FLOOR)).toBeTruthy();
    fireEvent.click(toggle());
    expect(window.localStorage.getItem(TECHNICAL_DETAILS_KEY)).toBe('off');
  });

  it('follows a change made in another tab of this browser', () => {
    render(<Page />);
    act(() => {
      window.localStorage.setItem(TECHNICAL_DETAILS_KEY, 'on');
      window.dispatchEvent(new StorageEvent('storage', { key: TECHNICAL_DETAILS_KEY, newValue: 'on' }));
    });
    expect(screen.getByText(FLOOR)).toBeTruthy();
    expect(toggle().getAttribute('aria-checked')).toBe('true');
  });

  it('when the browser refuses storage, the page still opens plain and the switch still works for this visit', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('storage is blocked'); });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('storage is blocked'); });
    const first = render(<Page />);
    expect(toggle().getAttribute('aria-checked')).toBe('false');
    expect(screen.queryByText(FLOOR)).toBeNull();
    fireEvent.click(toggle());
    expect(screen.getByText(FLOOR)).toBeTruthy();
    first.unmount();
    render(<Page />);
    expect(screen.getByText(FLOOR)).toBeTruthy();
  });

  it('says a lens heading in a reply in plain words, and the lens\'s own name only with technical details on', () => {
    render(<RichText text={'## INKASHAF\n- neighbourhood tool\n\n## SAMAJH (Deep Comprehension & Contextual Understanding)\n- tool libraries\n\n## Assessment'} />);
    expect(screen.getAllByRole('heading').map(h => h.textContent)).toEqual([LENS_GLOSS.inkashaf, LENS_GLOSS.samajh, 'Assessment']);
    expect(document.body.textContent).not.toMatch(/INKASHAF|SAMAJH/);
    act(() => { setTechnicalDetails(true); });
    expect(screen.getAllByRole('heading').map(h => h.textContent)).toEqual([
      `${LENS_GLOSS.inkashaf}· INKASHAF`, `${LENS_GLOSS.samajh}· SAMAJH (Deep Comprehension & Contextual Understanding)`, 'Assessment']);
    expect(screen.getAllByRole('listitem').map(li => li.textContent)).toEqual(['•neighbourhood tool', '•tool libraries']);
  });

  it('knows the six lens names, in any case and with their description in brackets, and nothing else', () => {
    expect(Object.keys(LENS_GLOSS)).toEqual(['inkashaf', 'samajh', 'soch', 'aqal', 'hoshiyari', 'iman']);
    for (const k of Object.keys(LENS_GLOSS)) {
      expect(lensOf(k.toUpperCase())).toBe(k);
      expect(lensOf(` ${k[0].toUpperCase()}${k.slice(1)} `)).toBe(k);
    }
    expect(lensOf('HOSHIYARI (Anomaly Detection & Risk Intelligence)')).toBe('hoshiyari');
    for (const h of ['Assessment', 'Iman and practice', 'Soch it to me', 'Next actions', '']) expect(lensOf(h)).toBeNull();
  });

  it('says the quality bar in plain words, its three figures adding up to the bar, and nothing when no count was recorded', () => {
    expect(qualityBarPlain({ measured: 0, attested: 1, total: 16 })).toBe(
      'Quality: the platform itself checked 0 of the 16 quality points; 1 rests only on what the run reported about '
      + 'itself; 15 were not checked. Turn on "Show technical details" at the top of the page to see the quality '
      + 'record\'s own figures.');
    expect(qualityBarPlain({ measured: 3, attested: 0, total: 16 })).toContain(
      'checked 3 of the 16 quality points; none rests only on what the run reported about itself; 13 were not checked.');
    expect(qualityBarPlain({ measured: 15, attested: 0, total: 16 })).toContain('; 1 was not checked.');
    expect(qualityBarPlain(null)).toBe('');
    expect(qualityBarPlain({ measured: null })).toBe('');
  });

  //  W479 - the switch turned off in the moment after a label is drawn, before a passive effect would have run, still
  //  hides it: the label listens from the commit that draws it (NativeAI.test's one failed run on PR 479)
  it('a label drawn a moment before the switch is turned off is hidden, not left on screen', async () => {
    act(() => { setTechnicalDetails(true); });
    render(<Late />);
    await new Promise<void>((drawn) => {
      const seen = new MutationObserver(() => {
        if (document.body.textContent?.includes(FLOOR)) { seen.disconnect(); drawn(); }
      });
      seen.observe(document.body, { subtree: true, childList: true });
    });
    act(() => { setTechnicalDetails(false); });
    expect(screen.queryByText(FLOOR)).toBeNull();
  });
});
