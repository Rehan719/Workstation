import { useState, useEffect, useRef } from 'react';
import { pageSignInChanged, PAGE_SIGN_IN_CHANGED_EVENT } from '../lib/pageSignIn';   // W1750

//  W1712 (FU-1896) - `protocols` is called at every connect, so a reconnect reads the token again; the token goes in
//  Sec-WebSocket-Protocol beside the fixed protocol the server selects, never in the URL (an access log keeps a URL)
//  W2704 - `enabled`: false opens nothing and retries nothing (the shell passes whether the server serves the stream;
//  a handshake a server cannot answer logged a 404 on every page, again on each reconnect)
export const useResilientWebSocket = (url: string, onMessage: (data: any) => void,
                                      protocols?: () => string[] | undefined, enabled: boolean = true) => {
  const ws = useRef<WebSocket | null>(null);
  const reconnectTimeout = useRef<number | null>(null);
  const [status, setStatus] = useState<'CONNECTING' | 'CONNECTED' | 'DISCONNECTED'>('DISCONNECTED');
  const retryCount = useRef(0);

  const connect = () => {
    if (pageSignInChanged()) return;   // W1750 - opened for no one once another tab signed in as someone else
    if (
      ws.current?.readyState === WebSocket.OPEN ||
      ws.current?.readyState === WebSocket.CONNECTING
    ) return;

    setStatus('CONNECTING');
    const offered = protocols ? protocols() : undefined;
    ws.current = offered && offered.length ? new WebSocket(url, offered) : new WebSocket(url);

    ws.current.onopen = () => {
      setStatus('CONNECTED');
      retryCount.current = 0;
    };

    ws.current.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        onMessage(data);
      } catch (e) {
        console.error('WebSocket message parse error:', e);
      }
    };

    ws.current.onclose = () => {
      setStatus('DISCONNECTED');

      // Exponential backoff
      const delay = Math.min(1000 * Math.pow(2, retryCount.current), 30000);
      retryCount.current++;

      reconnectTimeout.current = window.setTimeout(connect, delay);
    };

    ws.current.onerror = () => {
      ws.current?.close();
    };
  };

  //  W1750 (FU-2031) - a socket opened for the last person is closed, and not opened again, once another tab of this
  //  browser signs in as someone else, or out
  useEffect(() => {
    const onSignInChanged = () => {
      if (reconnectTimeout.current) clearTimeout(reconnectTimeout.current);
      if (ws.current) {
        ws.current.onclose = null;
        ws.current.close();
      }
      setStatus('DISCONNECTED');
    };
    window.addEventListener(PAGE_SIGN_IN_CHANGED_EVENT, onSignInChanged);
    return () => window.removeEventListener(PAGE_SIGN_IN_CHANGED_EVENT, onSignInChanged);
  }, []);

  useEffect(() => {
    if (!enabled) return undefined;
    // Deferred so React 18 StrictMode's mount->cleanup->mount dev-only
    // double-invoke cancels this before a real socket ever opens, instead
    // of opening one and immediately closing it mid-handshake.
    const connectTimeout = window.setTimeout(connect, 0);
    return () => {
      clearTimeout(connectTimeout);
      if (reconnectTimeout.current) clearTimeout(reconnectTimeout.current);
      if (ws.current) {
        ws.current.onclose = null; // Prevent reconnect on unmount
        ws.current.close();
      }
    };
  }, [url, enabled]);

  return { status };
};
