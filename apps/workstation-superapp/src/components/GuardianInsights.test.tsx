// G47 (W1920, FU-2838, W1903) - the guardian's view, the child's code sign-in and settings from what is stated,
// rendered against answers in the server's shape (agentic_core/auth/child_accounts.py, api/stated_settings.py). Every
// name is made up; nothing here is a real child or a real person.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { GuardianDigest, GuardianInsights } from './GuardianPanel';
import { ChildCodeSignIn } from './ChildCodeSignIn';
import { StatedSettings, prefsFrom } from './StatedSettings';

const VIEW = {
  child: 'g47-child', display_name: 'Made-up Child One', theme: 'light', band: 'H17',
  days: [{ day: '2026-12-14', sittings: 0, minutes: 0, portions: [] },
    { day: '2026-12-15', sittings: 2, minutes: 21, portions: [{ surah: 112, from_ayah: 1, to_ayah: 4 }] }],
  limits: { sitting_minutes: 30, daily_minutes: null, changed_at: null },
  choices: { sitting_minutes: [10, 15, 20, 30, 45, 60], daily_minutes: [null, 30, 45, 60, 90, 120], themes: ['light', 'dark'] },
  digest: ['In the 7 days to 2026-12-15, Made-up Child One signed in on 1 day(s), for 21 minute(s) in all.'],
  not_a_score: 'These are facts of what happened, not a score, a grade or a judgement of your child, and they are compared with nobody.',
  sent: 'Shown here only, in the app: nothing is emailed, pushed or sent anywhere.',
};

type Call = { url: string; method: string; body: any };
function network(answers: (url: string, method: string) => [number, any]): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal('fetch', vi.fn(async (u: any, init: any = {}) => {
    const url = String(u);
    const method = init.method || 'GET';
    calls.push({ url, method, body: init.body ? JSON.parse(init.body) : undefined });
    const [status, body] = answers(url, method);
    return new Response(JSON.stringify(body), { status });
  }));
  return calls;
}

afterEach(() => { vi.unstubAllGlobals(); try { localStorage.clear(); } catch { /* none */ } });

describe('G47 the guardian\'s view', () => {
  it('draws the child\'s facts by day, says they are not a score, and sends the guardian\'s choices', async () => {
    const calls = network((url, method) => {
      if (url.endsWith('/view')) return [200, VIEW];
      if (url.endsWith('/limits') && method === 'POST') return [200, { ...VIEW, limits: { ...VIEW.limits, sitting_minutes: 10 } }];
      if (url.endsWith('/code')) return [200, { code: 'ABCDEFGH23', minutes: 10, said: 'A one-time code for Made-up Child One.' }];
      return [404, { detail: 'not here' }];
    });
    render(<GuardianInsights child="g47-child" />);
    await waitFor(() => expect(screen.getByTestId('guardian-days').textContent).toContain('surah 112, 1-4'));
    expect(screen.getByTestId('guardian-not-a-score').textContent).toContain('not a score');
    expect(screen.getByTestId('guardian-insights').textContent).not.toMatch(/rank|streak|%|well done|better than/i);
    fireEvent.change(screen.getByTestId('guardian-sitting'), { target: { value: '10' } });
    await waitFor(() => expect(calls.some(c => c.url.endsWith('/limits'))).toBe(true));
    expect(calls.find(c => c.url.endsWith('/limits'))?.body).toEqual({ sitting_minutes: 10, daily_minutes: null });
    fireEvent.click(screen.getByTestId('guardian-code'));
    await waitFor(() => expect(screen.getByTestId('guardian-code-shown').textContent).toBe('ABCDEFGH23'));
  });

  it('hands the device to the child: the child\'s sign-in replaces the guardian\'s in this browser', async () => {
    localStorage.setItem('workstation_token', 'the-guardian');
    network((url) => {
      if (url.endsWith('/view')) return [200, VIEW];
      if (url.endsWith('/hand-over')) return [200, { access_token: 'the-child', refresh_token: 'the-child-r', said: 'handed over' }];
      return [404, { detail: 'not here' }];
    });
    render(<GuardianInsights child="g47-child" />);
    await waitFor(() => expect(screen.getByTestId('guardian-hand-over')).toBeTruthy());
    fireEvent.click(screen.getByTestId('guardian-hand-over'));
    await waitFor(() => expect(localStorage.getItem('workstation_token')).toBe('the-child'));
  });

  it('says the server\'s sentence when the view is refused, and draws the digest as facts', async () => {
    network((url) => {
      if (url.endsWith('/view')) return [403, { detail: 'The guardian\'s view is held from the public (H17).' }];
      if (url.endsWith('/digest')) return [200, { children: [{ child: 'g47-child', display_name: 'Made-up Child One', lines: VIEW.digest }], not_a_score: VIEW.not_a_score, sent: VIEW.sent }];
      return [404, { detail: 'not here' }];
    });
    render(<><GuardianInsights child="g47-child" /><GuardianDigest /></>);
    await waitFor(() => expect(screen.getByTestId('guardian-insights-said').textContent).toContain('held from the public'));
    await waitFor(() => expect(screen.getByTestId('guardian-digest-line').textContent).toContain('21 minute(s)'));
  });
});

describe('G47 a child signs in with its guardian\'s code', () => {
  it('shows the server\'s sentence for a code that does not work, and signs in with one that does', async () => {
    let ok = false;
    network(() => (ok ? [200, { access_token: 'the-child', refresh_token: 'r', token_type: 'bearer', expires_in: 3600 }]
      : [403, { detail: 'That code does not work. Ask your grown-up for a new one.' }]));
    const signedIn = vi.fn();
    render(<ChildCodeSignIn onSignedIn={signedIn} />);
    fireEvent.change(screen.getByTestId('child-code'), { target: { value: 'AAAAAAAAAA' } });
    fireEvent.click(screen.getByTestId('child-code-go'));
    await waitFor(() => expect(screen.getByTestId('child-code-said').textContent).toContain('does not work'));
    ok = true;
    fireEvent.change(screen.getByTestId('child-code'), { target: { value: 'ABCDEFGH23' } });
    fireEvent.click(screen.getByTestId('child-code-go'));
    await waitFor(() => expect(signedIn).toHaveBeenCalledWith(expect.objectContaining({ access_token: 'the-child' })));
  });
});

describe('G47 settings from what you state', () => {
  it('draws nothing while held, and applies the worked-out settings on the person\'s own click', async () => {
    network(() => [403, { detail: 'held' }]);
    const { container, unmount } = render(<StatedSettings prefs={{}} update={() => undefined} />);
    await new Promise(r => setTimeout(r, 0));
    expect(container.textContent).toBe('');
    unmount();
    const worked = { theme: { value: 'high contrast', from: 'your age band (60 and over)' }, density: { value: 'large', from: 'x' },
      pacing: { value: 'unhurried', from: 'x' }, layout: { value: 'simple', from: 'x' }, navigation: { value: 'guided', from: 'x' } };
    network((url) => (url.endsWith('/options')
      ? [200, { options: { age_band: ['60 and over'], role: ['learner'], skill: ['new to this'], preference: ['step by step'] }, said: 'Worked out only from the four things you stated here.' }]
      : [200, { settings: worked, said: 'x', kept: false }]));
    const update = vi.fn();
    render(<StatedSettings prefs={{ stated: { age_band: '60 and over', role: 'learner', skill: 'new to this', preference: 'step by step' } }} update={update} />);
    await waitFor(() => expect(screen.getByTestId('stated-said').textContent).toContain('four things you stated'));
    fireEvent.click(screen.getByTestId('stated-work'));
    await waitFor(() => expect(screen.getByTestId('stated-worked').textContent).toContain('from your age band'));
    expect(update).not.toHaveBeenCalled();
    fireEvent.click(screen.getByTestId('stated-use'));
    expect(update).toHaveBeenCalledWith(prefsFrom(worked));
    expect(prefsFrom(worked)).toEqual({ appearance: 'light', highContrast: true, fontScale: 'large', guidedMode: true, pacing: 'unhurried', layout: 'simple' });   // G143: the shell reads the layout
  });
});
