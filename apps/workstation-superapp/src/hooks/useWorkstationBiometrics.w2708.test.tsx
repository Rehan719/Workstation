// W2708 (an adviser demo's laptop dry run) - the shell asks the vitals ONCE per session (interval 0), not every six
// seconds on every page: one request, the reading kept for the session (a remount does not ask again), said as the last
// reading, not live, after ONCE_FRESH_MS; signing out forgets it. A polling caller (a positive interval) still polls.
// Made-up answers.
import { act, render, renderHook, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { BiometricStatus } from '../components/BiometricStatus';

import { ASKED_ONCE, ONCE_FRESH_MS, forgetSessionReading, useWorkstationBiometrics } from './useWorkstationBiometrics';

const LIVE = { status: 200, data: { circadian: { cycle: 'ACTIVE_FOCUS' }, cardiovascular: { resource_flow: 40, peristaltic_delay: 2 },
  communication: { active_channels: [], streams_served: false } } };

beforeEach(() => { forgetSessionReading(); });
afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); forgetSessionReading(); });

describe('useWorkstationBiometrics, once per session (W2708)', () => {
  it('asks once, keeps the reading across a remount, and asks again only after signing out', async () => {
    const get = vi.spyOn(axios, 'get').mockResolvedValue(LIVE as never);
    const first = renderHook(() => useWorkstationBiometrics(0));
    await waitFor(() => expect(first.result.current.live).toBe(true));
    await new Promise(r => setTimeout(r, 80));
    expect(get).toHaveBeenCalledTimes(1);
    first.unmount();
    const again = renderHook(() => useWorkstationBiometrics(0));
    await waitFor(() => expect(again.result.current.everRead).toBe(true));
    expect(again.result.current.cardiovascular.resource_flow).toBe(40);
    expect(again.result.current.live).toBe(false);
    expect(again.result.current.unread).toBe(ASKED_ONCE);
    expect(get).toHaveBeenCalledTimes(1);
    again.unmount();
    const out = renderHook(() => useWorkstationBiometrics(0, false));
    out.unmount();
    const back = renderHook(() => useWorkstationBiometrics(0));
    await waitFor(() => expect(back.result.current.live).toBe(true));
    expect(get).toHaveBeenCalledTimes(2);
    back.unmount();
  });

  it('says the reading as the last one, not live, once it is older than ONCE_FRESH_MS, with no new request', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const get = vi.spyOn(axios, 'get').mockResolvedValue(LIVE as never);
    const { result, unmount } = renderHook(() => useWorkstationBiometrics(0));
    await waitFor(() => expect(result.current.live).toBe(true));
    await act(async () => { vi.advanceTimersByTime(ONCE_FRESH_MS + 10); });
    expect(result.current.live).toBe(false);
    expect(result.current.unread).toBe(ASKED_ONCE);
    expect(get).toHaveBeenCalledTimes(1);
    unmount();
  });

  it('review 1: a remount before the first answer came asks again, rather than showing nothing', async () => {
    let answer: (v: unknown) => void = () => undefined;
    const get = vi.spyOn(axios, 'get').mockImplementationOnce(() => new Promise(r => { answer = r; }) as never)
      .mockResolvedValue(LIVE as never);
    const first = renderHook(() => useWorkstationBiometrics(0));
    first.unmount();                                  // gone before its answer: the reading is never kept
    await act(async () => { answer(LIVE); });
    const again = renderHook(() => useWorkstationBiometrics(0));
    await waitFor(() => expect(again.result.current.live).toBe(true));
    expect(get).toHaveBeenCalledTimes(2);
    again.unmount();
  });

  it('review 1: the chrome labels a reading taken once "Read once", and any other reading not live "Unread"', () => {
    function Shown({ unread }: { unread: string }) {
      const b = { ...useWorkstationBiometrics(0, false), loaded: true, live: false, everRead: true, unread };
      return <BiometricStatus biometrics={b} />;
    }
    const once = render(<Shown unread={ASKED_ONCE} />);
    expect(screen.getAllByText('Read once').length).toBeGreaterThan(0);
    expect(screen.queryAllByText('Unread')).toHaveLength(0);
    once.unmount();
    render(<Shown unread="the vitals route answered 503" />);
    expect(screen.getAllByText('Unread').length).toBeGreaterThan(0);
    expect(screen.queryAllByText('Read once')).toHaveLength(0);
  });

  it('a positive interval still polls', async () => {
    const get = vi.spyOn(axios, 'get').mockResolvedValue(LIVE as never);
    const { result, unmount } = renderHook(() => useWorkstationBiometrics(25));
    await waitFor(() => expect(result.current.live).toBe(true));
    await waitFor(() => expect(get.mock.calls.length).toBeGreaterThan(2));
    unmount();
  });
});
