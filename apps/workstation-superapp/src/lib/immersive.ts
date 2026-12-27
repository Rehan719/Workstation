import { apiJson } from '../lib/api';   // the app's one reader of an answer, imported as every page imports it (test_w927)

//  W1918 (P6.9) - IMMERSIVE LEARNING'S HOLD AND ANSWERS. The articulation views and the memory palace are built and held
//  from the public (hold H16), ON for the Owner's review accounts only. Whether they open is the server's decision for
//  the account signed in (GET /api/v1/qep/immersive), never this page's: an answer not read, or one that does not say
//  open, is held, and nothing of the scenes is drawn.
export const IMMERSIVE_ROUTE = '/api/v1/qep/immersive';
export const ARTICULATION_ROUTE = '/api/v1/qep/immersive/articulation';
export const PALACE_ROUTE = '/api/v1/qep/immersive/palace';
export const SETTINGS_ROUTE = '/api/v1/qep/immersive/settings';   // W1919 (P6.9 clause 2) - held with the scenes (H16)

export interface ImmersiveHold {
  hold: string;
  open: boolean;
  said: string;                      // the band or the held sentence, in the server's words
  scenes?: string[];
  teaches_only?: string;
  palace_said?: string;
  opens_when?: string;
  settings_open?: boolean;           // W1919 - the historical settings and the virtual mosque, the server's decision
  settings_said?: string;
}

export const IMMERSIVE_HELD: ImmersiveHold = { hold: '', open: false, said: '' };

/** The hold's answer for the account signed in now; held whenever it cannot be read. Never throws. */
export async function readImmersive(): Promise<ImmersiveHold> {
  try {
    const d = await apiJson<ImmersiveHold>(IMMERSIVE_ROUTE);
    return d && typeof d === 'object' && d.open === true ? d : { ...IMMERSIVE_HELD, said: String((d as ImmersiveHold | null)?.said ?? '') };
  } catch {
    return IMMERSIVE_HELD;           // not read: held, as for everyone the server does not open it for
  }
}

export type Flat = { x: number; y: number };
export type Vec3 = [number, number, number];
export type FigurePoint = { id: string; name: string; flat: Flat; at: Vec3 };
export type FigureGroup = { id: string; name: string; flat: { cx: number; cy: number; rx: number; ry: number }; at: Vec3 };
export type Teaching = {
  letter_id: string; version: number; text: string;
  code_point?: number; name?: string;   // review 2 - which letter the approved form is for (its glyph, its name)
  point: { id: string; name: string; group: string };
  also: { id: string; name: string; group: string }[];
  figure: { id: string; points: FigurePoint[]; groups: FigureGroup[] };
  band?: string;
  drafted_by?: string; for_the_scholar?: string;   // review 2 - a draft's author (an AI build session) and its open question
};
export type Letter = {
  letter_id: string; code_point: number; name: string; version: number;
  teaching: Teaching | null; approved?: string; withheld?: string; withheld_because?: string; draft?: Teaching;
};
export type ArticulationAnswer = {
  letters: Letter[]; said: string; review_view: boolean; drafts_band?: string;
  figure: { placeholder: boolean; said: string | null; row: string };
};

export type Verse = { ref: string; passage_id: string; text_arabic: string | null; sha256: string | null; said: string;
  not_confirmed?: string | null; confirmed?: string | null };   // G187 review 1 - drawn with the Arabic
export type WalkStep = {
  step: number; locus_id: string; name: string; room: string; room_name: string; flat: Flat; at: Vec3;
  passage: { surah: number; ayah_from: number; ayah_to: number; said: string } | null;
  verses?: Verse[];
};
export type PalaceAnswer = {
  palace: { palace_id: string; made_at?: string } | null;
  rooms: { id: string; name: string; flat: { x: number; y: number; w: number; h: number } }[];
  walk: WalkStep[]; said: string; basis?: string;
  source?: { row: string; notice: string; page: string } | null;   // G187 review 2 - whom the verses' text credits
};

/** A letter's glyph, built from its code point (no Arabic is typed in the app's source). */
export function glyphOf(codePoint: number): string {
  return Number.isInteger(codePoint) && codePoint > 0 ? String.fromCodePoint(codePoint) : '';
}

//  W1919 (P6.9 clause 2; merged round G53) - THE HISTORICAL SETTINGS AND THE VIRTUAL MOSQUE, as the server serves them:
//  each setting's whole form only as a scholar on the roster approved it; otherwise withheld, with why, and (for a
//  review account) the draft banded "draft, not approved by a scholar" with what keeps it from a learner.
export type SettingObject = { id: string; label: string; kind: 'region' | 'point' | 'room' | 'locus'; flat: { x: number; y: number; rx?: number; ry?: number; w?: number; h?: number }; at: Vec3 };
export type SettingForm = {
  setting_id: string; kind: string; version: number; title: string; summary: string;
  layout: SettingObject[]; stops: string[]; narrative: { text: string; source: string; at: string }[];
  band?: string; drafted_by?: string; problems?: string[];
};
export type SettingItem = {
  setting_id: string; kind: string; version: number; setting: SettingForm | null; approved?: string;
  withheld?: string; withheld_because?: string[]; draft?: SettingForm;
};
export type SettingsAnswer = {
  settings: SettingItem[]; said: string; review_view: boolean; drafts_band?: string;
  layout: { placeholder: boolean; said: string; row: string };
};
