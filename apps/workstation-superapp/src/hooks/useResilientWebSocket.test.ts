// W1712 (FU-1896) - the stream socket offers the fixed protocol and the access token in Sec-WebSocket-Protocol, read
// again at every connect, and never in the URL. W1750 (FU-2031) - a socket opened for the last person is closed when
// another tab of this browser signs in as someone else ('ws:page-signin-changed'), and is not opened again.
//
// The browser's WebSocket is stood in for by a class that records what each socket was opened with; nothing reaches
// a network. The tokens are made-up strings.
import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useResilientWebSocket } from './useResilientWebSocket';

type Opened = { url: string; protocols: string[] | undefined; closed: boolean };
const opened: Opened[] = [];
const sockets: StandInSocket[] = [];

class StandInSocket {
  static CONNECTING = 0; static OPEN = 1; static CLOSING = 2; static CLOSED = 3;
  readyState = 0;
  onopen: (() => void) | null = null;
  onmessage: ((e: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  rec: Opened;
  constructor(url: string, protocols?: string | string[]) {
    this.rec = { url, protocols: protocols === undefined ? undefined : ([] as string[]).concat(protocols), closed: false };
    opened.push(this.rec);
    sockets.push(this);
  }
  close() { this.rec.closed = true; this.readyState = 3; const f = this.onclose; if (f) f(); }
}

const URL_ = 'ws://localhost:8000/api/v154/ws/streams';
let held = 'w1712-made-up-token-1';

beforeEach(() => {
  opened.length = 0;
  sockets.length = 0;
  vi.useFakeTimers();
  vi.stubGlobal('WebSocket', StandInSocket);
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('the stream socket', () => {
  it('W1712 offers the fixed protocol and the token held now, and puts no token in the URL', () => {
    held = 'w1712-made-up-token-1';
    const { unmount } = renderHook(() => useResilientWebSocket(URL_, () => {},
      () => ['workstation.streams.v1', held]));
    act(() => { vi.advanceTimersByTime(1); });
    expect(opened.length).toBe(1);
    expect(opened[0].url).toBe(URL_);
    expect(opened[0].protocols).toEqual(['workstation.streams.v1', 'w1712-made-up-token-1']);
    unmount();
  });

  it('W1712 reads the token again at a reconnect', () => {
    held = 'w1712-made-up-token-1';
    const { unmount } = renderHook(() => useResilientWebSocket(URL_, () => {},
      () => ['workstation.streams.v1', held]));
    act(() => { vi.advanceTimersByTime(1); });
    expect(opened.length).toBe(1);
    held = 'w1712-made-up-token-2';
    act(() => { sockets[0].close(); });          // the server closed it: the hook reconnects after its back-off
    act(() => { vi.advanceTimersByTime(1500); });
    expect(opened.length).toBe(2);
    expect(opened[1].url).toBe(URL_);
    expect(opened[1].protocols).toEqual(['workstation.streams.v1', 'w1712-made-up-token-2']);
    unmount();
  });

  it('W1750 closes the socket, and opens no other, once another tab of this browser signs in as someone else', async () => {
    localStorage.setItem('workstation_token', 'w1750-made-up-token-of-a');
    const page = await import('../lib/pageSignIn');
    page.installPageSignIn();
    const { unmount } = renderHook(() => useResilientWebSocket(URL_, () => {},
      () => ['workstation.streams.v1', localStorage.getItem('workstation_token') ?? '']));
    act(() => { vi.advanceTimersByTime(1); });
    expect(opened.length).toBe(1);
    act(() => {
      localStorage.setItem('workstation_token', 'w1750-made-up-token-of-b');
      window.dispatchEvent(new StorageEvent('storage', { key: 'workstation_token', oldValue: 'w1750-made-up-token-of-a',
        newValue: 'w1750-made-up-token-of-b', storageArea: localStorage }));
    });
    expect(page.pageSignInChanged()).toBe(true);
    expect(opened[0].closed).toBe(true);
    act(() => { vi.advanceTimersByTime(60000); });
    expect(opened.length).toBe(1);
    unmount();
    localStorage.clear();
  });
});
