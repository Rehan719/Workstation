// W1105 (FU-399 part 94) — THE OWNER'S RATIFIED PLAN, ENTERED BY ONE ACTION, rendered against its routes' own answers.
//
// The entry reads the business plan document the Owner ratified, shows what would be entered, and writes nothing until
// it is confirmed; the confirmation carries the fingerprint of the document that was shown, so a document changed in
// between is refused. No rendered test mounted it. This mounts the real panel against what the routes answered on a
// fresh store (RatifiedPlanEntry.fixture.json, captured by w1105_capture.py): with sign-in off; for a made-up person
// with no role; and for a made-up administrator who previews, is refused a fingerprint that is not the document's,
// enters it, and edits one field by hand after.
// Capture (W1769; G150): RatifiedPlanEntry.fixture.json - captured again by g150_signin_capture.py; how it was first captured: W1105 -
// capture what the ratified plan entry reads and is answered (usage: w1105_capture.py TREE OUT). A fresh isolated
// store with no model, the heartbeat stopped as the suite does. Two made-up people are written into this store's own
// user list, an administrator and a person with no role; sign-in is turned on for this process only while they ask,
// and off again after. Each answer is kept as {status, body}: preview_off GET /api/v1/business-plan/ratified/preview
// with sign-in off: cannot be entered, and why preview_user GET .../ratified/preview the person with no role: the
// plan is not theirs to read preview_admin GET .../ratified/preview the administrator: what would be entered
// enter_stale POST .../ratified/enter a fingerprint that is not the document's entered POST .../ratified/enter the
// fingerprint of the document shown preview_entered GET .../ratified/preview after entering: who entered it, when, on
// what basis entered_again POST .../ratified/enter entering twice adds nothing twice edited POST
// /api/v1/business-plan/set one field edited by hand, made-up text preview_edited GET .../ratified/preview the field
// edited since is named The document is the repository's own (docs/business/BUSINESS_PLAN.md); no person's text is
// typed but the edit's. Its script (w1105_capture.py) is not kept in the tree: it gives a switch a value in its own
// process (sign-in or sign-up turned on or off), which no tracked file may do; the tree's tests set one only through
// monkeypatch.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './RatifiedPlanEntry.fixture.json';
import { RatifiedPlanEntry } from './RatifiedPlanEntry';

type Answer = { status: number; body: unknown };
const PREVIEW = '/api/v1/business-plan/ratified/preview';
const ENTER = '/api/v1/business-plan/ratified/enter';

//  the preview answers each of `previews` in turn (the last again after that), and the entry `entered`; what was
//  asked is kept in order
function serve(previews: Answer[], entered?: Answer) {
  const sent: { url: string; method: string; body: unknown }[] = [];
  let read = 0;
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    sent.push({ url, method, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const reply = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });
    if (url === PREVIEW && method === 'GET') return reply(previews[Math.min(read++, previews.length - 1)]);
    if (url === ENTER && method === 'POST' && entered) return reply(entered);
    return reply({ status: 599, body: { detail: `the test served nothing for ${method} ${url}` } });
  }));
  return sent;
}

function mount() {
  const entered = vi.fn();
  render(<RatifiedPlanEntry onEntered={entered} />);
  return entered;
}

describe('RatifiedPlanEntry, the Owner\'s ratified plan entered by one action, rendered', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('nothing is read until asked; the preview says the document, its ratification, every field and what is not entered', async () => {
    const a = captured.preview_admin.body;
    //  W1193c: the document has changed more than once since it was ratified, and the page says every change
    expect(a.changes.length).toBeGreaterThan(1);
    const sent = serve([captured.preview_admin]);
    const entered = mount();
    expect(sent).toEqual([]);
    fireEvent.click(screen.getByTestId('ratified-preview'));
    await waitFor(() => expect(screen.getByTestId('ratified-document').textContent).toBe(
      `${a.document} · ratified by the Owner on ${a.ratified_on}`
      + a.changes.map(c => ` · changed on ${c.on}: ${c.what}`).join('')));
    for (const [k, v] of Object.entries(a.fields)) {
      expect(screen.getByText(k.replace('_', ' ')).nextElementSibling?.textContent).toBe(v);
    }
    expect(screen.getByTestId('ratified-not-entered').textContent).toBe(
      `Not entered, because this plan has no place for them: ${a.not_entered.join(', ')}. Also, ${a.canvas}.`);
    expect(screen.getByTestId('ratified-enter').textContent).toBe('Enter this into the plan');
    expect(screen.queryByTestId('ratified-already')).toBeNull();
    expect(screen.queryByTestId('ratified-cannot')).toBeNull();
    expect(screen.queryByTestId('ratified-preview')).toBeNull();
    expect(sent).toEqual([{ url: PREVIEW, method: 'GET', body: undefined }]);
    expect(entered).not.toHaveBeenCalled();
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('ratified-plan-entry').textContent).toContain('Nothing is written until you confirm.'));
  });

  //  W1193c: a preview whose changes could not be read says so, never that the document did not change
  it('a preview with no changes to give says they could not be read', async () => {
    const a = captured.preview_admin.body;
    const body: Record<string, unknown> = { ...a };
    delete body.changes;
    serve([{ status: 200, body }]);
    mount();
    fireEvent.click(screen.getByTestId('ratified-preview'));
    await waitFor(() => expect(screen.getByTestId('ratified-document').textContent).toBe(
      `${a.document} · ratified by the Owner on ${a.ratified_on} · its changes since ratification could not be read`));
  });

  it('a preview whose changes are null says they could not be read', async () => {
    const a = captured.preview_admin.body;
    serve([{ status: 200, body: { ...a, changes: null, changed_since: null } }]);
    mount();
    fireEvent.click(screen.getByTestId('ratified-preview'));
    await waitFor(() => expect(screen.getByTestId('ratified-document').textContent).toBe(
      `${a.document} · ratified by the Owner on ${a.ratified_on} · its changes since ratification could not be read`));
  });

  it('entering sends the fingerprint of the document shown, says the basis and what was added, and reads the preview again', async () => {
    const a = captured.preview_admin.body;
    const e = captured.entered.body;
    const after = captured.preview_entered.body.already_entered;
    const sent = serve([captured.preview_admin, captured.preview_entered], captured.entered);
    const entered = mount();
    fireEvent.click(screen.getByTestId('ratified-preview'));
    await waitFor(() => expect(screen.getByTestId('ratified-enter').textContent).toBe('Enter this into the plan'));
    fireEvent.click(screen.getByTestId('ratified-enter'));
    await waitFor(() => expect(screen.getByTestId('ratified-said').textContent).toBe(
      `${e.stamp.basis}. ${e.objectives_added} objective(s) added.`));
    expect(sent[1]).toEqual({ url: ENTER, method: 'POST', body: { sha256: a.sha256 } });
    expect(entered).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(screen.getByTestId('ratified-already').textContent).toBe(
      `Entered ${after.entered_at} by ${after.entered_by}. ${after.basis}.`));
    expect(sent.map(s => `${s.method} ${s.url}`)).toEqual([`GET ${PREVIEW}`, `POST ${ENTER}`, `GET ${PREVIEW}`]);
  });

  it('a document changed after its preview is refused in the route\'s words, and nothing is said entered', async () => {
    serve([captured.preview_admin], captured.enter_stale);
    const entered = mount();
    fireEvent.click(screen.getByTestId('ratified-preview'));
    await waitFor(() => expect(screen.getByTestId('ratified-enter').textContent).toBe('Enter this into the plan'));
    fireEvent.click(screen.getByTestId('ratified-enter'));
    await waitFor(() => expect(screen.getByTestId('ratified-refusal').textContent).toBe(
      `Failed (HTTP 409): ${captured.enter_stale.body.detail}`));
    expect(screen.queryByTestId('ratified-said')).toBeNull();
    expect(entered).not.toHaveBeenCalled();
  });

  it('with sign-in off nothing can be entered, and the route\'s reason is said where the button would be', async () => {
    const off = captured.preview_off.body;
    serve([captured.preview_off]);
    mount();
    fireEvent.click(screen.getByTestId('ratified-preview'));
    await waitFor(() => expect(screen.getByTestId('ratified-cannot').textContent).toBe(
      `Cannot be entered now: ${off.cannot_because}.`));
    expect(off.can_enter).toBe(false);
    expect(screen.queryByTestId('ratified-enter')).toBeNull();
  });

  it('a person who is not the administrator reads no plan: the refusal is said, and nothing is offered to enter', async () => {
    serve([captured.preview_user]);
    mount();
    fireEvent.click(screen.getByTestId('ratified-preview'));
    await waitFor(() => expect(screen.getByTestId('ratified-refusal').textContent).toBe(
      `Failed (HTTP 404): ${captured.preview_user.body.detail}`));
    expect(screen.queryByTestId('ratified-document')).toBeNull();
    expect(screen.queryByTestId('ratified-enter')).toBeNull();
    expect(screen.getByTestId('ratified-preview').textContent).toBe('Show what would be entered');
  });

  it('a field edited by hand since the entry is named beside who entered it', async () => {
    const ed = captured.preview_edited.body;
    serve([captured.preview_edited]);
    mount();
    fireEvent.click(screen.getByTestId('ratified-preview'));
    await waitFor(() => expect(screen.getByTestId('ratified-already').textContent).toBe(
      `Entered ${ed.already_entered.entered_at} by ${ed.already_entered.entered_by}. ${ed.already_entered.basis}.`
      + ` Edited by hand since: ${ed.edited_since.join(', ')}.`));
    expect(ed.edited_since).toEqual(['strategy']);
  });

  //  W1686 (FU-1984) - AN ENTRY MADE FROM AN EARLIER VERSION OF ITS DOCUMENT. The route keeps the entry's stamp as it
  //  was written, with the fingerprint of the version entered (already_entered.sha256), beside the fingerprint of the
  //  document as it now is (sha256); it compares hand edits only against the version entered, so it sends no
  //  edited_since when the two differ. That answer is the captured one with the document's fingerprint moved on.
  const changedSinceEntry = () => {
    const body: Record<string, unknown> = { ...captured.preview_entered.body, sha256: 'f'.repeat(64) };
    delete body.edited_since;
    delete body.edited_since_basis;
    return body;
  };
  const CHANGED = 'The document has changed since this entry was made: the entry was made from an earlier version of '
    + 'it, and what is shown above is the document as it is now.';

  it('an entry made from the document as it now is says nothing of a change', async () => {
    const p = captured.preview_entered.body;
    expect(p.already_entered.sha256).toBe(p.sha256);
    serve([captured.preview_entered]);
    mount();
    fireEvent.click(screen.getByTestId('ratified-preview'));
    await waitFor(() => expect(screen.getByTestId('ratified-already').textContent).toBe(
      `Entered ${p.already_entered.entered_at} by ${p.already_entered.entered_by}. ${p.already_entered.basis}.`));
    expect(screen.queryByTestId('ratified-changed-since-entry')).toBeNull();
    expect(screen.queryByTestId('ratified-change-unknown')).toBeNull();
  });

  it('an entry made from an earlier version says the document has changed, and entering it again clears that', async () => {
    const was = captured.preview_entered.body.already_entered;
    const now = changedSinceEntry();
    expect(now.sha256).not.toBe(was.sha256);
    const sent = serve([{ status: 200, body: now }, captured.preview_entered], captured.entered);
    const entered = mount();
    fireEvent.click(screen.getByTestId('ratified-preview'));
    await waitFor(() => expect(screen.getByTestId('ratified-changed-since-entry').textContent).toBe(
      `${CHANGED} To enter the document as it is now, use "Enter this into the plan" below.`));
    expect(screen.getByTestId('ratified-already').textContent).toBe(
      `Entered ${was.entered_at} by ${was.entered_by}. ${was.basis}.`);
    expect(screen.queryByTestId('ratified-change-unknown')).toBeNull();
    expect(screen.getByTestId('ratified-enter').textContent).toBe('Enter this into the plan');
    fireEvent.click(screen.getByTestId('ratified-enter'));
    await waitFor(() => expect(screen.getByTestId('ratified-said').textContent).toBe(
      `${captured.entered.body.stamp.basis}. ${captured.entered.body.objectives_added} objective(s) added.`));
    expect(sent[1]).toEqual({ url: ENTER, method: 'POST', body: { sha256: now.sha256 } });
    expect(entered).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(screen.queryByTestId('ratified-changed-since-entry')).toBeNull());
  });

  it('an entry made from an earlier version that cannot be entered now points to the reason below', async () => {
    const off = captured.preview_off.body;
    serve([{ status: 200, body: { ...changedSinceEntry(), can_enter: false, cannot_because: off.cannot_because } }]);
    mount();
    fireEvent.click(screen.getByTestId('ratified-preview'));
    await waitFor(() => expect(screen.getByTestId('ratified-changed-since-entry').textContent).toBe(
      `${CHANGED} It cannot be entered now, for the reason given below.`));
    expect(screen.getByTestId('ratified-cannot').textContent).toBe(`Cannot be entered now: ${off.cannot_because}.`);
    expect(screen.queryByTestId('ratified-enter')).toBeNull();
  });

  it('an entry that does not record its version says the page cannot tell whether the document has changed', async () => {
    const p = captured.preview_entered.body;
    const stamp: Record<string, unknown> = { ...p.already_entered };
    delete stamp.sha256;
    serve([{ status: 200, body: { ...p, already_entered: stamp } }]);
    mount();
    fireEvent.click(screen.getByTestId('ratified-preview'));
    await waitFor(() => expect(screen.getByTestId('ratified-change-unknown').textContent).toBe(
      'This page cannot tell whether the document has changed since this entry was made: the entry does not record '
      + 'which version of the document it was made from.'));
    expect(screen.queryByTestId('ratified-changed-since-entry')).toBeNull();
  });

  it('a preview that does not say which version it shows says the page cannot tell', async () => {
    const body: Record<string, unknown> = { ...captured.preview_entered.body };
    delete body.sha256;
    serve([{ status: 200, body }]);
    mount();
    fireEvent.click(screen.getByTestId('ratified-preview'));
    await waitFor(() => expect(screen.getByTestId('ratified-change-unknown').textContent).toBe(
      'This page cannot tell whether the document has changed since this entry was made: the preview does not say '
      + 'which version of the document it shows.'));
    expect(screen.queryByTestId('ratified-changed-since-entry')).toBeNull();
  });
});
