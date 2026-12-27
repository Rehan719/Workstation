import { ApiError, apiJson, bodyDetail, bodyOrNull } from '../lib/api';   // the app's one reader of an answer, imported as every page imports it (test_w927)
import type { ForYourTeacher } from '../components/qep/SpotChecks';   // G81
import type { AiLabelBlock } from '../components/qep/AiLabel';   // W1953 - the one AI-generated label's block

//  W1951 (P6.16 clauses 1-2) - RECITATION SCORING'S HOLD AND ITS ONE SEND. Recitation scoring is built and held from
//  the public, ON for the Owner's review accounts. Whether it opens is the server's decision for the account signed in
//  (GET /api/v1/qep/recitation-scoring/scope), never this page's: an answer not read, or one that does not say open, is
//  held, and nothing of it is drawn. Open, the take the learner recorded in this tab (the recorder keeps it in memory) is
//  sent only when the learner chooses to, once, to this platform's own machine: converted here to 16 kHz 16-bit WAV
//  (the one format the server reads) and sent as base64 in the one field the route reads. Nothing is written to browser
//  storage, a cache or anywhere else, and nothing else is sent.
export const SCOPE_ROUTE = '/api/v1/qep/recitation-scoring/scope';
export const scoreRoute = (verseRef: string) => {
  const [s, a] = verseRef.split(':');
  return `/api/v1/qep/recitation-scoring/score/${Number(s)}/${Number(a)}`;
};
export const RATE = 16000;

export interface ScopeRule { rule: string; family: string; label: string; checks: string; expected_counts?: number[] }
export interface ScoringHold {
  hold: string;
  open: boolean;
  said: string;                        // the band or the held sentence, in the server's words
  opens_when?: string;
  scope?: { scope_version: number; assessed: ScopeRule[]; not_assessed: string[]; not_assessed_said: string; wording_review: string };
  model?: { installed: boolean; said: string };
  calibration_said?: string;
  teacher_said?: string;
  kept_said?: string;
  human_recitation_said?: string;
  hear_yourself_said?: string;         // the sentence shown beside the recorder while scoring is open
  most_seconds?: number;
  ai_label?: AiLabelBlock;             // W1953 - the one label, with its scope, confidence and sources
}
//  W1952: a finding is calibrated only where the server's generated calibration report calibrates its rule; each rule
//  line says so in the server's words, and whether a learner would be shown it (never decided here)
export interface Finding { rule: string; word: number; from_ms: number; to_ms: number; confidence: number; calibrated: boolean; said: string }
export interface RuleLine {
  rule: string; label: string; family: string; instances: number; checked: number; findings: number; not_checked?: string;
  calibrated?: boolean; calibration_said?: string; shown_to_a_learner?: boolean; for_the_scholar?: number;
}
export interface ScoringResult {
  verse: string; band: string; rules: RuleLine[]; findings: Finding[]; not_assessed_said: string;
  calibration_said: string; teacher_said: string; kept_said: string; human_recitation_said: string;
  ai_label?: AiLabelBlock;             // W1953 - a result without it draws no finding (the page fails closed)
  assessed_said?: string;              // G167 review 2 - the server's sentence: which rules were assessed here, and which were not
  for_your_teacher?: ForYourTeacher | null;   // G81 - the findings sealed to this account, to keep if they choose
}

//  G167 review 2 - what is said of a result beside its findings, on every page that draws one: the server's own sentence. An
//  answer that does not carry it is said as not assessed, never as nothing found.
export const NOT_SAID = 'Not assessed: the answer did not say which rules were assessed, so nothing is said of this recitation, for or against.';
export const assessedSaid = (r: ScoringResult): string =>
  (typeof r.assessed_said === 'string' && r.assessed_said.trim() ? r.assessed_said : NOT_SAID);

export const SCORING_HELD: ScoringHold = { hold: '', open: false, said: '' };

/** The hold's answer for the account signed in now; held whenever it cannot be read. Never throws. */
export async function readScoringHold(): Promise<ScoringHold> {
  try {
    const d = await apiJson<ScoringHold>(SCOPE_ROUTE);
    return d && typeof d === 'object' && d.open === true ? d : { ...SCORING_HELD, said: String((d as ScoringHold | null)?.said ?? '') };
  } catch {
    return SCORING_HELD;                 // not read: held, as for everyone the server does not open it for
  }
}

/** 16-bit PCM WAV bytes of one channel of samples at RATE. */
export function wavBytes(samples: Float32Array): Uint8Array {
  const out = new Uint8Array(44 + samples.length * 2);
  const v = new DataView(out.buffer);
  const word = (at: number, s: string) => { for (let i = 0; i < 4; i++) out[at + i] = s.charCodeAt(i); };
  word(0, 'RIFF'); v.setUint32(4, 36 + samples.length * 2, true); word(8, 'WAVE');
  word(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, RATE, true); v.setUint32(28, RATE * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  word(36, 'data'); v.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++) {
    const x = Math.max(-1, Math.min(1, samples[i]));
    v.setInt16(44 + i * 2, Math.round(x * 32767), true);
  }
  return out;
}

function base64(bytes: Uint8Array): string {
  let s = '';
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(s);
}

/** The take as 16 kHz mono WAV, decoded in this tab (no network): the browser's own decoder, resampling to RATE. */
export async function takeAsWav(take: Blob): Promise<Uint8Array> {
  const Ctx = (window as any).OfflineAudioContext || (window as any).webkitOfflineAudioContext;
  if (!Ctx) throw new Error('This browser cannot read the recording here, so nothing was sent.');
  const decoded: AudioBuffer = await new Ctx(1, 1, RATE).decodeAudioData(await take.arrayBuffer());
  const n = Math.round(decoded.duration * RATE);
  const offline = new Ctx(1, Math.max(1, n), RATE);
  const src = offline.createBufferSource();
  src.buffer = decoded;
  src.connect(offline.destination);
  src.start();
  const mixed: AudioBuffer = await offline.startRendering();
  return wavBytes(mixed.getChannelData(0));
}

/** Send the one take of the verse, once, at the learner's choice; the server's findings, or its sentence thrown. */
export async function sendTake(verseRef: string, take: Blob): Promise<ScoringResult> {
  const wav = await takeAsWav(take);
  return apiJson<ScoringResult>(scoreRoute(verseRef), { method: 'POST', body: { take_wav_base64: base64(wav) } });
}

/** G81 - an entrant's own practice take in one event, sent once at their choice through the event's own route
 *  (its gates, then recitation scoring's hold); the findings, shown to them only, or the server's sentence thrown. */
export async function sendPracticeTake(eventId: string, verseRef: string, take: Blob): Promise<ScoringResult> {
  const [s, a] = verseRef.split(':').map(Number);
  const wav = await takeAsWav(take);
  return apiJson<ScoringResult>(`/api/v1/qep/circle/events/${encodeURIComponent(eventId)}/practice/${s}/${a}`,
    { method: 'POST', body: { take_wav_base64: base64(wav) } });
}

/** G158 (P6.16 clause 5) - what the child's form answers (recitation_scoring.child_score), in a child's words. */
export interface ChildScore {
  scored: boolean; kept: boolean; said?: string; verse?: string; tips?: string[]; kept_said?: string; ai_label?: AiLabelBlock;
}
export const CHILD_RECORDING_ROUTE = '/api/v1/child-mode/recording';

/** A child's one take of the verse they chose, sent once when they press Send, as WAV bytes, to child mode's own route
 *  (the child's consent, the guardian's switch and the hold asked there); the answer, or the server's sentence thrown. */
export async function sendChildTake(verseRef: string, take: Blob): Promise<ChildScore> {
  const wav = await takeAsWav(take);
  const res = await fetch(`${CHILD_RECORDING_ROUTE}?verse=${encodeURIComponent(verseRef)}`,
    { method: 'POST', headers: { 'Content-Type': 'audio/wav' }, body: wav as BodyInit });
  if (!res.ok) throw new ApiError(res.status, bodyDetail(await bodyOrNull(res), res.statusText || 'request failed'));
  return res.json() as Promise<ChildScore>;
}
