import { apiJson } from '../lib/api';   // the app's one reader of an answer, imported as every page imports it (test_w927)

//  W1908 (P6.4) - THE MEMORISATION EXTRAS' HOLD. The map of a learner's own reviews, loop and segment of a reference
//  recitation and the plan file are built and held from the public, ON for the Owner's review accounts. Whether they
//  open is the server's decision for the account signed in (GET /api/v1/qep/memorisation/extras), never this page's:
//  an answer not read, or one that does not say open, is held, and nothing of the features is drawn. Whether a loop or
//  a segment may be played is the publisher's register row's, said in the same answer.
export const EXTRAS_ROUTE = '/api/v1/qep/memorisation/extras';

export interface LoopDecision {
  permitted: boolean;
  said: string;                      // the server's sentence: why the controls are offered or held
  basis?: string;
  row?: string;
  stored: false;                     // nothing of the audio is ever kept
  stored_basis?: string;
  most_loops: number;
  most_verses: number;
}

export interface ExtrasHold {
  hold: string;
  open: boolean;
  said: string;                      // the band or the held sentence, in the server's words
  map_said?: string;                 // "a count of your reviews, not a hifz certification", in the server's words
  opens_when?: string;
  loop?: LoopDecision;
  plan_most_bytes?: number;
  plan_said?: string;
}

export const EXTRAS_HELD: ExtrasHold = { hold: '', open: false, said: '' };

/** The hold's answer for the account signed in now; held whenever it cannot be read. Never throws. */
export async function readExtras(): Promise<ExtrasHold> {
  try {
    const d = await apiJson<ExtrasHold>(EXTRAS_ROUTE);
    return d && typeof d === 'object' && d.open === true ? d : { ...EXTRAS_HELD, said: String((d as ExtrasHold | null)?.said ?? '') };
  } catch {
    return EXTRAS_HELD;              // not read: held, as for everyone the server does not open it for
  }
}

/** Whether the player may offer a segment and a loop: the hold open, the row permitting it, a human reciter's recording. */
export function loopAllowed(x: ExtrasHold | null, humanRecitation: boolean | undefined): boolean {
  return !!x && x.open === true && x.loop?.permitted === true && humanRecitation === true;
}
