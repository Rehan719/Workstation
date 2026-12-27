// W1706 — the children's approval pack with sign-in on, rendered against its routes' own answers to each reader.
//
// With sign-in on, W1698 answers a reader who is neither a scholar on the roster nor an administrator with the pack's
// learner content withheld (learner_content_withheld, learner_content_basis); the pack said "0 learner texts (listed
// below)". And the pack's document was a plain link, which sends no sign-in: with sign-in on it was refused to every
// account, the scholar's included, and what the browser saved was the refusal. This mounts the real pack against what
// the pack and its document answered each reader on one store (../../pages/Withheld.fixture.json, captured by
// w1706_capture.py: made-up accounts, two made-up items, the pack's own words replaced by made-up ones, nothing
// approved, no token kept). The download is driven through the real token layer (lib/auth.ts's fetch), so what is
// held is the bearer the browser sends, and nothing but the network is stood in for.
// Capture (W1769): Withheld.fixture.json - captured again by g168_capture.py; how it was first captured: Capture
// Withheld.fixture.json from the app's own routes, on a fresh isolated store with sign-in ON and self-serve signup
// on, in this process only (usage: w1706_capture.py TREE OUT). Nothing is written into the tree but OUT. Its script
// (w1706_capture.py) is not kept in the tree: it gives a switch a value in its own process (sign-in or sign-up turned
// on or off), which no tracked file may do; the tree's tests set one only through monkeypatch.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';

import captured from '../../pages/Withheld.fixture.json';
import { ChildrenApprovalPack } from './ChildrenApprovalPack';

type Answer = { status: number; body: unknown };
type Doc = { status: number; content_type: string | null; text?: string; body?: unknown };
const PACK = '/api/v1/scholar-review/pack';
const DOC = '/api/v1/scholar-review/pack.md';
const SAVED_AS = 'children-tools-approval-pack.md';
const TOKEN = 'w1706.made-up-token.not-a-real-sign-in';
const ROSTER: [string, { name: string }][] = [['w1706-made-up-scholar', { name: 'W1706 made-up scholar' }]];
const DOWNLOAD = { name: 'Download the whole pack as one document' };

//  the network: each route as it answered this reader; every call kept with the headers it carried. The document's
//  answer is one Blob, so what the browser is handed to save can be told to be it
function network(pack: Answer, doc: Doc) {
  const sent: { url: string; auth: string | null }[] = [];
  const blob = new Blob([doc.text ?? ''], { type: doc.content_type ?? '' });
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const headers = (init?.headers ?? {}) as Record<string, string>;
    sent.push({ url, auth: headers.Authorization ?? null });
    if (url === PACK) return { ok: pack.status < 400, status: pack.status, statusText: '', json: async () => pack.body } as unknown as Response;
    if (url === DOC) {
      if (doc.status >= 400) return { ok: false, status: doc.status, statusText: '', json: async () => doc.body } as unknown as Response;
      return { ok: true, status: doc.status, headers: new Headers({ 'Content-Type': doc.content_type ?? '' }),
               blob: async () => blob } as unknown as Response;
    }
    return { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served here: ${url}` }) } as unknown as Response;
  }));
  return { sent, blob };
}

//  what the browser was handed to save: the object URL's Blob, and the name it is saved under
function saving() {
  const blobs: Blob[] = [];
  const names: string[] = [];
  Object.defineProperty(URL, 'createObjectURL', { configurable: true, value: (b: Blob) => { blobs.push(b); return 'blob:w1706'; } });
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) { names.push(this.download); });
  return { blobs, names };
}

describe('ChildrenApprovalPack with sign-in on, rendered against the answers each reader is given', () => {
  beforeAll(() => {
    Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, value: () => undefined });
  });
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('says the learner texts withheld from a person as withheld, with how many and the route\'s reason, never as none', async () => {
    network(captured.pack_person, captured.pack_md_person);
    render(<ChildrenApprovalPack roster={ROSTER} chosen="" />);
    const p = captured.pack_person.body;
    await waitFor(() => expect(screen.getByTestId('pack-learner-basis').textContent).toBe(
      `Learner texts: ${p.learner_content_basis}.`));
    expect(p.learner_content_withheld).toBe(2);
    expect(p.counts.learner_content).toBe(0);
    expect(screen.getByText(new RegExp(`· ${p.learner_content_withheld} learner texts, withheld from you$`))).toBeTruthy();
    expect(screen.queryByText(/learner texts \(listed below\)/)).toBeNull();
  });

  it('lists the scholar\'s learner texts, and says whose they are', async () => {
    network(captured.pack_scholar, captured.pack_md_scholar);
    render(<ChildrenApprovalPack roster={ROSTER} chosen="" />);
    const p = captured.pack_scholar.body;
    await waitFor(() => expect(screen.getByTestId('pack-learner-basis').textContent).toBe(
      `Learner texts: ${p.learner_content_basis}.`));
    expect(screen.getByText(new RegExp(`· ${p.counts.learner_content} learner texts \\(listed below\\)$`))).toBeTruthy();
  });

  it('fetches the pack\'s document with the signed-in person\'s bearer, never a token in a URL, and saves the answer itself', async () => {
    const readers = [
      { pack: captured.pack_scholar, doc: captured.pack_md_scholar, holds: 'W1706 made up: a queued item\'s text 1' },
      { pack: captured.pack_admin, doc: captured.pack_md_admin, holds: 'W1706 made up: a queued item\'s text 2' },
      //  a person who is neither: the document as W1698 narrows it, its learner content withheld and said so in it
      { pack: captured.pack_person, doc: captured.pack_md_person, holds: captured.pack_person.body.learner_content_basis },
    ];
    for (const { pack, doc, holds } of readers) {
      const { sent, blob } = network(pack, doc);
      const saved = saving();
      localStorage.setItem('workstation_token', TOKEN);
      vi.resetModules();
      const auth = await import('../../lib/auth');
      auth.installAuth();
      const view = render(<ChildrenApprovalPack roster={ROSTER} chosen="" />);
      await waitFor(() => expect(screen.getByTestId('pack-state').textContent).toContain(pack.body.basis));
      fireEvent.click(screen.getByRole('button', DOWNLOAD));
      await waitFor(() => expect(saved.names).toEqual([SAVED_AS]));
      expect(saved.blobs).toHaveLength(1);
      expect(saved.blobs[0]).toBe(blob);
      expect(doc.text).toContain(holds);
      expect(sent.filter(s => s.url.split('?')[0] === DOC)).toEqual([{ url: DOC, auth: `Bearer ${TOKEN}` }]);
      expect(sent.every(s => !s.url.includes('token') && !s.url.includes(TOKEN))).toBe(true);
      expect(screen.queryByTestId('pack-download-refused')).toBeNull();
      view.unmount();
      vi.restoreAllMocks();
      vi.unstubAllGlobals();
      localStorage.clear();
    }
    expect(captured.pack_md_person.text).not.toContain('W1706 made up: a queued item');
  });

  it('says a document refused after the pack was read (the sign-in ended) as refused, in the route\'s words, and saves nothing', async () => {
    const doc = captured.pack_md_signed_out;
    network(captured.pack_person, doc);
    const saved = saving();
    render(<ChildrenApprovalPack roster={ROSTER} chosen="" />);
    await waitFor(() => expect(screen.getByTestId('pack-state').textContent).toContain(captured.pack_person.body.basis));
    fireEvent.click(screen.getByRole('button', DOWNLOAD));
    await waitFor(() => expect(screen.getByTestId('pack-download-refused').textContent).toBe(
      `The pack's document was not downloaded. Export failed (HTTP ${doc.status}): ${doc.body.detail}`));
    expect(doc.status).toBe(401);
    expect(saved.names).toEqual([]);
    expect(saved.blobs).toEqual([]);
  });

  it('a tester is refused the pack and its document, as before, so no download is offered', async () => {
    network(captured.pack_tester, captured.pack_md_tester);
    render(<ChildrenApprovalPack roster={ROSTER} chosen="" />);
    await waitFor(() => expect(screen.getByRole('alert').textContent).toBe(
      `The approval pack could not be read. Failed (HTTP 403): ${captured.pack_tester.body.detail}`));
    expect(captured.pack_md_tester.status).toBe(403);
    expect(screen.queryByRole('button', DOWNLOAD)).toBeNull();
  });
});
