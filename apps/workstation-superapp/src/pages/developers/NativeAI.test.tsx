// W1048 (FU-399 part 67) — the Native AI page, rendered against its routes' own answers.
//
// On opening, the page reads the fabric's status and thirteen more records of the owned estate; it offers a completion,
// an ensemble, a quick swarm and a workflow tree. This mounts the real page against what each route answered on a fresh
// store with no model installed (NativeAI.fixture.json, captured by w1048_capture.py: every read on opening, one
// completion of the page's own default prompt, and the status route's own 500 when its read fails inside). Rendering
// found two defects, fixed in this round: every action's failure was said in one line under the header, far above its
// button, and kept on screen after a later success; and a failed read of the status dropped the route's reason.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './NativeAI.fixture.json';
import scope from '../EnergyScope.fixture.json';   // W1765
import routed from './NativeAI.route.fixture.json';   // W1976 (w1976_capture.py)
import { NativeAI } from './NativeAI';
import { setTechnicalDetails } from '../../components/TechnicalDetails';   // W1257

type Answer = { status: number; body: unknown };
const answers = { ...captured.answers, ...routed.answers } as Record<string, Answer>;   // W1976: the router's decision too
type Outcome = 'answered' | 'unreachable' | 'no reason';
const reply = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });

//  each read as its route answered it; each action's outcomes, in the order it is pressed
function serve(o: { statusFailed?: boolean; complete?: Outcome[]; swarm?: Outcome; tree?: Outcome; status?: unknown } = {}) {
  const complete = [...(o.complete ?? ['answered'])];
  const posted: unknown[] = [];
  const outcome = (x: Outcome | undefined, answered: Answer | null) => {
    if (x === 'unreachable') throw new TypeError('Failed to fetch');
    if (x === 'no reason' || !answered) return reply({ status: 500, body: {} });
    return reply(answered);
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { method?: string; body?: string }) => {
    if ((init?.method ?? 'GET') === 'GET') {
      //  W1242c - a status answer changed the way the server changes it, when a test gives one
      const a = o.statusFailed && url === '/api/v1/native-ai/status' ? captured.status_failed
        : o.status && url === '/api/v1/native-ai/status' ? { status: 200, body: o.status } : answers[url];
      return a ? reply(a) : reply({ status: 404, body: { detail: `not served here: ${url}` } });
    }
    posted.push([url, JSON.parse(init?.body ?? 'null')]);
    if (url === '/api/v1/native-ai/complete') return outcome(complete.shift(), captured.completed);
    if (url === '/api/v1/native-ai/swarm') return outcome(o.swarm, null);
    if (url === '/api/v1/native-ai/tree') return outcome(o.tree, null);
    return reply({ status: 404, body: { detail: `not served here: ${url}` } });
  }));
  return posted;
}

describe('NativeAI, rendered against its routes\' own answers', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    act(() => { setTechnicalDetails(false); });
  });

  // W1257 - the status is said first in plain words; the floor's label, what serves, the note and the basis are
  // technical labels, hidden until "Show technical details" is on
  it('opens on what each read answered: no model is connected, said in plain words, and no failure is said', async () => {
    serve();
    render(<NativeAI />);
    await waitFor(() => expect(screen.getByTestId('native-status-plain').textContent).toBe(
      'No AI model is connected yet; answers come from built-in rules.'));
    expect(screen.getByTestId('native-status-next-step').textContent).toContain('An administrator can');
    expect(screen.queryByText('Deterministic floor active')).toBeNull();
    expect(screen.queryByTestId('native-status-basis')).toBeNull();
    expect(screen.queryByTestId('native-status-error')).toBeNull();
  });

  it('with technical details on, shows the floor\'s label, what serves, the note and the basis beside the plain words', async () => {
    act(() => { setTechnicalDetails(true); });
    serve();
    render(<NativeAI />);
    expect(await screen.findByText('Deterministic floor active')).toBeTruthy();
    const st = answers['/api/v1/native-ai/status'].body as { active_model: string; mode: string; floor_note: string; floor_active_basis: string };
    expect(screen.getByText(`serving: ${st.active_model} · ${st.mode}`)).toBeTruthy();
    expect(screen.getByText(st.floor_note)).toBeTruthy();
    expect(screen.getByTestId('native-status-basis').textContent).toBe(`basis: ${st.floor_active_basis}`);
    expect(screen.getByTestId('native-status-plain').textContent).toBe('No AI model is connected yet; answers come from built-in rules.');
    act(() => { setTechnicalDetails(false); });
    expect(screen.queryByText('Deterministic floor active')).toBeNull();
  });

  //  G12 (F06's last part, FU-2171; W492's scan) - what serves is said where the model list is: on the captured answer no
  //  local model is read, so the native floor serves, with the local estate's sentence and the route's basis as the
  //  title (W492's two branches; this is the floor's)
  it('says what serves: the native floor, the local estate in the route\'s words, and the basis as its title', async () => {
    serve();
    render(<NativeAI />);
    const lc = answers['/api/v1/native-ai/lifecycle'].body as { serving_basis: string; configured_default: string;
                                                                  local_estate: { sentence: string } };
    await waitFor(() => expect(screen.getByTestId('serving-default').textContent).toContain('Serving: the native floor'));
    expect(screen.getByTestId('serving-default').getAttribute('title')).toBe(lc.serving_basis);
    //  CHANGED ON PURPOSE (G20, W2507; FU-2512): no default local name is in code, so the captured answer configures
    //  none (configured_default null) and the page names no configured model
    expect(lc.configured_default).toBeNull();
    expect(screen.getByTestId('local-estate-reading').textContent).toBe(` — ${lc.local_estate.sentence}`);
  });

  // W1242c - next to serve, by what a call declares, in the route's own words: the floor for both on the captured
  // status, and, with the switch on, a key set and no local model, the external provider for a declared call
  it('says next to serve by what a call declares, in the route\'s own words', async () => {
    const st = JSON.parse(JSON.stringify(answers['/api/v1/native-ai/status'].body));
    const next = st.next_to_serve;
    expect([next.declared_class.resource, next.no_class.resource]).toEqual(['native', 'native']);
    serve();
    render(<NativeAI />);
    await waitFor(() => expect(screen.getByTestId('native-status-next-declared').textContent).toBe(
      `Next to serve a call that declares what it carries: native — ${next.declared_class.basis}.`));
    expect(screen.getByTestId('native-status-next-undeclared').textContent).toBe(
      `Next to serve a call that declares nothing: native — ${next.no_class.basis}.`);
  });

  it('with an external provider next for a declared call, says it beside the floor for an undeclared one', async () => {
    const st = JSON.parse(JSON.stringify(answers['/api/v1/native-ai/status'].body));
    st.next_to_serve.declared_class = { resource: 'anthropic', is_model: true, basis: 'w1242c: the switch is on and no local model is reachable' };
    serve({ status: st });
    render(<NativeAI />);
    await waitFor(() => expect(screen.getByTestId('native-status-next-declared').textContent).toBe(
      'Next to serve a call that declares what it carries: anthropic — w1242c: the switch is on and no local model is reachable.'));
    expect(screen.getByTestId('native-status-next-undeclared').textContent).toContain('Next to serve a call that declares nothing: native — ');
  });

  it('a failed read of the fabric\'s status says the route\'s own reason', async () => {
    serve({ statusFailed: true });
    render(<NativeAI />);
    await waitFor(() => expect(screen.getByTestId('native-status-error').textContent).toBe(
      `The fabric's status could not be read: Failed (HTTP 500): ${captured.status_failed.body.detail}`));
  });

  it('a completion that reached no server is said beside its button, and a later one that is answered clears it', async () => {
    const posted = serve({ complete: ['unreachable', 'answered'] });
    render(<NativeAI />);
    fireEvent.click(await screen.findByRole('button', { name: /Run completion/ }));
    await waitFor(() => expect(screen.getByTestId('native-complete-error').textContent).toBe('Failed — backend unreachable.'));
    expect(screen.queryByTestId('native-status-error')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: /Run completion/ }));
    await waitFor(() => expect(screen.getByTestId('native-complete-tokens').textContent).toContain('tokens:'));
    expect(screen.queryByTestId('native-complete-error')).toBeNull();
    //  asked what the capture asked: the page's own default prompt and tier
    expect(posted[1]).toEqual(['/api/v1/native-ai/complete', captured.ask]);
  });

  it('the swarm and the tree each say their failure beside their own button', async () => {
    serve({ swarm: 'unreachable', tree: 'no reason' });
    render(<NativeAI />);
    fireEvent.click(await screen.findByRole('button', { name: /Run quick swarm/ }));
    await waitFor(() => expect(screen.getByTestId('native-swarm-error').textContent).toBe('Failed — backend unreachable.'));
    fireEvent.click(screen.getByRole('button', { name: /Plan \+ run workflow tree/ }));
    await waitFor(() => expect(screen.getByTestId('native-tree-error').textContent).toBe('Workflow-tree run failed (HTTP 500).'));
    expect(screen.getByTestId('native-swarm-error').textContent).toBe('Failed — backend unreachable.');
    expect(screen.queryByTestId('native-status-error')).toBeNull();
  });
});

// W1765 (S18.1, the Owner's ruling of 2026-11-22) - whose figure the energy is, in the server's words: the scope
// sentence as the route answered it on a fresh store with the work budget off (EnergyScope.fixture.json, captured by
// scripts/round_tools/captures/w1765_capture.py)
describe('NativeAI says whose figure the work budget left is (W1765)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    act(() => { setTechnicalDetails(false); });
  });

  it('the homeostasis answer\'s scope sentence is drawn beside the figure, as the route said it', async () => {
    const key = '/api/v1/native-ai/homeostasis';
    const kept = answers[key];
    answers[key] = { status: 200, body: scope.homeostasis } as Answer;
    try {
      act(() => { setTechnicalDetails(true); });
      serve();
      render(<NativeAI />);
      await waitFor(() => expect(screen.getByTestId('native-energy-scope').textContent).toBe(scope.homeostasis.organism.energy_scope_said));
    } finally {
      answers[key] = kept;
    }
  });

  // W1976 (F06) - the router's decision in its own words, asked with the form's defaults (NativeAI.route.fixture.json,
  // captured by w1976_capture.py on a fresh store with no model installed): the tier it chose and why, each tier it
  // rejected with its reason, and the Owner's ruled tie-break order, with no score
  it('the router\'s decision says the tier it chose, each tier it rejected and why, and the ruled tie-break order', async () => {
    serve();
    render(<NativeAI />);
    fireEvent.click(await screen.findByTestId('route-ask'));
    const r = routed.answers['/api/v1/native-ai/route?domain=classification&risk=normal&data_class=internal'].body;
    await waitFor(() => expect(screen.getByTestId('route-chosen').textContent).toBe(`${r.tier} — ${r.basis}`));
    await waitFor(() => expect(screen.getByTestId('route-decision').textContent).toContain(
      `rejected ${r.considered[0].tier}: ${r.considered[0].why_not}`));
    expect(screen.getByTestId('route-tie-break').textContent).toContain(
      `Tie-break, in the ruled order ${r.tie_break.order.join(' → ')}: ${r.tie_break.basis}.`);
    expect(screen.getByTestId('route-decision').textContent).not.toMatch(/score:/i);
  });
});
