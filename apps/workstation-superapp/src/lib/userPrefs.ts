import { silenceIsRight } from '../components/ReadFailures';   // W961 (FU-1181)
import { accountOf } from './sameSignIn';   // G58 (FU-2190) - whose the browser's preferences are
import { getToken } from './auth';
// E5 — personalisation (§9 "personalised to each user's instructions, history, preferences"). Stored
// locally in this browser (honest: no server profile). Used to greet the user and pre-seed defaults.

export interface UserPrefs {
  displayName?: string;
  defaultRealm?: string;   // §17.1 realm (enterprise · learning · developing · scholarship)
  defaultDomain?: string;  // §17.1 domain (religion · science · education · law · employment · care)
  language?: string;       // E7 — BCP-47 code; the INTERFACE language (translated in-house, see i18n DICTS)
  //  P3.6 clause (3) + OWNER RULING 2026-10-05 — DICTATION IS ITS OWN CONTROL, deliberately wider than
  //  the interface. One field used to serve both, so trimming the interface list to the languages with
  //  dictionaries would have removed voice dictation in the other seven. Falls back to `language`, then
  //  to en-US, so a user who never touches it keeps the behaviour they had.
  dictationLanguage?: string;
  pinned?: string[];       // §9 — user-customisable interface: nav item ids the user pinned for quick access
  // §9 (W357) — REAL adaptive-UI preferences (were fabricated constants): fontScale genuinely
  // enlarges the interface; guidedMode/tone are the user's own stored choice, honestly reflected.
  fontScale?: 'standard' | 'large';
  guidedMode?: boolean;    // show the guided affordances (default on)
  tone?: 'encouraging' | 'neutral';
  //  W1776 (merged round M29) - the learner's own: high contrast across the app (lib/highContrast.ts), and
  //  a practice reminder this browser shows while a tab is open (lib/reminders.ts; off unless turned on)
  highContrast?: boolean;
  reminder?: { on: boolean; time: string; days: number[] };
  //  W1906 (P6.3 clause 5) - the goal the learner states for the Quran platform's next-lesson suggestion: one id of
  //  the server's fixed list (GET /api/v1/qep/learning-goals), never inferred
  learningGoal?: string;
  //  W2401 (P11.4) - the person's stated appearance (theme/ThemeContext.tsx); rides the workspace like the rest
  appearance?: 'light' | 'dark' | 'system';
  //  G47 (W1903, P6.2 clause 4) - THE SETTINGS PROFILE, STATED FIELDS ONLY: the adult age band, role, skill and
  //  learning preference the person chose from the server's fixed lists (GET /api/v1/settings/stated/options), never
  //  inferred (X6); and the settings worked out from them that no other preference holds (components/StatedSettings.tsx):
  //  pacing (the lesson player reads it) and, G143, layout (lib/layoutMemory.ts startLayout and the shell read it)
  stated?: { age_band: string; role: string; skill: string; preference: string };
  pacing?: 'unhurried' | 'standard';
  layout?: 'simple' | 'standard';
  keepRecents?: boolean;   // G185 (FU-9601) - keep the pages opened last (lib/recents.ts); off until the person chooses it
}

// E7 — supported languages (§9 "accessible to all — all languages"). BCP-47 codes are used by the
// browser Web Speech API so a user can DICTATE in their own language today.
//
// P3.6 clause (3) + OWNER RULING 2026-10-05: THIS IS THE DICTATION LIST, DELIBERATELY WIDER THAN THE
// INTERFACE LIST. The item asks for the twelve to be trimmed to what has a dictionary, and trimming this
// list would also have narrowed voice dictation, because `prefs.language` drives the Web Speech API and
// the RTL direction. The Owner's approved shape was to trim the INTERFACE list and keep a wider set for
// DICTATION as a separate control — so nothing here is deleted, and the interface picker instead calls
// `interfaceLanguages()` from lib/i18n, which derives its options from the dictionaries that exist.
// Dictation in a language the interface cannot be translated into is a real capability, not a gap.
export const LANGUAGES: { code: string; label: string }[] = [
  { code: 'en-US', label: 'English' },
  { code: 'ar-SA', label: 'Arabic (العربية)' },
  { code: 'ur-PK', label: 'Urdu (اردو)' },
  { code: 'fr-FR', label: 'French (Français)' },
  { code: 'es-ES', label: 'Spanish (Español)' },
  { code: 'de-DE', label: 'German (Deutsch)' },
  { code: 'hi-IN', label: 'Hindi (हिन्दी)' },
  { code: 'bn-BD', label: 'Bengali (বাংলা)' },
  { code: 'zh-CN', label: 'Mandarin (中文)' },
  { code: 'id-ID', label: 'Indonesian' },
  { code: 'tr-TR', label: 'Turkish (Türkçe)' },
  { code: 'ms-MY', label: 'Malay' },
];

const KEY = 'ws_user_prefs_v1';
export const USER_PREFS_KEY = KEY;   // W2401 - another tab's change arrives as a storage event for this key

export function getPrefs(): UserPrefs {
  try { const p = JSON.parse(localStorage.getItem(KEY) || '{}'); return p && typeof p === 'object' ? p : {}; }
  catch { return {}; }
}

//  G58 (FU-2190) - WHOSE THE BROWSER'S PREFERENCES ARE. Each write records the account signed in when it was made
//  ('nobody' while signed out), read from the token this browser holds, so that at a change of who is signed in the
//  newcomer's stored preferences are adopted over what the browser held for SOMEONE ELSE (lib/outputHistory.ts
//  syncWorkspaceFromServer); a value held while signed out, for nobody, may still be kept, and the person's own wins.
export const USER_PREFS_FOR_KEY = 'ws_user_prefs_for_v1';
export const PREFS_FOR_NOBODY = 'nobody';
export function prefsAccountNow(): string {
  let t: string | null;
  try { t = getToken(); } catch { return 'unknown'; }
  return t ? (accountOf(t) ?? 'unknown') : PREFS_FOR_NOBODY;
}
export function prefsHeldFor(): string | null {
  try { return localStorage.getItem(USER_PREFS_FOR_KEY); } catch { return null; }
}

export function setPrefs(next: UserPrefs, forAccount?: string) {
  try {
    localStorage.setItem(USER_PREFS_FOR_KEY, forAccount ?? prefsAccountNow());
    localStorage.setItem(KEY, JSON.stringify(next));
    window.dispatchEvent(new CustomEvent('ws:user-prefs'));
  } catch { silenceIsRight('saved preferences are browser storage is a per-browser convenience that nothing else depends on')(); }
}

export function clearPrefs() {
  try { localStorage.removeItem(KEY); window.dispatchEvent(new CustomEvent('ws:user-prefs')); } catch { silenceIsRight('saved preferences are browser storage is a per-browser convenience that nothing else depends on')(); }
}

// §9 — user-customisable interface: pin/unpin nav items for a personal quick-access section.
export function getPinned(): string[] {
  const p = getPrefs().pinned;
  return Array.isArray(p) ? p : [];
}

export function togglePinned(id: string) {
  const prefs = getPrefs();
  const pinned = Array.isArray(prefs.pinned) ? prefs.pinned : [];
  const next = pinned.includes(id) ? pinned.filter(x => x !== id) : [...pinned, id];
  setPrefs({ ...prefs, pinned: next });
}
