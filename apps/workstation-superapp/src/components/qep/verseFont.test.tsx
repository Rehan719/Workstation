//  G191 (W3535, FU-3541) - the line beside a verse follows what the browser says of the carried font: until it has loaded, and
//  for good if it does not, what a device may leave out; once it has, that no scholar has looked at how it draws the signs.
import { act, cleanup, render, screen } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

afterEach(() => { cleanup(); vi.resetModules(); Reflect.deleteProperty(document, 'fonts'); });

async function page(load?: (font: string) => Promise<{ status: string }[]>) {
  if (load) Object.defineProperty(document, 'fonts', { configurable: true, value: { load } });
  const m = await import('./ScreenFontNote');
  render(<><m.ScreenFontNote /><m.ScreenFontNote /></>);
  return { said: () => screen.getAllByTestId('screen-font-note').map(n => n.textContent), m };
}

describe('the line beside a verse', () => {
  it('says what a device may leave out until the font has loaded, then that no scholar has looked, and asks once', async () => {
    let done: (f: { status: string }[]) => void = () => undefined;
    const load = vi.fn(() => new Promise<{ status: string }[]>(r => { done = r; }));
    const { said, m } = await page(load);
    expect(said()).toEqual([m.FONT_NOTE, m.FONT_NOTE]);
    await act(async () => { done([{ status: 'loaded' }]); });
    expect(said()).toEqual([m.FONT_NOT_LOOKED_AT, m.FONT_NOT_LOOKED_AT]);
    expect(load.mock.calls).toEqual([['1em "Scheherazade New 4.500"']]);
  });
  it('keeps saying it when the file fails, when no such font is known, and in a browser that cannot say', async () => {
    for (const load of [() => Promise.reject(new Error('made up')), () => Promise.resolve([]), () => Promise.resolve([{ status: 'error' }]), undefined]) {
      const { said, m } = await page(load);
      await act(async () => { await Promise.resolve(); });
      expect(said()).toEqual([m.FONT_NOTE, m.FONT_NOTE]);
      cleanup(); vi.resetModules(); Reflect.deleteProperty(document, 'fonts');
    }
  });
  it('gives the font\'s maker and a link to its licence', async () => {
    const { m } = await page();
    render(<m.FontCredit />);
    expect(screen.getByTestId('verse-font-credit').textContent).toContain('SIL Global');
    expect(screen.getByRole('link', { name: "Read the font's licence" }).getAttribute('href')).toContain('ScheherazadeNew-OFL');
  });
});
