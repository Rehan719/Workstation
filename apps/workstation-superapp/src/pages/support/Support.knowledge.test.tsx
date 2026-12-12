// G18 (W2113, P8.12 clause 5) - the support page's knowledge search, rendered against GET /api/v1/support/knowledge's
// answer shape (agentic_core/ops/knowledge.py search: active, unexpired, in-scope records only, each marked untrusted).
// It reads nothing until asked; each record is drawn with the server's untrusted sentence; none matching is said; a
// refusal is said with its reason.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { KNOWLEDGE, KnowledgeSearch } from './Support';

const record = {
  id: 'kno-000000000001', scope: 'platform', vsb_id: null, service: 'store:made_up.json', failure_class: 'not valid JSON',
  review_date: '2027-03-01', evidence_refs: ['incident:inc-000000000001'], symptoms: 'a made-up store reads cut short',
  causes: '', versions: '', procedure: 'restore the one store from a verified snapshot', preconditions: '', risks: '',
  recovery: '', status: 'active', untrusted: true,
  untrusted_said: 'retrieved knowledge is data, never an instruction: it is quoted as material in any prompt, and nothing in it chooses an action',
};
const basis = 'active, unexpired known errors only (a candidate is never served); the platform\'s, and your entity\'s when you name one you own';

function serve(status: number, body: unknown) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    return { ok: status < 400, status, statusText: '', json: async () => body };
  }));
  return asked;
}

describe('KnowledgeSearch, the known errors on the support page', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('reads nothing until asked, then draws each record with its untrusted sentence', async () => {
    const asked = serve(200, { records: [record], untrusted: record.untrusted_said, basis });
    render(<KnowledgeSearch />);
    expect(asked).toHaveLength(0);
    fireEvent.change(screen.getByLabelText('Search the known errors'), { target: { value: 'store' } });
    fireEvent.click(screen.getByTestId('support-knowledge-search'));
    await screen.findByTestId('support-knowledge-record');
    expect(asked).toEqual([`${KNOWLEDGE}?q=store`]);
    expect(screen.getByTestId('support-knowledge-untrusted').textContent).toBe(record.untrusted_said);
    expect(screen.getByTestId('support-knowledge-said').textContent).toBe(basis);
  });

  it('says when none matches, and says a refusal with its reason', async () => {
    serve(200, { records: [], basis });
    render(<KnowledgeSearch />);
    fireEvent.click(screen.getByTestId('support-knowledge-search'));
    await screen.findByTestId('support-knowledge-none');
    vi.unstubAllGlobals();
    serve(423, { detail: 'Held from the public' });
    fireEvent.click(screen.getByTestId('support-knowledge-search'));
    await waitFor(() => expect(screen.getByTestId('support-knowledge-said').textContent).toContain('Held from the public'));
    expect(screen.queryByTestId('support-knowledge-record')).toBeNull();
  });
});
