// G62 (FU-2186, P2.41) - THE SYNTHESIS STUDIO'S WEBSITE PREVIEW RUNS NO SCRIPT A MODEL WROTE AND DRAWS NO GENERATED
// STYLE CONTENT. A model writes the website whole; W738's Arabic rule reads its text (literal Arabic, JSON escapes and
// HTML numeric references) but not a letter a script builds from its number, nor a style sheet's generated content
// (::before { content: "\0627" }). The server keeps the stored page inert (agentic_core/synthesis/inert_page.py); this
// is the same transform where the page is drawn, so a page from an older history row or a stream is drawn inert too.
// The preview's frame is also sandboxed with no permission at all (no allow-scripts), and the page carries a policy
// that runs no script, so a route this transform missed still runs nothing.

import { holdsArabicScript } from './arabicVoice';

const RUNNING = ['script', 'iframe', 'object', 'embed', 'frame', 'frameset', 'applet', 'noscript', 'template'];
const PAIRED = new RegExp(`<\\s*(${RUNNING.join('|')})\\b[^>]*>[\\s\\S]*?<\\s*/\\s*\\1\\s*>`, 'gi');
const SINGLE = new RegExp(`<\\s*/?\\s*(?:${RUNNING.join('|')}|base)\\b[^>]*>`, 'gi');
const REFRESH = /<\s*meta\b[^>]*http-equiv\s*=\s*['"]?\s*refresh[^>]*>/gi;
const ON_ATTR = /\s+on[a-z]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi;
const BAD_URL =
  /(\s(?:href|src|action|formaction|xlink:href|data|poster|background)\s*=\s*)("|')?\s*(?:javascript|vbscript|data\s*:\s*text\/html)\s*:?[^"'\s>]*("|')?/gi;
const COUNTER_STYLE = /@counter-style\b[^{]*\{[^}]*\}/gi;
const GEN_DECL = /(?:^|(?<=[;{\s"']))(?:content|quotes)\s*:[^;}"']*(?:(?:"[^"]*"|'[^']*')[^;}"']*)*;?/gi;
const MARKER_DECL = /(?:^|(?<=[;{\s"']))list-style(?:-type)?\s*:[^;}]*(?:"|'|symbols\s*\()[^;}]*;?/gi;
const STYLE_EL = /(<\s*style\b[^>]*>)([\s\S]*?)(<\s*\/\s*style\s*>)/gi;
const STYLE_ATTR = /(\sstyle\s*=\s*)("([^"]*)"|'([^']*)')/gi;
const CSS_ESCAPE = /\\([0-9a-fA-F]{1,6})\s?/g;

// the frontend's one Arabic pattern (lib/arabicVoice.ts, W1826: the backend's VOICE_ARABIC_RANGES, which hold every
// range of W738's ARABIC_SCRIPT_RE and the two Siyaq numeral blocks); no second pattern is defined here
export const WITHHELD_MARK =
  "[Arabic text withheld: on this route it could only be AI-composed, and Arabic and Qur'anic text come only from a sourced edition]";

const isArabic = (cp: number) => cp <= 0x10ffff && holdsArabicScript(String.fromCodePoint(cp));

function css(text: string): string {
  return text
    .replace(COUNTER_STYLE, '')
    .replace(GEN_DECL, '')
    .replace(MARKER_DECL, '')
    .replace(CSS_ESCAPE, (m, hex: string) => (isArabic(parseInt(hex, 16)) ? WITHHELD_MARK : m));
}

/** The page without its scripts, embedded documents, event attributes, code addresses and generated style content
 *  (agentic_core/synthesis/inert_page.py's inert, the same rules). Idempotent. */
export function inert(html: string): string {
  let s = String(html ?? '');
  for (let i = 0; i < 4; i++) {
    const t = s
      .replace(PAIRED, '')
      .replace(SINGLE, '')
      .replace(REFRESH, '')
      .replace(ON_ATTR, '')
      .replace(BAD_URL, (_m, pre: string) => `${pre}"#"`);
    if (t === s) break;
    s = t;
  }
  s = s.replace(STYLE_EL, (_m, a: string, body: string, c: string) => a + css(body) + c);
  return s.replace(STYLE_ATTR, (_m, pre: string, _q: string, dq?: string, sq?: string) =>
    dq !== undefined ? `${pre}"${css(dq)}"` : `${pre}'${css(sq ?? '')}'`);
}

/** The policy the drawn page carries: no script, no frame, no address but its own inline styles and data images. */
export const PREVIEW_POLICY = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:";

/** The inert page with the policy as the first thing in its head, ready for the preview frame or a tab. */
export function previewDocument(html: string): string {
  const meta = `<meta http-equiv="Content-Security-Policy" content="${PREVIEW_POLICY}">`;
  const page = inert(html);
  const head = /<\s*head\b[^>]*>/i.exec(page);
  if (head) return page.slice(0, head.index + head[0].length) + meta + page.slice(head.index + head[0].length);
  return `<!DOCTYPE html><html><head>${meta}</head><body>${page}</body></html>`;
}
