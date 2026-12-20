//  W1923 (merged round G55; P6.13 clause 2) - A RECORDING AS A 16 kHz MONO WAV, MADE IN THE BROWSER. The Chief's voice
//  is heard only by the platform's LOCAL transcriber (POST /api/v1/describe/voice: whisper.cpp in the namespace box),
//  which takes WAV. The browser's own speech recognition is never used for it: a browser may send the voice to its
//  maker's service (P5.17 cl 6). The recorder's blob is decoded and resampled here by the browser's own audio
//  context, then written as 16-bit PCM; nothing leaves the page but the WAV posted to the platform.
export const WAV_RATE = 16000;

export function pcm16Wav(samples: Float32Array, rate: number = WAV_RATE): ArrayBuffer {
  const out = new ArrayBuffer(44 + samples.length * 2);
  const v = new DataView(out);
  const tag = (o: number, s: string) => { for (let i = 0; i < 4; i++) v.setUint8(o + i, s.charCodeAt(i)); };
  tag(0, 'RIFF'); v.setUint32(4, 36 + samples.length * 2, true); tag(8, 'WAVE');
  tag(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  tag(36, 'data'); v.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    v.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return out;
}

export async function blobToWav(blob: Blob): Promise<Blob> {
  const AC: any = (window as any).AudioContext || (window as any).webkitAudioContext;
  const OAC: any = (window as any).OfflineAudioContext || (window as any).webkitOfflineAudioContext;
  if (!AC || !OAC) throw new Error('this browser cannot decode a recording');
  const ctx = new AC();
  try {
    const decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
    const frames = Math.max(1, Math.ceil(decoded.duration * WAV_RATE));
    const off = new OAC(1, frames, WAV_RATE);
    const src = off.createBufferSource();
    src.buffer = decoded;
    src.connect(off.destination);
    src.start();
    const rendered = await off.startRendering();
    return new Blob([pcm16Wav(rendered.getChannelData(0))], { type: 'audio/wav' });
  } finally {
    //  closed in every case; a context that will not close fails the preparation, which the caller says
    await ctx.close();
  }
}
