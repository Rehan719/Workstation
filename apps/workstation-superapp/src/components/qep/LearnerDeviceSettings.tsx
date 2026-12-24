import React, { useEffect, useState } from 'react';
import type { UserPrefs } from '../../lib/userPrefs';
import { readDeviceHold, type DeviceHold } from '../../lib/deviceHold';
import { askReminderPermission, notificationsOffered, reminderOf } from '../../lib/reminders';

//  W1776 (merged round M29; P5.17) - HIGH CONTRAST AND A PRACTICE REMINDER, in Settings, for the accounts
//  hold H27 opens for (the server's answer; held from the public). Each choice goes into the page's preferences and is
//  saved by Settings' own Save preferences (W1700's check first). The reminder is off by default; notifications are
//  asked for only at the click on "Allow notifications", never when the page opens; the sentence that no server sends
//  a reminder is the server's.
const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

export const LearnerDeviceSettings: React.FC<{ prefs: UserPrefs; update: (patch: Partial<UserPrefs>) => void }> = ({ prefs, update }) => {
  const [hold, setHold] = useState<DeviceHold | null>(null);
  const [permission, setPermission] = useState<string>(() => (notificationsOffered() ? Notification.permission : 'unsupported'));
  useEffect(() => { void readDeviceHold().then(setHold); }, []);
  if (!hold?.open) return null;
  const reminder = reminderOf(prefs.reminder);
  const setReminder = (patch: Partial<typeof reminder>) => update({ reminder: { ...reminder, ...patch } });
  const allow = async () => setPermission(await askReminderPermission());

  return (
    <div data-testid="learner-device-settings" className="pt-2 border-t border-slate-800/60 space-y-3">
      <p data-testid="learner-device-band" className="text-xs font-semibold text-warn">{hold.said}</p>
      <label className="flex items-center gap-2 text-xs text-ink-secondary">
        <input type="checkbox" data-testid="pref-high-contrast" checked={prefs.highContrast === true}
          onChange={e => update({ highContrast: e.target.checked })} />
        High contrast (the whole app, text at 7:1 or more)
      </label>
      <div>
        <label className="flex items-center gap-2 text-xs text-ink-secondary">
          <input type="checkbox" data-testid="pref-reminder-on" checked={reminder.on}
            onChange={e => setReminder({ on: e.target.checked })} />
          A practice reminder from this browser
        </label>
        {reminder.on && (
          <div className="flex flex-wrap items-center gap-2 mt-2">
            <label htmlFor="pref-reminder-time" className="text-xs font-semibold text-ink-muted">Time</label>
            <input id="pref-reminder-time" type="time" data-testid="pref-reminder-time" value={reminder.time}
              onChange={e => setReminder({ time: e.target.value })}
              className="text-xs bg-surface border border-subtle rounded-lg text-ink-secondary px-2 py-1" />
            {DAYS.map((d, i) => (
              <label key={d} className="flex items-center gap-1 text-xs text-ink-secondary">
                <input type="checkbox" aria-label={`Remind on ${d}`} checked={reminder.days.includes(i)}
                  onChange={e => setReminder({ days: e.target.checked ? [...reminder.days, i] : reminder.days.filter(x => x !== i) })} />
                {d}
              </label>
            ))}
            {permission !== 'granted' && permission !== 'unsupported' && (
              <button type="button" data-testid="pref-reminder-allow" onClick={() => void allow()}
                className="text-xs font-black uppercase px-2 py-0.5 rounded border border-accent/40 text-accent">Allow notifications</button>
            )}
            <span data-testid="pref-reminder-permission" className="text-xs text-ink-muted">notifications: {permission}</span>
          </div>
        )}
        <p data-testid="pref-reminder-said" className="text-xs text-ink-muted mt-1">{hold.reminder_said}</p>
      </div>
    </div>
  );
};

export default LearnerDeviceSettings;
