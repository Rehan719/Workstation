// W1254 — Genesis asks before it starts, chooses no domain for the person, and asks the enterprise's name before one is
// registered.
//
// Found on the live site (the Owner's report of 2026-11-27): Genesis took "TEST: something to help people", asked
// nothing, and registered an enterprise from it with its body pending, asking for a name only afterwards; and its domain
// started on Science. This mounts the real page against the answers its routes gave (GenesisJourney.fixture.json), types
// the reported one-liner and the captured idea, and reads what is asked, what is sent and when. Every other idea, name
// and answer is made up.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './GenesisJourney.fixture.json';
import { GenesisJourney } from './GenesisJourney';

const REPORTED = 'TEST: something to help people';
const DOMAIN_NAMES = ['religion', 'science', 'education', 'law', 'employment', 'care'];
const THIN = 'Your idea does not yet say enough for Genesis to plan from, so nothing has been sent and no enterprise has '
  + 'been registered. Answer the questions below, or go ahead anyway.';

//  the routes as they answered; the two establish routes refuse, so nothing is drawn as registered here
function serve() {
  const fetched = vi.fn(async (url: string, init?: RequestInit) => {
    const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
    if (url === '/api/v1/genesis/journey' && init?.method === 'POST') return reply(200, captured.journey);
    if (url === '/api/v1/genesis/establish/stream') return reply(503, { detail: 'w1254 made up: the stream is not served here' });
    if (url === '/api/v1/genesis/establish') return reply(409, { detail: 'w1254 made up: nothing is registered here' });
    if (url === '/api/v1/economy/entity-types') return reply(200, captured.entity_types);
    if (url === '/api/v1/genesis/price') return reply(200, captured.price);
    return reply(200, {});
  });
  vi.stubGlobal('fetch', fetched);
  return fetched;
}
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const posted = (fetched: ReturnType<typeof serve>, url: string): any[] =>
  fetched.mock.calls.filter(([u, i]) => u === url && i?.method === 'POST').map(([, i]) => JSON.parse(String(i?.body)));
const box = () => screen.getByPlaceholderText(/Describe the problem to solve/) as HTMLTextAreaElement;
const domainButton = (d: string) => screen.getByRole('button', { name: d });
const mount = () => render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);

describe('Genesis asks before it starts (W1254)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('chooses no domain for the person, and says so', async () => {
    serve();
    mount();
    expect(DOMAIN_NAMES.map(d => domainButton(d).getAttribute('aria-pressed'))).toEqual(Array(6).fill('false'));
    await waitFor(() => expect(screen.getByTestId('genesis-domain-said').textContent).toBe(
      'No domain is chosen yet. Choose the one this idea belongs to.'));
  });

  it('the reported one-liner: three questions, and nothing sent or registered until a domain, a name and "Go ahead anyway"', async () => {
    const fetched = serve();
    mount();
    fireEvent.change(box(), { target: { value: REPORTED } });
    fireEvent.click(screen.getByLabelText('Establish a VSB on completion'));
    fireEvent.click(screen.getByText('Launch Journey → Establish VSB'));
    await waitFor(() => expect(screen.getByTestId('genesis-asking-said').textContent).toBe(THIN));
    expect(within(screen.getByTestId('genesis-questions')).getAllByRole('textbox').map(i => i.getAttribute('aria-label')))
      .toEqual(['Who is it for?', 'What will they get, or pay for?', 'Where will it happen?']);
    expect(screen.getByTestId('genesis-asking-rule').textContent).toContain('fewer than three words of its own');
    expect(screen.getByTestId('genesis-asking-domain').textContent).toBe(
      'Choose the domain this idea belongs to, under Domain above.');
    expect(screen.getByTestId('genesis-asking-name').textContent).toBe(
      "Type the enterprise's name in Enterprise name above. The enterprise is registered under that name, so the name "
      + 'is asked before anything is registered.');
    const anyway = screen.getByRole('button', { name: 'Go ahead anyway' }) as HTMLButtonElement;
    expect(anyway.disabled).toBe(true);
    expect(screen.getByTestId('genesis-asking-needs').textContent).toBe(
      'Choose a domain first. Give the enterprise a name first. Answer each question to add it to your idea, or go '
      + 'ahead anyway with what you have written so far.');
    fireEvent.click(anyway);
    expect(posted(fetched, '/api/v1/genesis/journey')).toEqual([]);
    fireEvent.click(domainButton('care'));
    expect(anyway.disabled).toBe(true);                      // the name is still to come
    fireEvent.change(screen.getByLabelText('Enterprise name'), { target: { value: 'W1254 Made Up Help' } });
    expect(anyway.disabled).toBe(false);
    expect(posted(fetched, '/api/v1/genesis/journey')).toEqual([]);
    fireEvent.click(anyway);
    await screen.findByTestId(`rail-state-${1}`);
    const sent = posted(fetched, '/api/v1/genesis/journey');
    expect(sent.map(b => [b.problem, b.domain, b.establish, b.name])).toEqual([[REPORTED, 'care', true, 'W1254 Made Up Help']]);
    expect(screen.queryByTestId('genesis-asking')).toBeNull();
  }, 15000);   // a whole page and a journey: more than the default five seconds on a loaded runner

  it('with its domain chosen, the one-liner is still asked about; the answers are added to the idea, a line each', async () => {
    const fetched = serve();
    mount();
    fireEvent.click(domainButton('care'));
    fireEvent.change(box(), { target: { value: REPORTED } });
    fireEvent.click(screen.getByText('Launch Genesis Journey'));
    await waitFor(() => expect(screen.getByTestId('genesis-asking-said').textContent).toBe(THIN));
    expect(screen.queryByTestId('genesis-asking-domain')).toBeNull();
    expect(posted(fetched, '/api/v1/genesis/journey')).toEqual([]);
    const start = screen.getByRole('button', { name: 'Add my answers and start' }) as HTMLButtonElement;
    fireEvent.change(screen.getByLabelText('Who is it for?'), { target: { value: 'older people living alone' } });
    fireEvent.change(screen.getByLabelText('What will they get, or pay for?'), { target: { value: 'a weekly visit and a call' } });
    expect(start.disabled).toBe(true);                       // one question is still unanswered
    fireEvent.change(screen.getByLabelText('Where will it happen?'), { target: { value: 'one town' } });
    expect(start.disabled).toBe(false);
    fireEvent.click(start);
    await screen.findByTestId(`rail-state-${1}`);
    const [sent] = posted(fetched, '/api/v1/genesis/journey');
    expect(sent.problem).toBe(`${REPORTED}\nWho it is for: older people living alone\nWhat they get or pay for: a weekly `
      + 'visit and a call\nWhere: one town');
    expect([sent.domain, sent.establish]).toEqual(['care', undefined]);
    expect(box().value).toBe(sent.problem);
  }, 15000);   // a whole page and a journey: more than the default five seconds on a loaded runner

  it('"Go ahead anyway" sends the answers already typed, and leaves out the questions left empty', async () => {
    const fetched = serve();
    mount();
    fireEvent.click(domainButton('care'));
    fireEvent.change(box(), { target: { value: REPORTED } });
    fireEvent.click(screen.getByText('Launch Genesis Journey'));
    await waitFor(() => expect(screen.getByTestId('genesis-asking-said').textContent).toBe(THIN));
    fireEvent.change(screen.getByLabelText('Who is it for?'), { target: { value: 'older people living alone' } });
    fireEvent.click(screen.getByRole('button', { name: 'Go ahead anyway' }));
    await screen.findByTestId(`rail-state-${1}`);
    const [sent] = posted(fetched, '/api/v1/genesis/journey');
    expect(sent.problem).toBe(`${REPORTED}\nWho it is for: older people living alone`);
    expect(box().value).toBe(sent.problem);
  }, 15000);   // a whole page and a journey: more than the default five seconds on a loaded runner

  it('the captured idea, with its domain chosen, starts at once: nothing is asked', async () => {
    const fetched = serve();
    mount();
    fireEvent.change(box(), { target: { value: captured.request.problem } });
    fireEvent.click(domainButton('science'));
    expect(domainButton('science').getAttribute('aria-pressed')).toBe('true');
    fireEvent.click(screen.getByText('Launch Genesis Journey'));
    await screen.findByTestId(`rail-state-${1}`);
    expect(screen.queryByTestId('genesis-asking')).toBeNull();
    expect(posted(fetched, '/api/v1/genesis/journey').map(b => [b.problem, b.domain]))
      .toEqual([[captured.request.problem, 'science']]);
  }, 15000);   // a whole page and a journey: more than the default five seconds on a loaded runner

  it('with no domain chosen, the one the words point to is offered, and nothing is sent until it is confirmed', async () => {
    const fetched = serve();
    const idea = 'W1254 made up: after-school tutoring for pupils in maths, for families on one estate';
    mount();
    fireEvent.change(box(), { target: { value: idea } });
    await waitFor(() => expect(screen.getByTestId('genesis-domain-said').textContent).toBe(
      'From your words ("pupils", "tutoring", "maths"), this looks like Education. Choose Education to confirm it, or '
      + 'choose another domain above.'));
    fireEvent.click(screen.getByText('Launch Genesis Journey'));
    await waitFor(() => expect(screen.getByTestId('genesis-asking-said').textContent).toBe(
      'Before Genesis starts, it needs what is listed below. Nothing has been sent and no enterprise has been registered.'));
    expect(screen.getByTestId('genesis-asking-domain').textContent).toBe(
      'Choose the domain this idea belongs to, under Domain above. From your words, it looks like Education.');
    expect(screen.queryByTestId('genesis-questions')).toBeNull();
    expect(posted(fetched, '/api/v1/genesis/journey')).toEqual([]);
    fireEvent.click(screen.getByTestId('genesis-domain-confirm'));
    expect(domainButton('education').getAttribute('aria-pressed')).toBe('true');
    fireEvent.click(screen.getByRole('button', { name: 'Start the journey' }));
    await screen.findByTestId(`rail-state-${1}`);
    expect(posted(fetched, '/api/v1/genesis/journey').map(b => [b.problem, b.domain])).toEqual([[idea, 'education']]);
  }, 15000);   // a whole page and a journey: more than the default five seconds on a loaded runner

  it('the two-step establish asks the name first, and registers nothing without one', async () => {
    const fetched = serve();
    mount();
    fireEvent.change(box(), { target: { value: captured.request.problem } });
    fireEvent.click(domainButton('science'));
    fireEvent.click(screen.getByText('Launch Genesis Journey'));
    await screen.findByTestId(`rail-state-${1}`);
    const establish = screen.getByText('Establish VSB IDBO Entity').closest('button') as HTMLButtonElement;
    expect(establish.disabled).toBe(true);
    expect(screen.getByTestId('genesis-establish-name-needed').textContent).toBe(
      'Give the enterprise a name first. It is registered under that name, so the name is asked before anything is registered.');
    fireEvent.click(establish);
    expect(posted(fetched, '/api/v1/genesis/establish/stream')).toEqual([]);
    fireEvent.change(screen.getByLabelText('Name for the enterprise'), { target: { value: 'W1254 Made Up Tools' } });
    //  W1504 - the captured journey was answered by the fallback alone: the second confirmation is given first
    fireEvent.click(screen.getByRole('checkbox', { name: 'I understand that no AI model wrote any of this, and I want to establish the enterprise anyway' }));
    expect(establish.disabled).toBe(false);
    expect(screen.queryByTestId('genesis-establish-name-needed')).toBeNull();
    fireEvent.click(establish);
    await waitFor(() => expect(posted(fetched, '/api/v1/genesis/establish').map(b => b.name)).toEqual(['W1254 Made Up Tools']));
    expect(posted(fetched, '/api/v1/genesis/establish/stream').map(b => b.name)).toEqual(['W1254 Made Up Tools']);
  }, 15000);   // a whole page and a journey: more than the default five seconds on a loaded runner
});
