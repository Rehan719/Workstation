// W996 (FU-399 part 28) — the Law hub, rendered against the Law routes' own answers.
//
// The hub says what this machine does in Law before any form: the tools that call no model come first, then each
// form's sentence for what it returns with no model, then the template list with the one it holds for a qualified
// read. This mounts the real page against the answers its reads gave on a fresh store (LawHub.fixture.json, captured
// by w996_capture.py), and has the server refuse each read. A refusal says the server's reason, and a count on the
// page is the server's.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import captured from './LawHub.fixture.json';
import { LawHub } from './LawHub';

type Reply = { status: number; body: unknown; notJson?: boolean };
const ok = (body: unknown): Reply => ({ status: 200, body });
const refused = (status: number, detail: string): Reply => ({ status, body: { detail } });

const TEMPLATES = '/api/v1/law/templates';
const TOOLS = '/api/v1/law/tools';
//  W1818 - the review-options answer each Law form's tier card reads
const RO = (endpoint: string) => `/api/v1/review-options?endpoint=${encodeURIComponent(endpoint)}`;

function serve(over: Record<string, Reply> = {}) {
  const base: Record<string, Reply> = {
    [TEMPLATES]: ok(captured.templates), [TOOLS]: ok(captured.tools),
    '/api/v1/native-ai/status': ok(captured.serving), '/api/v1/law/help': ok(captured.help),
    '/api/v1/law/urgent': ok(captured.urgent),   // W1166
    '/api/v1/law/checklists': ok(captured.checklists),   // W1168
    ...Object.fromEntries(Object.entries(captured.review_options).map(([ep, a]) => [RO(ep), ok(a)])),   // W1818
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = (url in over ? over[url] : base[url]) ?? refused(404, `not served in this test: ${url}`);
    return {
      ok: r.status < 400, status: r.status, statusText: '',
      json: async () => { if (r.notJson) throw new SyntaxError('Unexpected token < in JSON at position 0'); return r.body; },
    };
  }));
}

function mount() {
  render(
    <MemoryRouter>
      <AdaptiveUIProvider>
        <LawHub />
      </AdaptiveUIProvider>
    </MemoryRouter>,
  );
}

describe('LawHub, rendered against the Law routes\' own answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('the urgent routes come before anything else on the page, in the route\'s own words', async () => {
    serve();
    mount();
    const box = await screen.findByTestId('law-urgent');
    expect(box.compareDocumentPosition(screen.getByRole('heading', { level: 1 })) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(Array.from(box.querySelectorAll('[data-testid="urgent-situation"]')).map(e => e.textContent))
      .toEqual(captured.urgent.routes.map(r => r.situation));
    expect(Array.from(box.querySelectorAll('[data-testid="urgent-step"]')).map(e => e.textContent))
      .toEqual(captured.urgent.routes.flatMap(r => r.steps));
    expect(box.querySelector('[data-testid="urgent-basis"]')!.textContent).toBe(captured.urgent.basis);
  });

  it('a list of urgent routes that could not be read is said in its place, with the line to call 999', async () => {
    serve({ '/api/v1/law/urgent': refused(503, 'the register of sources could not be read') });
    mount();
    const note = await screen.findByTestId('law-urgent-note');
    expect(note.textContent).toBe('The urgent routes could not be read (Failed (HTTP 503): the register of sources '
      + 'could not be read). '
      + 'If you are in immediate danger, call 999.');
    expect(screen.queryByTestId('law-urgent')).toBeNull();
    expect(note.compareDocumentPosition(screen.getByRole('heading', { level: 1 })) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  //  W1167 (P5.11 clause 7) - the research route's own answer to a question on a regulated subject (its POST is
  //  axios's, answered here with the answer the route gave): its row after the urgent routes, before the people
  it('a question on a regulated subject is answered by its row and a route, after the urgent routes', async () => {
    serve();
    const a = captured.research_boundary;
    const post = vi.spyOn(axios, 'post').mockResolvedValue({ data: a } as never);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Research' }));
    fireEvent.change(screen.getByLabelText('Legal question'), { target: { value: a.question } });
    fireEvent.click(screen.getByRole('button', { name: /Research question/ }));
    const box = await screen.findByTestId('law-research-boundary');
    expect(post.mock.calls[0][0]).toBe('/api/v1/law/research');
    const b = a.boundary;
    expect(within(box).queryAllByTestId('boundary-subject').map(e => e.textContent)).toEqual([`${b.subject}: regulated advice, not answered here`]);
    expect(within(box).queryAllByTestId('boundary-regulated').map(e => e.textContent)).toEqual([`${b.regulated}.`]);
    expect(within(box).queryAllByTestId('boundary-words').map(e => e.textContent)).toEqual(b.words);
    //  W1181 - each quote says the page it is from, inside its own item: the page the route named for it, or none
    const items = Array.from(box.querySelectorAll('li')).filter(li => li.querySelector('[data-testid="boundary-words"]'));
    expect(items.map(li => [li.querySelector('[data-testid="boundary-words"]')?.textContent,
      li.querySelector('[data-testid="boundary-words-from"]')?.textContent ?? null]))
      .toEqual(b.words.map((w, i) => {
        const s = b.sources.find(x => x.id === b.words_from[i]);
        return [w, s ? ` (${s.name ?? s.id})` : null];
      }));
    expect(within(box).queryAllByTestId('boundary-place').map(e => e.textContent)).toEqual(b.places.map(p => `${p.nation}: ${p.name} (${p.own_site})`));
    expect(within(box).queryAllByTestId('boundary-read').map(e => e.textContent)).toEqual([`Read: ${b.sources.map(s => `${s.name}, ${s.checked}`).join('; ')}.`]);
    expect(within(box).queryAllByTestId('boundary-regulator').map(e => e.textContent)).toEqual(
      [`Regulator: ${b.regulator.name}. Its own page was read: ${b.regulator.page.name}, ${b.regulator.page.checked}.`]);
    //  the urgent routes come first, the people it is routed to after, and the answer's text is the route's message
    expect(screen.getByTestId('law-research-urgent').compareDocumentPosition(box) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(box.compareDocumentPosition(screen.getByTestId('law-routed-to-people')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByText(a.analysis)).toBeTruthy();
    // W1976 (F06) - the regulated subject is said as regulated advice not answered here, each route with where its words come from
    await waitFor(() => expect(screen.getByTestId('regulated-boundary').textContent).toContain('regulated advice, not answered here'));
    expect(screen.getAllByTestId('boundary-words-from')[0].textContent).toContain('(Find an immigration adviser (GOV.UK))');
  });

  it('what runs here is the server\'s, and the count of forms that need a model is its list\'s', async () => {
    serve();
    mount();
    const noModel = captured.tools.needs_no_model;
    expect(await screen.findAllByTestId('law-no-model-tool')).toHaveLength(noModel.length);
    const n = captured.tools.needs_a_model.length;
    expect(screen.getByTestId('law-forms-need-a-model').textContent).toMatch(
      new RegExp(`^The ${n === 1 ? 'one form' : `${n} forms`} further down need${n === 1 ? 's' : ''} a model\\.`));
    // W1976 (F06) - the card that holds them, under its own heading, before any form
    await waitFor(() => expect(screen.getByTestId('law-what-runs-here').textContent).toMatch(/^What this machine does in Law/));
    // W1976 review - the heading is drawn before any answer, so the card is read by what it holds: the tools that call
    // no model, by the names the server lists, and it stands before the statute panel and the matter forms
    const card = screen.getByTestId('law-what-runs-here');
    await waitFor(() => expect(within(card).getAllByTestId('law-no-model-tool').map(e => e.querySelector('span')?.textContent))
      .toEqual(noModel.map((t: { name: string }) => t.name)));
    expect(card.compareDocumentPosition(screen.getByTestId('law-statute-panel')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(card.compareDocumentPosition(screen.getByTestId('matter-assembly-panel')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('a list with a different number of forms is counted as the server lists them', async () => {
    const one = { ...captured.tools, needs_a_model: captured.tools.needs_a_model.slice(0, 1) };
    serve({ [TOOLS]: ok(one) });
    mount();
    await waitFor(() => expect(screen.getByTestId('law-forms-need-a-model').textContent).toMatch(/^The one form further down needs a model\./));
  });

  it('a refused read of the tools says the server\'s reason', async () => {
    serve({ [TOOLS]: refused(503, 'the tools register is being rebuilt') });
    mount();
    await waitFor(() => expect(screen.getByTestId('law-tools-note').textContent).toBe(
      'What each Law tool does could not be read (Failed (HTTP 503): the tools register is being rebuilt), so nothing is said about it here. Each answer still says what composed it.'));
  });

  it('a refused read of the templates says the server\'s reason on the draft tab', async () => {
    serve({ [TEMPLATES]: refused(502, 'the template store did not answer') });
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Draft' }));
    await waitFor(() => expect(screen.getByTestId('law-templates-note').textContent).toMatch(
      /^The template list could not be read \(Failed \(HTTP 502\): the template store did not answer\), so the templates typed/));
  });

  it('an answer that is not JSON is said by its status, not by the parser', async () => {
    serve({ [TOOLS]: { status: 502, body: null, notJson: true } });
    mount();
    await waitFor(() => expect(screen.getByTestId('law-tools-note').textContent)
      .toMatch(/^What each Law tool does could not be read \(Failed \(HTTP 502\): /));
    expect(screen.getByTestId('law-tools-note').textContent).not.toContain('Unexpected token');   // once it has settled
  });

  it('the templates held for a qualified read are said on the draft tab', async () => {
    serve();
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Draft' }));
    const held = captured.templates.held;
    await waitFor(() => expect(screen.getByTestId('law-templates-held').textContent).toContain(held.reason));
  });

  // W1195 (P5.18 clause 4) - the reserved documents, beside the held line, with what the screen reads
  it('the reserved documents are said on the draft tab, with what the screen of a request reads', async () => {
    serve();
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Draft' }));
    const reserved = captured.templates.reserved;
    await waitFor(() => expect(screen.getByTestId('law-templates-reserved').textContent).toContain(reserved.reason));
    expect(screen.getByTestId('law-templates-reserved').textContent).toContain(reserved.screen_basis);
  });

  // W1195 (review PW5) - the person's half of 'refused through the route a person would use': words typed on the
  // Draft tab are posted, the route refuses them (its own answer, captured by a real POST), and the page says the
  // route's reason whole, never a status or a guess
  it('a reserved document asked for in a listed template\'s words is refused, in the route\'s own words', async () => {
    serve();
    const refusal = captured.generate_refused;
    const post = vi.spyOn(axios, 'post').mockRejectedValue(
      { response: { status: refusal.status, data: { detail: refusal.detail } } } as never);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Draft' }));
    const asked = refusal.request;
    fireEvent.change(await screen.findByLabelText('Template'), { target: { value: asked.template_id } });
    fireEvent.change(screen.getByLabelText('Parties (key: value per line)'),
      { target: { value: Object.entries(asked.parties).map(([k, v]) => `${k}: ${v}`).join('\n') } });
    fireEvent.change(screen.getByLabelText('Custom instructions (optional)'), { target: { value: asked.custom_instructions } });
    fireEvent.click(screen.getByRole('button', { name: /Draft document/ }));
    expect(await screen.findByText(refusal.detail)).toBeTruthy();
    expect(post.mock.calls[0][0]).toBe('/api/v1/law/generate');
    const body = post.mock.calls[0][1] as { template_id: string; parties: unknown; custom_instructions: string };
    expect([body.template_id, body.parties, body.custom_instructions]).toEqual(
      [asked.template_id, asked.parties, asked.custom_instructions]);
  });

  // W1741 (P5.15) - a composed research answer: the urgent routes first, the answer, and the help from a person under
  // it, each place with what it is for and for whom; the form asks for no facts
  it('a composed research answer shows the urgent routes first and the help from a person under it', async () => {
    serve();
    const a = captured.research_composed;
    const post = vi.spyOn(axios, 'post').mockResolvedValue({ data: a } as never);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Research' }));
    expect(screen.queryByLabelText('Context / facts (optional)')).toBeNull();
    fireEvent.change(screen.getByLabelText('Legal question'), { target: { value: a.question } });
    fireEvent.click(screen.getByRole('button', { name: /Research question/ }));
    const help = await screen.findByTestId('law-research-help');
    expect(post.mock.calls[0][0]).toBe('/api/v1/law/research');
    expect((post.mock.calls[0][1] as Record<string, unknown>).context).toBeUndefined();
    expect(a.method).toBe('general information');
    const items = Array.from(help.querySelectorAll('li'));
    expect(items).toHaveLength(a.help_from_a_person.length);
    items.forEach((li, i) => expect(li.textContent).toContain(`${a.help_from_a_person[i].name} - ${a.help_from_a_person[i].for_what}`));
    expect(screen.getByTestId('law-research-urgent').compareDocumentPosition(help) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.queryByTestId('law-routed-to-people')).toBeNull();
    // W1976 (F06) - each place says for whom and when its page was read, in the server's words
    await waitFor(() => expect(screen.getAllByTestId('law-routed-checked')).toHaveLength(a.help_from_a_person.length));
    screen.getAllByTestId('law-routed-checked').forEach((e, i) => {
      const p = a.help_from_a_person[i];
      expect(e.textContent).toContain(p.checked);
      for (const nation of p.nations) expect(e.textContent).toContain(nation);
    });
  });

  // W1741 - the analyser explains what clauses of a kind commonly mean: its focus defaults to the general one and its
  // options say what each asks for; its answer carries the help from a person; no form says "own AI"
  it('the analyser defaults to the general focus with plain labels, and its answer carries the help list', async () => {
    serve();
    const a = captured.analyse_composed;
    vi.spyOn(axios, 'post').mockResolvedValue({ data: a } as never);
    mount();
    const focus = await screen.findByLabelText('What to explain') as HTMLSelectElement;
    expect(focus.value).toBe('general');
    expect(Array.from(focus.options).map(o => o.textContent)).toEqual(['The clauses in general',
      'Clauses people often ask a solicitor about', 'Clauses that relate to rules such as data protection',
      'Clauses often discussed before signing']);
    expect(document.body.textContent).not.toContain('own AI');
    fireEvent.change(screen.getByLabelText('Legal document text'), { target: { value: 'This made-up agreement.' } });
    fireEvent.click(screen.getByRole('button', { name: /Analyse document/ }));
    const help = await screen.findByTestId('law-analyse-help');
    expect(help.querySelectorAll('li')).toHaveLength(a.help_from_a_person.length);
  });

  // W1742 (P5.18, P5.15) - the clerk's card is drawn only when the server lists the clerk; a production deployment's
  // list (captured with ENVIRONMENT=production in the capture process) does not, and no element of the clerk is drawn.
  // The heading says plainly what the page is.
  it('the heading says Law, and the clerk is drawn only when the server lists it', async () => {
    serve();
    mount();
    expect(captured.tools.needs_no_model.map(t => t.id)).toContain('matter');
    const clerk = () => document.querySelector('[data-testid="matter-assembly-panel"]');
    await waitFor(() => expect(clerk()).not.toBeNull());
    expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Law');
    expect(screen.getByTestId('law-what-this-page-is').textContent).toBe(
      'General legal information and document tools. Not legal advice.');
    expect(document.body.textContent).not.toContain('Bastion of Order');
  });

  it('the list a production deployment serves leaves the clerk out, and no element of the clerk is drawn', async () => {
    serve({ [TOOLS]: ok(captured.tools_production) });
    mount();
    expect(captured.tools_production.needs_no_model.map(t => t.id)).toEqual(['statute', 'help', 'time_limit']);
    await waitFor(() => expect(screen.getAllByTestId('law-no-model-tool')).toHaveLength(3));
    expect(document.querySelector('[data-testid="matter-assembly-panel"]')).toBeNull();
  });

  // W1818 (P5.15 clause 7, Law) - the tier card: for each form, the review it has reached and the Law reviewer agent's
  // calibration, each in the server's words, and what the Law reviewer is in the Law router's sentence. On a fresh store
  // the reviewer has no run of its own, so it is said uncalibrated and no rates are drawn.
  it('the tier card says each form\'s review and the Law reviewer\'s calibration as the server says them', async () => {
    serve();
    mount();
    const ro: Record<string, any> = captured.review_options;
    const order = ['/api/v1/law/analyse', '/api/v1/law/generate', '/api/v1/law/research'];
    await waitFor(() => expect(screen.getAllByTestId('law-tier-reviewer').map(e => e.textContent))
      .toEqual(order.map(ep => `Reviewer agent (${ro[ep].reviewer.agent}): ${ro[ep].reviewer.label} — ${ro[ep].reviewer.basis}.`)));
    expect(ro['/api/v1/law/research'].reviewer.label).toBe('Uncalibrated');
    expect(screen.getAllByTestId('law-tier-review').map(e => e.textContent))
      .toEqual(order.map(ep => `Review reached: ${ro[ep].review.label} — ${ro[ep].review.basis}.`));
    expect(document.querySelectorAll('[data-testid="law-tier-reviewer-rates"]')).toHaveLength(0);
    await waitFor(() => expect(screen.getByTestId('law-reviewer-said').textContent).toBe(captured.tools.reviewer.said));
    // W1976 (F06) - the card the lines stand in, under its heading
    await waitFor(() => expect(screen.getByTestId('law-tiers').textContent).toMatch(/^The review each form has reached/));
    // W1976 review - the heading is drawn before any answer: the card holds the server's lines (each form's reviewer and
    // the reviewer's own sentence), so it is read by what it holds
    const tiers = screen.getByTestId('law-tiers');
    expect(screen.getAllByTestId('law-tier-reviewer').every(e => tiers.contains(e))).toBe(true);
    expect(tiers.contains(screen.getByTestId('law-reviewer-said'))).toBe(true);
  });

  it('a tier that could not be read is said on its form\'s line, and no tier is shown there', async () => {
    serve({ [RO('/api/v1/law/research')]: refused(503, 'the record of reviews could not be read') });
    mount();
    await waitFor(() => expect(screen.getAllByTestId('law-tier-refusal').map(e => e.textContent)).toEqual([
      'The tier of review this form has reached could not be read, so none is shown: Failed (HTTP 503): the record of '
      + 'reviews could not be read']));
    await waitFor(() => expect(screen.getAllByTestId('law-tier-reviewer')).toHaveLength(2));
  });

  // W1975 (F05) - the routed own-case answer's published material (W1808), captured by w1975_capture.py: each rule's
  // words with what it applies to and what it was read from, each list's items in the page's words, and the rows each
  // was read from with the day each was read
  it('a question about the person\'s own case draws each rule\'s words, each list\'s items and the day each row was read', async () => {
    serve();
    const a = captured.research_own_case;
    vi.spyOn(axios, 'post').mockResolvedValue({ data: a } as never);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Research' }));
    fireEvent.change(screen.getByLabelText('Legal question'), { target: { value: a.question } });
    fireEvent.click(screen.getByRole('button', { name: /Research question/ }));
    const box = await screen.findByTestId('law-research-published-material');
    const items = Array.from(box.querySelectorAll('[data-testid="law-research-material-item"]'));
    expect(items).toHaveLength(a.published_material.length);
    const m = a.published_material as any[];
    items.forEach((li, i) => {
      const name = li.querySelector('[data-testid="law-research-material-name"]')?.textContent;
      expect(name).toBe(m[i].kind ? `${m[i].name} (${m[i].kind})` : m[i].name);
      const words = Array.from(li.querySelectorAll('[data-testid="law-research-material-words"]')).map(e => e.textContent);
      const want = [...(m[i].periods ?? []).map((p: any) => `\u201c${p.words}\u201d - ${p.applies_to} (${p.read_from})`),
        ...(m[i].list?.groups ?? []).flatMap((g: any) => g.items.map((w: string) => `\u201c${w}\u201d`))];
      expect(words).toEqual(want);
      const rows = m[i].sources ?? m[i].list?.sources ?? [];
      const read = li.querySelector('[data-testid="law-research-material-read"]')?.textContent ?? null;
      expect(read).toBe(rows.length ? `Read: ${rows.map((s: any) => `${s.name}, ${s.checked}`).join('; ')}.` : null);
    });
    expect(m.some(x => (x.periods ?? []).length > 0) && m.some(x => x.list)).toBe(true);
    expect(box.compareDocumentPosition(screen.getByTestId('law-routed-to-people')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  // W1975 (F05) - a composed answer's other authorities (W1808), captured by w1975_capture.py: each shown with its row
  // and the day it was read, each removed said by its kind and why
  it('a composed answer draws each other authority it names, shown or removed', async () => {
    serve();
    const a = captured.research_other_authorities;
    vi.spyOn(axios, 'post').mockResolvedValue({ data: a } as never);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Research' }));
    fireEvent.change(screen.getByLabelText('Legal question'), { target: { value: a.question } });
    fireEvent.click(screen.getByRole('button', { name: /Research question/ }));
    const box = await screen.findByTestId('law-research-other-authorities');
    const o = a.authorities.other as any;
    expect(o.shown.length).toBeGreaterThan(0);
    expect(o.withheld.length).toBeGreaterThan(0);
    expect(Array.from(box.querySelectorAll('[data-testid="law-research-other-authority"]')).map(e => e.textContent))
      .toEqual(o.shown.map((s: any) => `${s.name} (${s.kind}): ${s.basis}, ${s.checked}.`));
    expect(Array.from(box.querySelectorAll('[data-testid="law-research-other-authority-withheld"]')).map(e => e.textContent))
      .toEqual(o.withheld.map((w: any) => `Removed from the answer: ${w.kind}${w.times > 1 ? ` (named ${w.times} times)` : ''}: ${w.basis}.`));
    expect(box.textContent).toContain(o.basis);
  });

  it('G168 an authority taken out of an answer is said with its reason, one line for each', async () => {
    serve();
    const a = captured.research_other_authorities;
    vi.spyOn(axios, 'post').mockResolvedValue({ data: a } as never);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Research' }));
    fireEvent.change(screen.getByLabelText('Legal question'), { target: { value: a.question } });
    fireEvent.click(screen.getByRole('button', { name: /Research question/ }));
    const o = a.authorities.other as any;
    const out = await screen.findAllByTestId('law-research-other-authority-withheld');
    expect(out).toHaveLength(o.withheld.length);
    expect(out[0].textContent).toContain(`Removed from the answer: ${o.withheld[0].kind}`);
    expect(out[0].textContent).toContain(o.withheld[0].basis);
  });
});
