import React from 'react';

//  W1826 (merged round M40, P5.17 clause 6) - THE SOURCED ARABIC, KEPT FROM A SCREEN READER'S SYNTHESISED VOICE.
//  A screen reader reads text aloud with a synthesised voice, so every node that shows the sourced Arabic on the Quran
//  pages is aria-hidden, and this label stands just before it for assistive technology: the passage by its surah and
//  ayah numbers, and where the human recitation is. Where a verse's words are separate nodes, the label also names the
//  word by its place in the verse (the reference, never a transliteration). Nothing here transliterates, translates or
//  composes Arabic; the label holds no Arabic.
//  Review 2 (M40, accessibility): the control is shown only with a verse opened for review (under the Hifz heading) or
//  practised (under "Hidden verse"), so the pointer says where it is; a page that shows the Arabic away from those
//  cards says where they are (`where`, the Recitation tab: " (both on the Memorization tab)").
export const RECITATION_POINTER = 'to hear it, a human reciter\'s recitation plays with "Listen to a reference recitation", '
  + 'shown with a verse opened for review under the Hifz heading or practised under "Hidden verse"';

//  "2:255" -> "surah 2, ayah 255"; "2" -> "surah 2"; anything else is said as the reference it is
//  F02 (W1971): the religion hub's tafsir says its reference "Surah 2:255" or "Surah 2:255-257" (an en dash or a hyphen),
//  read as "surah 2, ayah 255" and "surah 2, ayahs 255 to 257"
export function passageWords(ref: string): string {
  const m = /^\s*(?:surah\s+)?(\d{1,3})(?::(\d{1,3})(?:\s*[-\u2013]\s*(\d{1,3}))?)?\s*$/i.exec(String(ref ?? ''));
  if (!m) return String(ref ?? '');
  if (m[3]) return `surah ${m[1]}, ayahs ${m[2]} to ${m[3]}`;
  return m[2] ? `surah ${m[1]}, ayah ${m[2]}` : `surah ${m[1]}`;
}

//  `what` says which Arabic, ending in the word before the passage ("The Arabic of", "The words shared by")
export function arabicLabel(passage: string, what = 'The Arabic of', where = ''): string {
  return `${what} ${passage}, from its sourced edition, is not read aloud here by a synthesised voice; `
    + `${RECITATION_POINTER}${where}.`;
}

export const ArabicLabel: React.FC<{ passage: string; what?: string; where?: string }> = ({ passage, what, where }) => (
  <span className="sr-only" data-testid="arabic-label">{arabicLabel(passage, what, where)}</span>
);
