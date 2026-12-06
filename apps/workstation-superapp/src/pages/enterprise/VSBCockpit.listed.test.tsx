// W1976f (F06, part 6) - the cockpit on an entity whose record is an old one, and its repository panel once the
// repository is shipped and the products listed, rendered against the routes' own answers on a fresh store
// (VSBCockpit.listed.fixture.json, captured by w1976f_cockpit_capture.py: a made-up entity established through
// Genesis, its record written back as the store holds an old one, under the single-user label with no stamp, as
// test_w753_ writes one; its repository shipped; one made-up objective with a KPI added on the Business Plan; one
// made-up report produced verbatim; its products listed). The owner line (the org tab's, where
// the cockpit opens) labels the old record in the server's words,
// given at the read (W753); the panel draws the shipped tree, offers the archive of every file, and says the listing's
// own basis once the page's button lists the products (W586).
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './VSBCockpit.listed.fixture.json';
import { VSBCockpit } from './VSBCockpit';

type Answer = { status: number; body: any };
const answers = captured.answers as unknown as Record<string, Answer>;
const VID = captured.vsb_id;
const listed = captured.listed as unknown as Answer;
const axiosRefusal = (status: number, data: unknown) =>
  Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });

function serve() {
  const posted: string[] = [];
  vi.spyOn(axios, 'get').mockImplementation(async (url: string, config?: { params?: unknown; validateStatus?: unknown }) => {
    const key = config?.params ? `${url}?${new URLSearchParams(config.params as Record<string, string>).toString()}` : url;
    const a = answers[key] ?? { status: 404, body: { detail: `not served here: ${key}` } };
    if (a.status >= 400 && !config?.validateStatus) throw axiosRefusal(a.status, a.body);
    return { status: a.status, data: a.body };
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string) => {
    posted.push(url);
    if (url !== `/api/v1/marketplace/listings/from-entity/${VID}`) throw axiosRefusal(404, { detail: `not served here: ${url}` });
    return { status: listed.status, data: listed.body };
  });
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: false, status: 404, statusText: 'Not Found', json: async () => ({ detail: `not served here: ${url}` }) })));
  return posted;
}

const mount = (tab: string) => render(<MemoryRouter initialEntries={[`/cockpit?tab=${tab}`]}><VSBCockpit /></MemoryRouter>);

describe('VSBCockpit: an old record\'s owner, and the shipped repository with its products listed (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('an old record under the single-user label says so beside its owner, in the server\'s words given at the read', async () => {
    serve();
    mount('org');
    const stamp = answers[`/api/v1/vsb/${VID}`].body.owner_stamp;
    expect(stamp.stamped_at_creation).toBe(false);
    await waitFor(() => expect(screen.getByTestId('cockpit-owner-stamp').textContent).toBe(`(${stamp.label})`));
    expect(screen.getByTestId('cockpit-owner-stamp').getAttribute('title')).toBe(stamp.basis);
  });

  it('the shipped repository draws its tree, offers every file as a zip, and the listing says its own basis', async () => {
    const posted = serve();
    mount('transform');
    const tree = answers[`/api/v1/vsb/${VID}/repo`].body.tree as string[];
    expect(tree.length).toBeGreaterThan(0);
    await waitFor(() => expect(within(screen.getByTestId('cockpit-repo-tree')).getAllByRole('button')).toHaveLength(tree.length));
    expect(within(screen.getByTestId('cockpit-repo-tree')).getByText(tree[0])).toBeTruthy();
    expect(screen.getByTestId('cockpit-repo-zip').textContent).toBe(`Download all ${tree.length} file(s) as a zip`);
    fireEvent.click(screen.getByTestId('cockpit-list-products'));
    await waitFor(() => expect(screen.getByTestId('cockpit-listed-result').textContent).toBe(listed.body.basis));
    expect(listed.body.listed_count).toBe(1);
    expect(posted).toEqual([`/api/v1/marketplace/listings/from-entity/${VID}`]);
    expect(screen.queryByTestId('cockpit-repo-error')).toBeNull();
  });
});
