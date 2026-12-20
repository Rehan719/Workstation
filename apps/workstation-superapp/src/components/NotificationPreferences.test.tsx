// G58 (FU-2711) - the notice settings, rendered against the preferences route's answer written in its shape
// (agentic_core/notifications.py preferences_of): the customer's emergency-access notice is drawn on and fixed (its box
// checked and disabled, said to be always on); every other kind is drawn as the person switched it.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { NotificationPreferencesForm } from './NotificationPreferences';

const PREFS = {
  kinds: {
    customer_access_alert: { on: true, fixed: true, label: 'Emergency access to your business', asks_ack: false,
      default: 'on, fixed', template: 'Emergency read access to {entity} was opened by an administrator until {until} (grant {grant})' },
    mention: { on: false, fixed: false, label: 'Mentioned', asks_ack: false, default: 'off', template: 'Mentioned in {entity}, channel {channel}' },
  },
  quiet: null, digest: { on: false, time: null, kinds: [] },
};

describe('NotificationPreferencesForm (G58, FU-2711)', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('draws the emergency-access notice on and fixed, and the other kinds as switched', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: '', json: async () => PREFS })));
    render(<NotificationPreferencesForm />);
    await waitFor(() => expect(screen.getByTestId('notice-kind-customer_access_alert')).toBeTruthy());
    const fixed = screen.getByTestId('notice-kind-customer_access_alert') as HTMLInputElement;
    expect(fixed.checked).toBe(true);
    expect(fixed.disabled).toBe(true);
    expect(screen.getByTestId('notice-fixed-customer_access_alert').textContent).toContain('cannot be turned off');
    const other = screen.getByTestId('notice-kind-mention') as HTMLInputElement;
    expect(other.checked).toBe(false);
    expect(other.disabled).toBe(false);
    expect(screen.queryByTestId('notice-fixed-mention')).toBeNull();
  });
});
