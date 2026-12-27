// FU-3067 (G149; P17.37) - a coding agent's turn is asked on the commission trace: the exact prompt is shown beside the
// digest its approval is bound to, and a turn that could not run is said, with why, before anybody can be asked.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { COMMISSIONS, CommissionTrace, startTurnUrl, traceUrl, turnsUrl } from './CommissionTrace';

const ID = 'cm-0000000000a1';
const WORDS = 'tidy the made-up module\n  exactly,  with its  spaces';
const turn = (cannot: string[]) => ({ approval_id: 'cca-made-up', agent: 'opencode', prompt: WORDS, payload_digest: 'd'.repeat(64),
  expires_at: '2026-12-26T01:00:00Z', cannot });

function serve(cannot: string[], state = 'in_progress') {
  const sent: Array<[string, any]> = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === 'POST') sent.push([url, JSON.parse(String(init.body))]);
    const base: Record<string, unknown> = {
      '/api/v1/auth/me': { auth_enabled: false },
      [COMMISSIONS]: { commissions: [{ id: ID, scope: 'platform', state, need: { what: 'made up' } }] },
      [traceUrl(ID)]: { trace: { state: { value: state, label: 'measured' } } },
      [turnsUrl(ID)]: { agents: [{ name: 'opencode', product: 'OpenCode', cannot }], turns: [turn(cannot)], said: 'held here' },
      [startTurnUrl(ID)]: { job: 'job-1', replay: false },
    };
    const body = base[url];
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, statusText: '', json: async () => body ?? {} };
  }));
  return sent;
}

async function open() {
  render(<CommissionTrace />);
  await waitFor(() => screen.getByTestId(`commission-trace-open-${ID}`));
  fireEvent.click(screen.getByTestId(`commission-trace-open-${ID}`));
  await waitFor(() => screen.getByTestId('commission-trace-chain'));
}

describe('a coding agent\'s turn, asked on the commission trace', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

  it('shows the exact prompt beside the digest its approval is bound to, asks with those words and starts by the approval', async () => {
    const sent = serve([]);
    await open();
    await waitFor(() => screen.getByTestId('agent-turn-prompt-cca-made-up'));
    expect(screen.getByTestId('agent-turn-prompt-cca-made-up').textContent).toBe(WORDS);
    expect(screen.getByTestId('agent-turn-cca-made-up').textContent).toContain('d'.repeat(64));
    fireEvent.change(screen.getByTestId('agent-turns-agent'), { target: { value: 'opencode' } });
    fireEvent.change(screen.getByTestId('agent-turns-prompt'), { target: { value: WORDS } });
    fireEvent.click(screen.getByTestId('agent-turns-ask'));
    await waitFor(() => expect(sent).toEqual([[turnsUrl(ID), { agent: 'opencode', prompt: WORDS }]]));
    fireEvent.click(screen.getByTestId('agent-turn-start-cca-made-up'));
    await waitFor(() => expect(sent[1]).toEqual([startTurnUrl(ID), { approval_id: 'cca-made-up' }]));
  });

  it('says why a turn could not run before anybody is asked, and offers neither act', async () => {
    const sent = serve(['the agent\'s switch AGENT_OPENCODE is off, and only the Owner sets it']);
    await open();
    await waitFor(() => screen.getByTestId('agent-turns-agent'));
    fireEvent.change(screen.getByTestId('agent-turns-agent'), { target: { value: 'opencode' } });
    fireEvent.change(screen.getByTestId('agent-turns-prompt'), { target: { value: WORDS } });
    expect(screen.getByTestId('agent-turns-cannot').textContent).toContain('AGENT_OPENCODE is off');
    expect((screen.getByTestId('agent-turns-ask') as HTMLButtonElement).disabled).toBe(true);
    expect(screen.queryByTestId('agent-turn-start-cca-made-up')).toBeNull();
    expect(sent).toEqual([]);
  });

  it('is not offered for a commission that is not in progress', async () => {
    serve([], 'proposed');
    await open();
    expect(screen.queryByTestId('agent-turns')).toBeNull();
  });
});
