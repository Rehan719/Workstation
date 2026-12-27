import { fromBox } from '../lib/sendOutside';   // FU-9752 - which box's tick this request may carry
import { useCallback, useEffect, useRef, useState } from 'react';
import { describeReadFailure, silenceIsRight } from '../components/ReadFailures';   // W931
import { useLocation } from 'react-router-dom';
import axios from 'axios';
import { axiosDetail, errorMessage } from '../lib/api';   // W1011 - a refusal's detail as text, whatever its shape
import { getPrefs } from '../lib/userPrefs';
import { signInNow, stillSignedIn } from '../lib/outputHistory';   // W1700 - the sign-in a message is sent under
import { CONVERSATION_WORDS } from '../lib/deleteWords';   // G58 (FU-2703)
import { voiceable } from '../lib/arabicVoice';   // W1826 (M40) - no synthesised voice reads Arabic script
import { arabicDictation, heardArabic } from '../components/DictateButton';   // F03 (W1972) - the dictation button's own reads
import { browserReads, READ_NOT_HERE, readAloud, stopReading, useClosedBesideThePage } from '../lib/browserSpeech';   // G185 (FU-3512)
import { VOICE_ROUTE } from '../components/LocalVoiceButton';   // FU-2915 (G82) - the local transcriber's route, one spelling
import { blobToWav } from '../lib/wav';   // FU-2915 (G82) - the recording made a WAV in this tab

export interface AvatarSuggestedArea {
  route: string;    // WHITELISTED backend catalogue — only real platform routes
  label: string;
  because: string;  // honest match reason
}

export interface AvatarMessage {
  role: 'user' | 'assistant';
  content: string;
  imageDataUrl?: string;
  servedBy?: string;     // which OWNED resource answered (in-house provenance)
  isExternal?: boolean;
  suggestedAreas?: AvatarSuggestedArea[];  // §5/§9 guided navigation — "Take me there"
  suggestedAreasBasis?: string;            // W820 (FU-826) - how the areas were matched, as the server says
  // W490 (sweep S10.11, C7) — the backend ALREADY says when it could not honour the request:
  // image_understood=false when no vision model read the attachment, and language=null when the
  // deterministic floor could not answer in the language asked for. The hook dropped all of it, so a
  // user saw a fluent reply beside their image and concluded it had been read.
  imageRequested?: boolean;
  imageUnderstood?: boolean;
  imageServedBy?: string | null;
  imageIsExternal?: boolean;
  imageStatus?: string;   // W490 (refutation) — WHICH not-read state it was
  imageRefusal?: string | null;   // W1146 (FU-1293) - the measured reason no text came from the image (P3.5 clause 2)
  languageRequested?: string | null;
  languageHonoured?: string | null;
  keptOnPlatform?: string | null; // G181 review 1 - why the message was not sent to an outside AI model, in the server's words
  languageNote?: string | null;    // W1146 (FU-1293) - the floor's own note on a language it could not answer in
  profileApplied?: boolean;   // W505 (P2.3)
  profileState?: string | null;   // W616 (FU-397) — 'unreadable' is said, never shown as "no profile"
  groundedIn?: string | null;     // W625 (FU-535) — which entity the answer was grounded in, shown
  groundingUsed?: boolean | null; // W648 (FU-650) — false when the record reached the prompt and the floor did not read it
  groundingBasis?: string | null;
  profileBasis?: string | null;
  cleared?: boolean | null;          // ledger v17 R5.1 - true only when the clearance chain approved this reply
  clearanceReason?: string | null;   // the server's own sentence; shown under any reply that was not cleared
}

export type AvatarFaceState = 'idle' | 'thinking' | 'speaking';

// W325 — the user's grounding VSB: their most recent owned entity (the bearer layer scopes the listing, so only
// accessible entities resolve). Null = no VSB yet.
//  W1076 - read for each message: it was read once per page load and kept, so an entity made or updated since was
//  never the one grounded while the reply said "your most recently updated one", and a person who signed in after
//  another on the same page sent the other person's entity with every message
async function resolveGroundingVsb(): Promise<string | null> {
  try {
    const r = await fetch('/api/v1/vsb');
    //  W1029 - a refused read of the entities is not "no entity": it is not kept, so the next message asks again (its
    //  {detail} was read as a list of none, and none was kept for the page's whole life)
    if (!r.ok) return null;
    const d = await r.json();
    const rows: any[] = d.entities ?? [];
    // W625 (FU-535, M2 v9 R5.2) — /api/v1/vsb lists MOST RECENT FIRST, so rows[0] is the latest; this took the last
    // row, the least-recently-touched entity, while its own comment said "most recent".
    return rows.length ? (rows[0].vsb_id ?? null) : null;
  } catch { return null; }
}

//  W1700 - said beside the input when a message is not sent because who is signed in changed before it went
const NOT_SENT = 'Who is signed in changed before this message went, so it was not sent: nothing of it reached the '
  + 'account signed in now.';

const _LANG_NAMES: Record<string, string> = {
  en: 'English', ur: 'Urdu', ar: 'Arabic', fr: 'French', es: 'Spanish', de: 'German',
  tr: 'Turkish', id: 'Indonesian', ms: 'Malay', bn: 'Bengali', hi: 'Hindi', zh: 'Chinese',
};
function prefLanguageName(): string | undefined {
  const raw = (getPrefs().language || '').trim();
  if (!raw) return undefined;
  return _LANG_NAMES[raw.split('-')[0].toLowerCase()] ?? raw;
}

// Maps the current route to a domain context the backend uses to tailor its
// system prompt (see DOMAIN_PROMPTS in agentic_core/avatars/api.py).
const routeToContext = (pathname: string): string => {
  const map: { prefix: string; context: string }[] = [
    { prefix: '/ceo', context: 'ceo' },
    { prefix: '/capital', context: 'capital' },
    { prefix: '/bto', context: 'bto' },
    { prefix: '/employment', context: 'employment' },
    { prefix: '/realm', context: 'realms' },
    { prefix: '/qep', context: 'domains' },
    { prefix: '/religion', context: 'domains' },
    { prefix: '/science', context: 'domains' },
    { prefix: '/law', context: 'domains' },
    { prefix: '/care', context: 'domains' },
    { prefix: '/education', context: 'domains' },
    { prefix: '/products', context: 'products' },
    { prefix: '/marketplace', context: 'products' },
    { prefix: '/forge', context: 'coe' },
    { prefix: '/factory', context: 'coe' },
    { prefix: '/admin', context: 'entity' },
    { prefix: '/orchestrator', context: 'organism' },
    { prefix: '/introspection', context: 'organism' },
  ];
  const match = map.find(m => pathname.startsWith(m.prefix));
  return match?.context ?? 'general';
};

/**
 * Single shared source of truth for the user<->avatar interaction, lifted out
 * of the old AvatarWidget popup so it can be consumed by three independent
 * footer sections at once: the voice/sound visualizer (left), the rich-text
 * conversation history (center), and the avatar figure (right) — all reading
 * and driving the exact same real session, not three disconnected copies.
 */
export type AiStatus = 'online' | 'offline' | 'checking';

//  F03 (W1972; M29's microphone ruling, the row review 1 of F02 found) - THE COMPANION'S VOICE INPUT TAKES NO ARABIC
//  AND DOES NOT LISTEN ON THE QURAN PAGES. CHANGED ON PURPOSE (G82, FU-2915): the avatar's microphone (drawn by
//  AvatarWidget in the footer of every page) started the browser's own speech service, which may send the voice to its
//  maker, or posted the recording to the avatar's outside route. Now it does neither: a voice is recorded only where the
//  platform's LOCAL transcriber is installed (asked at the click, before the microphone is), made a WAV in this tab and
//  posted to /api/v1/describe/voice, where it is heard on this platform and not kept; elsewhere the companion says it
//  does not listen, and records nothing. There is no other path a voice can take. And, as the dictation button
//  (components/DictateButton.tsx, read with its own functions, never a second copy):
//  - while the dictation language is Arabic, or another written in Arabic script, it does not listen and records nothing;
//  - a transcript holding Arabic script (read as the dictation button reads it) is never sent;
//  - on the religion hub, the Quran platform's pages and the children's pages it draws no microphone at all: the voice
//    is taken there only by an on-device speech engine (the Owner's question 40, as recommended), and this app knows of
//    none, so none serves.
export const VOICE_OFF_PREFIXES = ['/religion', '/qep', '/children/'];
export const VOICE_OFF_HERE = 'No voice input on this page: the companion does not listen on the religion hub, the '
  + 'Quran platform\'s pages or the children\'s pages, because no on-device speech engine serves here. Type to the companion instead.';
export const VOICE_NOT_FOR_ARABIC = 'The companion does not take Arabic script by voice, so it does not listen while the '
  + 'dictation language is Arabic or another language written in Arabic script. Type to the companion instead.';
export const VOICE_HEARD_ARABIC = 'Nothing was sent: the companion does not take Arabic by voice. Type the words instead.';
//  FU-2915 (G82) - said when the companion does not listen, and nothing was recorded
export const VOICE_NOT_INSTALLED = 'The companion does not listen here: no local transcriber is installed on this platform, '
  + 'and a voice is never sent anywhere else. Nothing was recorded. Type to the companion instead.';
export const VOICE_UNCHECKED = 'The companion does not listen: whether a local transcriber is installed could not be read. '
  + 'Nothing was recorded. Type to the companion instead.';
//  the local transcriber's own state, read now: null when it could not be read
async function transcriberInstalled(): Promise<boolean | null> {
  try {
    const r = await axios.get('/api/v1/describe/engines');
    const audio = r.data?.engines?.audio;
    const t = Array.isArray(audio) ? audio.find((e: any) => e?.reads === 'the words spoken') : null;
    return t ? t.state === 'installed' : null;
  } catch { return null; }
}
//  review 1: the path as the router matches it - the router reads a path without regard to case and with its escapes
//  read ('/Religion' and '/%72eligion' draw the religion hub), so it is read so here (and a repeated slash as one)
const routerPath = (pathname: string): string => {
  //  each escape of a plain character is read as that character (the pages' own paths are plain characters)
  const p = String(pathname ?? '').replace(/%([0-7][0-9a-fA-F])/g, (_m, h: string) => String.fromCharCode(parseInt(h, 16)));
  return p.toLowerCase().replace(/\/{2,}/g, '/');
};
export const voiceOffHere = (pathname: string): boolean => {
  const path = routerPath(pathname);
  return VOICE_OFF_PREFIXES.some(p => p.endsWith('/') ? path.startsWith(p) : (path === p || path.startsWith(`${p}/`) || path.startsWith(`${p}-`)));
};

//  G62 (FU-2256, P2.40) - `asks`: whether the session may be asked about (the shell passes false until the session is
//  read, and while it answers that nobody is signed in); the status route needs a signed-in session, so the sign-in page
//  asked it for a 401. Asked once `asks` turns true (a sign-in), as before when it is true from the start.
export function useAvatarSession(asks: boolean = true) {
  const location = useLocation();
  const context = routeToContext(location.pathname);
  const voiceAllowed = !voiceOffHere(location.pathname);       // F03 (W1972) - no microphone on the Quran pages
  //  F03 (W1972) - read when the words or the recording come back: a voice started on another page and still heard
  //  after a move onto one of those pages is dropped there, never sent nor posted to be transcribed
  const voiceAllowedRef = useRef(voiceAllowed);
  voiceAllowedRef.current = voiceAllowed;

  const readsNothing = useClosedBesideThePage(location.pathname);   // G185 (review 1) - no reply is read aloud here
  const readsNothingNow = useRef(readsNothing);
  readsNothingNow.current = readsNothing;

  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<AvatarMessage[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [speakReplies, setSpeakReplies] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [pendingImage, setPendingImage] = useState<string | null>(null);
  const [notice, setNotice] = useState('');
  const [volume, setVolume] = useState(1);
  const [hasPlayedAudio, setHasPlayedAudio] = useState(false);
  const [aiStatus, setAiStatus] = useState<AiStatus>('checking');
  const [sendError, setSendError] = useState('');   // W1076 - a reply that did not come, said beside the input
  //  W1076 - the conversation on screen. Clearing it, or a change of who is signed in, starts another; an answer
  //  still on its way for the one before is dropped. One message is answered at a time.
  const conversation = useRef(0);
  const inFlight = useRef(false);

  // Real-time amplitude (0-100), sampled from an actual Web Audio analyser —
  // never randomized/faked. `amplitude` tracks TTS playback, `micAmplitude`
  // tracks the user's live microphone input while recording.
  const [amplitude, setAmplitude] = useState(0);
  const [micAmplitude, setMicAmplitude] = useState(0);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const startingVoice = useRef(false);      // FU-2915 - one start at a time: a second click opens no second microphone
  const audioPlayerRef = useRef<HTMLAudioElement | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const micAnalyserRef = useRef<AnalyserNode | null>(null);
  const rafRef = useRef<number | null>(null);

  const getAudioContext = () => {
    if (!audioCtxRef.current) {
      audioCtxRef.current = new AudioContext();
    }
    return audioCtxRef.current;
  };

  const checkAiStatus = useCallback(async () => {
    setAiStatus('checking');
    try {
      const res = await axios.get('/api/v1/avatar/status', { timeout: 6000, validateStatus: () => true });
      // The avatar runs on Workstation's OWN native fabric — always online. Provider flags are
      // optional accelerants only, so they no longer gate the status.
      setAiStatus(res.status === 200 && (res.data?.online || res.data?.native || res.data?.ollama_online || res.data?.openai_key_present) ? 'online' : 'offline');
    } catch {
      setAiStatus('offline');
    }
  }, []);

  useEffect(() => {
    if (asks) checkAiStatus();
  }, [checkAiStatus, asks]);

  // Continuous sampling loop — only reads real analyser data, defaults to 0
  // (not a fake idle wobble) whenever there's no actual audio to measure.
  useEffect(() => {
    const sample = () => {
      if (analyserRef.current && speaking) {
        const data = new Uint8Array(analyserRef.current.frequencyBinCount);
        analyserRef.current.getByteFrequencyData(data);
        const avg = data.reduce((a, b) => a + b, 0) / data.length;
        setAmplitude(Math.min(100, Math.round((avg / 255) * 140)));
      } else {
        setAmplitude(0);
      }
      if (micAnalyserRef.current && recording) {
        const data = new Uint8Array(micAnalyserRef.current.frequencyBinCount);
        micAnalyserRef.current.getByteFrequencyData(data);
        const avg = data.reduce((a, b) => a + b, 0) / data.length;
        setMicAmplitude(Math.min(100, Math.round((avg / 255) * 160)));
      } else {
        setMicAmplitude(0);
      }
      rafRef.current = requestAnimationFrame(sample);
    };
    rafRef.current = requestAnimationFrame(sample);
    return () => { if (rafRef.current) cancelAnimationFrame(rafRef.current); };
  }, [speaking, recording]);

  //  G185 (review 1) - a reply still being read when the page becomes a closed one is stopped
  useEffect(() => {
    if (!readsNothing) return;
    stopReading();
    audioPlayerRef.current?.pause();
    setSpeaking(false);
  }, [readsNothing]);

  const speakText = useCallback(async (text: string) => {
    // W325, corrected by G185 (FU-3512) — the browser's own voice first (opened by
    // lib/browserSpeech.ts). It is not this platform's: a browser may send the words to its maker to be read, so a voice
    // it marks as on this device is used when it names one, and the sentence beside the control says which. Beside a
    // page of faith, children, care or law nothing is read aloud (review 1: closed as the reply was asked, or now), by
    // the browser or by the /speak path, the Owner-gated outside accelerant.
    if (readsNothing || readsNothingNow.current) { setNotice(READ_NOT_HERE); return; }
    if (browserReads()) {
      try {
        setSpeaking(true);
        //  W1826 (M40, P5.17 clause 6) - Arabic script is not handed to the voice: the other words, then the sentence
        //  that points to the human recitation
        const done = () => { setSpeaking(false); setAmplitude(0); };
        readAloud(voiceable(text.slice(0, 1200)).text, { volume, done });
        //  W1076 - a reply the browser speaks is no audio element and cannot be rewound: the rewind control was
        //  offered for it and did nothing
        return;
      } catch { setSpeaking(false); }
    }
    try {
      setSpeaking(true);
      const resp = await axios.post('/api/v1/avatar/speak', { text: voiceable(text).text }, { responseType: 'blob' });   // W1826
      const url = URL.createObjectURL(resp.data);
      const audio = new Audio(url);
      audio.volume = volume;
      audioPlayerRef.current = audio;
      setHasPlayedAudio(true);

      try {
        const ctx = getAudioContext();
        if (ctx.state === 'suspended') await ctx.resume();
        const source = ctx.createMediaElementSource(audio);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 64;
        source.connect(analyser);
        analyser.connect(ctx.destination);
        analyserRef.current = analyser;
      } catch { silenceIsRight('the Web Audio level graph is optional visual flair; playback works without it')(); }

      audio.onended = () => { setSpeaking(false); setAmplitude(0); };
      await audio.play();
    } catch (err: any) {
      setSpeaking(false);
      setNotice(axiosDetail(err, 'Voice output is currently unavailable.'));
    }
  }, [volume, readsNothing]);

  const sendMessage = useCallback(async (overrideText?: string) => {
    const text = (overrideText ?? input).trim();
    if (!text && !pendingImage) return;
    //  W1076 - one message at a time: the send button waits for the answer and Enter did not, so a second message
    //  went while the first was answered (the first exchange opened two sessions; replies came back in either
    //  order). Words heard while one is answered are put in the box, not lost.
    if (inFlight.current) {
      if (overrideText) setInput(prev => (prev.trim() ? `${prev} ${text}` : text));
      return;
    }
    inFlight.current = true;
    const asked = conversation.current;
    const askedAs = signInNow();   // W1700 - and the sign-in it is sent under, kept as it starts
    setSending(true);
    setNotice('');
    setSendError('');
    const userMsg: AvatarMessage = { role: 'user', content: text, imageDataUrl: pendingImage || undefined };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    const imageBase64 = pendingImage ? pendingImage.split(',')[1] : undefined;
    setPendingImage(null);
    try {
      // W325 — enterprise-aware from the PLATFORM surface: the user's most recent VSB grounds
      // the avatar (resolved once, tenancy via the bearer layer), and their language preference
      // travels with every message.
      //  W1700 - THE ENTITY IS READ FIRST, AND WHO IS SIGNED IN IS ASKED AFTER. It was read inside the chat call's own
      //  arguments, so the call went after that read's wait, under whoever was signed in by then (the token layer puts
      //  the token held on each call as it goes): after a sign-out and another person's sign-in in that wait, in this tab
      //  or in another (which shares this storage and tells this one nothing), what the first person typed, with their
      //  entity's id, went under the second person's token and opened an avatar session for them; W1076's mark was asked
      //  only when the answer came. Now, after the last wait and before the call is sent, nothing goes when the
      //  conversation was set aside, or when the sign-in the message was sent under is no longer held, which is said.
      const groundedIn = await resolveGroundingVsb();
      if (asked !== conversation.current) return;
      if (!stillSignedIn(askedAs)) { setSendError(NOT_SENT); return; }
      const resp = await axios.post('/api/v1/avatar/chat', {
        session_id: sessionId,
        message: text || 'Describe this image.',
        context,
        image_base64: imageBase64,
        vsb_id: groundedIn,
        language: prefLanguageName(),
      }, { headers: fromBox('avatar-panel') });
      //  W1076 - an answer for a conversation cleared while it was on its way is dropped, and a session it opened
      //  is closed: it was said in the new conversation under no question, and the next message continued it
      if (asked !== conversation.current) {
        const opened: string | null = !sessionId ? (resp.data?.session_id ?? null) : null;
        //  G58 (FU-2703) - the session opened for a conversation the person cleared, with the words they typed then
        if (opened) axios.delete(`/api/v1/avatar/session/${opened}`, { params: { confirm: CONVERSATION_WORDS } })
          .catch(e => setNotice(`The conversation was cleared here, but not on the server: ${describeReadFailure(e)}`));
        return;
      }
      if (!sessionId) setSessionId(resp.data.session_id);
      const replyText: string = resp.data.response;
      setMessages(prev => [...prev, {
        role: 'assistant', content: replyText,
        servedBy: resp.data.served_by, isExternal: resp.data.is_external,
        suggestedAreas: resp.data.suggested_areas || [],
        suggestedAreasBasis: resp.data.suggested_areas_basis ?? undefined,
        // W490 — carried, because a reply that did not read the image must not look like one that did
        imageRequested: Boolean(imageBase64),
        imageUnderstood: Boolean(resp.data.image_understood),
        imageServedBy: resp.data.image_served_by ?? null,
        imageIsExternal: Boolean(resp.data.image_is_external),
        imageStatus: resp.data.image_status ?? undefined,
        //  W1146 (FU-1293) - the route's own reason and note: the panel said a fixed sentence in place of each
        imageRefusal: typeof resp.data.image_refusal === 'string' ? resp.data.image_refusal : null,
        languageRequested: prefLanguageName() || null,
        languageHonoured: resp.data.language ?? null,
        keptOnPlatform: typeof resp.data.kept_on_platform === 'string' ? resp.data.kept_on_platform : null,
        languageNote: typeof resp.data.language_note === 'string' ? resp.data.language_note : null,
        // W505 (P2.3) — whether the user's profile shaped this answer. Produced by the gateway since W428
        // and shown by nothing until now.
        profileApplied: Boolean(resp.data.profile_applied),
        profileState: resp.data.profile_state ?? null,
        groundedIn: resp.data.grounded_in ?? null,
        groundingUsed: resp.data.grounding_used ?? null,       // W648 (FU-650)
        groundingBasis: resp.data.grounding_basis ?? null,
        profileBasis: resp.data.profile_basis ?? null,
        cleared: resp.data.cleared ?? null,
        clearanceReason: typeof resp.data.clearance_reason === 'string' ? resp.data.clearance_reason : null,
      }]);
      if (speakReplies) speakText(replyText);
      setAiStatus('online');
    } catch (err: any) {
      if (asked !== conversation.current) return;
      const detail: string =
        axiosDetail(err, '') ||
        //  W1028 - a server that answered with no reason is said by its status: it was "Could not reach the avatar
        //  backend"; only a call that reached no server is said as one
        (err?.response ? errorMessage(err)
          : err?.code === 'ECONNREFUSED' || err?.code === 'ERR_NETWORK'
          ? 'Backend server is not running. Start the Workstation API server.'
          : errorMessage(err));
      setAiStatus('offline');
      //  W1076 - said as the failure it was, beside the input: it was put in the conversation in the avatar's own
      //  voice, under "Avatar"
      setSendError(`No reply came: ${detail}`);
    } finally {
      if (asked === conversation.current) {
        inFlight.current = false;
        setSending(false);
      }
    }
  }, [input, pendingImage, sessionId, context, speakReplies, speakText]);

  //  W1076 - a voice message is sent as the conversation stands when it is heard: the recorder's
  //  answer called the send as it was when the recording started, so a session opened meanwhile was
  //  not continued (another was opened)
  const sendLatest = useRef(sendMessage);
  useEffect(() => { sendLatest.current = sendMessage; }, [sendMessage]);

  const startRecording = useCallback(async () => {
    //  FU-2915 (G82) - the one path: this platform's local transcriber, or the companion says it does not listen
    //  W1700 (review 2) - THE SIGN-IN A VOICE MESSAGE IS HEARD UNDER, kept as the recording starts. A voice message
    //  waits for its words (the recording's transcription, which sends the audio to the platform first)
    //  before it is handed to the send, and kept its sign-in only as it was handed over, after that wait: words spoken
    //  while one person was signed in, heard after another tab signed someone else in, were read for the next person's
    //  entity and sent under their token, the recording itself was sent to be transcribed under it, and after a
    //  sign-out and another sign-in in this tab the words went into the next person's conversation. Now, before the
    //  recording is sent and again when the words come, nothing of them goes when the sign-in they were heard under is
    //  no longer held (the same token, or one issued to the same account), which is said beside the input.
    //  F03 (W1972) - before anything listens or records: not on the Quran pages, and not in an Arabic-script language
    if (!voiceAllowedRef.current) { setNotice(VOICE_OFF_HERE); return; }
    //  P3.6 clause (3) — dictation has its own preference, wider than the interface list
    const voiceLang = getPrefs().dictationLanguage || getPrefs().language || 'en-US';
    if (arabicDictation(voiceLang)) { setNotice(VOICE_NOT_FOR_ARABIC); return; }
    const heardAs = signInNow();
    const stillHeard = (): boolean => {
      if (stillSignedIn(heardAs)) return true;
      setSendError(NOT_SENT);
      return false;
    };
    if (startingVoice.current) return;
    startingVoice.current = true;
    try {
      //  FU-2915 - the transcriber is asked before the microphone is: where none is installed nothing is recorded
      const installed = await transcriberInstalled();
      if (!voiceAllowedRef.current || !stillHeard()) return;   // moved onto a Quran page, or the sign-in changed, meanwhile
      if (!installed) { setNotice(installed === null ? VOICE_UNCHECKED : VOICE_NOT_INSTALLED); return; }
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!voiceAllowedRef.current || !stillHeard()) { stream.getTracks().forEach(t => t.stop()); return; }

      try {
        const ctx = getAudioContext();
        const micSource = ctx.createMediaStreamSource(stream);
        const micAnalyser = ctx.createAnalyser();
        micAnalyser.fftSize = 64;
        micSource.connect(micAnalyser);
        micAnalyserRef.current = micAnalyser;
      } catch { silenceIsRight('the live microphone level is optional visual flair; recording works without it')(); }

      const recorder = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      recorder.ondataavailable = (e) => chunks.push(e.data);
      recorder.onstop = async () => {
        stream.getTracks().forEach(t => t.stop());
        micAnalyserRef.current = null;
        setRecording(false);
        const recordedBlob = new Blob(chunks.splice(0), { type: recorder.mimeType || 'audio/webm' });   // not kept in the page
        if (!stillHeard()) return;   // W1700 (review 2) - before the recording is sent to be transcribed
        if (!voiceAllowedRef.current) return;   // F03 (W1972) - moved onto a Quran page: the recording is not posted, nor kept
        setTranscribing(true);
        try {
          const wav = await blobToWav(recordedBlob);
          if (!voiceAllowedRef.current) return;   // F03 (W1972) - and again after the wait the WAV was made in
          if (!stillHeard()) return;   // W1700 - the last wait before the recording goes
          const formData = new FormData();
          formData.append('file', wav, 'voice.wav');
          const resp = await axios.post(VOICE_ROUTE, formData);
          if (!voiceAllowedRef.current) return;   // review 1 - moved onto a Quran page while it was transcribed: not sent
          const text = String(resp.data?.text ?? '').trim();
          if (heardArabic(text)) { setNotice(VOICE_HEARD_ARABIC); return; }   // F03 (W1972) - never sent
          if (text && !stillHeard()) return;   // W1700 (review 2) - and after the transcription's wait
          if (text) sendLatest.current(text);
        } catch (err: any) {
          setNotice(axiosDetail(err, 'Voice transcription is currently unavailable.'));
        } finally {
          setTranscribing(false);
        }
      };
      mediaRecorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      setNotice('Microphone access was denied or is unavailable.');
    } finally {
      startingVoice.current = false;
    }
  }, [sendMessage]);

  const stopRecording = useCallback(() => {
    const recorder = mediaRecorderRef.current;
    mediaRecorderRef.current = null;
    recorder?.stop();
    setRecording(false);
  }, []);

  //  F03 (W1972) - a move onto a page where the companion does not listen stops any listening at once
  useEffect(() => {
    if (!voiceAllowed && recording) stopRecording();
  }, [voiceAllowed, recording, stopRecording]);

  const toggleRecording = useCallback(() => {
    if (recording) stopRecording(); else startRecording();
  }, [recording, startRecording, stopRecording]);

  const handleImageFile = useCallback((file: File) => {
    const reader = new FileReader();
    reader.onload = () => setPendingImage(reader.result as string);
    reader.readAsDataURL(file);
  }, []);

  //  G58 (FU-2703) - the server's copy is cleared only with the words the person typed back (ClearConversationButton)
  const clearConversation = useCallback((asked?: { confirm: string }) => {
    if (sessionId && asked) {
      //  W931 - the screen is emptied at once; a delete the server refuses is said, never left as a clear that happened
      axios.delete(`/api/v1/avatar/session/${sessionId}`, { params: { confirm: asked.confirm } })
        .catch(e => setNotice(`The conversation was cleared here, but not on the server: ${describeReadFailure(e)}`));
    }
    conversation.current += 1;   // W1076 - an answer still on its way belongs to the cleared conversation
    inFlight.current = false;
    setSending(false);
    setMessages([]);
    setSessionId(null);
    setNotice('');
    setSendError('');
    setHasPlayedAudio(false);
  }, [sessionId]);

  //  W1076 - a change of who is signed in sets the conversation aside: the shell outlives a sign-out (the sign-in
  //  page is inside it), so the next person saw the previous person's conversation and their next message went
  //  to it. The session stays the previous person's; nothing here can close it for them.
  useEffect(() => {
    const aside = () => {
      conversation.current += 1;
      inFlight.current = false;
      setSending(false);
      setMessages([]);
      setSessionId(null);
      setInput('');
      setPendingImage(null);
      setNotice('');
      setSendError('');
      setHasPlayedAudio(false);
    };
    window.addEventListener('ws:identity', aside);
    return () => window.removeEventListener('ws:identity', aside);
  }, []);

  const rewind = useCallback((seconds: number = 5) => {
    const audio = audioPlayerRef.current;
    if (!audio) return;
    audio.currentTime = Math.max(0, audio.currentTime - seconds);
  }, []);

  const setVolumeLevel = useCallback((v: number) => {
    const clamped = Math.max(0, Math.min(1, v));
    setVolume(clamped);
    if (audioPlayerRef.current) audioPlayerRef.current.volume = clamped;
  }, []);

  const faceState: AvatarFaceState = speaking ? 'speaking' : (sending || transcribing) ? 'thinking' : 'idle';

  return {
    context,
    sessionId,
    messages,
    input, setInput,
    sending,
    recording,
    transcribing,
    voiceAllowed,   // F03 (W1972) - false on the Quran pages: no microphone is drawn
    speakReplies, setSpeakReplies,
    speaking,
    pendingImage, setPendingImage,
    notice, setNotice,
    sendError,
    volume, setVolumeLevel,
    amplitude, micAmplitude,
    canRewind: hasPlayedAudio,
    aiStatus,
    checkAiStatus,
    sendMessage,
    startRecording,
    stopRecording,
    toggleRecording,
    handleImageFile,
    clearConversation,
    rewind,
    speakText,
    faceState,
  };
}

export type UseAvatarSessionReturn = ReturnType<typeof useAvatarSession>;
