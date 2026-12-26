// G150 (FU-2171, FU-399) - what a learner, a person asking for help and a person starting something see where an answer
// was withheld, changed or approved, rendered against the routes' own answers on a fresh store (Seen.g150.fixture.json,
// captured by g150_seen_capture.py: made-up words under a made-up model's name, a made-up scholar on that store's own
// roster, no model asked and nothing outside reached). Each claim was held only by a scan of the page's source. Every
// sentence expected here is read from the answer, and each test says what the answer must not show.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../components/AdaptiveUIProvider';
import { DomainTool } from '../components/DomainTool';
import tools from '../components/DomainTool.fixture.json';
import { QEPStudio } from '../components/QEPStudio';
import studio from '../components/QEPStudio.fixture.json';
import { LawHub } from './domains/LawHub';
import lawReads from './domains/LawHub.fixture.json';
import { ProjectsHub } from './projects/ProjectsHub';
import captured from './Seen.g150.fixture.json';
import { listOutputs, saveOutput, signInNow } from '../lib/outputHistory';
import { MyWork } from './MyWork';
import { GenesisJourney } from './synthesis/GenesisJourney';
import genesis from './synthesis/GenesisJourney.fixture.json';

vi.mock('../components/HifzPractice', () => ({ HifzPractice: () => <p>memorisation practice stand-in</p> }));

type Answer = { status: number; body: any; request?: any };
const c = captured as unknown as Record<string, Answer>;

function serve(table: Record<string, Answer>) {
  const sent: { url: string; body?: any }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const a = table[url] ?? { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}
const press = (name: string | RegExp) => fireEvent.click(screen.getByRole('button', { name }));

describe('what a person sees where an answer was withheld, changed or approved (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); sessionStorage.clear(); });

  //  a Religion tool's draft, and the refine route's captured answer to its rewrite
  async function refine(answer: Answer) {
    const signed = (tools as any).signed;
    vi.stubGlobal('fetch', vi.fn(async (url: string) => ({
      ok: true, status: 200, statusText: '',
      json: async () => (url.startsWith('/api/v1/review-options?endpoint=') ? signed.body : url === '/api/v1/native-ai/status' ? (tools as any).status : {}),
    })));
    const ask = answer.request;
    const post = vi.spyOn(axios, 'post')
      .mockResolvedValueOnce({ status: 200, data: { note: ask.previous, ai_provenance: { served_by: 'native', is_external: false } } })
      .mockResolvedValueOnce({ status: answer.status, data: answer.body });
    render(<MemoryRouter><DomainTool title={ask.context} description="what it does" endpoint={ask.source_endpoint} resultKey="note"
      fields={[{ name: 'notes', label: 'Notes', type: 'textarea' }]} /></MemoryRouter>);
    fireEvent.change(await screen.findByLabelText('Notes'), { target: { value: 'G150 made up' } });
    press(/Generate/);
    fireEvent.change(await screen.findByLabelText('Refinement instruction'), { target: { value: ask.instruction } });
    press(/^Refine$/);
    await waitFor(() => expect(post).toHaveBeenLastCalledWith('/api/v1/refine', expect.objectContaining(ask)));
  }

  it('a rewrite no scholar has approved is said to be withheld, by the reason, and the person\'s own draft stands', async () => {
    const a = c.refine_withheld;
    await refine(a);
    await waitFor(() => expect(screen.getByTestId('refine-withheld').textContent).toBe(
      `Scholar review — the rewrite is withheld: ${a.body.review_note}`));
    expect(screen.queryByTestId('refine-approved')).toBeNull();
    expect(screen.getByTestId('tool-result-text').textContent).toContain(a.request.previous);
    expect(document.body.textContent).not.toContain(c.refine_approved.body.refined);
  });

  it('a rewrite a scholar approved is shown, with who approved it and on what footing', async () => {
    const a = c.refine_approved;
    await refine(a);
    await waitFor(() => expect(screen.getByTestId('refine-approved').textContent).toBe(
      `Scholar review — this rewrite was approved: ${a.body.scholar_review.basis}`));
    expect(a.body.scholar_review.basis).toContain('attested, not verified');
    expect(screen.queryByTestId('refine-withheld')).toBeNull();
    expect(screen.getByTestId('tool-result-text').textContent).toContain(a.body.refined);
  });

  const studioReads = (over: Record<string, Answer>) => {
    const s = studio as any;
    return serve({ '/api/v1/auth/me': s.me, '/api/v1/qep/suwar': s.suwar, '/api/v1/qep/status': s.status,
      '/api/v1/qep/translation/status': { status: 200, body: { ...s.translation_status.body, available: true } },
      [`/api/v1/qep/hifz/progress/${s.uid}`]: s.progress_after, [`/api/v1/qep/gamification/${s.uid}`]: s.gamification, ...over });
  };

  it('a composed translation is said to be withheld in the server\'s words, and none of it is drawn', async () => {
    const a = c.translation;
    const sent = studioReads({ '/api/v1/qep/translation/translate': a });
    const { container } = render(<QEPStudio />);
    await waitFor(() => expect(screen.getByRole('button', { name: /Translate to English/ })).toBeTruthy());
    const box = screen.getByRole('button', { name: /Translate to English/ }).closest('div')!.parentElement!.querySelector('textarea')
      ?? container.querySelectorAll('textarea')[container.querySelectorAll('textarea').length - 1];
    fireEvent.change(box, { target: { value: a.request.text } });
    press(/Translate to English/);
    await waitFor(() => expect(screen.getByTestId('qep-translation-withheld').textContent).toBe(a.body.withheld_note));
    expect(screen.queryByTestId('qep-translation-text')).toBeNull();
    expect(screen.getByText(a.body.label)).toBeTruthy();
    expect(sent.find(x => x.url.endsWith('/translate'))!.body.text).toBe(a.request.text);
  });

  it('an approved lesson says that a model wrote it, who approved it by role, when, which version and its sources', async () => {
    const a = c.lesson_approved, l = a.body.approved_label;
    studioReads({ '/api/v1/qep/tajweed/lesson': a });
    render(<QEPStudio />);
    press('Generate');
    await waitFor(() => expect(screen.getByTestId('qep-lesson-label').textContent).toContain(
      `${l.ai_assisted ? 'AI-assisted' : 'not AI-assisted'} · approved by ${l.reviewer} on ${l.approved_on} · version ${l.version}`));
    expect(l.ai_assisted).toBe(true);
    expect(screen.getByTestId('qep-lesson-label').textContent).not.toContain('A made-up scholar');   // the role, never the name
  });

  it('a lesson not yet approved carries no approval label', async () => {
    studioReads({ '/api/v1/qep/tajweed/lesson': c.lesson_withheld });
    render(<QEPStudio />);
    press('Generate');
    await waitFor(() => expect(screen.getByTestId('qep-lesson-withheld')).toBeTruthy());
    expect(screen.queryByTestId('qep-lesson-label')).toBeNull();
  });

  it('a legal answer lists each Act it names with where it was read, and says one was withheld without naming it', async () => {
    const f = lawReads as any, a = c.research;
    const ok = (body: unknown) => ({ status: 200, body });
    serve({ '/api/v1/law/templates': ok(f.templates), '/api/v1/law/tools': ok(f.tools), '/api/v1/law/help': ok(f.help),
      '/api/v1/law/urgent': ok(f.urgent), '/api/v1/law/checklists': ok(f.checklists), '/api/v1/native-ai/status': ok(f.serving) });
    vi.spyOn(axios, 'post').mockResolvedValue({ data: a.body } as never);
    render(<MemoryRouter><AdaptiveUIProvider><LawHub /></AdaptiveUIProvider></MemoryRouter>);
    fireEvent.click(await screen.findByRole('button', { name: 'Research' }));
    fireEvent.change(screen.getByLabelText('Legal question'), { target: { value: a.request.question } });
    press(/Research question/);
    const box = await screen.findByTestId('law-research-authorities');
    const [shown] = a.body.authorities.shown, [held] = a.body.authorities.withheld;
    expect(within(box).getAllByTestId('law-research-authority').map(e => e.textContent)).toEqual([
      `${shown.name}: ${shown.basis}, ${shown.checked}.`]);
    expect(within(box).getAllByTestId('law-research-authority-withheld').map(e => e.textContent!.trim())).toEqual([
      `An Act withheld from the answer: ${held.basis}.`]);
    expect(document.body.textContent).not.toMatch(/Made Up/);
  });

  it('a journey started from a withheld answer says so, by the reason, and starts from the question only', async () => {
    const reason = c.refine_withheld.body.review_note as string;
    sessionStorage.setItem('ws_genesis_seed_g150', JSON.stringify({ title: 'A tool', domain: 'science', input: 'G150 made up: my question',
      output: '', output_withheld: reason }));
    serve({});
    render(<MemoryRouter initialEntries={['/genesis?seed=seed_g150']}><GenesisJourney /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('genesis-seed-withheld').textContent).toBe(
      `The domain tool's answer was withheld, so this journey starts from your question only: ${reason}`));
    expect((screen.getByPlaceholderText(/Describe the problem to solve/) as HTMLTextAreaElement).value).toBe('G150 made up: my question');
  });

  it('a project whose description was changed still shows the words the person first wrote', async () => {
    const p = c.project.body;
    vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
      if (url === '/api/v1/projects/') return { status: 200, data: c.projects.body };
      if (url === `/api/v1/projects/${p.id}`) return { status: 200, data: p };
      throw Object.assign(new Error('404'), { isAxiosError: true, response: { status: 404, data: { detail: 'none' } } });
    });
    serve({});
    render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter><ProjectsHub /></MemoryRouter></QueryClientProvider>);
    fireEvent.click(await screen.findByRole('button', { name: new RegExp(`^${p.title}`) }));
    await waitFor(() => expect(screen.getByTestId('project-first-words').textContent).toContain(`: ${p.first_description}`));
    expect(screen.getByTestId('project-first-words').textContent).toContain('What you first wrote');
    expect(screen.queryByTestId('project-first-words-not-kept')).toBeNull();
    expect(p.first_description).not.toBe(p.description);
  });

  it('an idea too thin to start is asked about, and "Go ahead anyway" sends nothing until a domain is chosen', async () => {
    const g = genesis as any;
    const sent = serve({ '/api/v1/economy/entity-types': { status: 200, body: g.entity_types }, '/api/v1/genesis/price': { status: 200, body: g.price },
      '/api/v1/genesis/journey': { status: 200, body: g.journey } });
    render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
    fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: 'help people' } });
    fireEvent.click(screen.getByText('Launch Genesis Journey'));
    const anyway = await screen.findByTestId('genesis-asking-anyway') as HTMLButtonElement;
    expect(anyway.disabled).toBe(true);
    fireEvent.click(anyway);
    expect(sent.filter(x => x.url === '/api/v1/genesis/journey')).toEqual([]);
    fireEvent.click(screen.getByRole('button', { name: 'care' }));
    await waitFor(() => expect((screen.getByTestId('genesis-asking-anyway') as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(screen.getByTestId('genesis-asking-anyway'));
    await waitFor(() => expect(sent.filter(x => x.url === '/api/v1/genesis/journey').map(x => [x.body.problem, x.body.domain])).toEqual([['help people', 'care']]));
  });

  it('an output opened from its link in My Work is said by its title, and one not there is never said as opened', async () => {
    localStorage.clear();
    saveOutput({ kind: 'domain-tool', title: 'G150 made up: an answer', domain: 'science', summary: '', content: c.refine_approved.body.refined } as any, signInNow());
    const id = listOutputs().find(x => x.title === 'G150 made up: an answer')!.id;
    const first = render(<MemoryRouter initialEntries={[`/my-work?item=${id}`]}><MyWork /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('mywork-asked').textContent).toBe('Opened below: G150 made up: an answer.'));
    first.unmount();
    render(<MemoryRouter initialEntries={['/my-work?item=not-there']}><MyWork /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('mywork-asked').textContent).toContain('The result you were sent here for is not in My Work.'));
  });

  it('G168 a project made before its first words were kept says they were not', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    const p = c.project.body;
    vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
      if (url === '/api/v1/projects/') return { status: 200, data: JSON.parse(JSON.stringify(c.projects.body), (k, v) => (k === 'first_description' ? null : v)) };
      if (url === `/api/v1/projects/${p.id}`) return { status: 200, data: { ...p, first_description: null } };
      throw Object.assign(new Error('404'), { isAxiosError: true, response: { status: 404, data: { detail: 'none' } } });
    });
    serve({});
    render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter><ProjectsHub /></MemoryRouter></QueryClientProvider>);
    fireEvent.click(await screen.findByRole('button', { name: new RegExp(`^${p.title}`) }));
    await waitFor(() => expect(screen.getByTestId('project-first-words-not-kept').textContent).toContain('were not kept: it was made before they were recorded.'));
  });
});
