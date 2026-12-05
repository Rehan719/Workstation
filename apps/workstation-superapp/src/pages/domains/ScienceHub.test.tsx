// W1004 (FU-399 part 34) — the Science hub, rendered against the science routes' own answers.
//
// The hub offers its research tools (synthesis, hypotheses, experiment design, literature), filling their methodology
// selects from the methodologies the API lists, each by its name. This mounts the real page against the answers its
// reads gave on a fresh store (ScienceHub.fixture.json, captured by w1004_capture.py), and has the server refuse the
// list and answer it empty. A refusal says the server's reason, and an empty list is said as empty, not as unread.
//
// W2300 (SC01, P10.1) - each of the four tools' answers, as the route gave it on the floor (the same capture's
// `answers`), draws what it is (what_this_is, and the sources retrieved: none) beneath its text, in the server's words;
// and the registry's cards call no output an evidence report or a map of key works.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import { TOOL_REGISTRY } from '../../lib/toolRegistry';
import captured from './ScienceHub.fixture.json';
import { ScienceHub } from './ScienceHub';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const refused = (status: number, detail: string): Reply => ({ status, body: { detail } });

const METHODS = '/api/v1/science/methodologies';

function serve(over: Record<string, Reply> = {}) {
  const base: Record<string, Reply> = { [METHODS]: ok(captured.methodologies), '/api/v1/native-ai/status': ok(captured.serving) };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = (url in over ? over[url] : base[url]) ?? refused(404, `not served in this test: ${url}`);
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
}

function mount() {
  render(
    <MemoryRouter>
      <AdaptiveUIProvider>
        <ScienceHub />
      </AdaptiveUIProvider>
    </MemoryRouter>,
  );
}

const offered = () => Array.from((screen.getByLabelText('Methodology') as HTMLSelectElement).options)
  .map(o => [o.value, o.textContent]);

describe('ScienceHub, rendered against the science routes\' own answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  // W2300 (SC01, P10.1) - the tab, the field the question goes in, the button, and the answer the route gave
  const TOOLS: [string, string | null, string, RegExp, any][] = [
    ['the research synthesis', null, 'Research question', /Synthesise report/, captured.answers.synthesise],
    ['the hypotheses', 'Hypotheses', 'Research question', /Generate hypotheses/, captured.answers.hypothesis],
    ['the experiment design', 'Experiment Design', 'Hypothesis to test', /Design the study/, captured.answers.experiment_design],
    ['the literature outline', 'Literature', 'Research question', /Map the literature/, captured.answers.literature],
  ];
  it.each(TOOLS)('%s draws what it is beneath its text, in the server\'s words', async (_n, tab, field, button, got) => {
    serve();
    vi.spyOn(axios, 'post').mockResolvedValue({ data: got } as never);
    mount();
    if (tab) fireEvent.click(screen.getByRole('button', { name: tab }));
    fireEvent.change(await screen.findByLabelText(field), { target: { value: 'W2300 a made-up question' } });
    fireEvent.click(screen.getByRole('button', { name: button }));
    const line = await screen.findByTestId('science-what-this-is');
    expect(got.sources_retrieved).toBe(0);
    await waitFor(() => expect(screen.getByTestId('science-what-this-is').textContent).toBe(
      `${got.what_this_is} Sources retrieved: 0.`));
    expect(got.what_this_is).toContain('no source was retrieved or checked');
    const text = screen.getByTestId('tool-result-text');
    expect(!!(text.compareDocumentPosition(line) & Node.DOCUMENT_POSITION_FOLLOWING)).toBe(true);
  });

  it('the hypotheses answer carries the novelty sentence the page says', async () => {
    serve();
    mount();
    fireEvent.click(screen.getByRole('button', { name: 'Hypotheses' }));
    await screen.findByLabelText('Research question');
    expect(captured.answers.hypothesis.novelty_basis).toBeTruthy();
    expect(document.body.textContent).toContain(captured.answers.hypothesis.novelty_basis);
    // W1976 (F06) - a stated absence: the manufacturing-record gate has routes and no screen, and the page says so
    await waitFor(() => expect(screen.getByTestId('science-gmp-absent').textContent).toContain(
      'Not on this page: the manufacturing-record (GMP) gate'));
    expect(screen.getByTestId('science-gmp-absent').textContent).toContain('/api/v1/science/gmp/');
  });

  it('no Science card calls its output an evidence report or a map of key works', () => {
    const science = TOOL_REGISTRY.find(d => d.route === '/science');
    const said = (science?.tools ?? []).map(t => `${t.title} ${t.desc}`).join(' ').toLowerCase();
    expect(science?.tools.length).toBe(4);
    expect(said).not.toContain('evidence report');
    expect(said).not.toContain('key works');
    expect(said).toContain('no sources retrieved');
    expect(said).toContain('a review you would run');
  });

  it('the methodologies offered are the server\'s, each by its name', async () => {
    serve();
    mount();
    const listed = captured.methodologies.methodologies;
    await waitFor(() => expect(offered()).toEqual(listed.map(m => [m.id, m.name])));
    expect(screen.queryByTestId('science-methods-note')).toBeNull();
  });

  it('a refused read of the methodologies says the server\'s reason', async () => {
    serve({ [METHODS]: refused(503, 'the methodology register is locked') });
    mount();
    await waitFor(() => expect(screen.getByTestId('science-methods-note').textContent).toBe(
      'The methodology list could not be read (Failed (HTTP 503): the methodology register is locked), so only the '
      + 'methodologies typed on this page are offered.'));
  });

  it('an empty list of methodologies is said as empty, not as unread', async () => {
    serve({ [METHODS]: ok({ ...captured.methodologies, methodologies: [] }) });
    mount();
    await waitFor(() => expect(screen.getByTestId('science-methods-note').textContent).toBe(
      'The server lists no methodologies, so only the methodologies typed on this page are offered.'));
  });
});
