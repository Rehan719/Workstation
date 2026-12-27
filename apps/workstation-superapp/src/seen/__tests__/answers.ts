// G168 (FU-3445) - one stand-in for the server in the rendered tests of this folder: a table of "METHOD /path" -> the
// answer, given to fetch and to axios alike. A path in no table is answered 404 with its own words, so nothing a page
// asked for is made up in silence. Every call is kept, with its body.
import axios, { AxiosError } from 'axios';
import { vi } from 'vitest';

import agreements from '../../components/AgreementsPanel.fixture.json';

export type Answer = { status: number; body: unknown };
export type Table = Record<string, Answer | ((body: any, url: string) => Answer)>;
export interface Call { key: string; body: any }

/** A refusal captured from a route (GET /api/v1/agreements while its file is torn): a real status and a real sentence. */
export const UNREAD: Answer = agreements.list_unread;
export const WHY: string = agreements.list_unread.body.detail;
export const ok = (body: unknown): Answer => ({ status: 200, body });
/** A refusal in the shape every route gives one: {detail}. */
export const no = (detail: string, status = 409): Answer => ({ status, body: { detail } });
export const OWNER = { 'GET /api/v1/auth/me': ok({ username: 'g168-made-up-owner', role: 'admin', auth_enabled: true }) };
export const PERSON = { 'GET /api/v1/auth/me': ok({ username: 'g168-made-up-person', role: 'user', auth_enabled: true }) };

/** The answers served: a key with its query first, then without it, then `rest` (a 404 when not given). */
export function serve(table: Table, rest?: Answer): Call[] {
  const calls: Call[] = [];
  const find = (method: string, url: string, body: any): Answer => {
    const key = `${method.toUpperCase()} ${url}`;
    calls.push({ key, body });
    const a = table[key] ?? table[key.split('?')[0]] ?? rest ?? { status: 404, body: { detail: `not served here: ${key}` } };
    return typeof a === 'function' ? a(body, url) : a;
  };
  const read = (b: unknown) => { try { return typeof b === 'string' ? JSON.parse(b) : b; } catch { return b; } };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const a = find(init?.method || 'GET', String(url), read(init?.body));
    const text = JSON.stringify(a.body);
    return { ok: a.status < 400, status: a.status, statusText: '', headers: new Headers({ 'content-type': 'application/json' }),
      json: async () => JSON.parse(text), text: async () => text, blob: async () => new Blob([text]) } as unknown as Response;
  }));
  axios.defaults.adapter = async config => {
    const a = find(config.method || 'get', axios.getUri({ url: config.url, params: config.params }), read(config.data));
    const response = { data: a.body, status: a.status, statusText: '', headers: {}, config } as any;
    if (!config.validateStatus || config.validateStatus(a.status)) return response;
    throw new AxiosError(`Request failed with status code ${a.status}`, 'ERR_BAD_REQUEST', config as any, {}, response);
  };
  return calls;
}
