// FU-2918 (merged round G71; P6.13 clause 2) - THE CHIEF'S INSTRUCTION BY VOICE, HEARD ON THIS PLATFORM ONLY. The Board
// of Directors' and the entity cockpit's Chief instruction fields take a voice as the AI CEO chat does (W1923): at the
// person's click it records, makes a 16 kHz mono WAV in this tab (lib/wav.ts), and posts it to /api/v1/describe/voice,
// where the platform's LOCAL transcriber hears it and the recording is not kept. The browser's own speech recognition is
// never used here (a browser may send the voice to its maker). Where no local transcriber is installed the button says
// so and does not listen. The words heard are appended to the field for the person to read and send: nothing is sent
// by voice alone. Arabic is not taken by voice (the server refuses it, and words holding Arabic script are not entered).
import React, { useEffect, useRef, useState } from 'react';
import axios from 'axios';
import { Mic, Square } from 'lucide-react';
import { blobToWav } from '../lib/wav';
import { heardArabic } from './DictateButton';
import { axiosDetail } from '../lib/api';

export const LOCAL_VOICE_CHECKING = 'Voice: checking whether a local transcriber is installed…';
export const LOCAL_VOICE_OFF = 'Voice: no local transcriber is installed here, so this does not listen. Type the instruction instead.';
export const LOCAL_VOICE_UNCHECKED = 'Voice: could not be checked, so it does not listen.';
export const LOCAL_VOICE_ON = 'Voice: heard on this platform by its local transcriber; the recording is not kept.';
export const LOCAL_VOICE_ARABIC = 'Nothing was entered: the Chief\'s instruction does not take Arabic by voice. Type the words instead.';
export const LOCAL_VOICE_HEARD = 'Heard by the local transcriber; check the words, then issue the instruction.';
export const VOICE_ROUTE = '/api/v1/describe/voice';

interface Props { onTranscript: (text: string) => void; testId: string; label?: string }

export const LocalVoiceButton: React.FC<Props> = ({ onTranscript, testId, label = 'Speak the instruction' }) => {
  const [on, setOn] = useState<boolean | null>(null);
  const [said, setSaid] = useState(LOCAL_VOICE_CHECKING);
  const [recording, setRecording] = useState(false);
  const recRef = useRef<any>(null);

  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const r = await fetch('/api/v1/describe/engines');
        const d = r.ok ? await r.json() : null;
        const t = (d?.engines?.audio ?? []).find((e: any) => e?.reads === 'the words spoken');
        if (!live) return;
        if (!t) { setOn(false); setSaid(LOCAL_VOICE_UNCHECKED); return; }
        setOn(t.state === 'installed');
        setSaid(t.state === 'installed' ? LOCAL_VOICE_ON : LOCAL_VOICE_OFF);
      } catch { if (live) { setOn(false); setSaid(LOCAL_VOICE_UNCHECKED); } }
    })();
    return () => { live = false; };
  }, []);

  const toggle = async () => {
    if (recording) { recRef.current?.stop(); return; }
    if (!on) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const MR: any = (window as any).MediaRecorder;
      const rec = new MR(stream);
      const chunks: Blob[] = [];
      rec.ondataavailable = (ev: any) => { if (ev.data?.size) chunks.push(ev.data); };
      rec.onstop = async () => {
        stream.getTracks().forEach((tr: any) => tr.stop());
        setRecording(false);
        try {
          const wav = await blobToWav(new Blob(chunks, { type: rec.mimeType || 'audio/webm' }));
          chunks.length = 0;                               // the recording is not kept in the page either
          const fd = new FormData();
          fd.append('file', wav, 'voice.wav');
          const r = await axios.post(VOICE_ROUTE, fd);
          const text = String(r.data?.text ?? '');
          if (heardArabic(text)) { setSaid(LOCAL_VOICE_ARABIC); return; }
          if (text.trim()) onTranscript(text.trim());
          setSaid(LOCAL_VOICE_HEARD);
        } catch (e) { setSaid(`Not heard: ${axiosDetail(e, 'the recording could not be heard here')}`); }
      };
      recRef.current = rec;
      rec.start();
      setRecording(true);
    } catch { setSaid('Not recording: the microphone could not be opened.'); }
  };

  return (
    <div className="flex items-center gap-2">
      <button type="button" data-testid={testId} onClick={() => void toggle()} aria-disabled={!on}
        aria-label={recording ? 'Stop and hear the words' : label} title={said}
        className={`flex items-center gap-1 px-3 py-1.5 rounded-lg border text-[11px] font-bold ${on ? 'border-highlight/50 text-highlight hover:bg-highlight/10' : 'border-subtle text-ink-muted cursor-not-allowed'}`}>
        {recording ? <Square size={12} /> : <Mic size={12} />} {recording ? 'Stop' : label}
      </button>
      <p role="status" aria-live="polite" data-testid={`${testId}-said`} className="text-[10px] text-ink-muted">{said}</p>
    </div>
  );
};

export default LocalVoiceButton;
