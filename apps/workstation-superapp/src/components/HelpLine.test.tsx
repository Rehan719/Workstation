// G190 review 1 (FU-3610) - the line on every page: read with nothing answered, opened by its button, the server's routes drawn,
// 999 said when they do not come, and drawn once in each of the Shell's two layouts.
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { HelpLine, LINE_999, SHORT } from './HelpLine';
import shell from './layout/Shell?raw';
import app from '../App?raw';
import { URGENT_MISSING } from './UrgentRoutes';

const WAYS = { routes: [{ id: 'r', situation: 'A made-up situation', nations: ['England'], steps: ['A made-up step.'], here: null,
  sources: [], places: [{ nation: 'Wales', name: 'A made-up line', number: '000', link: null, own_site: 'not opened' }] }],
  route: { route: 'Speak to a person.' }, awaiting: 'A draft.' };
const answer = (status: number, body: unknown) => vi.spyOn(globalThis, 'fetch')
  .mockImplementation(async () => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } }));
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe('G190 review 1, the line on every page', () => {
  it('says 999 and asks the server nothing until it is opened', () => {
    const asked = answer(200, WAYS);
    render(<HelpLine />);
    const line = screen.getByTestId('help-line');
    expect(line.textContent).toContain(LINE_999);
    expect([line.getAttribute('lang'), line.getAttribute('dir')]).toEqual(['en', 'ltr']);
    expect(asked).not.toHaveBeenCalled();
  });

  it('on a phone is one button that names 999, and opens the same', async () => {
    answer(200, WAYS);
    render(<HelpLine short />);
    expect(screen.getByTestId('help-line').textContent).toBe(SHORT);
    expect(SHORT).toContain('999');
    fireEvent.click(screen.getByTestId('help-line-open'));
    expect(screen.getByTestId('help-line-999').textContent).toBe(LINE_999);
    expect(await screen.findByText('A made-up step.')).toBeTruthy();
  });

  it('opens the routes with 999 read first, and gives focus back', async () => {
    const asked = answer(200, WAYS);
    render(<HelpLine />);
    screen.getByTestId('help-line-open').focus();
    fireEvent.click(screen.getByTestId('help-line-open'));
    expect(document.activeElement).toBe(screen.getByTestId('help-line-999'));
    expect(await screen.findByText('A made-up step.')).toBeTruthy();
    expect(asked.mock.calls.map(x => x[0])).toEqual(['/api/v1/support/help-now']);
    fireEvent.click(screen.getByTestId('help-line-close'));
    await waitFor(() => expect(screen.queryByTestId('help-line-ways')).toBeNull());
    expect(document.activeElement).toBe(screen.getByTestId('help-line-open'));
  });

  it('takes focus from the control a real browser focuses as a dialog opens', () => {
    answer(200, WAYS);
    const show = vi.fn(function (this: HTMLDialogElement) { this.setAttribute('open', ''); this.querySelector('button')?.focus(); });
    Object.defineProperty(HTMLDialogElement.prototype, 'showModal', { configurable: true, value: show });
    try {
      render(<HelpLine />);
      fireEvent.click(screen.getByTestId('help-line-open'));
      expect(show).toHaveBeenCalled();
      expect(document.activeElement).toBe(screen.getByTestId('help-line-999'));
    } finally { delete (HTMLDialogElement.prototype as { showModal?: unknown }).showModal; }
  });

  it('says 999 when the routes do not come, and asks again the next time', async () => {
    const asked = answer(503, { detail: 'busy' });
    render(<HelpLine />);
    fireEvent.click(screen.getByTestId('help-line-open'));
    await waitFor(() => expect(screen.getByTestId('urgent-missing').textContent).toBe(URGENT_MISSING));
    expect(screen.getByTestId('help-line-999').textContent).toBe(LINE_999);
    fireEvent.click(screen.getByTestId('help-line-close'));
    fireEvent.click(screen.getByTestId('help-line-open'));
    await waitFor(() => expect(asked).toHaveBeenCalledTimes(2));
  });

  it('is in both of the Shell\'s layouts, above the page, and every adult route is inside the Shell', () => {
    expect(shell.match(/<HelpLine \/>/g)).toHaveLength(1);
    expect(shell.match(/<HelpLine short \/>/g)).toHaveLength(1);
    for (const part of shell.split(/<HelpLine (?:short )?\/>/).slice(1)) expect(part.indexOf('<KeptPlace kept={page} />')).toBeGreaterThan(0);   // G194: the one page both layouts show
    expect(shell).toContain('<KeptContent kept={page}>{children(activeTab)}</KeptContent>');
    const routes = app.slice(app.indexOf('<Routes>'), app.indexOf('</Routes>'));
    expect(app.match(/<Routes>/g)).toHaveLength(1);
    expect(app.indexOf('<Shell>')).toBeLessThan(app.indexOf('<Routes>'));
    expect(app.indexOf('</Shell>')).toBeGreaterThan(app.indexOf('</Routes>'));
    expect(routes).toContain('path="/login"');
  });
});
