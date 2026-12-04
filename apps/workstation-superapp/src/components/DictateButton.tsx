import { silenceIsRight } from './ReadFailures';   // W961 (FU-1181)
import React, { useEffect, useRef, useState } from 'react';
import { Mic, Loader2 } from 'lucide-react';
import { holdsArabicScript } from '../lib/arabicVoice';   // F02 (W1971) - the voice's own ranges, never a second copy

// E6 — voice input (§9 multimodal). A mic button that dictates speech into a text field using the browser's
// native Web Speech API (in-house: runs in the browser, no server). FEATURE-DETECTED — if the API is
// unavailable, it renders nothing (honest: no fake mic). On a final transcript it calls onTranscript(text);
// the caller appends it into its field.

//  F02 (W1971; M29's microphone ruling, the row W1775 found) - DICTATION NEVER TAKES ARABIC BY VOICE. The browser may
//  send the voice to its maker's speech service to turn it into text, and this platform receives only that text. Arabic
//  is never taken that way: a transcript holding Arabic script (read as the voice reads it - folded with NFKC, its
//  invisible and bidi characters left out, by lib/arabicVoice.ts's ranges, the backend's VOICE_ARABIC_RANGES) is not
//  entered, and while the dictation language is Arabic, or another written in Arabic script, the button does not listen
//  at all. Religious text is not taken by voice either: the religion hub's tools draw no button (DomainTool's
//  `dictation`, set off by ReligionHub.tsx).
export const NO_ARABIC_BY_VOICE = 'Nothing was entered: dictation does not take Arabic by voice. Type the words instead.';
export const NOT_FOR_ARABIC = 'Dictation does not take Arabic script by voice, so it does not listen while the dictation language is Arabic or another language written in Arabic script.';
//  review 1: only what does not show is left out - a format character outside the voice's own ranges (zero-width,
//  bidi controls, the soft hyphen) and the byte-order mark. The format characters inside them (the number signs, the
//  end-of-ayah marks, Extended-B's marks above, the letter mark) are Arabic and are read by the voice's ranges; no
//  second Arabic pattern is written here
const INVISIBLE = /\p{Cf}/u;
const BYTE_ORDER_MARK = '\uFEFF';
const shows = (c: string): boolean => !INVISIBLE.test(c) || (c !== BYTE_ORDER_MARK && holdsArabicScript(c));
export const heardArabic = (text: string): boolean =>
  holdsArabicScript(Array.from(String(text ?? '').normalize('NFKC')).filter(shows).join(''));
//  review 2: a dictation language written in Arabic script is not listened to either - Urdu, offered beside Arabic in
//  Settings, and Persian, Pashto, Sindhi, Kashmiri and the rest. Every transcript in it would hold Arabic script and be
//  refused, after the voice had already gone to the browser's speech service, and a recitation would go with it. A
//  language is read by its primary subtag (Arabic's own, and those written in Arabic script) or by its script: the tag's
//  own, or the likely one Intl.Locale gives it ("az-IR", "pa-Arab").
const ARABIC_SCRIPT_LANGUAGES = ['ar', 'arb', 'ary', 'arz', 'apc', 'ajp', 'acm', 'aeb', 'arq', 'ars', 'shu', 'ur', 'fa',
  'prs', 'ps', 'sd', 'ks', 'ckb', 'ug', 'pnb', 'skr', 'bal', 'azb', 'glk', 'mzn', 'lrc'];
//  only a plain tag (language, script, region) is handed to Intl.Locale, which never throws on one; any other is judged
//  by its primary subtag alone
const PLAIN_TAG = /^[A-Za-z]{2,3}(?:-[A-Za-z]{4})?(?:-(?:[A-Za-z]{2}|\d{3}))?$/;
const likelyScript = (tag: string): string => {
  if (!PLAIN_TAG.test(tag) || typeof Intl === 'undefined' || typeof Intl.Locale !== 'function') return '';
  const loc = new Intl.Locale(tag);
  return loc.script ?? loc.maximize().script ?? '';
};
export const arabicDictation = (lang: string): boolean => {
  const tag = String(lang ?? '').trim();
  if (!tag) return false;
  return ARABIC_SCRIPT_LANGUAGES.includes(tag.split(/[-_]/)[0].toLowerCase()) || likelyScript(tag) === 'Arab';
};

type SpeechRecognitionCtor = new () => any;
function getSR(): SpeechRecognitionCtor | null {
  if (typeof window === 'undefined') return null;
  return (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition || null;
}

interface DictateButtonProps {
  onTranscript: (text: string) => void;
  lang?: string;
}

export const DictateButton: React.FC<DictateButtonProps> = ({ onTranscript, lang = 'en-US' }) => {
  const SR = getSR();
  const [listening, setListening] = useState(false);
  const [err, setErr] = useState('');
  const recRef = useRef<any>(null);

  useEffect(() => () => { try { recRef.current?.abort?.(); } catch { silenceIsRight('the browser speech recognition may already have stopped when the button unmounts')(); } }, []);

  if (!SR) return null; // honest: no Web Speech support → no button
  //  F02 (W1971) - Arabic is never taken by voice: no listening at all while the language is written in Arabic script
  if (arabicDictation(lang)) return <span data-testid="dictate-not-for-arabic" className="text-[9px] text-slate-500">{NOT_FOR_ARABIC}</span>;

  const toggle = () => {
    if (listening) { try { recRef.current?.stop?.(); } catch { silenceIsRight('the browser speech recognition may already have stopped when it is stopped again')(); } return; }
    setErr('');
    try {
      const rec = new SR();
      rec.lang = lang;
      rec.continuous = false;
      rec.interimResults = false;
      rec.onresult = (e: any) => {
        const text = Array.from(e.results).map((r: any) => r[0]?.transcript ?? '').join(' ').trim();
        if (text && heardArabic(text)) { setErr(NO_ARABIC_BY_VOICE); return; }   // F02 (W1971) - nothing entered
        if (text) onTranscript(text);
      };
      rec.onend = () => setListening(false);
      rec.onerror = (e: any) => { setListening(false); if (e?.error && e.error !== 'aborted' && e.error !== 'no-speech') setErr('Voice input unavailable (check microphone permission).'); };
      recRef.current = rec;
      rec.start();
      setListening(true);
    } catch { setErr('Could not start voice input.'); setListening(false); }
  };

  return (
    <div className="inline-flex flex-col gap-1">
      <button type="button" onClick={toggle}
        {...({ 'aria-pressed': listening ? 'true' : 'false' } as { 'aria-pressed': 'true' | 'false' })}
        aria-label={listening ? 'Stop dictation' : 'Dictate by voice'} title={listening ? 'Listening — click to stop' : 'Dictate by voice'}
        className={`text-[9px] font-black uppercase tracking-widest px-3 py-1.5 rounded-lg border flex items-center gap-1.5 transition-all ${
          listening ? 'bg-aura/15 border-aura/40 text-aura' : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-white'
        }`}>
        {listening ? <Loader2 size={11} className="animate-spin" /> : <Mic size={11} />} {listening ? 'Listening…' : 'Dictate'}
      </button>
      {err && <span data-testid="dictate-said" className="text-[9px] text-amber-400 font-bold">{err}</span>}
    </div>
  );
};
