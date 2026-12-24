import React, { useEffect, useRef, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { apiJson, errorMessage } from '../../lib/api';
import { readExtras, loopAllowed, type ExtrasHold } from '../../lib/memorisationExtras';   // W1908 (P6.4)

//  W717 (OWNER RULING 2026-10-13) - a REFERENCE recitation to listen to, the words lighting as it plays. Fetched only
//  when asked for, played from the publisher's own address and never stored. Nothing here listens to the learner, and
//  nothing here assesses anyone.
//  W1774 (merged round M24; P5.17, FU-1925, the restart's round R5) - ONE PLAYER, on the review card and on the
//  hidden-verse card. Beside it, the reciter's name and the riwayah as the publisher states it (or "not declared"), the
//  credit naming the reciter; the words light only when the server found the publisher's timings are for the text shown,
//  word for word (never by their count), and otherwise the server's own sentence says why nothing lights; a playback
//  speed for a human reciter's recording only. On the hidden-verse card no text is given to it, so playing reveals
//  nothing: it lights nothing and shows no word.
//  W1908 (P6.4 clause 2) - A SEGMENT AND A LOOP, held (the memorisation extras' hold) and offered only where the
//  publisher's register row permits playing a fetched recitation again, for a human reciter's recording: a word range
//  of this verse (only when the timings were checked for the text shown) or a run of verses by their keys, played a
//  chosen number of times from this page's audio element. Otherwise the controls are shown disabled with the
//  server's sentence. Nothing of the audio is kept: no store, cache or browser storage is touched here.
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
  const [extras, setExtras] = useState<ExtrasHold | null>(null);
  const [loops, setLoops] = useState(1);
  const [fromWord, setFromWord] = useState(0);
  const [toWord, setToWord] = useState<number | null>(null);
  const [untilKey, setUntilKey] = useState('');
  const playsLeft = useRef(1);
  //  W1073's rule: an answer is said only under the verse it was asked for
  const asked = useRef(verseRef);
  useEffect(() => { asked.current = verseRef; setListen(null); setListenRefusal(''); onLit?.(null); setFromWord(0); setToWord(null); setUntilKey(''); setLoops(1); }, [verseRef]);
  const listenVerse = listen ? listen.verses.find(v => v.verse_key === verseRef) ?? null : null;
  const timings = listen?.timings_text && listen.timings_text.verse_key === verseRef ? listen.timings_text : null;
  //  the words light ONLY when the server found the publisher's timings are for the text shown, word for word
  const wordsLight = !!listenVerse && !!shownWords && timings?.matches === true;
  const reciter = reciters?.find(r => r.id === (listen?.reciter_id ?? reciterId)) ?? null;
  const reciterName = reciter?.name ?? (listen ? `reciter ${listen.reciter_id}` : '');
  //  W1908 - the part played: the whole verse unless a permitted segment is chosen
  const mayLoop = loopAllowed(extras, listen?.human_recitation);
  const [vs, va] = verseRef.split(':').map(Number);
  const laterVerses = listen ? listen.verses.filter(v => { const [s, a] = v.verse_key.split(':').map(Number); return s === vs && a > va; })
    .slice(0, Math.max(0, (extras?.loop?.most_verses ?? 1) - 1)) : [];
  const untilVerse = mayLoop && untilKey ? laterVerses.find(v => v.verse_key === untilKey) ?? null : null;
  const segWords = mayLoop && wordsLight && !untilVerse && listenVerse && listenVerse.words.length ? listenVerse.words : null;
  const lastWord = segWords ? segWords.length - 1 : 0;
  const segFrom = !listenVerse ? 0 : segWords ? segWords[Math.min(fromWord, lastWord)].from_ms : listenVerse.from_ms;
  const segTo = !listenVerse ? 0 : untilVerse ? untilVerse.to_ms
    : segWords ? segWords[Math.max(Math.min(toWord ?? lastWord, lastWord), Math.min(fromWord, lastWord))].to_ms : listenVerse.to_ms;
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
      const held = await readExtras();                 // W1908 - the hold and the row's decision, read with the answer
      if (asked.current === forRef) setExtras(held);
    } catch (e) { if (asked.current === forRef) { setListen(null); setListenRefusal(errorMessage(e)); } }
    setBusy(false);
  };
  const onAudioReady = () => {
    const a = audioRef.current;
    if (!a || !listenVerse) return;
    a.currentTime = segFrom / 1000;
    if (listen?.human_recitation === true) a.playbackRate = speed;
  };
  //  found by driving it: after the verse ended, play did nothing, because the position was already past
  //  the verse. Play always begins the verse again unless it is part-way through it.
  const onAudioPlay = () => {
    const a = audioRef.current;
    if (!a || !listenVerse) return;
    const ms = a.currentTime * 1000;
    //  W1908 - a play from the segment's start (or from outside it) counts the chosen number of plays afresh
    if (ms < segFrom + 50 || ms >= segTo - 50) playsLeft.current = mayLoop ? loops : 1;
    if (ms < segFrom || ms >= segTo - 50) a.currentTime = segFrom / 1000;
  };
  const onAudioTime = () => {
    const a = audioRef.current;
    if (!a || !listenVerse) return;
    const ms = a.currentTime * 1000;
    if (ms >= segTo) {
      //  W1908 - played again only where the row permits it, the chosen number of times; otherwise once, then it stops
      if (mayLoop && playsLeft.current > 1) { playsLeft.current -= 1; a.currentTime = segFrom / 1000; return; }
      a.pause(); onLit?.(null); return;
    }
    if (!wordsLight) return;
    const i = listenVerse.words.findIndex(w => ms >= w.from_ms && ms < w.to_ms);
    onLit?.(i >= 0 ? i : null);
  };
  const chooseSpeed = (v: number) => { setSpeed(v); if (audioRef.current) audioRef.current.playbackRate = v; };

  return (
    <div data-testid="listen-reference" className="mb-2">
      <HoldMark id="H08" />
      <button type="button" onClick={() => startListening()} disabled={busy}
        className="text-xs font-bold text-info hover:text-info underline underline-offset-2">
        {busy ? 'Fetching…' : 'Listen to a reference recitation'}
      </button>
      {reciters && reciters.length > 1 && (
        <select aria-label="Reciter" value={reciterId ?? ''} onChange={e => startListening(Number(e.target.value))}
          className="ml-2 text-xs bg-surface border border-subtle rounded text-ink-secondary">
          {reciters.map(r => <option key={r.id} value={r.id}>{r.name}</option>)}
        </select>
      )}
      {listenRefusal && <p data-testid="listen-refusal" className="text-xs text-warn mt-1">{listenRefusal}</p>}
      {listen && !listenVerse && (
        <p data-testid="listen-no-timing" className="text-xs text-warn mt-1">
          The publisher gives no timing for {verseRef}, so this verse cannot be played by itself.
        </p>
      )}
      {listen && listenVerse && (
        <>
          {/* W1746 (M14) - before play, beside the player: what pressing play loads and who sees the address */}
          <p data-testid="listen-play-notice" className="text-xs text-warn mt-1">{listen.play_notice}</p>
          {/* W1774 - the reciter, and the riwayah only as the publisher states it */}
          <p data-testid="listen-reciter" className="text-xs text-ink-secondary mt-1">
            Recited by {reciterName} · riwayah {reciter?.riwayah ? `${reciter.riwayah}, as the publisher states it` : 'not declared by the publisher'}
          </p>
          <audio ref={audioRef} src={listen.audio_url} controls preload="none" aria-label={`Reference recitation of ${verseRef} by ${reciterName}`}
            onLoadedMetadata={onAudioReady} onPlay={onAudioPlay} onTimeUpdate={onAudioTime} className="mt-1 w-full h-8" />
          {listen.human_recitation === true && (
            <label className="text-xs text-ink-muted mt-1 flex items-center gap-1" title={listen.human_recitation_basis}>
              Playback speed
              <select aria-label="Playback speed" data-testid="listen-speed" value={speed} onChange={e => chooseSpeed(Number(e.target.value))}
                className="text-xs bg-surface border border-subtle rounded text-ink-secondary">
                {SPEEDS.map(s => <option key={s} value={s}>{s}x</option>)}
              </select>
            </label>
          )}
          {extras?.open === true && listen.human_recitation === true && (
            <fieldset data-testid="listen-loop" disabled={!mayLoop} aria-label="Segment and loop"
              className="text-xs text-ink-muted mt-1 flex flex-wrap items-center gap-1 border border-subtle rounded p-1">
              {segWords && (
                <>
                  <label>From word
                    <select aria-label="From word" data-testid="listen-from-word" value={fromWord} onChange={e => setFromWord(Number(e.target.value))}
                      className="ml-1 text-xs bg-surface border border-subtle rounded text-ink-secondary">
                      {segWords.map((w, i) => <option key={w.word} value={i}>{i + 1}</option>)}
                    </select>
                  </label>
                  <label>to word
                    <select aria-label="To word" data-testid="listen-to-word" value={toWord ?? lastWord} onChange={e => setToWord(Number(e.target.value))}
                      className="ml-1 text-xs bg-surface border border-subtle rounded text-ink-secondary">
                      {segWords.map((w, i) => <option key={w.word} value={i}>{i + 1}</option>)}
                    </select>
                  </label>
                </>
              )}
              <label>Through verse
                <select aria-label="Through verse" data-testid="listen-until" value={untilKey} onChange={e => setUntilKey(e.target.value)}
                  className="ml-1 text-xs bg-surface border border-subtle rounded text-ink-secondary">
                  <option value="">{verseRef} only</option>
                  {laterVerses.map(v => <option key={v.verse_key} value={v.verse_key}>{v.verse_key}</option>)}
                </select>
              </label>
              <label>Times to play
                <select aria-label="Times to play" data-testid="listen-loops" value={mayLoop ? loops : 1} onChange={e => setLoops(Number(e.target.value))}
                  className="ml-1 text-xs bg-surface border border-subtle rounded text-ink-secondary">
                  {Array.from({ length: extras.loop?.most_loops ?? 1 }, (_, i) => i + 1).map(n => <option key={n} value={n}>{n}</option>)}
                </select>
              </label>
              <span data-testid="listen-loop-said" className="basis-full text-warn">{extras.loop?.said}</span>
            </fieldset>
          )}
          {timings && !timings.matches && <p data-testid="listen-timings-differ" className="text-xs text-warn mt-1">{timings.said}</p>}
          <p data-testid="listen-basis" className="text-xs text-ink-muted mt-1">
            {reciterName} · {listen.credit}{listen.environment ? ` · ${listen.environment} service` : ''} · {listen.assessed_basis}
          </p>
        </>
      )}
      {/* the player ends here */}
    </div>
  );
};
