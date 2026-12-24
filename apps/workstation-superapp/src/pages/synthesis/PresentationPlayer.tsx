import React, { useState, useEffect, useRef } from 'react';
import { silenceIsRight } from '../../components/ReadFailures';   // W931 - a silence with its reason
import { provenanceBadge } from '../../lib/api';   // W1023 - what composed the deck, as the result's card says it
import { Card, Button, Badge } from '@workstation/ui';
import { Play, Pause, SkipForward, SkipBack, Volume2, Maximize2, X, Sparkles } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

interface Slide {
  id: number;
  title: string;
  content: string;
  narration: string;
  animation?: string;
  sound?: string;
  visual?: string;
}

export const PresentationPlayer: React.FC<{
  slides: Slide[]; onClose: () => void; servedBy?: string | null; isExternal?: boolean;
}> = ({ slides, onClose, servedBy, isExternal }) => {
  const [currentIdx, setCurrentIdx] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [progress, setProgress] = useState(0);
  const playerRef = useRef<HTMLDivElement>(null);

  const currentSlide = slides[currentIdx];

  const toggleFullscreen = () => {
    if (!document.fullscreenElement) {
      playerRef.current?.requestFullscreen().catch(silenceIsRight('a refused fullscreen leaves the player as it is, which the person sees'));
    } else {
      document.exitFullscreen().catch(silenceIsRight('a refused exit leaves the player full screen, which the person sees'));
    }
  };

  useEffect(() => {
    if (!playing) return;

    const interval = setInterval(() => {
      setProgress(prev => {
        if (prev >= 100) {
          if (currentIdx < slides.length - 1) {
            setCurrentIdx(c => c + 1);
            return 0;
          } else {
            setPlaying(false);
            return 100;
          }
        }
        return prev + 2; // ~5 seconds per slide
      });
    }, 100);

    return () => clearInterval(interval);
  }, [playing, currentIdx, slides.length]);

  // W1023 - a deck with no slide took the player down: its first slide was read unchecked
  if (!currentSlide) {
    return (
      <div className="fixed inset-0 z-[100] bg-canvas flex flex-col items-center justify-center gap-6 p-10">
        <p role="status" data-testid="player-nothing-to-play" className="text-sm font-bold text-warn">
          This deck has no slide, so there is nothing to play.
        </p>
        <button type="button" onClick={onClose} className="px-5 py-3 rounded-2xl bg-surface border border-subtle text-ink-secondary text-xs font-black uppercase">Close</button>
      </div>
    );
  }
  const prov = provenanceBadge(servedBy, isExternal);

  return (
    <div ref={playerRef} className="fixed inset-0 z-[100] bg-canvas flex flex-col p-10 animate-in fade-in duration-500">
      <header className="flex justify-between items-center mb-10">
         <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-xl bg-accent flex items-center justify-center text-accent-ink shadow-2xl shadow-aura/20">
               <Sparkles size={24} />
            </div>
            <div>
               {/* W1023 - this called every deck an "AI CEO Presentation", whatever composed it: a deck is the
                   studio's, and the badge says what composed it, from the result it was opened from */}
               <h2 className="text-xl font-black text-ink uppercase tracking-tighter flex items-center gap-3">
                 Presentation
                 <span data-testid="player-provenance" title={prov.title}
                       className={`text-xs font-black uppercase px-2 py-0.5 rounded ${prov.cls}`}>{prov.label}</span>
               </h2>
               {/* W489 (sweep S5.14, C3) — the header claimed an active autonomous narration that does not exist:
    nothing in this player or anything it imports plays sound at all — the guard checks that by
    name. The narration is a SCRIPT, shown as text, and the header now says only that. */}
               <p className="text-xs text-accent font-black uppercase tracking-widest">Sovereign Studio v1.0 • Narration script shown as text</p>
            </div>
         </div>
         <button type="button" onClick={onClose} aria-label="Close presentation" className="p-4 rounded-full bg-surface border border-subtle text-ink-muted hover:text-ink transition-all">
            <X size={24} />
         </button>
      </header>

      <div className="flex-1 flex gap-10 min-h-0">
         {/* Slide Content */}
         <Card className="flex-1 p-20 bg-overlay/40 border-subtle relative overflow-hidden flex flex-col justify-center text-center">
            <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(100,255,218,0.02)_0%,transparent_70%)]" />

            <AnimatePresence mode="wait">
               <motion.div
                 key={currentIdx}
                 initial={{ opacity: 0, scale: 0.95, y: 20 }}
                 animate={{ opacity: 1, scale: 1, y: 0 }}
                 exit={{ opacity: 0, scale: 1.05, y: -20 }}
                 transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
                 className="relative z-10 space-y-10"
               >
                  <h1 className="text-7xl font-black text-ink tracking-tighter uppercase italic leading-tight">
                    {currentSlide.title}
                  </h1>
                  <p className="text-2xl text-ink-muted font-bold max-w-4xl mx-auto leading-relaxed">
                    {currentSlide.content}
                  </p>
                  {/* W1023 - a named image was drawn as a box holding its file name, as if it were shown */}
                  {currentSlide.visual && (
                    <div className="w-64 h-64 bg-surface border border-subtle rounded-3xl mx-auto flex items-center justify-center italic text-ink-muted uppercase font-black text-xs tracking-widest">
                       An image is named for this slide ({currentSlide.visual.split('/').pop()}); the player does not show images.
                    </div>
                  )}
               </motion.div>
            </AnimatePresence>
         </Card>

         {/* Narration Sidebar */}
         <div className="w-96 flex flex-col gap-6">
            <Card className="p-8 bg-accent/5 border-accent/20">
               <div className="flex items-center gap-3 text-accent mb-6">
                  <Volume2 size={18} />
                  <span className="text-xs font-black uppercase tracking-[0.2em]">AI Narration Script</span>
               </div>
               {/* W1023 - a slide with no narration showed an empty pair of quotes as its script */}
               <p data-testid="player-narration" className="text-sm text-ink-secondary font-bold leading-relaxed italic">
                  {currentSlide.narration ? `"${currentSlide.narration}"` : 'This slide has no narration.'}
               </p>
            </Card>

            <Card className="flex-1 p-8 bg-overlay border-subtle overflow-y-auto custom-scrollbar">
               <h3 className="text-xs font-semibold text-ink-muted mb-6">Presentation Outline</h3>
               <div className="space-y-4">
                  {slides.map((s, i) => (
                    <div
                      key={s.id}
                      onClick={() => { setCurrentIdx(i); setProgress(0); }}
                      className={`p-4 rounded-xl border transition-all cursor-pointer ${i === currentIdx ? 'bg-accent/10 border-accent' : 'bg-surface border-subtle opacity-40 hover:opacity-100'}`}
                    >
                       <p className="text-xs font-semibold text-ink truncate">{i+1}. {s.title}</p>
                    </div>
                  ))}
               </div>
            </Card>
         </div>
      </div>

      {/* Controls */}
      <footer className="mt-10 flex items-center gap-10">
         <div className="flex items-center gap-4">
            <button type="button" onClick={() => { setCurrentIdx(c => Math.max(0, c - 1)); setProgress(0); }} aria-label="Previous slide" className="p-4 rounded-2xl bg-surface border border-subtle text-ink-muted hover:text-ink"><SkipBack size={20} /></button>
            <button
              type="button"
              onClick={() => setPlaying(!playing)}
              aria-label={playing ? 'Pause' : 'Play'}
              className="w-20 h-20 rounded-3xl bg-white text-accent-ink flex items-center justify-center shadow-2xl shadow-white/10 hover:scale-105 transition-transform"
            >
               {playing ? <Pause size={32} /> : <Play size={32} className="ml-1" />}
            </button>
            <button type="button" onClick={() => { setCurrentIdx(c => Math.min(slides.length - 1, c + 1)); setProgress(0); }} aria-label="Next slide" className="p-4 rounded-2xl bg-surface border border-subtle text-ink-muted hover:text-ink"><SkipForward size={20} /></button>
         </div>

         <div className="flex-1 space-y-3">
            <div className="flex justify-between text-xs font-black uppercase text-ink-muted tracking-widest">
               <span>Slide {currentIdx + 1} of {slides.length}</span>
               {/* W489 — this reported a synchronisation percentage. Nothing is synchronised: it is a
                   slide timer, +2 every 100ms. */}
               <span>{progress.toFixed(0)}% of slide time</span>
            </div>
            <div className="w-full h-1.5 bg-surface rounded-full overflow-hidden">
               <motion.div
                 className="h-full bg-accent"
                 animate={{ width: `${progress}%` }}
                 transition={{ duration: 0.1 }}
               />
            </div>
         </div>

         <button type="button" onClick={toggleFullscreen} aria-label="Fullscreen" className="p-4 rounded-2xl bg-surface border border-subtle text-ink-muted hover:text-ink"><Maximize2 size={20} /></button>
      </footer>
    </div>
  );
};
