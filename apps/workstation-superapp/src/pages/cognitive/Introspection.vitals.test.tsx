// W1976g (F06, part 7) - Self Vision labels the vital the route calls a load reading as a load state, never as
// cognition (W633, FU-567). Rendered against the biometrics route's own answer on a fresh store
// (Introspection.fixture.json, captured by w994_capture.py).
import { render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Introspection.fixture.json';
import { Introspection } from './Introspection';

describe('Introspection: the load reading is labelled as one (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); });

  it('the vital the route calls a load reading is labelled Load state, with the route\'s state, and no vital is called Cognition', async () => {
    vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
      if (url !== '/api/v1/biometrics/status') throw new Error(`not served in this test: ${url}`);
      return { status: 200, data: captured.status };
    });
    render(<Introspection />);
    const cog = captured.status.cognition;
    expect(cog.basis).toContain('not cognition');
    await waitFor(() => expect(screen.getAllByTestId('introspection-vital').map(v => within(v).getAllByRole('paragraph')[0]?.textContent))
      .toEqual(['Circadian', 'Load state', 'Immune', 'Nervous']));
    const load = screen.getAllByTestId('introspection-vital').find(v => v.textContent?.startsWith('Load state'))!;
    expect(load.textContent).toBe(`Load state${cog.state}`);
    expect(screen.queryByText(/^Cognition$/i)).toBeNull();
  });
});
