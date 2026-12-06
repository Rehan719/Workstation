// W1976f (F06, part 6) - what is installed and what is only a lead (W745), rendered against the Native AI routes' own
// answers on a fresh store with no model installed (NativeAI.fixture.json, captured by w1242c_capture.py and
// w1048_capture.py). The installed models and the candidate register each say "not read yet" while their read is out
// (the two reads are held back here until the test lets them go, the only change to the captured answers), then the
// runtime's own basis and the register's leads, the configured default marked where the register marks it.
import { render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './NativeAI.fixture.json';
import { NativeAI } from './NativeAI';

type Answer = { status: number; body: any };
const answers = captured.answers as unknown as Record<string, Answer>;
const INSTALLED = '/api/v1/native-ai/lifecycle/installed';
const CANDIDATES = '/api/v1/native-ai/lifecycle/candidates';
const reply = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });

function serve() {
  let letGo: () => void = () => undefined;
  const gate = new Promise<void>(go => { letGo = go; });
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url === INSTALLED || url === CANDIDATES) await gate;
    const a = answers[url];
    return a ? reply(a) : reply({ status: 404, body: { detail: `not served here: ${url}` } });
  }));
  return () => letGo();
}

describe('NativeAI: what is installed and what is only a lead (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('says each read is not read yet while it is out, then the runtime\'s basis and the register\'s leads with the configured default', async () => {
    const letGo = serve();
    render(<NativeAI />);
    await waitFor(() => expect(screen.getByTestId('installed-models-pending').textContent).toBe(
      'Not read yet: the local runtime is being asked what it holds. Nothing is said here about what is installed until it answers.'));
    expect(screen.getByTestId('model-candidates-pending').textContent).toBe('Not read yet: the candidate register is being read.');
    expect(within(screen.getByTestId('installed-models')).queryByTestId('installed-models-basis')).toBeNull();
    letGo();
    const inst = answers[INSTALLED].body;
    const cand = answers[CANDIDATES].body;
    await waitFor(() => expect(within(screen.getByTestId('installed-models')).getByTestId('installed-models-basis').textContent)
      .toBe(`${inst.basis}${inst.read_from ? ` Read from ${inst.read_from} at ${inst.read_at}.` : ''}`));
    expect(screen.queryByTestId('installed-models-pending')).toBeNull();
    await waitFor(() => expect(within(screen.getByTestId('model-candidates')).getByTestId('model-candidates-basis').textContent)
      .toBe(`${cand.basis}. ${cand.download_decision}`));
    expect(screen.queryByTestId('model-candidates-pending')).toBeNull();
    expect(within(screen.getByTestId('model-candidates')).getAllByTestId('model-candidate')).toHaveLength(cand.leads.length);
    const marked = cand.leads.filter((l: any) => l.configured_default === true);
    expect(marked).toHaveLength(1);
    expect(screen.getAllByTestId('model-candidate-configured-default')).toHaveLength(1);
    expect(screen.getByTestId('model-candidate-configured-default').textContent).toBe(' · the configured default');
    expect(screen.getByTestId('model-candidate-configured-default').closest('[data-testid="model-candidate"]')?.textContent)
      .toContain(marked[0].name);
  });
});
