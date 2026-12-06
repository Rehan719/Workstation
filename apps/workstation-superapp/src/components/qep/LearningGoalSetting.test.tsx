// W1906 (P6.3 clause 5) - the stated goal in Settings, which everyone opens: the held list (H37) is asked only of a
// signed-in session, so sign-in off sends no request the hold can only refuse (the browser smoke's /settings), and a
// signed-in session is drawn the server's list. Made-up answers in the routes' shapes.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { LearningGoalSetting } from './LearningGoalSetting';

function serve(me: object) {
  const sent: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    sent.push(url);
    const body = url === '/api/v1/auth/me' ? me
      : url === '/api/v1/qep/learning-goals' ? { goals: [{ id: 'made-up-goal', label: 'Made-up goal', tracks: ['tajwid'] }] }
      : { detail: 'not served' };
    return { ok: true, status: 200, statusText: '', json: async () => body, text: async () => JSON.stringify(body),
      headers: new Headers({ 'content-type': 'application/json' }) } as unknown as Response;
  }));
  return sent;
}

describe('LearningGoalSetting asks the held list only of a signed-in session', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  //  W2702 (the Owner's ruling of 5 Dec 2026: delivered for review) - with sign-in off the list is asked and the server
  //  decides: open off production (drawn), held on a production machine (nothing drawn)
  it('with sign-in off it asks the list and draws the server\'s answer', async () => {
    const sent = serve({ auth_enabled: false, message: 'made-up' });
    render(<LearningGoalSetting prefs={{} as never} update={() => {}} />);
    await waitFor(() => expect(screen.getByTestId('learning-goal-setting')).toBeTruthy());
    expect(sent).toContain('/api/v1/qep/learning-goals');
    expect(screen.getByText('Made-up goal (tajwid)')).toBeTruthy();
  });

  it('an anonymous session sends no request for the held list and draws nothing', async () => {
    const sent = serve({ anonymous: true });
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      sent.push(url);
      return { ok: false, status: 401, statusText: '', json: async () => ({ detail: 'Not authenticated' }),
        text: async () => '{}', headers: new Headers({ 'content-type': 'application/json' }) } as unknown as Response;
    }));
    const { container } = render(<LearningGoalSetting prefs={{} as never} update={() => {}} />);
    await waitFor(() => expect(sent).toContain('/api/v1/auth/me'));
    await new Promise(r => setTimeout(r, 20));
    expect(sent).not.toContain('/api/v1/qep/learning-goals');
    expect(container.textContent).toBe('');
  });

  it('a signed-in session is drawn the server\'s list', async () => {
    const sent = serve({ user: { username: 'made-up-user', role: 'user' } });
    render(<LearningGoalSetting prefs={{} as never} update={() => {}} />);
    await waitFor(() => expect(screen.getByTestId('learning-goal-setting')).toBeTruthy());
    expect(sent).toContain('/api/v1/qep/learning-goals');
    expect(screen.getByText('Made-up goal (tajwid)')).toBeTruthy();
  });
});
