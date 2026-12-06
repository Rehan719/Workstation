// W2704 (an adviser demo) - a stream the server does not serve is never opened: with `enabled` false no socket is made
// and nothing is retried; once it is true the socket opens. The browser's WebSocket is a stand-in; nothing reaches a
// network.
import { renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useResilientWebSocket } from './useResilientWebSocket';

const opened: string[] = [];
class StandInSocket {
  static CONNECTING = 0; static OPEN = 1; static CLOSING = 2; static CLOSED = 3;
  readyState = 0;
  onopen: (() => void) | null = null; onmessage: (() => void) | null = null;
  onclose: (() => void) | null = null; onerror: (() => void) | null = null;
  constructor(url: string) { opened.push(url); }
  close() { this.readyState = 3; }
}
const URL_ = 'ws://localhost:8000/api/v154/ws/streams';

beforeEach(() => { opened.length = 0; vi.useFakeTimers(); vi.stubGlobal('WebSocket', StandInSocket); });
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

describe('useResilientWebSocket enabled (W2704)', () => {
  it('opens nothing while the stream is not served, and opens it once it is', () => {
    const { rerender } = renderHook(({ on }) => useResilientWebSocket(URL_, () => {}, undefined, on), { initialProps: { on: false } });
    vi.advanceTimersByTime(60000);
    expect(opened).toEqual([]);
    rerender({ on: true });
    vi.advanceTimersByTime(10);
    expect(opened).toEqual([URL_]);
  });
});
