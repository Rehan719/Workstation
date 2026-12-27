// W1976e (F06, part 5) - the Organism Anatomy page in three states its opening capture does not hold, rendered against
// the routes' own answers: a genome population that holds a crossover's offspring (OrganismAnatomy.lab.fixture.json,
// captured by w1976e_anatomy_capture.py: two made-up entities encoded and crossed on a fresh store), the offspring
// opened from the list, a settings store that could not be read whole, and a refused genome read. Every other read is
// the opening capture's (OrganismAnatomy.fixture.json, w998_capture.py). The refused genome read is this test's own
// (a 503 with a reason the test writes); what the page says of it is the page's own sentence.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OrganismAnatomy.fixture.json';
import lab from './OrganismAnatomy.lab.fixture.json';
import { OrganismAnatomy } from './OrganismAnatomy';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });

const URL = {
  health: '/api/v1/organism/health-summary', life: '/api/v1/organism/lifecycle', systems: '/api/v1/organism/systems',
  signals: '/api/v1/organism/nervous/signals?n=25', heal: '/api/v1/organism/self-healing/log',
  genome: '/api/v1/organism/genome', config: '/api/v1/organism/config',
};
const OFFSPRING = `/api/v1/organism/genome/${lab.offspring.genome_id}`;

function serve(over: Record<string, Reply> = {}) {
  const base: Record<string, Reply> = {
    [URL.health]: ok(captured.health), [URL.life]: ok(captured.life), [URL.systems]: ok(captured.systems),
    [URL.signals]: ok(captured.signals), [URL.heal]: ok(captured.heal_log), [URL.genome]: ok(lab.genome),
    [URL.config]: ok(captured.config), [OFFSPRING]: ok(lab.offspring),
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = (url in over ? over[url] : base[url]) ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
}

describe('OrganismAnatomy, the genome lab and the settings store, rendered against the routes\' own answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('a crossover\'s offspring, opened from the list, says it is a candidate in the route\'s words, and the population says what it is made of', async () => {
    serve();
    render(<OrganismAnatomy />);
    expect(lab.offspring.candidate).toBe(true);
    const comp = Object.entries(lab.genome.population.fitness_composition);
    expect(comp.length).toBeGreaterThan(1);
    await waitFor(() => expect(screen.getByTestId('genome-fitness-composition').textContent).toBe(
      comp.map(([k, v]) => `${v} ${k}`).join(' · ')));
    fireEvent.click(screen.getByText(lab.offspring.entity_name));
    await waitFor(() => expect(screen.getByTestId('genome-candidate').textContent).toBe(lab.offspring.candidate_basis));
    expect(screen.getByTestId('genome-candidate').textContent).toContain('CANDIDATE only');
  });

  it('a settings store that could not be read whole says so, and how it is repaired, in the route\'s words', async () => {
    serve({ [URL.config]: ok(lab.config_torn) });
    render(<OrganismAnatomy />);
    await waitFor(() => expect(screen.getByTestId('config-store-unreadable').textContent).toBe(lab.config_torn.store_unreadable));
    expect(screen.getByTestId('config-store-unreadable').textContent).toContain('/api/v1/organism/config/repair?store=settings');
  });

  it('a refused genome read says the list failed and is not empty', async () => {
    serve({ [URL.genome]: { status: 503, body: { detail: 'a made-up refusal of this file' } } });
    render(<OrganismAnatomy />);
    await waitFor(() => expect(screen.getByTestId('anatomy-genomes-unread').textContent).toBe(
      'genome list failed to load — not empty, unknown'));
    expect(screen.queryByText('no genomes yet — encode one above')).toBeNull();
  });

  it('G168 a genome with no provenance says its axes are unknown, and a change history not read is never an empty one', async () => {
    const { trait_provenance: _none, ...old } = lab.offspring as any;
    serve({ [OFFSPRING]: ok({ ...old, parent_genomes: [] }), '/api/v1/organism/config/history': ok({ history: null, store_unreadable: 'made-up: the history file is torn' }) });
    render(<OrganismAnatomy />);
    fireEvent.click(await screen.findByText(lab.offspring.entity_name));
    await waitFor(() => expect(screen.getByTestId('genome-provenance-unknown').textContent).toContain('whether these axes were analysed or defaulted is unknown'));
    fireEvent.click(screen.getByRole('button', { name: 'Change history' }));
    await waitFor(() => expect(screen.getByTestId('config-history-unreadable').textContent).toBe('made-up: the history file is torn'));
    expect(screen.queryByText('no changes recorded yet')).toBeNull();
  });
});
