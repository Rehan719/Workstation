// W1690 - an AI answer that comes after a change of who is signed in is set aside: nothing of it is kept in the next
// person's My Work, shown on their page or pushed to their server workspace, and the page says so beside the button.
//
// Found in W1688's review and registered by it: the domain tools' run and refine (DomainTool.tsx) and the Genesis
// journey's launch (pages/synthesis/GenesisJourney.tsx) send their request, wait, and save what comes back to My Work
// (lib/outputHistory.ts, saveOutput), and never asked again who is signed in. Driven on W1688's tree with the real
// WorkspaceSync and DomainTool mounted: a request held while A signed out and B signed in, then answered: A's answer
// and what A typed went into the store setToken had just cleared for B, and the one PUT, under B's token, carried them
// into B's server workspace. The sign-in page's own sign-out does not reload the page, another tab shares this
// storage, and the Genesis journey's launch keeps running after the person leaves the page. Each page now keeps the
// sign-in as its request starts (signInNow) and shows the answer only while that sign-in is still held (stillSignedIn,
// W1688's rule: the same token, or one issued to the same account), and saveOutput takes it and keeps nothing once it
// is not.
//
// Mounted: the real WorkspaceSync, as the shell holds it, with the real DomainTool (the Care page's care plan tool) or
// the real Genesis page, against answers the routes gave: the session and workspace routes' (WorkspaceSync.fixture.json,
// two made-up accounts; A's workspace holds one made-up record and "law" pinned, B's was never written), the care plan
// route's and its review options (DomainTool.fixture.json), the refine route's (Deliverables.fixture.json) and the
// Genesis journey's (GenesisJourney.fixture.json). The tokens are made up in the shape the sign-in hands out, each
// naming its made-up account by the uid the session route answered for it. Each route answers by the token stored when
// it is asked, each answer in a later task; the tool's, the rewrite's and the journey's request can be held and let go;
// every PUT is recorded with the token stored when it was sent and its body, and read only after the push's own wait.
// Past CAP reads the workspace route holds its answer for ever, so a sync that reads without end ends a case red.
// Capture (W1769; G150): WorkspaceSync.fixture.json - captured again by g150_signin_capture.py; how it was first captured: Capture
// WorkspaceSync.fixture.json from the app's own routes, on a fresh isolated store with sign-in ON and self-serve
// signup on, in this process only (usage: w1687_capture.py TREE OUT). Its script (w1687_capture.py) is not kept in
// the tree: it gives a switch a value in its own process (sign-in or sign-up turned on or off), which no tracked file
// may do; the tree's tests set one only through monkeypatch.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import tool from './DomainTool.fixture.json';
import captured from './layout/WorkspaceSync.fixture.json';
import journeyAnswers from '../pages/synthesis/GenesisJourney.fixture.json';
import delivered from '../pages/Deliverables.fixture.json';
import { DomainTool } from './DomainTool';
import { WorkspaceSync } from './layout/WorkspaceSync';
import { GenesisJourney } from '../pages/synthesis/GenesisJourney';
import { clearToken, setToken } from '../lib/auth';
import { saveOutput, signInNow } from '../lib/outputHistory';

type Answer = { status: number; body: unknown };
type Who = 'a' | 'b';
type Held = 'tool' | 'refine' | 'journey';
type Put = { token: string | null; body: { history: { id: string; [k: string]: unknown }[]; prefs: unknown } };
const TOKEN_KEY = 'workstation_token';
const WORKSPACE = '/api/v1/user/workspace';
const ENDPOINT = '/api/v1/care/care-plan';
const REFINE = '/api/v1/refine';
const JOURNEY = '/api/v1/genesis/journey';
const HISTORY = 'ws_output_history_v1';
const PREFS = 'ws_user_prefs_v1';
const UID_A = captured.me_a.body.user_id;
const UID_B = captured.me_b.body.user_id;

//  a token in the shape the sign-in hands out, issued to one made-up account; `issued` tells a renewed one from the
//  first. Nothing here checks a signature, and the page does not either: the server checks the token on every call
const tokenFor = (uid: string, sub: string, issued: string) => {
  const claims = btoa(JSON.stringify({ sub, uid, type: 'access', w1690_issued: issued }))
    .replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
  return `w1690-made-up-head.${claims}.w1690-made-up-signature`;
};
const TOKEN_A = tokenFor(UID_A, captured.me_a.body.username, 'first');
const TOKEN_A_RENEWED = tokenFor(UID_A, captured.me_a.body.username, 'renewed');
const TOKEN_B = tokenFor(UID_B, captured.me_b.body.username, 'first');
const ACCOUNT: Record<string, Who> = { [TOKEN_A]: 'a', [TOKEN_A_RENEWED]: 'a', [TOKEN_B]: 'b' };

const RECORD = captured.workspace_a.body.history[0];   // A's one made-up record, in A's server workspace
const A_BODY = { history: captured.workspace_a.body.history, prefs: captured.workspace_a.body.prefs };
const EMPTY_BODY = { history: [], prefs: {} };
const TYPED = tool.care_plan_echo.asked.care_needs[0];      // what A types into the care plan tool
const SHOWN = tool.care_plan_echo.body.disclaimer;           // shown under the care plan once it is in
const REWRITE = delivered.refine.refined;                    // the refine route's answer
const IDEA = journeyAnswers.request.problem;
const JOURNEY_SHOWN = 'Export the journey (§4.9) as a deliverable';   // shown once a journey's result is in
const SET_ASIDE = 'Who is signed in changed while this answer was on its way, so it was set aside: it is not shown, not '
  + 'kept in My Work and not saved to the account signed in now.';
const CAP = 20;                // the most reads the workspace route answers in one case
const SETTLE_MS = 1600;        // past the push's own wait (1.2 s, lib/outputHistory.ts), so every push due has gone

//  the routes answer by the token stored when they are asked; the tool's, the rewrite's and the journey's request can
//  be held until the test lets it go
function serve() {
  const reads: (string | null)[] = [];
  const puts: Put[] = [];
  const sent: { what: Held; token: string | null }[] = [];
  const holding = new Set<Held>();
  const waiting: Partial<Record<Held, () => void>> = {};
  const held = async (what: Held) => {
    sent.push({ what, token: localStorage.getItem(TOKEN_KEY) });
    if (holding.has(what)) await new Promise<void>(go => { waiting[what] = go; });
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const token = localStorage.getItem(TOKEN_KEY);
    const who: Who | null = token === null ? null : ACCOUNT[token] ?? null;
    let a: Answer;
    if (url === WORKSPACE && !init?.method) {
      reads.push(token);
      if (reads.length > CAP) return new Promise<never>(() => undefined);   // read without end: held here, for ever
      a = who === 'a' ? captured.workspace_a : who === 'b' ? captured.workspace_b : captured.workspace_signed_out;
    } else if (url === WORKSPACE && init?.method === 'PUT') {
      const body = JSON.parse(String(init.body)) as Put['body'];
      puts.push({ token, body });
      a = who ? { status: 200, body: { ...captured.put_a.body, count: body.history.length } } : captured.workspace_signed_out;
    } else if (url === JOURNEY && init?.method === 'POST') {
      await held('journey');
      a = { status: 200, body: journeyAnswers.journey };
    } else if (url === '/api/v1/review-options?endpoint=' + encodeURIComponent(ENDPOINT)) {
      a = tool.review_care_plan;
    } else if (url === '/api/v1/native-ai/status') {
      a = { status: 200, body: tool.status };
    } else if (url === '/api/v1/economy/entity-types') {
      a = { status: 200, body: journeyAnswers.entity_types };
    } else if (url === '/api/v1/genesis/price') {
      a = { status: 200, body: journeyAnswers.price };
    } else {
      a = { status: 200, body: {} };   // as the Genesis page's own rendered tests answer the reads they do not look at
    }
    await new Promise(r => setTimeout(r, 0));
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body };
  }));
  vi.spyOn(axios, 'post').mockImplementation(async (url: string) => {
    if (url === ENDPOINT) { await held('tool'); return { status: 200, data: tool.care_plan_echo.body } as never; }
    if (url === REFINE) { await held('refine'); return { status: 200, data: delivered.refine } as never; }
    throw new Error(`not served in this test: POST ${url}`);
  });
  const hold = (what: Held) => { holding.add(what); };
  const letGo = (what: Held) => { holding.delete(what); waiting[what]?.(); };
  return { reads, puts, sent, hold, letGo };
}

//  the Care page's care plan tool, as the shell holds the workspace sync beside every page
const careTool = () => (
  <MemoryRouter>
    <WorkspaceSync />
    <DomainTool title="Care plan" description="what it does" endpoint={ENDPOINT} resultKey="care_plan"
      submitLabel="Build care plan" fields={[{ name: 'care_needs', label: 'Care needs (one per line)', type: 'list' }]} />
  </MemoryRouter>
);
const stored = (key: string): unknown => {
  const raw = localStorage.getItem(key);
  return raw === null ? null : JSON.parse(raw);
};
const memoryOf = (uid: string) => stored(`ws_genesis_memory_v1:${uid}`) as { running?: unknown } | null;
//  every push due is waited for before the pushes are read
const settle = () => act(async () => { await new Promise(r => setTimeout(r, SETTLE_MS)); });
const build = () => screen.getByRole('button', { name: /Build care plan/ });
const launchButton = () => screen.getByRole('button', { name: /Launch Genesis Journey/ });
//  signed in at boot as A: A's workspace is read, adopted and pushed back once, under A's token
async function bootedAsA(puts: Put[]) {
  await waitFor(() => expect(stored(HISTORY)).toEqual([RECORD]));
  await settle();
  expect(puts).toEqual([{ token: TOKEN_A, body: A_BODY }]);
}
async function askCarePlan() {
  fireEvent.change(screen.getByLabelText('Care needs (one per line)'), { target: { value: TYPED } });
  fireEvent.click(build());
}
async function launchJourney() {
  fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: IDEA } });
  fireEvent.click(screen.getByRole('button', { name: 'science' }));
  fireEvent.click(launchButton());
}
//  A signs out and B signs in, in this page, as the sign-in page does without a reload; B's own workspace is read
async function aSignsOutAndBSignsIn() {
  act(() => clearToken());
  act(() => setToken(TOKEN_B));
  await waitFor(() => expect(stored(HISTORY)).toEqual([]));
}

describe('an AI answer, across a change of who is signed in (W1690)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    localStorage.clear();
    sessionStorage.clear();
  });

  it('a care plan asked by A and answered after A signed out and B signed in is not kept, shown or pushed', async () => {
    localStorage.setItem(TOKEN_KEY, TOKEN_A);
    const { reads, puts, sent, hold, letGo } = serve();
    render(careTool());
    await bootedAsA(puts);
    hold('tool');
    await askCarePlan();
    await waitFor(() => expect(sent).toEqual([{ what: 'tool', token: TOKEN_A }]));
    await aSignsOutAndBSignsIn();
    await act(async () => { letGo('tool'); });
    await waitFor(() => expect(screen.getByText(SET_ASIDE)).toBeInTheDocument());
    await settle();
    expect(reads).toEqual([TOKEN_A, TOKEN_B]);
    //  said beside the button that asked, and nothing of A's answer on B's page
    expect(screen.getByText(SET_ASIDE).previousElementSibling).toBe(build());
    expect(screen.queryByRole('heading', { name: 'Result' })).toBeNull();
    expect(document.body.textContent).not.toContain(SHOWN);
    //  nothing of A's in this browser's store
    expect(stored(HISTORY)).toEqual([]);
    expect(localStorage.getItem(PREFS)).toBeNull();
    //  two PUTs: A's own, under A's token, before the change; then B's own, under B's token, with nothing of A's
    expect(puts).toEqual([{ token: TOKEN_A, body: A_BODY }, { token: TOKEN_B, body: EMPTY_BODY }]);
    expect(JSON.stringify(puts.slice(1))).not.toContain(TYPED);
  }, 20000);

  it('the care plan for the person still signed in is kept, shown and pushed, as before', async () => {
    localStorage.setItem(TOKEN_KEY, TOKEN_A);
    const { puts, sent, hold, letGo } = serve();
    render(careTool());
    await bootedAsA(puts);
    hold('tool');
    await askCarePlan();
    await waitFor(() => expect(sent).toEqual([{ what: 'tool', token: TOKEN_A }]));
    await act(async () => { letGo('tool'); });
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Result' })).toBeInTheDocument());
    expect(screen.getByText(SHOWN)).toBeInTheDocument();
    expect(screen.queryByText(SET_ASIDE)).toBeNull();
    await settle();
    const kept = stored(HISTORY) as Put['body']['history'];
    expect(kept.map(r => [r.kind, r.title, r.endpoint, r.input])).toEqual(
      [['domain-tool', 'Care plan', ENDPOINT, TYPED], [RECORD.kind, RECORD.title, undefined, RECORD.input]]);
    expect(puts).toEqual([{ token: TOKEN_A, body: A_BODY },
                          { token: TOKEN_A, body: { history: kept, prefs: captured.workspace_a.body.prefs } }]);
  }, 20000);

  it('a care plan whose token is renewed while it is out is the same person\'s, and is kept and pushed', async () => {
    localStorage.setItem(TOKEN_KEY, TOKEN_A);
    const { puts, sent, hold, letGo } = serve();
    render(careTool());
    await bootedAsA(puts);
    hold('tool');
    await askCarePlan();
    await waitFor(() => expect(sent).toEqual([{ what: 'tool', token: TOKEN_A }]));
    //  renewed in place, as lib/auth.ts's exchange stores a renewed token: the same account, and nothing told
    act(() => { localStorage.setItem(TOKEN_KEY, TOKEN_A_RENEWED); });
    await act(async () => { letGo('tool'); });
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Result' })).toBeInTheDocument());
    expect(screen.queryByText(SET_ASIDE)).toBeNull();
    await settle();
    const kept = stored(HISTORY) as Put['body']['history'];
    expect(kept.map(r => r.input)).toEqual([TYPED, RECORD.input]);
    expect(puts).toEqual([{ token: TOKEN_A, body: A_BODY },
                          { token: TOKEN_A_RENEWED, body: { history: kept, prefs: captured.workspace_a.body.prefs } }]);
  }, 20000);

  it('a rewrite asked by A and answered after B signed in is not kept, shown or pushed, and is said beside Refine', async () => {
    localStorage.setItem(TOKEN_KEY, TOKEN_A);
    const { puts, sent, hold, letGo } = serve();
    render(careTool());
    await bootedAsA(puts);
    await askCarePlan();
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Result' })).toBeInTheDocument());
    await settle();
    expect(puts.length).toBe(2);                                  // A's care plan, pushed under A's token
    hold('refine');
    fireEvent.change(screen.getByLabelText('Refinement instruction'), { target: { value: 'w1690 made up: shorter' } });
    fireEvent.click(screen.getByRole('button', { name: /Refine/ }));
    await waitFor(() => expect(sent).toEqual([{ what: 'tool', token: TOKEN_A }, { what: 'refine', token: TOKEN_A }]));
    await aSignsOutAndBSignsIn();
    await act(async () => { letGo('refine'); });
    await waitFor(() => expect(screen.getByText(SET_ASIDE)).toBeInTheDocument());
    await settle();
    expect(screen.getByText(SET_ASIDE).previousElementSibling?.contains(screen.getByRole('button', { name: /Refine/ }))).toBe(true);
    expect(document.body.textContent).not.toContain('refined ×1');
    expect(document.body.textContent).not.toContain('Executive Summary');   // the rewrite's first heading
    expect(stored(HISTORY)).toEqual([]);
    expect(puts.map(p => p.token)).toEqual([TOKEN_A, TOKEN_A, TOKEN_B]);
    expect(puts[2]).toEqual({ token: TOKEN_B, body: EMPTY_BODY });
    expect(JSON.stringify(puts)).not.toContain(JSON.stringify(REWRITE).slice(1, 120));
  }, 20000);

  it('a Genesis journey launched by A and answered after B signed in is not kept, shown or pushed', async () => {
    localStorage.setItem(TOKEN_KEY, TOKEN_A);
    const { puts, sent, hold, letGo } = serve();
    render(<MemoryRouter><WorkspaceSync /></MemoryRouter>);
    render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
    await bootedAsA(puts);
    hold('journey');
    await launchJourney();
    await waitFor(() => expect(sent).toEqual([{ what: 'journey', token: TOKEN_A }]));
    await aSignsOutAndBSignsIn();
    await act(async () => { letGo('journey'); });
    await waitFor(() => expect(screen.getByText(SET_ASIDE)).toBeInTheDocument());
    await settle();
    expect(screen.getByText(SET_ASIDE).previousElementSibling).toBe(launchButton());
    expect(screen.queryByText(JOURNEY_SHOWN)).toBeNull();
    expect(stored(HISTORY)).toEqual([]);
    expect(puts).toEqual([{ token: TOKEN_A, body: A_BODY }, { token: TOKEN_B, body: EMPTY_BODY }]);
    //  the journey A sent is no longer said to be running, for A; nothing is kept for B
    expect(memoryOf(UID_A)?.running).toBeNull();
    expect(memoryOf(UID_B)).toBeNull();
  }, 20000);

  it('a Genesis journey left running when A leaves the page, answered after B signed in, is not kept or pushed', async () => {
    localStorage.setItem(TOKEN_KEY, TOKEN_A);
    const { puts, sent, hold, letGo } = serve();
    render(<MemoryRouter><WorkspaceSync /></MemoryRouter>);
    const page = render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
    await bootedAsA(puts);
    hold('journey');
    await launchJourney();
    await waitFor(() => expect(sent).toEqual([{ what: 'journey', token: TOKEN_A }]));
    page.unmount();                                               // A goes to the sign-in page: the launch runs on
    await aSignsOutAndBSignsIn();
    await act(async () => { letGo('journey'); });
    await waitFor(() => expect(memoryOf(UID_A)?.running).toBeNull());
    await settle();
    expect(stored(HISTORY)).toEqual([]);
    expect(puts).toEqual([{ token: TOKEN_A, body: A_BODY }, { token: TOKEN_B, body: EMPTY_BODY }]);
  }, 20000);

  it('a Genesis journey for the person still signed in is kept, shown and pushed, as before', async () => {
    localStorage.setItem(TOKEN_KEY, TOKEN_A);
    const { puts, sent, hold, letGo } = serve();
    render(<MemoryRouter><WorkspaceSync /></MemoryRouter>);
    render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
    await bootedAsA(puts);
    hold('journey');
    await launchJourney();
    await waitFor(() => expect(sent).toEqual([{ what: 'journey', token: TOKEN_A }]));
    await act(async () => { letGo('journey'); });
    await waitFor(() => expect(screen.getByText(JOURNEY_SHOWN)).toBeInTheDocument());
    expect(screen.queryByText(SET_ASIDE)).toBeNull();
    await settle();
    const kept = stored(HISTORY) as Put['body']['history'];
    expect(kept.map(r => [r.kind, r.input])).toEqual([['genesis', IDEA], [RECORD.kind, RECORD.input]]);
    expect(puts).toEqual([{ token: TOKEN_A, body: A_BODY },
                          { token: TOKEN_A, body: { history: kept, prefs: captured.workspace_a.body.prefs } }]);
  }, 20000);

  it('a Genesis journey whose token is renewed while it is out is the same person\'s, and is kept and pushed', async () => {
    localStorage.setItem(TOKEN_KEY, TOKEN_A);
    const { puts, sent, hold, letGo } = serve();
    render(<MemoryRouter><WorkspaceSync /></MemoryRouter>);
    render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
    await bootedAsA(puts);
    hold('journey');
    await launchJourney();
    await waitFor(() => expect(sent).toEqual([{ what: 'journey', token: TOKEN_A }]));
    act(() => { localStorage.setItem(TOKEN_KEY, TOKEN_A_RENEWED); });
    await act(async () => { letGo('journey'); });
    await waitFor(() => expect(screen.getByText(JOURNEY_SHOWN)).toBeInTheDocument());
    await settle();
    const kept = stored(HISTORY) as Put['body']['history'];
    expect(kept.map(r => r.kind)).toEqual(['genesis', RECORD.kind]);
    expect(puts.map(p => p.token)).toEqual([TOKEN_A, TOKEN_A_RENEWED]);
    expect(puts[1].body.history).toEqual(kept);
  }, 20000);

  it('My Work keeps nothing saved for a sign-in no longer held, whichever page saves it', async () => {
    localStorage.setItem(TOKEN_KEY, TOKEN_A);
    const { puts } = serve();
    const askedAsA = signInNow();
    act(() => clearToken());
    act(() => setToken(TOKEN_B));
    const late = { kind: 'domain-tool' as const, title: 'w1690 made up: an answer for A', output: 'w1690 made up: A only' };
    expect(saveOutput(late, askedAsA)).toBeNull();
    expect(saveOutput(late, undefined as never)).toBeNull();
    expect(localStorage.getItem(HISTORY)).toBeNull();
    const own = saveOutput({ kind: 'domain-tool', title: 'w1690 made up: B\'s own', output: 'w1690 made up: B' }, signInNow());
    expect(own?.title).toBe('w1690 made up: B\'s own');
    await settle();
    expect(puts).toEqual([{ token: TOKEN_B, body: { history: [own], prefs: {} } }]);
  }, 20000);
});
