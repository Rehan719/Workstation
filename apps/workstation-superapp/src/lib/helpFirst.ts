// G190 (FU-3610) - HELP FIRST, read from every answer in one place. The server reads the words of every request for
// distress or danger before its route runs (agentic_core/help_first.py) and puts `help_first` first in the answer: a member
// of a JSON object, a stream's first line. lib/auth.ts (every axios and fetch call) and lib/agui.ts (every stream) hand it
// here, and components/HelpFirst.tsx, mounted once around the whole app, draws it. No page reads it for itself, so no page
// can leave it out. It is held in memory only: nothing is stored, sent or logged.
import type { UrgentRoute } from '../components/UrgentRoutes';

export const HELP_KEY = 'help_first';
type Ni = { nation: string; page?: string | null; first?: { text: string } };
export type HelpRoute = UrgentRoute & { steps_for?: string; northern_ireland?: Ni };
export interface Help {
  level: 'first' | 'beside' | 'unread';
  child: boolean;
  heading: string;
  first: string[];
  routes: HelpRoute[];
  route: { route: string; reviewed_by?: string; checked_on?: string } | null;
  statement: string | null;
  said: string[];
  nobody_told: string | null;
  awaiting: string | null;
}
/** the help, and whether focus is moved to it: not for a search made while the person is still typing */
export type Shown = { help: Help; typing: boolean };

let shown: Shown | null = null;
const heard = new Set<() => void>();
export const helpNow = () => shown;
export const onHelp = (f: () => void) => { heard.add(f); return () => { heard.delete(f); }; };
const set = (s: Shown | null) => { shown = s; heard.forEach(f => f()); };
export const closeHelp = () => set(null);

/** Shows the help an answer carries. Plain help is never replaced by the lesser kind, nor drawn again over itself. */
export function noteHelp(body: unknown, typing = false): void {
  const help = body && typeof body === 'object' ? (body as Record<string, unknown>)[HELP_KEY] as Help | undefined : undefined;
  if (!help || !Array.isArray(help.first) || !help.first.length) return;
  const weight = (s: Shown) => (s.help.level === 'first' ? 2 : 0) + (s.typing ? 0 : 1);
  const next = { help, typing };
  if (shown && weight(shown) >= weight(next) && shown.help.first[0] === help.first[0]) return;
  if (shown && shown.help.level === 'first' && help.level !== 'first') return;
  set(next);
}

/** The help of an answer that is a bare list: it has no member to carry it, so its header does. */
export function noteHeader(value: unknown, typing = false): void {
  if (typeof value !== 'string' || !value.startsWith('{')) return;
  try { noteHelp({ [HELP_KEY]: JSON.parse(value) }, typing); } catch { noHelpRead(); }
}

/** Whether a call can carry a person's words: one with a body, or with something in its address's query. */
export const carriesWords = (method: string, url: string) => method.toUpperCase() !== 'GET' || url.includes('?');

/** The page's own read is handed the answer without the help, as an axios answer is: a page that saves, downloads or sends
 *  back what it was answered would otherwise keep a note that the person was in distress. */
function withoutHelp(res: Response): void {
  const json = res.json.bind(res), text = res.text.bind(res);
  const bare = (d: unknown) => {
    if (d && typeof d === 'object' && HELP_KEY in d) delete (d as Record<string, unknown>)[HELP_KEY];
    return d;
  };
  res.json = async () => bare(await json());
  res.text = async () => {
    const t = await text();
    return t.startsWith(`{"${HELP_KEY}"`) ? JSON.stringify(bare(JSON.parse(t))) : t;
  };
}

/** A fetch answer: its copy is read beside the page's own read, which is handed the rest. */
export function noteResponse(res: Response, method: string, url: string): Response {
  try {
    if (!url.startsWith('/api') || !carriesWords(method, url) || typeof res?.clone !== 'function'
      || !(res.headers?.get?.('content-type') ?? '').startsWith('application/json')) return res;
    noteHeader(res.headers.get('x-help-first'), method.toUpperCase() === 'GET');
    withoutHelp(res);
    res.clone().text().then(t => { if (t.startsWith(`{"${HELP_KEY}"`)) noteHelp(JSON.parse(t), method.toUpperCase() === 'GET'); })
      .catch(noHelpRead);
  } catch { noHelpRead(); }
  return res;
}
//  W959's rule, the silence named: an answer cut off before it was whole carried no help that can be drawn; the page's own
//  read of the same answer says that it failed
const noHelpRead = (): void => undefined;

/** A stream's comment line: `: help_first {...}` before its first event. */
export function noteComment(line: string): void {
  const m = /^:\s?help_first (\{.*)$/.exec(line);
  if (!m) return;
  try { noteHelp({ [HELP_KEY]: JSON.parse(m[1]) }); } catch { noHelpRead(); }
}
