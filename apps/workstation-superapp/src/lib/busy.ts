//  G155 review 2 (FU-3436) - THE PLATFORM'S "BUSY" ANSWER IS TRIED AGAIN, AND ONLY THEN SAID. Past its limits the platform
//  answers 503 with Retry-After and { busy: true } (agentic_core/overload.py): the request was not started and nothing was
//  changed, so sending it again is safe for a read and for a change alike. No page did, so a page that opens many small
//  reads at once had failed panels until the person reloaded it. lib/auth.ts sends such a call again, at most BUSY_TRIES
//  times, after the wait the answer names; one still busy after that is handed to the page, which says its sentence.
//  Any other 503 (the erasure hold, no model available) carries no `busy` and is never sent again.
export const BUSY_TRIES = 2;
const LONGEST_WAIT = 30;     // seconds, whatever the answer names

type Answered = { status?: number; clone?: () => { json: () => Promise<unknown> } };

export const saysBusy = (status: unknown, body: unknown): boolean =>
  status === 503 && !!body && typeof body === 'object' && (body as { busy?: unknown }).busy === true;

/** The body of a fetch's busy answer, or null for any other answer. The answer itself stays unread for the page. */
export async function busyBody(r: Answered): Promise<unknown | null> {
  if (r?.status !== 503 || typeof r.clone !== 'function') return null;
  const body = await r.clone().json().then((b: unknown) => b, () => null);
  return saysBusy(503, body) ? body : null;
}

/** Waits as long as the answer names, and up to two seconds more, so that a page's calls do not all come back at once.
 *  False when the page gave the call up meanwhile. */
export function waitItsTurn(body: unknown, signal?: { aborted?: boolean } | null): Promise<boolean> {
  const named = Number((body as { retry_after_seconds?: unknown })?.retry_after_seconds);
  const s = Math.min(LONGEST_WAIT, Number.isFinite(named) && named > 0 ? named : 10) + Math.random() * 2;
  return new Promise(done => { setTimeout(() => done(!signal?.aborted), s * 1000); });
}
