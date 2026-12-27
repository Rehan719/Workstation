import { useSyncExternalStore } from 'react';

//  G191 (W3535, FU-3541) - THE FONT THE PLATFORM CARRIES FOR THE QUR'AN'S TEXT, and whether this page has it. The file is the
//  maker's own (assets/fonts), served by our own server only. Its version stands in the family's name (index.css), so a copy
//  of another version on the device is never taken for it. The state is what the browser itself says of the file: 'drawn' only
//  once it has loaded; waiting, failed, or a browser that cannot say, is 'not', and the page then says what a device may do.
export const VERSE_FONT = 'Scheherazade New 4.500';

let drawn = false;
let asked = false;
const heard = new Set<() => void>();

export function askVerseFont(): void {
  if (asked || typeof document === 'undefined' || !document.fonts?.load) return;
  asked = true;
  document.fonts.load(`1em "${VERSE_FONT}"`).then(faces => {
    drawn = faces.length > 0 && faces.every(f => f.status === 'loaded');
    heard.forEach(f => f());
  }, () => { /* not loaded: the state stays 'not', and the page says so */ });
}

const listen = (f: () => void) => { heard.add(f); askVerseFont(); return () => { heard.delete(f); }; };
//  asked for as soon as a page that draws verses opens, before the text itself has come, so the verse seldom waits for it
export const useVerseFont = (): 'drawn' | 'not' => (useSyncExternalStore(listen, () => drawn, () => false) ? 'drawn' : 'not');
