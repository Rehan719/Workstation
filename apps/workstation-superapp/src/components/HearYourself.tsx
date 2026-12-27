import React, { useEffect, useRef, useState } from 'react';

//  W1775 (merged round M29; P5.17 clause 2, the restart's round R6) - HEAR YOURSELF, ON THIS DEVICE ONLY.
//  Beside the reference player a learner may record their own recitation, play it back and discard it. The microphone
//  is asked for at the click on Start and at no other moment; the sound is kept in this component's memory as one
//  Blob, never written to browser storage, a cache or the network, and dropped on Discard and when the card closes.
//  W1951 (P6.16 clauses 1-2): where the server opens recitation scoring for the account signed in, the take is also
//  handed to the page (onTake), which sends it to this platform's own machine only when the learner presses Send;
//  this file itself still sends nothing.
//  An on-device level meter (the browser's AnalyserNode, the root mean square of the samples) offers the next word of
//  the text shown after a set quiet: no speech model, no transcription, no comparison with the reference or with
//  anything else, and nothing assesses it. The sentence shown is the server's (GET /api/v1/qep/device-features), and
//  the component is drawn only where that answer opens hold H27 (the Owner's review accounts; held from the public).
//  This is the one file of the app that may use the microphone for the Quran platform (test_w717, changed on purpose).
//  G49 (FU-2140): where the page hands it onShare (the studio does only where the circle's own answer opens the
//  recording share, lib/circleRecordingShare.ts), a "Share this recording with my educator" button beside the take hands
//  that one take to the page at the learner's click, and says the server's sentence back; this file still sends nothing.

//  the quiet that offers the next word, and the level below which a moment counts as quiet (RMS of samples in -1..1)
export const QUIET_MS = 2500;
export const QUIET_LEVEL = 0.02;
const METER_EVERY_MS = 100;

type Phase = 'idle' | 'asking' | 'recording' | 'recorded';

export const HearYourself: React.FC<{ said: string; words?: string[]; quietMs?: number; onTake?: (take: Blob | null) => void; onBusy?: (busy: boolean) => void; onShare?: (take: Blob) => Promise<string> }> = ({ said, words = [], quietMs = QUIET_MS, onTake, onBusy, onShare }) => {
  const [phase, setPhase] = useState<Phase>('idle');
  const [refusal, setRefusal] = useState('');
  const [take, setTake] = useState<string | null>(null);          // an object URL of the Blob in memory, or none
  const [level, setLevel] = useState(0);
  const [offerNext, setOfferNext] = useState(false);
  const [cue, setCue] = useState(-1);
  const [sharing, setSharing] = useState(false);              // G49 (FU-2140) - one take at a time
  const [shareSaid, setShareSaid] = useState('');
  const stream = useRef<MediaStream | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const parts = useRef<Blob[]>([]);
  const blob = useRef<Blob | null>(null);
  const meter = useRef<{ ctx: AudioContext; timer: number } | null>(null);
  const takeRef = useRef<string | null>(null);
  //  review 1: whether the card is still open, so a microphone granted or a take made after it closed is let go
  const closed = useRef(false);

  const stopMeter = () => {
    const m = meter.current;
    meter.current = null;
    if (!m) return;
    window.clearInterval(m.timer);
    void m.ctx.close();                                       // closed once: the meter is taken off first
  };
  const release = () => {
    stopMeter();
    stream.current?.getTracks().forEach(t => t.stop());       // the microphone is let go the moment it is not needed
    stream.current = null;
  };
  const drop = () => {
    if (takeRef.current) URL.revokeObjectURL(takeRef.current);
    takeRef.current = null;
    blob.current = null;
    parts.current = [];
    setTake(null);
    setShareSaid('');
    onTake?.(null);                                           // W1951 - the page holds no take either
  };
  //  the card closed: whatever was recorded goes with it, and the microphone is let go
  useEffect(() => { closed.current = false; return () => {
    closed.current = true;
    if (recorder.current && recorder.current.state !== 'inactive') recorder.current.stop();
    recorder.current = null;
    release();
    drop();
  }; }, []);
  //  W1918 review 2 - the page is told while the microphone is asked for, a recording is made or a take is held (and
  //  that it is over when the card closes), so a teaching view beside it can close: a yes or no, never the sound
  useEffect(() => { onBusy?.(phase !== 'idle'); return () => onBusy?.(false); }, [phase, onBusy]);

  const watchLevel = (s: MediaStream) => {
    const Ctx = (window as any).AudioContext || (window as any).webkitAudioContext;
    if (!Ctx) return;                                         // no meter in this browser: nothing is offered by it
    const ctx: AudioContext = new Ctx();
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 1024;
    ctx.createMediaStreamSource(s).connect(analyser);
    const samples = new Float32Array(analyser.fftSize);
    let quietSince = Date.now();
    const timer = window.setInterval(() => {
      analyser.getFloatTimeDomainData(samples);
      let sum = 0;
      for (let i = 0; i < samples.length; i++) sum += samples[i] * samples[i];
      const rms = Math.sqrt(sum / samples.length);
      setLevel(rms);
      if (rms >= QUIET_LEVEL) { quietSince = Date.now(); return; }
      if (Date.now() - quietSince >= quietMs) setOfferNext(true);
    }, METER_EVERY_MS);
    meter.current = { ctx, timer };
  };

  const start = async () => {
    setRefusal(''); drop(); setOfferNext(false); setCue(-1);
    const md = navigator.mediaDevices;
    if (!md || typeof md.getUserMedia !== 'function' || typeof (window as any).MediaRecorder !== 'function') {
      setRefusal('This browser offers no microphone recording, so nothing was recorded.');
      return;
    }
    setPhase('asking');
    let s: MediaStream;
    try {
      s = await md.getUserMedia({ audio: true, video: false });
    } catch (e) {
      const name = (e as { name?: string })?.name;
      setRefusal(name === 'NotAllowedError' || name === 'SecurityError'
        ? 'The microphone was not allowed, so nothing was recorded. You can allow it in your browser and press Start again.'
        : `The microphone could not be opened (${name || 'unknown reason'}), so nothing was recorded.`);
      setPhase('idle');
      return;
    }
    if (closed.current) { s.getTracks().forEach(t => t.stop()); return; }   // review 1: the card closed while asking
    stream.current = s;
    const rec = new MediaRecorder(s);
    recorder.current = rec;
    parts.current = [];
    rec.ondataavailable = (ev: BlobEvent) => { if (ev.data && ev.data.size > 0) parts.current.push(ev.data); };
    rec.onstop = () => {
      release();
      if (closed.current) { parts.current = []; return; }   // review 1: the card closed: no take is made
      const b = new Blob(parts.current, { type: rec.mimeType || 'audio/webm' });
      parts.current = [];
      blob.current = b;
      onTake?.(b);                                            // W1951 - sent only if the learner presses Send
      const url = URL.createObjectURL(b);
      takeRef.current = url;
      setTake(url);
      setPhase('recorded');
    };
    rec.start();
    watchLevel(s);
    setPhase('recording');
  };
  const stop = () => {
    setOfferNext(false);
    if (recorder.current && recorder.current.state !== 'inactive') recorder.current.stop();
    recorder.current = null;
  };
  const discard = () => { drop(); setPhase('idle'); setOfferNext(false); setCue(-1); };
  //  G49 (FU-2140) - the one take in memory handed to the page at this click, once; the page sends it, not this file
  const shareIt = async () => {
    const b = blob.current;
    if (!b || !onShare || sharing) return;
    setSharing(true); setShareSaid('');
    //  the page's share answers in the server's words, a refusal included (lib/circleRecordingShare.ts never rejects)
    setShareSaid(await onShare(b));
    setSharing(false);
  };
  const nextWord = () => { setCue(c => Math.min(c + 1, words.length - 1)); setOfferNext(false); };

  return (
    <div data-testid="hear-yourself" className="mt-2 p-2 rounded-lg border border-subtle bg-overlay/60">
      <span hidden data-hold="H27" />{/* G81 - HoldMark written out: this file imports nothing of the app */}
      <p className="text-xs font-semibold text-ink-muted mb-1">Hear yourself</p>
      <p data-testid="hear-yourself-said" className="text-xs text-ink-muted mb-2">{said}</p>
      <div className="flex flex-wrap gap-1.5 items-center">
        {phase !== 'recording' && (
          <button type="button" data-testid="hear-yourself-start" onClick={() => void start()} disabled={phase === 'asking'}
            className="text-xs font-black uppercase px-2 py-0.5 rounded border border-accent/40 text-accent hover:bg-accent/10">Start recording myself</button>
        )}
        {phase === 'recording' && (
          <button type="button" data-testid="hear-yourself-stop" onClick={stop}
            className="text-xs font-black uppercase px-2 py-0.5 rounded border border-strong text-ink-secondary">Stop</button>
        )}
        {phase === 'recording' && (
          <span data-testid="hear-yourself-level" aria-label="Sound level, measured on this device" role="meter" aria-valuemin={0} aria-valuemax={1}
            aria-valuenow={Math.min(1, Number(level.toFixed(2)))} className="inline-block w-16 h-1.5 bg-surface-raised rounded">
            <span className="block h-1.5 bg-accent rounded" style={{ width: `${Math.min(100, Math.round(level * 400))}%` }} />
          </span>
        )}
        {offerNext && words.length > 0 && cue < words.length - 1 && (
          <button type="button" data-testid="hear-yourself-next-word" onClick={nextWord}
            className="text-xs font-black uppercase px-2 py-0.5 rounded border border-info/40 text-info">Show the next word</button>
        )}
        {take && (
          <>
            <audio data-testid="hear-yourself-replay" controls src={take} className="h-7" aria-label="Your own recording, played from this tab" />
            <button type="button" data-testid="hear-yourself-discard" onClick={discard}
              className="text-xs font-black uppercase px-2 py-0.5 rounded border border-danger/40 text-danger">Discard</button>
            {onShare && (
              <button type="button" data-testid="hear-yourself-share" onClick={() => void shareIt()} disabled={sharing}
                className="text-xs font-black uppercase px-2 py-0.5 rounded border border-info/40 text-info">Share this recording with my educator</button>
            )}
          </>
        )}
      </div>
      {cue >= 0 && words[cue] && (
        <>
          {/* W1826 (M40, P5.17 clause 6) - the cue hidden from assistive technology, labelled by its place in the verse */}
          <span className="sr-only" data-testid="arabic-label">The cue, word {cue + 1} of {words.length} of the verse under review, from its sourced edition, is not read aloud here by a synthesised voice; to hear it, a human reciter's recitation plays with "Listen to a reference recitation".</span>
          <p data-testid="hear-yourself-cue" aria-hidden="true" lang="ar" className="mt-1 text-sm text-white font-arabic verse-text" dir="rtl">{words[cue]}</p>
        </>
      )}
      {shareSaid && <p role="status" data-testid="hear-yourself-share-said" className="mt-1 text-xs text-ink-secondary">{shareSaid}</p>}
      {refusal && <p role="alert" data-testid="hear-yourself-refusal" className="mt-1 text-xs text-warn">{refusal}</p>}
    </div>
  );
};

export default HearYourself;
