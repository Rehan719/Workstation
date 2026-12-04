// W1766 (merged round M19; FU-1954) — the Native AI page says a local model served by the configured OLLAMA_MODEL
// name, with nothing promoted, as configured and unpromoted: no evaluation of this build, and whether its licence text
// was read; the licence family is the one read from the licence text, and the runtime's family tag is said as the
// model's architecture, never as a licence. The page's other reads are NativeAI.fixture.json's; its lifecycle and
// installed answers are NativeAI.configured.fixture.json's, captured by S/w1736_capture.py with a stand-in runtime
// holding a made-up model under a made-up configured name and a made-up licence text.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './NativeAI.fixture.json';
import configured from './NativeAI.configured.fixture.json';
import { NativeAI } from './NativeAI';

type Answer = { status: number; body: unknown };
const answers: Record<string, Answer> = {
  ...(captured.answers as Record<string, Answer>),
  '/api/v1/native-ai/lifecycle': configured.lifecycle,
  '/api/v1/native-ai/lifecycle/installed': configured.installed,
};
const reply = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });

describe('NativeAI says a configured model is served unpromoted and reads a licence family from the text (W1766)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('draws the server\'s basis, whether the licence was read, and the family from the licence text', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const a = answers[url];
      return a ? reply(a) : reply({ status: 404, body: { detail: `not served here: ${url}` } });
    }));
    render(<NativeAI />);
    const sbc = configured.lifecycle.body.served_by_configuration;
    expect(sbc.served_by_configuration).toBe(true);
    await waitFor(() => expect(screen.getByTestId('serving-by-configuration').textContent).toContain(sbc.basis as string));
    expect(screen.getByTestId('serving-by-configuration').textContent).toContain('licence read: yes');
    expect(screen.getByTestId('serving-by-configuration').textContent).toContain(sbc.covers as string);
    const row = configured.installed.body.models[0];
    await waitFor(() => expect(screen.getByTestId('installed-model-licence-family').textContent).toBe(
      `licence family: ${row.licence_family}`));
    expect(screen.getByTestId('installed-model-detail').textContent).toContain(
      `model family (architecture, not a licence) ${row.family}`);
  });
});
