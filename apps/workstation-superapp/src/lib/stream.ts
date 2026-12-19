// W1008 - ONE READER OF A STREAMED ANSWER, now a SHIM (W3314, AP-15; merged round G21). The reader is lib/agui.ts's
// aguiPost, which reads the server's AG-UI runs (ids, resume after a drop, a frame it cannot read said as an error),
// and refusalOf moved there with it (S-18). This file only re-exports them, for one round: AP-16 (W3315) removes it
// once no importer remains. Nothing reads a stream here.
import { aguiPost } from './agui';

export { refusalOf } from './agui';

/** POST `body` to `url` and hand each frame of the streamed answer to `onChunk`, then call `onDone` (lib/agui.ts's
 *  aguiPost, as streamPost was called). */
export async function streamPost<E>(
  url: string,
  body: object,
  onChunk: (ev: E) => void,
  onDone: () => void,
  onError: (e: string) => void,
): Promise<void> {
  return aguiPost<E>(url, body, onChunk, onDone, onError);
}
