// W1976g (F06, part 7) - the curriculum's framework select shows each framework by the name the API gives it, and its
// value is still the framework's id, which is what the form sends (W816, FU-835). Rendered against the education
// routes' own answers on a fresh store (EducationHub.fixture.json, captured by w1004_capture.py).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import captured from './EducationHub.fixture.json';
import { EducationHub } from './EducationHub';

const RO = (endpoint: string) => `/api/v1/review-options?endpoint=${encodeURIComponent(endpoint)}`;
const ANSWERS: Record<string, unknown> = {
  '/api/v1/education/frameworks': captured.frameworks, '/api/v1/education/tools': captured.tools,
  '/api/v1/native-ai/status': captured.serving,
  ...Object.fromEntries(Object.entries(captured.review_options).map(([ep, a]) => [RO(ep), a])),
};

//  the curriculum form's framework select, among the form's selects
const select = () => screen.getAllByTestId('tool-select').find(s => s.getAttribute('aria-label') === 'Framework') as HTMLSelectElement;

describe('EducationHub: the framework select names each framework and sends its id (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('each framework the API lists is offered by its name, with its id as the value the form sends', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const body = ANSWERS[url];
      return body === undefined
        ? { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) }
        : { ok: true, status: 200, statusText: '', json: async () => body };
    }));
    render(<MemoryRouter><AdaptiveUIProvider><EducationHub /></AdaptiveUIProvider></MemoryRouter>);
    fireEvent.click(screen.getByRole('button', { name: 'Curriculum' }));
    const fw = captured.frameworks.frameworks as { id: string; name: string }[];
    expect(fw.length).toBeGreaterThan(1);
    expect(fw.every(f => f.name !== f.id)).toBe(true);
    await waitFor(() => expect(Array.from(select().options).map(o => [o.value, o.textContent])).toEqual(fw.map(f => [f.id, f.name])));
    fireEvent.change(select(), { target: { value: fw[1].id } });
    expect(select().value).toBe(fw[1].id);
    expect(select().selectedOptions[0].textContent).toBe(fw[1].name);
  });
});
