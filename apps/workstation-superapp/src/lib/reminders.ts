//  W1776 (merged round M29; P5.17) - A PRACTICE REMINDER, THE BROWSER'S OWN. The learner chooses a time of
//  day and the days (Settings, userPrefs' reminder; off by default; hold H27). This browser shows the reminder with
//  its Notification API, at that time, only while a tab of the platform is open, and only after the learner allowed
//  notifications at their own click. No server sends it, and nothing is sent to anyone: no request is made here.
export interface ReminderPref { on: boolean; time: string; days: number[] }   // time "HH:MM"; days 0 (Sunday) - 6

export const REMINDER_OFF: ReminderPref = { on: false, time: '18:00', days: [] };
export const REMINDER_TITLE = 'Time for your Quran practice';
export const REMINDER_BODY = 'A reminder from this browser, at the time you chose. Nothing was sent to anyone.';
const EVERY_MS = 20_000;

export function reminderOf(p: unknown): ReminderPref {
  const r = (p && typeof p === 'object' ? p : {}) as Partial<ReminderPref>;
  const time = typeof r.time === 'string' && /^([01]\d|2[0-3]):[0-5]\d$/.test(r.time) ? r.time : REMINDER_OFF.time;
  const days = Array.isArray(r.days) ? r.days.filter(d => Number.isInteger(d) && d >= 0 && d <= 6) : [];
  return { on: r.on === true, time, days: [...new Set(days)].sort() };
}

export function notificationsOffered(): boolean {
  return typeof window !== 'undefined' && 'Notification' in window;
}

/** At the learner's click only: ask the browser for permission to show notifications. */
export async function askReminderPermission(): Promise<NotificationPermission | 'unsupported'> {
  if (!notificationsOffered()) return 'unsupported';
  return Notification.requestPermission();
}

/** While this tab is open: show the reminder once on each chosen day at the chosen time. Returns the stop. */
export function startReminders(pref: ReminderPref, now: () => Date = () => new Date()): () => void {
  if (!pref.on || pref.days.length === 0 || !notificationsOffered() || Notification.permission !== 'granted') return () => undefined;
  let shownOn = '';
  const tick = () => {
    const d = now();
    const hhmm = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
    const day = d.toDateString();
    if (shownOn === day || !pref.days.includes(d.getDay()) || hhmm !== pref.time) return;
    shownOn = day;
    new Notification(REMINDER_TITLE, { body: REMINDER_BODY, tag: 'qep-practice-reminder' });
  };
  tick();
  const timer = window.setInterval(tick, EVERY_MS);
  return () => window.clearInterval(timer);
}
