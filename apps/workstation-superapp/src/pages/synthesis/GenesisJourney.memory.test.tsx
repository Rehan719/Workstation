// W1254 — Genesis keeps the idea, domain, name and latest result for the person signed in, and says where the result
// is kept in My Work.
//
// Found on the live site (the Owner's report of 2026-11-27): the idea typed and the finished result were lost on a
// refresh or on leaving the page; the results were kept in My Work and Genesis never said so; and a journey left
// mid-run finished and appeared only in My Work. This mounts the real page against the answers its routes gave
// (GenesisJourney.fixture.json), leaves it and opens it again, as the same account and as another, with the journey's
// answer held back where a case needs it to come late. Every token is a made-up one, shaped as the server's are.
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { listOutputs, saveOutput, signInNow } from '../../lib/outputHistory';   // W1690 - a save names its sign-in
import captured from './GenesisJourney.fixture.json';
import { GenesisJourney } from './GenesisJourney';

const IDEA = captured.request.problem;
const RUNNING = 'Genesis is working on your journey. Your result will be saved in My Work as soon as it finishes, even '
  + 'if you go to another page in Workstation. If you reload or close this tab before then, it is not saved.';
const tokenFor = (uid: string) => {
  const claims = btoa(JSON.stringify({ sub: 'w1254-made-up-name', uid, type: 'access' }))
    .replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
  return `w1254-made-up-head.${claims}.w1254-made-up-signature`;
};

//  the routes as they answered; `journey`, when given, is the journey route's answer, held back until it settles
function serve(journey?: Promise<unknown>) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
    if (url === '/api/v1/genesis/journey' && init?.method === 'POST') {
      return journey ? journey.then(body => reply(200, body)) : reply(200, captured.journey);
    }
    if (url === '/api/v1/economy/entity-types') return reply(200, captured.entity_types);
    if (url === '/api/v1/genesis/price') return reply(200, captured.price);
    return reply(200, {});
  }));
}
const box = () => screen.getByPlaceholderText(/Describe the problem to solve/) as HTMLTextAreaElement;
const mount = () => render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
const said = () => screen.getByTestId('genesis-my-work-said').textContent;
const linkTo = () => screen.getByTestId('genesis-my-work-link').getAttribute('href');
const kept = () => Array.from({ length: localStorage.length }, (_, i) => localStorage.key(i) ?? '')
  .filter(k => k.startsWith('ws_genesis_memory'));
async function launch() {
  fireEvent.change(box(), { target: { value: IDEA } });
  fireEvent.click(screen.getByRole('button', { name: 'science' }));
  fireEvent.click(screen.getByText('Launch Genesis Journey'));
  await waitFor(() => expect(said()).toBe(RUNNING));
  return new URLSearchParams((linkTo() ?? '').split('?')[1]).get('item') ?? '';
}

describe('Genesis keeps what the person typed and says where the result is kept (W1254)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('puts the idea, domain and name back when the page opens again, and lets them go on Start over', async () => {
    serve();
    mount();
    fireEvent.change(box(), { target: { value: IDEA } });
    fireEvent.click(screen.getByRole('button', { name: 'law' }));
    fireEvent.click(screen.getByLabelText('Establish a VSB on completion'));
    fireEvent.change(screen.getByLabelText('Enterprise name'), { target: { value: 'W1254 Made Up Tools' } });
    cleanup();
    mount();
    expect(box().value).toBe(IDEA);
    expect(screen.getByRole('button', { name: 'law' }).getAttribute('aria-pressed')).toBe('true');
    await waitFor(() => expect(screen.getByTestId('genesis-restored').textContent).toBe(
      'What you typed here last time is back in the box, with the domain and name you chose. To clear them, choose Start over.'));
    fireEvent.click(screen.getByLabelText('Establish a VSB on completion'));
    expect((screen.getByLabelText('Enterprise name') as HTMLInputElement).value).toBe('W1254 Made Up Tools');
    fireEvent.click(screen.getByTestId('genesis-start-over'));
    expect(box().value).toBe('');
    expect((screen.getByLabelText('Enterprise name') as HTMLInputElement).value).toBe('');
    expect(screen.getByRole('button', { name: 'law' }).getAttribute('aria-pressed')).toBe('false');
    expect(screen.queryByTestId('genesis-my-work')).toBeNull();
    expect(kept()).toEqual([]);
    cleanup();
    mount();
    expect(box().value).toBe('');
  }, 15000);   // a whole page, mounted more than once: more than the default five seconds on a loaded runner

  it('says while the journey runs where its result will be, and once it is saved, links to it in My Work', async () => {
    let answer: (body: unknown) => void = () => undefined;
    serve(new Promise(r => { answer = r; }));
    mount();
    const id = await launch();
    expect(id).toMatch(/^out-genesis-/);
    expect(screen.getByTestId('genesis-my-work-link').textContent).toBe('Open My Work');
    expect(listOutputs().some(r => r.id === id)).toBe(false);
    answer(captured.journey);
    await waitFor(() => expect(said()).toBe('Your result is saved in My Work.'));
    expect(linkTo()).toBe(`/my-work?item=${id}`);
    expect(screen.getByTestId('genesis-my-work').textContent).toContain('Your result is saved in My Work.');
    expect(screen.getByTestId('genesis-my-work-link').textContent).toBe('Open it in My Work');
    const rec = listOutputs().find(r => r.id === id);
    expect([rec?.kind, rec?.title, rec?.domain]).toEqual(['genesis', `Genesis: ${IDEA.slice(0, 70)}`, 'science']);
    //  back again: the idea is in the box, and the last result is found in My Work and offered
    cleanup();
    mount();
    await waitFor(() => expect(said()).toBe(
      `Your last result is saved in My Work: "${rec?.title}", saved ${new Date(rec?.ts ?? 0).toLocaleString()}.`));
    expect(linkTo()).toBe(`/my-work?item=${id}`);
    expect(box().value).toBe(IDEA);
  }, 15000);   // a whole page, mounted more than once: more than the default five seconds on a loaded runner

  it('a journey left running finishes while the person is away: it is saved in My Work and offered on return', async () => {
    let answer: (body: unknown) => void = () => undefined;
    serve(new Promise(r => { answer = r; }));
    mount();
    const id = await launch();
    cleanup();                                                   // the person goes to another page
    answer(captured.journey);
    await waitFor(() => expect(listOutputs().some(r => r.id === id)).toBe(true));   // the page that sent it saved it
    const rec = listOutputs().find(r => r.id === id);
    mount();
    await waitFor(() => expect(said()).toBe(`Your journey finished while you were away. Your result is saved in My Work: `
      + `"${rec?.title}", saved ${new Date(rec?.ts ?? 0).toLocaleString()}.`));
    expect(linkTo()).toBe(`/my-work?item=${id}`);
    //  a later look in the same visit (the workspace read, its save to the server, another page's save) says it the same
    await act(async () => { window.dispatchEvent(new CustomEvent('ws:output-history')); await Promise.resolve(); });
    expect(said()).toMatch(/^Your journey finished while you were away\. /);
    //  said once: the next visit offers it as the last result
    cleanup();
    mount();
    await waitFor(() => expect(said()).toBe(
      `Your last result is saved in My Work: "${rec?.title}", saved ${new Date(rec?.ts ?? 0).toLocaleString()}.`));
  }, 15000);   // a whole page, mounted more than once: more than the default five seconds on a loaded runner

  it('a journey not back when the page was left is said as not in My Work yet, and offered once its result is', async () => {
    serve(new Promise(() => undefined));                         // its answer never comes to this page
    mount();
    const id = await launch();
    cleanup();
    mount();
    await waitFor(() => expect(said()).toMatch(new RegExp('^A journey you started here at .+ had not come back when you '
      + 'left this page, and its result is not in My Work yet\\. If you went to another page in Workstation, it is still '
      + 'running, and its result will be saved in My Work and shown here when it finishes\\. If the page was reloaded or '
      + 'closed, the result was not saved: run the journey again\\.$')));
    expect(linkTo()).toBe('/my-work');
    saveOutput({ id, kind: 'genesis', title: 'Genesis: W1254 made up', output: 'W1254 made up: what the page that sent it saved' },
               signInNow());
    await waitFor(() => expect(said()).toMatch(
      /^Your journey finished while you were away\. Your result is saved in My Work: "Genesis: W1254 made up", saved /));
    expect(linkTo()).toBe(`/my-work?item=${id}`);
  }, 15000);   // a whole page, mounted more than once: more than the default five seconds on a loaded runner

  it('a journey refused because the session ended is not said, once signed in again, as one still running', async () => {
    localStorage.setItem('workstation_token', tokenFor('w1254-made-up-uid-a'));
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
      if (url === '/api/v1/genesis/journey' && init?.method === 'POST') {
        localStorage.removeItem('workstation_token');   // the token layer clears a sign-in the server no longer takes
        return reply(401, { detail: 'w1254 made up: the session ended' });
      }
      if (url === '/api/v1/economy/entity-types') return reply(200, captured.entity_types);
      if (url === '/api/v1/genesis/price') return reply(200, captured.price);
      return reply(200, {});
    }));
    mount();
    fireEvent.change(box(), { target: { value: IDEA } });
    fireEvent.click(screen.getByRole('button', { name: 'science' }));
    fireEvent.click(screen.getByText('Launch Genesis Journey'));
    await screen.findByText(/w1254 made up: the session ended/);
    cleanup();
    localStorage.setItem('workstation_token', tokenFor('w1254-made-up-uid-a'));   // signed in again
    mount();
    expect(box().value).toBe(IDEA);
    expect(screen.queryByTestId('genesis-my-work-said')).toBeNull();
    expect(kept()).toEqual(['ws_genesis_memory_v1:w1254-made-up-uid-a']);
  }, 15000);   // a whole page, mounted more than once: more than the default five seconds on a loaded runner

  it('signed in, the last result is looked for in the account\'s workspace before it is said not to be there', async () => {
    localStorage.setItem('workstation_token', tokenFor('w1254-made-up-uid-a'));
    localStorage.setItem('ws_genesis_memory_v1:w1254-made-up-uid-a', JSON.stringify(
      { idea: IDEA, domain: 'science', name: '', resultId: 'out-genesis-w1254-kept', seen: true, running: null, at: 1 }));
    const record = { id: 'out-genesis-w1254-kept', kind: 'genesis', title: 'Genesis: W1254 made up', output: 'W1254 made up', ts: 1 };
    let answer: () => void = () => undefined;
    const workspace = new Promise<void>(r => { answer = r; });
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
      if (url === '/api/v1/user/workspace' && !init?.method) { await workspace; return reply(200, { history: [record], prefs: {} }); }
      if (url === '/api/v1/economy/entity-types') return reply(200, captured.entity_types);
      if (url === '/api/v1/genesis/price') return reply(200, captured.price);
      return reply(200, {});
    }));
    mount();
    expect(screen.queryByTestId('genesis-my-work-said')).toBeNull();   // nothing is said missing while it is read
    answer();
    await waitFor(() => expect(said()).toBe(
      `Your last result is saved in My Work: "Genesis: W1254 made up", saved ${new Date(1).toLocaleString()}.`));
    expect(linkTo()).toBe('/my-work?item=out-genesis-w1254-kept');
  }, 15000);   // a whole page, mounted more than once: more than the default five seconds on a loaded runner

  it('never shows one account\'s idea to another', async () => {
    serve();
    localStorage.setItem('workstation_token', tokenFor('w1254-made-up-uid-a'));
    mount();
    fireEvent.change(box(), { target: { value: IDEA } });
    fireEvent.click(screen.getByRole('button', { name: 'law' }));
    cleanup();
    localStorage.setItem('workstation_token', tokenFor('w1254-made-up-uid-b'));
    mount();
    expect(box().value).toBe('');
    expect(screen.getByRole('button', { name: 'law' }).getAttribute('aria-pressed')).toBe('false');
    expect(screen.queryByTestId('genesis-restored')).toBeNull();
    cleanup();
    localStorage.setItem('workstation_token', tokenFor('w1254-made-up-uid-a'));
    mount();
    expect(box().value).toBe(IDEA);
  }, 15000);   // a whole page, mounted more than once: more than the default five seconds on a loaded runner

  it('G168 an idea only this tab kept is put back, and the page says so', async () => {
    serve();
    mount();
    fireEvent.change(box(), { target: { value: IDEA } });
    cleanup();
    localStorage.clear();                             // the browser's longer memory gone; the tab's draft is not
    mount();
    expect(box().value).toBe(IDEA);
    await waitFor(() => expect(screen.getByTestId('genesis-draft-restored').textContent).toContain('What you typed here before is back in the box.'));
  }, 15000);
});
