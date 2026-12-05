// W1708 review 1 (FU-2006) — the Care page's tools do not offer "Refine this output"; the card says so in its place.
//
// POST /api/v1/refine refuses every refine of a draft that came from one of the Care page's tools (a route under
// /api/v1/care/), before anything is composed, and sends the person back to that tool's form: a refine would rewrite
// the draft with none of the checks the form applies, and with the refiner's tier of review. The result card offered
// the Refine box on each of the four tools all the same, an act that always refused. Mounted: the real Care page
// against the Care routes' own answers (CareHub.fixture.json, W976's capture), a tool run and its answer shown; and the
// same card on a Care route with no page saying otherwise, which still offers it (as every other form does).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import { DomainTool } from '../../components/DomainTool';
import captured from './CareHub.fixture.json';
import { CareHub } from './CareHub';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const NOT_OFFERED = 'Refine is not offered for this tool\'s answer: a refine would rewrite it with none of the checks '
  + 'this form applies, and with the refiner\'s tier of review, not this tool\'s. To change it, change what you supply '
  + 'on the form above and run it again.';
const REVIEW = (ep: string) => '/api/v1/review-options?endpoint=' + encodeURIComponent(ep);

function serve() {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const reply = ({ status, body }: Reply) => ({ ok: status < 400, status, statusText: '', json: async () => body });
    if (url === '/api/v1/care/tools') return reply(ok(captured.tools));
    if (url === '/api/v1/care/hazards') return reply(ok(captured.hazards));
    if (url === REVIEW('/api/v1/care/handover')) return reply(ok(captured.review_handover));
    if (url === REVIEW('/api/v1/care/risk-assess')) return reply(ok(captured.review_risk));
    if (url === REVIEW('/api/v1/care/care-plan')) return reply(ok(captured.review_care_plan));
    if (url === REVIEW('/api/v1/care/safeguarding')) return reply(ok(captured.review_safeguarding));
    if (url === '/api/v1/native-ai/status') return reply(ok(captured.status));
    return reply({ status: 404, body: { detail: `not served in this test: ${url}` } });
  }));
}

function mount() {
  render(
    <MemoryRouter>
      <AdaptiveUIProvider>
        <CareHub />
      </AdaptiveUIProvider>
    </MemoryRouter>,
  );
}

const FULL = 'resp_rate: 22\nspo2: 93\noxygen: air\nsystolic_bp: 105\npulse: 112\ntemp: 38.4\nconsciousness: alert';

describe('the Care page\'s tools say refine is not offered, in the place of an act that always refuses (W1708)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('a NEWS2 assessment is shown with no Refine box, and the card says refine is not offered for it', async () => {
    serve();
    const post = vi.spyOn(axios, 'post').mockResolvedValue({ data: captured.news2 } as never);
    mount();
    await screen.findAllByTestId('care-source-tool');
    fireEvent.click(screen.getByRole('button', { name: 'Risk Assess' }));
    fireEvent.change(await screen.findByLabelText('Observations / data (key: value per line)'), { target: { value: FULL } });
    fireEvent.click(screen.getByRole('button', { name: /Assess risk/ }));
    await waitFor(() => expect(screen.getByTestId('refine-not-offered').textContent).toBe(NOT_OFFERED));
    expect(screen.queryByLabelText('Refinement instruction')).toBeNull();
    expect(screen.queryByText('Refine this output')).toBeNull();
    expect(post.mock.calls.map(c => c[0])).toEqual(['/api/v1/care/risk-assess']);
  });

  it('the handover\'s answer is shown with no Refine box either, and nothing is posted to the refine', async () => {
    serve();
    const post = vi.spyOn(axios, 'post').mockResolvedValue({ data: captured.handover_uncalibrated } as never);
    mount();
    await screen.findByTestId('review-option-tier');
    fireEvent.change(screen.getByLabelText('Patient summary'), { target: { value: 'w1708 made up: 84F' } });
    fireEvent.change(screen.getByLabelText('Current situation'), { target: { value: 'w1708 made up: fell at 0300' } });
    fireEvent.click(screen.getByRole('button', { name: /Compose handover/ }));
    await waitFor(() => expect(screen.getByTestId('refine-not-offered').textContent).toBe(NOT_OFFERED));
    expect(screen.queryByLabelText('Refinement instruction')).toBeNull();
    expect(screen.queryByRole('button', { name: /^Refine$/ })).toBeNull();
    expect(post.mock.calls.map(c => c[0])).toEqual(['/api/v1/care/handover']);
  });

  it('the same card with no page saying otherwise still offers Refine this output, and says nothing of it', async () => {
    serve();
    vi.spyOn(axios, 'post').mockResolvedValue({ data: captured.news2 } as never);
    render(
      <MemoryRouter>
        <DomainTool title="w1708 made-up tool" description="what it does" endpoint="/api/v1/care/risk-assess"
          resultKey="assessment" submitLabel="Assess risk"
          fields={[{ name: 'patient_data', label: 'Observations / data (key: value per line)', type: 'keyvalue' }]} />
      </MemoryRouter>,
    );
    fireEvent.change(screen.getByLabelText('Observations / data (key: value per line)'), { target: { value: FULL } });
    fireEvent.click(screen.getByRole('button', { name: /Assess risk/ }));
    await waitFor(() => expect(screen.getByLabelText('Refinement instruction')).toBeTruthy());
    expect(screen.getByText('Refine this output')).toBeTruthy();
    expect(screen.queryByTestId('refine-not-offered')).toBeNull();
  });
});
