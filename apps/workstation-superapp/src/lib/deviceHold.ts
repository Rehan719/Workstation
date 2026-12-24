import { ApiError, apiJson } from '../lib/api';   // the app's one reader of an answer, imported as every page imports it (test_w927)

//  W1775 and W1776 (merged round M29; P5.17) - HOLD H27: the Quran platform's device features (hearing yourself, the
//  offline copy, high contrast and a local reminder) are built and held from the public, ON for the Owner's review
//  accounts. Whether they open is the server's decision for the account signed in (agentic_core/holds.py is_open,
//  asked by GET /api/v1/qep/device-features), never this page's: an answer not read, or one that does not say open,
//  is held, and nothing of the features is drawn.
export const DEVICE_FEATURES_ROUTE = '/api/v1/qep/device-features';

export interface DeviceHold {
  hold: string;
  open: boolean;
  said: string;                      // the band or the held sentence, in the server's words
  hear_yourself_said?: string;       // the sentence shown beside the recorder, in the server's words
  offline_said?: string;             // what the offline copy keeps and where, in the server's words
  reminder_said?: string;            // that a reminder is the browser's own, in the server's words
  unread?: boolean;                  // G81 (FU-2126) - the server could not be reached, so it did not answer at all
}

export const HELD: DeviceHold = { hold: 'H27', open: false, said: '' };

/** The hold's answer for the account signed in now; held whenever it cannot be read. Never throws. */
export async function readDeviceHold(): Promise<DeviceHold> {
  try {
    const d = await apiJson<DeviceHold>(DEVICE_FEATURES_ROUTE);
    return d && typeof d === 'object' && d.open === true ? d : { ...HELD, said: String((d as DeviceHold | null)?.said ?? '') };
  } catch (e) {
    //  not read: held, as for everyone the server does not open it for (G81: and said to be unread, when no answer came)
    return e instanceof ApiError ? HELD : { ...HELD, unread: true };
  }
}
