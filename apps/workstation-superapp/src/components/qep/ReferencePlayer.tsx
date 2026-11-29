import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

//  W717 (OWNER RULING 2026-10-13) - a REFERENCE recitation to listen to, the words lighting as it plays. Fetched only
//  when asked for, played from the publisher's own address and never stored. Nothing here listens to the learner, and
//  nothing here assesses anyone.
//  W1774 (merged round M24; P5.17, FU-1925, the restart's round R5) - ONE PLAYER, on the review card and on the
//  hidden-verse card. Beside it, the reciter's name and the riwayah as the publisher states it (or "not declared"), the
//  credit naming the reciter; the words light only when the server found the publisher's timings are for the text shown,
//  word for word (never by their count), and otherwise the server's own sentence says why nothing lights; a playback
//  speed for a human reciter's recording only. On the hidden-verse card no text is given to it, so playing reveals
//  nothing: it lights nothing and shows no word.
type ListenVerse = { verse_key: string; from_ms: number; to_ms: number; words: { word: number; from_ms: number; to_ms: number }[] };
type Listen = {
  audio_url: string; reciter_id: number; credit?: string; environment?: string; assessed_basis?: string; play_notice?: string; verses: ListenVerse[];
  timings_text?: { verse_key: string; matches: boolean; said: string }; human_recitation?: boolean; human_recitation_basis?: string;
};
type Reciter = { id: number; name: string; riwayah?: string | null };
//  the speeds a learner may choose (0.75x to 1.25x), applied by the browser's playbackRate: nothing is re-recorded
const SPEEDS = [0.75, 0.85, 1, 1.1, 1.25];

export const ReferencePlayer: React.FC<{ verseRef: string; shownWords?: string[] | null; onLit?: (i: number | null) => void }> = ({ verseRef, shownWords = null, onLit }) => {
  const [busy, setBusy] = useState(false);
  const [reciters, setReciters] = useState<Reciter[] | null>(null);
  const [reciterId, setReciterId] = useState<number | null>(null);
  const [listen, setListen] = useState<Listen | null>(null);
  const [listenRefusal, setListenRefusal] = useState('');
  const [speed, setSpeed] = useState(1);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  //  W1073's rule: an answer is said only under the verse it was asked for
  const asked = useRef(verseRef);
  useEffect(() => { asked.current = verseRef; setListen(null); setListenRefusal(''); onLit?.(null); }, [verseRef]);
  const listenVerse = listen ? listen.verses.find(v => v.verse_key === verseRef) ?? null : null;
  const timings = listen?.timings_text && listen.timings_text.verse_key === verseRef ? listen.timings_text : null;
  //  the words light ONLY when the server found the publisher's timings are for the text shown, word for word
  const wordsLight = !!listenVerse && !!shownWords && timings?.matches === true;
  const reciter = reciters?.find(r => r.id === (listen?.reciter_id ?? reciterId)) ?? null;
  const reciterName = reciter?.name ?? (listen ? `reciter ${listen.reciter_id}` : '');
  const startListening = async (chosen?: number) => {
    const forRef = verseRef;
    setBusy(true); setListenRefusal(''); onLit?.(null);
    try {
      let list = reciters;
      if (!list) {
        list = ((await apiJson('/api/v1/qep/recitation/reciters')).reciters ?? []) as Reciter[];
        setReciters(list);
      }
      //  the default is chosen by the publisher's own name for the reciter, never by a number typed here
      const id = chosen ?? reciterId ?? (list.find(r => /husar/i.test(r.name)) ?? list[0])?.id;
      if (id == null) { setListen(null); setListenRefusal('The publisher lists no reciter, so nothing can be played.'); setBusy(false); return; }
      setReciterId(id);
      const [ls, la] = forRef.split(':');
      const heard = await apiJson(`/api/v1/qep/recitation/audio/${ls}?reciter_id=${id}&verse=${la}`);
      if (asked.current === forRef) setListen(heard);
    } catch (e) { if (asked.current === forRef) { setListen(null); setListenRefusal(errorMessage(e)); } }
    setBusy(false);
  };
  const onAudioReady = () => {
    const a = audioRef.current;
    if (!a || !listenVerse) return;
    a.currentTime = listenVerse.from_ms / 1000;
    if (listen?.human_recitation === true) a.playbackRate = speed;
  };
  //  found by driving it: after the verse ended, play did nothing, because the position was already past
  //  the verse. Play always begins the verse again unless it is part-way through it.
  const onAudioPlay = () => {
    const a = audioRef.current;
    if (!a || !listenVerse) return;
    const ms = a.currentTime * 1000;
    if (ms < listenVerse.from_ms || ms >= listenVerse.to_ms - 50) a.currentTime = listenVerse.from_ms / 1000;
  };
  const onAudioTime = () => {
    const a = audioRef.current;
    if (!a || !listenVerse) return;
    const ms = a.currentTime * 1000;
    if (ms >= listenVerse.to_ms) { a.pause(); onLit?.(null); return; }   // one verse, then it stops
    if (!wordsLight) return;
    const i = listenVerse.words.findIndex(w => ms >= w.from_ms && ms < w.to_ms);
    onLit?.(i >= 0 ? i : null);
  };
  const chooseSpeed = (v: number) => { setSpeed(v); if (audioRef.current) audioRef.current.playbackRate = v; };

  return (
    <div data-testid="listen-reference" className="mb-2">
      <button type="button" onClick={() => startListening()} disabled={busy}
        className="text-[9px] font-bold text-sky-400 hover:text-sky-300 underline underline-offset-2">
        {busy ? 'Fetching…' : 'Listen to a reference recitation'}
      </button>
      {reciters && reciters.length > 1 && (
        <select aria-label="Reciter" value={reciterId ?? ''} onChange={e => startListening(Number(e.target.value))}
          className="ml-2 text-[9px] bg-slate-900 border border-slate-800 rounded text-slate-300">
          {reciters.map(r => <option key={r.id} value={r.id}>{r.name}</option>)}
        </select>
      )}
      {listenRefusal && <p data-testid="listen-refusal" className="text-[9px] text-amber-300/90 mt-1">{listenRefusal}</p>}
      {listen && !listenVerse && (
        <p data-testid="listen-no-timing" className="text-[9px] text-amber-300/90 mt-1">
          The publisher gives no timing for {verseRef}, so this verse cannot be played by itself.
        </p>
      )}
      {listen && listenVerse && (
        <>
          {/* W1746 (M14) - before play, beside the player: what pressing play loads and who sees the address */}
          <p data-testid="listen-play-notice" className="text-[9px] text-amber-200/90 mt-1">{listen.play_notice}</p>
          {/* W1774 - the reciter, and the riwayah only as the publisher states it */}
          <p data-testid="listen-reciter" className="text-[9px] text-slate-300 mt-1">
            Recited by {reciterName} · riwayah {reciter?.riwayah ? `${reciter.riwayah}, as the publisher states it` : 'not declared by the publisher'}
          </p>
          <audio ref={audioRef} src={listen.audio_url} controls preload="none" aria-label={`Reference recitation of ${verseRef} by ${reciterName}`}
            onLoadedMetadata={onAudioReady} onPlay={onAudioPlay} onTimeUpdate={onAudioTime} className="mt-1 w-full h-8" />
          {listen.human_recitation === true && (
            <label className="text-[9px] text-slate-400 mt-1 flex items-center gap-1" title={listen.human_recitation_basis}>
              Playback speed
              <select aria-label="Playback speed" data-testid="listen-speed" value={speed} onChange={e => chooseSpeed(Number(e.target.value))}
                className="text-[9px] bg-slate-900 border border-slate-800 rounded text-slate-300">
                {SPEEDS.map(s => <option key={s} value={s}>{s}x</option>)}
              </select>
            </label>
          )}
          {timings && !timings.matches && <p data-testid="listen-timings-differ" className="text-[9px] text-amber-300/90 mt-1">{timings.said}</p>}
          <p data-testid="listen-basis" className="text-[9px] text-slate-500 mt-1">
            {reciterName} · {listen.credit}{listen.environment ? ` · ${listen.environment} service` : ''} · {listen.assessed_basis}
          </p>
        </>
      )}
      {/* the player ends here */}
    </div>
  );
};
