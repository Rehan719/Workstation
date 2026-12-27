import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { apiJson, errorMessage } from '../../lib/api';
import type { DeviceHold } from '../../lib/deviceHold';
import { forgetOwnRecord, keepForOffline, keepOwnRecord, offlineKept, offlineSupported, readOwnRecord, removeOfflineCopy, syncOwnRecordWhenOnline } from '../../lib/offlinePack';

//  W1776 (merged round M29; P5.17) - THE OFFER, on the Quran platform's studio only (hold H27). "Keep the
//  text for offline use" registers the worker that keeps the licensed text (lib/offlinePack.ts, public/sw.js); with the
//  learner's religious-data opt-in standing (optedIn true), the record the progress route answered for them is kept too, encrypted,
//  and shown read-only when the progress cannot be read. "Remove the offline copy" deletes all of it. The sentence is
//  the server's.
//  G81 (FU-2126) - `open` is hold H27's answer as the server gave it now (null when it was not reached and the offer is drawn
//  from the answer kept with the record): it is sealed with the record, so the offer can be drawn offline for a day.
export const OfflinePackOffer: React.FC<{
  uid: string | null; said: string; optedIn: boolean | null; progress: unknown | null; progressUnread: boolean;
  onCopy: (record: any, keptAt: string) => void; open?: DeviceHold | null;
}> = ({ uid, said, optedIn, progress, progressUnread, onCopy, open }) => {
  const [kept, setKept] = useState(false);
  const [msg, setMsg] = useState('');
  const [copyAt, setCopyAt] = useState('');

  useEffect(() => {
    if (!offlineSupported()) return;
    offlineKept().then(setKept).catch(e => setMsg(`Whether an offline copy is kept could not be read: ${errorMessage(e)}`));
  }, []);
  //  the learner's own record, kept while the copy is on and their opt-in stands; forgotten once it does not
  useEffect(() => {
    if (!kept || !uid) return;
    if (optedIn === false) { void forgetOwnRecord(); return; }     // the opt-in does not stand: nothing is kept
    if (optedIn === true && progress && !copyAt) keepOwnRecord(uid, progress, open ?? undefined).catch(e => setMsg(`Your record was not kept for offline reading: ${errorMessage(e)}`));
  }, [kept, uid, optedIn, progress, copyAt, open]);
  //  G47 (W1903, P6.2 clause 6) - background sync: back online, the learner's own record is read again and kept,
  //  encrypted, for this account only, while the copy is kept and the opt-in stands; nothing is sent from the device
  useEffect(() => {
    if (!kept || !uid || optedIn !== true) return undefined;
    return syncOwnRecordWhenOnline(uid, () => apiJson(`/api/v1/qep/hifz/progress/${encodeURIComponent(uid)}`),
      at => { setCopyAt(''); setMsg(`Back online: your own record was read again and kept on this device at ${at}.`); });
  }, [kept, uid, optedIn]);
  //  the progress could not be read (offline): the kept copy, if it is this account's, read-only. Offline the opt-in
  //  cannot be asked (null): the copy was kept only under it, and is read; an opt-in known withdrawn reads nothing
  useEffect(() => {
    if (!kept || !uid || optedIn === false || !progressUnread) return;
    readOwnRecord(uid).then(c => { if (c) { setCopyAt(c.kept_at); onCopy(c.record, c.kept_at); } })
      .catch(e => setMsg(`The offline copy of your record could not be read: ${errorMessage(e)}`));
  }, [kept, uid, optedIn, progressUnread]);

  const keep = async () => {
    setMsg('');
    try { await keepForOffline(); setKept(true); setMsg('The text you read from now on is kept on this device for offline use, where it may be kept.'); }
    catch (e) { setMsg(errorMessage(e)); }
  };
  const remove = async () => {
    setMsg('');
    try { await removeOfflineCopy(); setKept(false); setCopyAt(''); setMsg('The offline copy was removed from this device.'); }
    catch (e) { setMsg(errorMessage(e)); }
  };

  if (!offlineSupported()) return null;
  return (
    <div data-testid="qep-offline" className="p-3 rounded-xl border border-subtle bg-overlay/40">
      <HoldMark id="H27" />
      <p data-testid="qep-offline-said" className="text-xs text-ink-muted mb-2">{said}</p>
      {!kept ? (
        <button type="button" data-testid="qep-offline-keep" onClick={() => void keep()}
          className="text-xs font-black uppercase px-2 py-0.5 rounded border border-accent/40 text-accent hover:bg-accent/10">Keep the text for offline use</button>
      ) : (
        <button type="button" data-testid="qep-offline-remove" onClick={() => void remove()}
          className="text-xs font-black uppercase px-2 py-0.5 rounded border border-subtle text-ink-secondary">Remove the offline copy</button>
      )}
      {copyAt && (
        <p data-testid="qep-offline-copy" className="mt-1 text-xs text-warn">
          Shown from the copy of your record kept on this device at {copyAt}, read-only. A review or a trouble spot you mark now is kept on this device, encrypted, and sent once when you are back online under this same sign-in; no other change is kept.
        </p>
      )}
      {msg && <p data-testid="qep-offline-message" className="mt-1 text-xs text-ink-muted">{msg}</p>}
    </div>
  );
};

export default OfflinePackOffer;
