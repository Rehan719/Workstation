// W1771 (merged round M39; FU-399 part 115, P2.41; FU-1136's leg) - the Self Vision page's host CPU headroom bar says
// the window its figure was sampled over. Until now only a source scan held it (test_w756_fu1136); here the bar a person
// reads is drawn from the biometrics route's own answer (Introspection.fixture.json, captured by w994_capture.py), as
// Introspection.test.tsx mounts it: the window and the headroom are the answer's, never typed.
import { render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Introspection.fixture.json';
import { Introspection } from './Introspection';

function serve(data: unknown) {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    if (url !== '/api/v1/biometrics/status') throw new Error(`not served in this test: ${url}`);
    return { status: 200, data } as never;
  });
}

const row = (start: string) => screen.getAllByTestId('load-visual').find(e => e.textContent?.startsWith(start));

describe('Introspection, the host CPU headroom bar and its sampling window, rendered', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('the headroom bar names the window the route sampled over, beside the headroom it drew', async () => {
    const cv = captured.status.cardiovascular;
    expect(typeof cv.host_cpu_window_seconds).toBe('number');     // the state this answer is in
    serve(captured.status);
    render(<Introspection />);
    await screen.findByText('Self Vision');
    await waitFor(() => expect(row('Host CPU headroom')).toBeTruthy());
    expect(row('Host CPU headroom')!.querySelector('span')!.textContent).toBe(
      `Host CPU headroom (over ${cv.host_cpu_window_seconds} s)`);
    //  CHANGED ON PURPOSE (G144): the page draws the semantic name, so the test reads it
    expect(row('Host CPU headroom')!.querySelector('span.text-ink')!.textContent).toBe(`${Math.round(cv.resource_flow)}%`);
  });

  it('an answer that names no window draws the bar without one: nothing is typed in its place', async () => {
    const st = JSON.parse(JSON.stringify(captured.status));
    st.cardiovascular.host_cpu_window_seconds = null;
    serve(st);
    render(<Introspection />);
    await screen.findByText('Self Vision');
    await waitFor(() => expect(row('Host CPU headroom')).toBeTruthy());
    expect(row('Host CPU headroom')!.querySelector('span')!.textContent).toBe('Host CPU headroom');
  });
});
