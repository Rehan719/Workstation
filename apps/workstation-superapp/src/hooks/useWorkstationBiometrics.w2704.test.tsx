// W2704 (an adviser demo) - where the machine has no host reader the vitals route answers 200, not measured, with its
// sentence: the hook says it as not live (never the defaults as the host's figures) and asks no more; and it carries
// whether the server serves the live stream, which the shell opens only then. Made-up answers.
import { renderHook, waitFor } from '@testing-library/react';
import axios from 'axios';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { useWorkstationBiometrics } from './useWorkstationBiometrics';

afterEach(() => { vi.restoreAllMocks(); });

describe('useWorkstationBiometrics on a machine with no host reader (W2704)', () => {
  it('is not live, says the server\'s sentence, and asks once', async () => {
    const get = vi.spyOn(axios, 'get').mockResolvedValue({ status: 200, data: {
      measured: false, said: 'made-up: the host is not read on this machine',
      communication: { streams_served: false } } } as never);
    const { result } = renderHook(() => useWorkstationBiometrics(20));
    await waitFor(() => expect(result.current.unread).toBe('made-up: the host is not read on this machine'));
    expect(result.current.live).toBe(false);
    expect(result.current.everRead).toBe(false);
    expect(result.current.streamsServed).toBe(false);
    await new Promise(r => setTimeout(r, 120));
    expect(get).toHaveBeenCalledTimes(1);
  });

  it('carries whether the stream is served on a live reading, as the server says it', async () => {
    for (const served of [true, false]) {
      const get = vi.spyOn(axios, 'get').mockResolvedValue({ status: 200, data: {
        circadian: { cycle: 'ACTIVE_FOCUS' }, cardiovascular: { resource_flow: 40, peristaltic_delay: 2 },
        communication: { active_channels: [], streams_served: served } } } as never);
      const { result, unmount } = renderHook(() => useWorkstationBiometrics(60000));
      await waitFor(() => expect(result.current.live).toBe(true));
      expect(result.current.streamsServed).toBe(served);
      unmount();
      get.mockRestore();
    }
  });
});
