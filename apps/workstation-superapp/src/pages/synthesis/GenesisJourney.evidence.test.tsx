// Capture (W1769): GenesisJourney.evidence.fixture.json - its capture script is not kept; how it was captured: W2327
// (merged round G40, P10.24 clause 1): GenesisJourney.evidence.fixture.json holds POST /api/v1/genesis/journey's
// answer on a fresh made-up data root with sign-in off and no model installed (the floor served every stage), the
// hazard screen reading the suite's test-only placeholder file, given one made-up enquiry kept in the one person's
// Science store through the store's own writer (evidence.mutate: a verified reference, a cited sentence and its
// retrieval's evidence cutoff), and the same request given a run id (422). Nothing was fetched; the request is in the
// file.
//
// W2327 (SC15, P10.24 clause 1) - the Genesis page sends the founder's own enquiry or dossier id with the journey and
// draws what stage 3 read beside it: the evidence cutoff, the cited sentences and the verified references in the
// records' own words; a refused id (a run) is said in the server's words, and nothing is drawn as read.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './GenesisJourney.evidence.fixture.json';
import gates from './GenesisJourney.gates.fixture.json';
import { GenesisJourney } from './GenesisJourney';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const reply = (status: number, body: unknown): any => ({ ok: status < 400, status, statusText: status < 400 ? 'OK' : 'Unprocessable',
  json: async () => JSON.parse(JSON.stringify(body)) });

function serve(refuse = false) {
  const posted: Record<string, unknown>[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url === '/api/v1/genesis/journey' && init?.method === 'POST') {
      posted.push(JSON.parse(String(init.body)));
      return refuse ? reply(captured.refused.status, captured.refused.body) : reply(200, captured.journey);
    }
    if (url === '/api/v1/economy/entity-types') return reply(200, gates.entity_types);
    if (url === '/api/v1/genesis/price') return reply(200, gates.price);
    return reply(404, { detail: `not served here: ${url}` });
  }));
  return posted;
}

async function launch(id: string) {
  render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
  fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: captured.request.problem } });
  fireEvent.click(screen.getByRole('button', { name: 'science' }));
  fireEvent.change(screen.getByTestId('genesis-evidence-id'), { target: { value: id } });
  fireEvent.click(screen.getByText('Launch Genesis Journey'));
}

describe('Genesis reads the founder\'s own evidence (W2327)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('sends the id and draws the cutoff, the cited sentences and the verified references in the records\' words', async () => {
    const posted = serve();
    await launch(captured.request.evidence_id);
    const ev = captured.journey.research_evidence;
    await waitFor(() => expect(screen.getByTestId('genesis-research-evidence-cutoff').textContent).toBe(
      `Evidence cutoff: ${ev.evidence_cutoff}`));
    expect(posted[0].evidence_id).toBe(captured.request.evidence_id);
    expect(screen.getAllByTestId('genesis-research-evidence-sentence').map(n => n.textContent)).toEqual(
      ev.cited_sentences.map(s => s.sentence));
    expect(screen.getAllByTestId('genesis-research-evidence-reference').map(n => n.textContent)).toEqual(
      ev.verified.map(v => `${v.title} (${v.levels.join('; ')})`));
    expect(screen.getByTestId('genesis-research-basis').textContent).toBe(captured.journey.research_basis);
  }, 20000);

  it('a run is refused in the server\'s words, and nothing is drawn as read', async () => {
    const posted = serve(true);
    await launch('run-0123456789abcdef');
    await waitFor(() => expect(document.body.textContent).toContain(captured.refused.body.detail));
    expect(posted[0].evidence_id).toBe('run-0123456789abcdef');
    expect(screen.queryByTestId('genesis-research-evidence')).toBeNull();
  }, 20000);
});
