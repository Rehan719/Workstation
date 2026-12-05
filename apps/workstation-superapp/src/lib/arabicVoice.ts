//  W1826 (merged round M40, P5.17 clause 6) - THE ARABIC IS NEVER VOICED BY A SYNTHESISED VOICE.
//  Audio-first operation with human recitation only: no synthesised voice - the browser's speech, the avatar's
//  external voice route, a local voice engine - ever reads Arabic script aloud. Every place the app hands text to a
//  synthesised voice passes it through voiceable(): a text holding Arabic script is not spoken as it stands; its
//  Arabic is left out and NOT_VOICED is said in its place, pointing to the human recitation.
//
//  ONE PATTERN, THE BACKEND'S. VOICE_ARABIC_RANGES mirrors agentic_core/religious_domain/composed_text.py's
//  VOICE_ARABIC_RANGES: every block of Arabic script (Arabic, Arabic Supplement, Arabic Extended-B and -A, the two
//  Presentation Forms blocks, and the astral Rumi Numeral Symbols, Arabic Extended-C, the Indic and Ottoman Siyaq
//  Numbers and Arabic Mathematical Alphabetic Symbols, read with the u flag), written as escapes so no Arabic letter is
//  typed here; test_w1826 holds the two equal, and no other frontend file defines one. W1957 (merge pass 2, changed on
//  purpose 2026-12-05): the religious gates' ARABIC_SCRIPT_RE (W659/W1723) now reads every block but the two Siyaq
//  numeral blocks, which the voice reads as well.
//  Text is folded (NFKC) before it is read, so Arabic letters written as other code points (the mathematical Arabic
//  symbols among them) are read as the letters they are. NOT_VOICED is the backend's sentence, word for word.
//
//  WHAT IT DOES NOT DO: it never transliterates, translates or composes Arabic, and it judges nothing: all Arabic
//  script is withheld from the voice, the Qur'an's and any other, because no rule here can tell them apart.
export const VOICE_ARABIC_RANGES = '\u0600-\u06FF\u0750-\u077F\u0870-\u089F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF\u{10E60}-\u{10E7F}\u{10EC0}-\u{10EFF}\u{1EC70}-\u{1ECBF}\u{1ED00}-\u{1ED4F}\u{1EE00}-\u{1EEFF}';
const ARABIC_SCRIPT = new RegExp(`[${VOICE_ARABIC_RANGES}]`, 'u');
const ARABIC_RUN = new RegExp(`[${VOICE_ARABIC_RANGES}][${VOICE_ARABIC_RANGES}\\s\u200C\u200D]*`, 'gu');

export const NOT_VOICED = 'The Arabic is not read aloud by a synthesised voice. To hear it, listen to a human '
  + 'reciter: "Listen to a reference recitation" in the Quran studio plays the reference recitation.';

export const holdsArabicScript = (text: string): boolean => ARABIC_SCRIPT.test(String(text ?? '').normalize('NFKC'));

//  The text a synthesised voice may speak: the text as it is when it holds no Arabic script; otherwise its other
//  words, then NOT_VOICED (withheld: true)
export function voiceable(text: string): { text: string; withheld: boolean } {
  const raw = String(text ?? '');
  const folded = raw.normalize('NFKC');
  if (!ARABIC_SCRIPT.test(folded)) return { text: raw, withheld: false };
  const rest = folded.replace(ARABIC_RUN, ' ').split(/\s+/).filter(Boolean).join(' ');
  return { text: rest ? `${rest} ${NOT_VOICED}` : NOT_VOICED, withheld: true };
}
