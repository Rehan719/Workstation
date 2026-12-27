// G176 (FU-3489) - the page anyone may complain on about how their data is used, rendered against its routes' answers
// (written here in their shape; integration_tests/test_g176_data_complaints.py drives the routes themselves).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { noTourHere } from '../components/FirstRunTour';
import { goToSignIn } from '../lib/auth';
import { DataComplaint } from './DataComplaint';

const FIRST = { said: 'If anyone is in immediate danger, call 999 now. Nobody watches this page all the time.', routes: [],
  a_child: 'A made-up line about a child.', a_child_elsewhere: 'A made-up line for Northern Ireland.',
  if_you_are_a_child: 'A made-up line for a child.', from_a_child: 'A made-up line on what a child writes.' };
const REGULATOR = { said: 'You may also go to the regulator.', page: 'https://regulator.invalid/', name: 'A page of theirs', read_on: '2026-11-20' };
const ABOUT = { first: FIRST, who_reads: 'The administrators read it.', what_happens: ['They record the outcome.'],
  no_date: 'We cannot tell you a day.', kept: 'It is kept.', contact_said: 'You need not say.', regulator: REGULATOR,
  words_said: 'You can write for someone else.', lost_key: 'Nobody can give you another key.',
  words_least: 10, words_most: 3000, contact_most: 200 };
const REFERENCE = 'DC-AAAAA-BBBBB-CCCCC';
const KEY = 'g176-made-up-stand-in-not-a-key';
const MADE = { reference: REFERENCE, key: KEY, first: FIRST, keep_these: 'Keep both now: the key is shown once.',
  what_happens: ['They record the outcome.'], no_date: 'We cannot tell you a day.', regulator: REGULATOR };

function serve(answers: Record<string, { status: number; body: unknown }>) {
  const calls: { method: string; url: string; body?: any }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    calls.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const r = answers[`${method} ${url}`] ?? { status: 404, body: { detail: 'not served in this test' } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return calls;
}
const AT = '/api/v1/support/data-complaints';
const show = () => render(<MemoryRouter><DataComplaint /></MemoryRouter>);
const say = (words: string) => fireEvent.change(screen.getByLabelText(/What happened, and what you want put right/), { target: { value: words } });

describe('a complaint about how a person\'s data is used', () => {
  afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); sessionStorage.clear(); });

  it('says where to go in danger before it asks for anything, and who reads it', async () => {
    serve({ [`GET ${AT}/about`]: { status: 200, body: ABOUT } });
    show();
    const first = await screen.findByText(FIRST.said);
    const form = screen.getByRole('form', { name: 'Make a complaint' });
    expect(first.compareDocumentPosition(form) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByText(ABOUT.who_reads)).toBeTruthy();
    expect(screen.getByText(ABOUT.no_date)).toBeTruthy();
    expect(screen.getByRole('link', { name: /Information Commissioner/ }).getAttribute('href')).toBe(REGULATOR.page);
  });

  it('sends only the words when no contact is given, shows the key once and keeps nothing in the browser', async () => {
    const calls = serve({ [`GET ${AT}/about`]: { status: 200, body: ABOUT }, [`POST ${AT}`]: { status: 200, body: MADE } });
    show();
    await screen.findByText(ABOUT.who_reads);
    say('You keep my address for no reason');
    fireEvent.click(screen.getByRole('button', { name: 'Send the complaint' }));
    await waitFor(() => expect(screen.getByTestId('data-complaint-key').textContent).toBe(KEY));
    expect(screen.getByTestId('data-complaint-reference').textContent).toBe(REFERENCE);
    expect(document.activeElement?.textContent).toBe('We have your complaint');
    expect(calls.filter(c => c.method === 'POST')).toEqual([{ method: 'POST', url: AT, body: { words: 'You keep my address for no reason' } }]);
    expect(JSON.stringify({ ...localStorage, ...sessionStorage })).not.toContain(KEY);
    expect(window.location.href).not.toContain(KEY);
  });

  it('keeps what was typed when the server refuses, and says why', async () => {
    serve({ [`GET ${AT}/about`]: { status: 200, body: ABOUT }, [`POST ${AT}`]: { status: 429, body: { detail: 'Try again later.' } } });
    show();
    await screen.findByText(ABOUT.who_reads);
    say('A complaint that is refused');
    fireEvent.click(screen.getByRole('button', { name: 'Send the complaint' }));
    await waitFor(() => expect(screen.getByTestId('data-complaint-error').textContent).toBe('Try again later.'));   // no status number for a person
    expect(screen.getByDisplayValue('A complaint that is refused')).toBeTruthy();
  });

  it('reads an answer with the reference and key in the body, and draws markup as text', async () => {
    const markup = '<img src=x onerror="alert(1)"><b>bold</b>';
    const calls = serve({ [`GET ${AT}/about`]: { status: 200, body: ABOUT }, [`POST ${AT}/read`]: { status: 200, body: {
      reference: REFERENCE, state: 'answered', steps: [{ did: 'answered', at: '2026-12-26T10:00:00Z' }],
      answers: [{ at: '2026-12-26T10:00:00Z', outcome: 'We agree with your complaint.', answer: markup }],
      no_date: 'x', regulator: REGULATOR } } });
    show();
    fireEvent.change(screen.getByLabelText('Reference'), { target: { value: REFERENCE } });
    fireEvent.change(screen.getByLabelText('Key'), { target: { value: KEY } });
    fireEvent.click(screen.getByRole('button', { name: 'Read it' }));
    expect(await screen.findByText(markup)).toBeTruthy();
    expect(document.querySelector('img')).toBeNull();
    expect(calls.filter(c => c.url !== `${AT}/about`)).toEqual([{ method: 'POST', url: `${AT}/read`, body: { reference: REFERENCE, key: KEY } }]);
    expect((screen.getByLabelText('Key') as HTMLInputElement).value).toBe('');
  });

  it('says, beside the button, that a reference and key were not found', async () => {
    const detail = 'No complaint here has that reference and key.';
    serve({ [`GET ${AT}/about`]: { status: 200, body: ABOUT }, [`POST ${AT}/read`]: { status: 404, body: { detail } } });
    show();
    fireEvent.change(screen.getByLabelText('Reference'), { target: { value: REFERENCE } });
    fireEvent.change(screen.getByLabelText('Key'), { target: { value: 'wrong' } });
    fireEvent.click(screen.getByRole('button', { name: 'Read it' }));
    await waitFor(() => expect(screen.getByTestId('data-complaint-read-error').textContent).toBe(detail));
    expect(screen.queryByTestId('data-complaint-read')).toBeNull();
  });

  it('says what to do about a lost key, and lets a person write again only when they say they kept both', async () => {
    serve({ [`GET ${AT}/about`]: { status: 200, body: ABOUT }, [`POST ${AT}`]: { status: 200, body: MADE } });
    show();
    await waitFor(() => expect(screen.getByTestId('data-complaint-lost-key').textContent).toContain(ABOUT.lost_key));
    expect(screen.getByText(FIRST.if_you_are_a_child)).toBeTruthy();
    expect(screen.getByTestId('data-complaint-from-child-mode').textContent).toBe(FIRST.from_a_child);
    say('A first made-up complaint');
    fireEvent.click(screen.getByRole('button', { name: 'Send the complaint' }));
    const again = await screen.findByRole('button', { name: 'I have kept both. Make another complaint' });
    again.focus();                           // as a press of it does in a browser
    fireEvent.click(again);
    expect(screen.queryByTestId('data-complaint-key')).toBeNull();
    expect((screen.getByLabelText(/What happened, and what you want put right/) as HTMLTextAreaElement).value).toBe('');
    await waitFor(() => expect(document.activeElement?.textContent).toBe('Make a complaint'));
  });

  it('never says an answer is still to come once a complaint was removed', async () => {
    serve({ [`GET ${AT}/about`]: { status: 200, body: ABOUT }, [`POST ${AT}/read`]: { status: 200, body: {
      reference: REFERENCE, state: 'removed', steps: [{ did: 'removed', at: '2026-12-26T10:00:00Z' }], answers: [],
      no_date: 'x', regulator: REGULATOR } } });
    show();
    fireEvent.change(screen.getByLabelText('Reference'), { target: { value: REFERENCE } });
    fireEvent.change(screen.getByLabelText('Key'), { target: { value: KEY } });
    fireEvent.click(screen.getByRole('button', { name: 'Read it' }));
    await waitFor(() => expect(screen.getByTestId('data-complaint-removed').textContent).toContain('No answer will come here'));
    expect(screen.queryByText(/There is no answer yet/)).toBeNull();
  });

  it('says to call 999 when the page could not be read', async () => {
    serve({});
    show();
    await waitFor(() => expect(screen.getByTestId('data-complaint-about-error').textContent).toContain('call 999 now'));
  });

  it('is never sent away to sign in, however its address is written', async () => {
    const assign = vi.fn();
    const real = window.location;
    for (const [pathname, sent] of [['/data-complaint', 0], ['/Data-Complaint/', 0], ['/login', 0], ['/support', 1]] as const) {
      assign.mockClear();
      vi.stubGlobal('location', { ...real, pathname, search: '', hash: '', origin: real.origin, href: real.origin + pathname, assign });
      expect(noTourHere()).toBe(!sent);      // and no welcome card opens over it
      goToSignIn(false);
      await waitFor(() => expect(assign).toHaveBeenCalledTimes(sent));
    }
  });
});
