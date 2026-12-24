// G83 (FU-3027, P10.4) - a model-made link to evidence reads "automated" on the Science page, and a person's link
// reads nothing of the kind. The evidence browser draws GET /api/v1/science/claims/{id}'s own answer.
// Capture (W1769): ScienceDiscover.g83.fixture.json - its capture script is not kept; how it was captured:
// integration_tests/test_g83_records.py::test_g83_p104_ (G83, FU-3027) captures GET /api/v1/science/claims/{id} on a
// made-up claim with one link a person made and one a model made, sign-in off, a fresh data root, its ids and
// instants put to fixed words, and compares the fixture with the route on every run (G83_CAPTURE=1 writes it again).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import fixture from './ScienceDiscover.g83.fixture.json';
import { EvidenceBrowser } from './ScienceDiscover';

function serve() {
  const fn = vi.fn(async (url: string) => {
    const hit = url === `/api/v1/science/claims/${fixture.claim.id}`;
    return { ok: hit, status: hit ? 200 : 404, statusText: '', json: async () => (hit ? fixture : { detail: 'no claim of that id' }) };
  });
  vi.stubGlobal('fetch', fn);
  return fn;
}

async function open() {
  render(<EvidenceBrowser />);
  fireEvent.change(screen.getByLabelText('Claim id'), { target: { value: fixture.claim.id } });
  fireEvent.click(screen.getByRole('button', { name: 'Open the claim' }));
  await waitFor(() => expect(screen.getAllByTestId('science-evidence-link')).toHaveLength(2));
  return screen.getAllByTestId('science-evidence-link');
}

describe('the evidence browser says who made each link (FU-3027)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    document.documentElement.classList.remove('dark');
    document.documentElement.removeAttribute('data-theme');
  });

  for (const theme of ['light', 'dark'] as const) {
    it(`a model's link reads automated and its maker's kind; a person's reads nothing of it (${theme})`, async () => {
      if (theme === 'dark') {
        document.documentElement.classList.add('dark');
        document.documentElement.setAttribute('data-theme', 'dark');
      }
      serve();
      const [person, model] = await open();
      expect(fixture.links[0].made_by.kind).toBe('person');
      expect(fixture.links[1].made_by.kind).toBe('model');
      expect(person.textContent).toContain('supports: a made-up abstract g83');
      expect(person.textContent).not.toMatch(/automated/i);
      expect(person.querySelector('[data-testid="science-evidence-automated"]')).toBeNull();
      const mark = model.querySelector('[data-testid="science-evidence-automated"]') as HTMLElement;
      expect(mark).not.toBeNull();
      expect(mark.textContent).toContain('automated: made by a model (a made-up model)');
      expect(mark.textContent).toContain(fixture.links[1].automated_said);
      //  the theme's own ink (it reads in light and dark), never a fixed colour
      expect(mark.className).toContain('text-warn');
      expect(mark.className).not.toMatch(/text-(?:amber|yellow|orange|red)-\d/);
    });
  }
});
