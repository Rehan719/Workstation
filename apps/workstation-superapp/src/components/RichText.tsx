// W1238 - ONE RENDERER FOR A REPLY'S TEXT, shared by the AI CEO chat (pages/CEOChat.tsx) and the footer's conversation
// panel (components/avatar/ConversationPanel.tsx). The CEO chat printed a reply as plain text, so the structured
// floor's frame reached the reader as raw markdown ("## Assessment", "- term", "_[...]_"); the panel had its own
// smaller renderer (bold, inline code and bullets only), which this replaces.
//
// It builds React elements only. No raw HTML is set anywhere, so whatever a reply carries is shown as text, and it
// makes no link: a markdown link, an address or an anchor tag in a reply is shown as typed and cannot be followed.
// Each line is read in one pass, so a long line of markers with no partner cannot stall the page, and a value that
// is not a string is shown as its text instead of failing the render.
//   a line '# ' to '###### '     a heading (the hashes and the space are not shown)
//   a line '- '                  an item of a list; consecutive items are one list
//   an empty line                a gap; a run of empty lines is one gap
//   a line of '```' (W1255)      opens a block of code (a language word after it is not shown), closed by the next
//                                line of as many backticks or more: every line between is shown as typed, indentation
//                                and blank lines too, in one <pre>, and is read by no other rule, so a '# comment' is
//                                not a heading and a YAML '- ' line is not a list item. A block never closed runs to
//                                the end of the text, shown as typed.
//   any other line               a line of its own
//   inline **bold**, `code` and _italic_. An underscore opens an italic only at the line's start or after a character
//   that is not a letter or a digit, and closes it only at the line's end or before one, so a name such as
//   AI_ALLOW_EXTERNAL keeps its underscores. A marker with no partner is shown as typed.
//
// W2701 (an adviser demo; the Owner, 5 Dec 2026) - WHAT THE FLOOR WRITES FOR ITS OWN RECORDS IS NOT DRAWN. With no
// model the floor answers, and two notes meant for the engine's records reached the reader as part of the answer:
// the floor's provenance marker on its first line (FLOOR_MARKER, agentic_core/ai/native/engine.py's _MARKER, which
// the engine also reads to strip its own carried framing) and the orchestrator's "[model · served by x]:" label in
// front of each part it produced. cleanAnswer takes both out, once, before anything is drawn; who served an answer
// stays said by each page's own provenance line and floor note, in plain words. What is kept, saved or exported is
// the text as it came. plainAnswer says an answer as one line of plain words, for a place that shows a line.
import React from 'react';
import { lensOf } from '../lib/plainWords';   // W1257 - a lens heading said in plain words
import { LensName } from './TechnicalDetails';

export type InlinePart = { kind: 'text' | 'bold' | 'code' | 'em'; text: string };

const isWordChar = (ch: string | undefined): boolean => !!ch && /[\p{L}\p{N}]/u.test(ch);

/** The line's inline parts, in order: bold, code, italic and the plain text between them. */
export function inlineParts(line: string): InlinePart[] {
  const out: InlinePart[] = [];
  let plain = '';
  const flush = () => { if (plain) { out.push({ kind: 'text', text: plain }); plain = ''; } };
  //  no closing underscore stands at or after this index. Whether an underscore closes does not depend on the one
  //  that opened, so once a scan finds no closer no later opener scans again: one pass, however many openers
  let noCloser = line.length;
  let i = 0;
  while (i < line.length) {
    if (line.startsWith('**', i)) {
      const end = line.indexOf('**', i + 2);
      if (end > i + 2) { flush(); out.push({ kind: 'bold', text: line.slice(i + 2, end) }); i = end + 2; continue; }
    } else if (line[i] === '`') {
      const end = line.indexOf('`', i + 1);
      if (end > i + 1) { flush(); out.push({ kind: 'code', text: line.slice(i + 1, end) }); i = end + 1; continue; }
    } else if (line[i] === '_' && !isWordChar(line[i - 1]) && line[i + 1] !== undefined && line[i + 1] !== ' ' && line[i + 1] !== '_') {
      let end = -1;
      for (let j = i + 2; j < noCloser; j++) {
        if (line[j] === '_' && line[j - 1] !== ' ' && !isWordChar(line[j + 1])) { end = j; break; }
      }
      if (end < 0) noCloser = Math.min(noCloser, i + 2);
      if (end > 0) { flush(); out.push({ kind: 'em', text: line.slice(i + 1, end) }); i = end + 1; continue; }
    }
    plain += line[i];
    i += 1;
  }
  flush();
  return out;
}

function inline(line: string): React.ReactNode[] {
  return inlineParts(line).map((p, k) => {
    if (p.kind === 'bold') return <strong key={k} className="font-bold text-white">{p.text}</strong>;
    if (p.kind === 'code') return <code key={k} className="px-1 py-0.5 rounded bg-black/30 text-aura font-mono text-[11px]">{p.text}</code>;
    if (p.kind === 'em') return <em key={k} className="italic">{p.text}</em>;
    return <React.Fragment key={k}>{p.text}</React.Fragment>;
  });
}

const HEADING = /^(#{1,6}) +(.*)$/;
//  W1255 - a fence: three backticks or more; one that opens may carry a language word, one that closes stands alone
const OPEN_FENCE = /^(`{3,})[^`]*$/;
const CLOSE_FENCE = /^(`{3,})$/;
const HEADING_TAG = ['h3', 'h4', 'h5', 'h6', 'h6', 'h6'] as const;

//  W2701 - the floor's marker (engine.py's _MARKER without its italic underscores; test_w2701 holds the two equal)
export const FLOOR_MARKER = '[Workstation native structured engine — owned, no external dependency]';
//  W2701 - orchestrator.py's label in front of each produced part: "[<model> · served by <server>]:", on a line of its
//  own (review 1: only a line that is the label and nothing else, so no words a person or a model wrote on it are lost)
const SERVED_LABEL = /^[ \t]*\[[^\[\]\n]{1,160} · served by [^\[\]\n]{0,160}\]:[ \t]*$/;

/** W2701 - the answer without the notes the floor writes for its own records: its marker, wherever it stands (a
 *  carried stage can hold it mid-line), and a line that is only the served-by label. Anything else is kept as it came. */
export function cleanAnswer(text: unknown): string {
  const t = String(text ?? '').split(`_${FLOOR_MARKER}_`).join('').split(FLOOR_MARKER).join('');
  return t.split('\n').map(line => line.replace(SERVED_LABEL, '')).join('\n');
}

/** W2701 - an answer as one line of plain words, for a place that shows a line (a stage's step, a preview): the notes
 *  above taken out, a heading said with a colon after it, a list's dash, a fence and the inline marks not shown. */
export function plainAnswer(text: unknown): string {
  const out: string[] = [];
  for (const raw of cleanAnswer(text).split('\n')) {
    let line = raw.trim();
    if (!line || /^`{3,}/.test(line)) continue;
    const h = HEADING.exec(line);
    if (h) line = /[.:;!?]$/.test(h[2].trim()) ? h[2].trim() : `${h[2].trim()}:`;
    else if (line.startsWith('- ')) line = line.slice(2);
    const said = inlineParts(line).map(p => p.text).join('').trim();
    if (said) out.push(said);
  }
  return out.join(' ');
}

/** The text as React elements: headings, lists, gaps and lines, each line's inline parts rendered. */
export function renderRichText(text: string): React.ReactNode[] {
  const out: React.ReactNode[] = [];
  let items: string[] = [];
  let gap = false;
  //  W1255 - a block of code being read: the length of the fence that opened it (0: no block is open) and its lines
  let fence = 0;
  let code: string[] = [];
  const endList = () => {
    if (!items.length) return;
    out.push(
      <ul key={`ul${out.length}`} className="space-y-0.5">
        {items.map((it, k) => (
          <li key={k} className="flex gap-2 pl-1"><span aria-hidden="true" className="text-aura">•</span><span>{inline(it)}</span></li>
        ))}
      </ul>);
    items = [];
  };
  //  W1255 - a block of code is shown whole, as typed, in one <pre>; React sets its lines as text, so nothing in them
  //  is read as markup
  const endCode = () => {
    if (!fence) return;
    out.push(
      <pre key={`pre${out.length}`} data-richtext="code"
        className="font-mono text-[11px] leading-relaxed whitespace-pre-wrap break-words bg-black/30 rounded-lg p-3 overflow-x-auto">
        <code>{code.join('\n')}</code>
      </pre>);
    fence = 0;
    code = [];
  };
  //  W2701 - the floor's own notes are taken out first (cleanAnswer)
  for (const raw of cleanAnswer(text).split('\n')) {
    //  W1255 - inside a block of code every line is kept as typed until a fence as long as the opening one closes it
    if (fence) {
      const close = CLOSE_FENCE.exec(raw.trim());
      if (close && close[1].length >= fence) endCode();
      else code.push(raw.replace(/\r$/, ''));
      continue;
    }
    const line = raw.trimEnd();
    const lead = line.trimStart();
    if (!lead) { endList(); gap = out.length > 0; continue; }
    if (gap) { out.push(<div key={`gap${out.length}`} aria-hidden="true" className="h-2" />); gap = false; }
    //  W1255 - a fence opens a block of code
    const open = OPEN_FENCE.exec(lead);
    if (open) { endList(); fence = open[1].length; continue; }
    if (lead.startsWith('- ')) { items.push(lead.slice(2)); continue; }
    endList();
    const h = HEADING.exec(lead);
    if (h) {
      //  W1257 - a heading that is one of the six lens names alone is said by its plain gloss; the name is a
      //  technical label, shown beside it only with "Show technical details" on
      const lens = lensOf(h[2]);
      out.push(React.createElement(HEADING_TAG[h[1].length - 1],
        { key: `h${out.length}`, className: 'font-black text-white mt-1' },
        lens ? <LensName heading={h[2]} lens={lens} /> : inline(h[2])));
      continue;
    }
    out.push(<p key={`p${out.length}`}>{inline(line)}</p>);
  }
  endList();
  endCode();   // W1255 - a block never closed runs to the end of the text
  return out;
}

/** A reply's text, rendered. */
export const RichText: React.FC<{ text: string }> = ({ text }) => <>{renderRichText(text)}</>;
