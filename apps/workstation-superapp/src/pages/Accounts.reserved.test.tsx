// W1706 — the accounts page says an account under a name no account may hold, rendered against the route's own answer.
//
// With sign-in off, a support ticket's asker, a rating's giver and a confirmation's are recorded as "anonymous", and
// the ownership check compares a record's owner with the username: an account under that name would be shown those
// records as its own. The name is refused at every path that makes an account now (agentic_core/auth/core.py), and an
// account that already holds it is kept, not deleted, and said: the administrator's listing marks it (name_reserved).
// This mounts the real page against what GET /api/v1/auth/users answered the administrator on a store holding such an
// account, planted as one made before the name was refused would be (Withheld.fixture.json, captured by
// w1706_capture.py: made-up accounts, no token or hash kept). The sentence is said beside that account, in the route's
// words, its access can still be revoked, and no other account carries it.
// Capture (W1769): Withheld.fixture.json - captured again by g168_capture.py; how it was first captured: Capture
// Withheld.fixture.json from the app's own routes, on a fresh isolated store with sign-in ON and self-serve signup
// on, in this process only (usage: w1706_capture.py TREE OUT). Nothing is written into the tree but OUT. Its script
// (w1706_capture.py) is not kept in the tree: it gives a switch a value in its own process (sign-in or sign-up turned
// on or off), which no tracked file may do; the tree's tests set one only through monkeypatch.
import { render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Withheld.fixture.json';
import { Accounts } from './Accounts';

const USERS = '/api/v1/auth/users';

describe('Accounts, rendered against the listing the administrator is given', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('says an account under a name no account may hold beside it, in the route\'s words, and keeps it with its revoke', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const ok = url === USERS;
      return { ok, status: ok ? 200 : 404, statusText: '',
               json: async () => (ok ? captured.users.body : { detail: `not served here: ${url}` }) } as unknown as Response;
    }));
    render(<Accounts />);
    const users = captured.users.body.users as { username: string; name_reserved?: string }[];
    const held = users.filter(u => u.name_reserved);
    expect(held.map(u => u.username)).toEqual(['anonymous']);
    await waitFor(() => expect(screen.getByTestId('account-name-reserved').textContent).toBe(held[0].name_reserved));
    expect(screen.getAllByTestId('account-name-reserved')).toHaveLength(1);
    const card = screen.getByTestId(`account-${held[0].username}`);
    expect(within(card).getByTestId('account-name-reserved')).toBeTruthy();
    expect(within(card).getByRole('button', { name: 'Revoke access' })).toBeTruthy();
    expect(held[0].name_reserved).toContain('is kept, not deleted');
  });

  it('says on both of two accounts whose names are one file on a Windows disk, and on no other', async () => {
    const said = "Another account's name differs from this one only in capitals, blanks or accents.";
    const [one] = captured.users.body.users.filter(u => u.username !== 'anonymous' && u.role !== 'admin');
    const users = [...captured.users.body.users.filter(u => u !== one),
                   ...[one.username, one.username.toUpperCase()].map(username => ({ ...one, username, name_shared: said }))];
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: '',
                                                json: async () => ({ ...captured.users.body, users }) }) as unknown as Response));
    render(<Accounts />);
    await waitFor(() => expect(screen.getAllByTestId('account-name-shared')).toHaveLength(2));
    for (const name of [one.username, one.username.toUpperCase()]) {
      expect(within(screen.getByTestId(`account-${name}`)).getByTestId('account-name-shared').textContent).toBe(said);
    }
  });
});
