// W1976e (F06, part 5) - the Native AI page's actions that meet a refusal, its blocks that stand without the
// lifecycle, and a baseline's settings, rendered against the routes' own answers: every read on opening as
// NativeAI.fixture.json holds it (w1048_capture.py), with the saved cascades and the baselines of
// NativeAI.saved.fixture.json (w1976e_nativeai_capture.py: one made-up cascade defined, and the floor's baseline run
// once on demand, on a fresh store with no model installed). The refusals are this test's own (a 503 with a reason the
// test writes, "a made-up refusal of this file"); what the page says around each is the page's own. One answer is
// edited here, and said where it is: no local model is installed where the capture ran, so the lifecycle's list of
// discovered models is given one made-up name for the lifecycle action's refusal.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './NativeAI.fixture.json';
import saved from './NativeAI.saved.fixture.json';
import { NativeAI } from './NativeAI';

type Answer = { status: number; body: unknown };
const answers = { ...captured.answers, ...saved.answers } as Record<string, Answer>;
const reply = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });
const REASON = 'a made-up refusal of this file';
const refused: Answer = { status: 503, body: { detail: REASON } };
const CASCADE = saved.answers['/api/v1/resources/swarm'].body.cascades[0];

//  each read as its route answered it; a GET or a POST named in `refuse` is refused with the test's own reason
function serve(o: { refuse?: string[]; get?: Record<string, Answer> } = {}) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { method?: string }) => {
    if ((o.refuse ?? []).includes(url)) return reply(refused);
    if ((init?.method ?? 'GET') === 'GET') {
      const a = o.get?.[url] ?? answers[url];
      return a ? reply(a) : reply({ status: 404, body: { detail: `not served here: ${url}` } });
    }
    return reply({ status: 404, body: { detail: `not served here: ${url}` } });
  }));
}

describe('NativeAI, actions refused and blocks that stand alone, rendered against the routes\' own answers', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('an ensemble that was refused is said beside its button with the route\'s status and reason', async () => {
    serve({ refuse: ['/api/v1/native-ai/ensemble'] });
    render(<NativeAI />);
    fireEvent.click(await screen.findByRole('button', { name: /Ensemble \(all owned models\)/ }));
    await waitFor(() => expect(screen.getByTestId('native-ensemble-error').textContent).toBe(`Failed (HTTP 503): ${REASON}`));
  });

  it('a cascade the define route refused says the save failed, its status and the route\'s reason', async () => {
    serve({ refuse: ['/api/v1/resources/swarm/define'] });
    render(<NativeAI />);
    fireEvent.click(await screen.findByRole('button', { name: /Save cascade/ }));
    await waitFor(() => expect(screen.getByTestId('cascade-save-error').textContent).toBe(`Save failed (HTTP 503): ${REASON}.`));
  });

  it('a saved cascade whose run was refused says so under that cascade', async () => {
    serve({ refuse: ['/api/v1/resources/swarm/run'] });
    render(<NativeAI />);
    await screen.findByText(CASCADE.name);
    fireEvent.click(screen.getByRole('button', { name: /^Run$/ }));
    await waitFor(() => expect(screen.getByTestId('cascade-run-error').textContent).toBe(`Failed (HTTP 503): ${REASON}`));
  });

  it('editing a saved cascade says Save updates it', async () => {
    serve();
    render(<NativeAI />);
    await screen.findByText(CASCADE.name);
    fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
    await waitFor(() => expect(screen.getByTestId('cascade-edit-mode').textContent).toContain('Editing a saved cascade — Save updates it.'));
    expect((screen.getByPlaceholderText('Cascade name…') as HTMLInputElement).value).toBe(CASCADE.name);
  });

  it('a lifecycle action the route refused is said beside the models, with its status and reason', async () => {
    //  edited here: the lifecycle as captured, with one made-up model name in its discovered list (none is installed
    //  where the capture ran, and the page offers an action only on a discovered model)
    const lc = JSON.parse(JSON.stringify(answers['/api/v1/native-ai/lifecycle']));
    lc.body.discovered = ['w1976e-made-up-local-model'];
    serve({ refuse: ['/api/v1/native-ai/lifecycle/evaluate'], get: { '/api/v1/native-ai/lifecycle': lc } });
    render(<NativeAI />);
    await screen.findByText('w1976e-made-up-local-model');
    fireEvent.click(screen.getByRole('button', { name: 'evaluate' }));
    await waitFor(() => expect(screen.getByTestId('lifecycle-action-error').textContent).toBe(`Failed (HTTP 503): ${REASON}`));
  });

  it('with the lifecycle refused, what each statement rests on and the behaviour baseline still stand', async () => {
    serve({ refuse: ['/api/v1/native-ai/lifecycle'] });
    render(<NativeAI />);
    await waitFor(() => expect(screen.getByTestId('lifecycle-error').textContent).toBe(
      `The model lifecycle could not be read (Failed (HTTP 503): ${REASON}): the serving default, retirements and recent evaluations are not shown.`));
    const ev = answers['/api/v1/native-ai/evidence-levels'].body as { boundary: string; surfaces: { path: string }[] };
    await waitFor(() => expect(within(screen.getByTestId('evidence-levels')).getByText(ev.boundary)).toBeTruthy());
    expect(within(screen.getByTestId('evidence-levels')).getAllByTestId('evidence-surface')).toHaveLength(ev.surfaces.length);
    const bl = saved.answers['/api/v1/native-ai/baseline?limit=6'].body;
    await waitFor(() => expect(within(screen.getByTestId('behaviour-baseline')).getByText(bl.basis)).toBeTruthy());
  });

  it('a baseline run says the settings it ran under, in the record\'s own words', async () => {
    serve();
    render(<NativeAI />);
    const run = saved.answers['/api/v1/native-ai/baseline?limit=6'].body.runs[0];
    expect(run.serving.settings.sampling).toBe('none: the floor samples nothing');
    await waitFor(() => expect(screen.getByTestId('baseline-settings').textContent).toContain(`Settings: ${run.serving.settings.sampling}`));
    expect(screen.getByTestId('behaviour-baseline').textContent).toContain(run.run_id);
  });
});
