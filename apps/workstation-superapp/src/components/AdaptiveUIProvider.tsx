import React, { useState, createContext, useContext, useEffect } from 'react';
import { MotionConfig } from 'framer-motion';   // W2402 (P11.6) - reduced motion, as the device asks
import { Toaster } from '@workstation/ui/toaster';   // W2404 (P11.8) - the one live region every toast is said in
import { getPrefs, setPrefs } from '../lib/userPrefs';
import { applyHighContrast } from '../lib/highContrast';   // W1776 (M29) - the learner's high contrast
import { reminderOf, startReminders } from '../lib/reminders';   // W1776 (M29) - the browser's own reminder
import { readDeviceHold } from '../lib/deviceHold';   // W1776 (M29) review 1 - both only where hold H27 opens

// §9 (W357) — REAL adaptive UI, driven by the user's OWN stored preferences (was fabricated
// constants + a dead updateProfile). fontScale genuinely enlarges the interface (an inline root
// font-size, not a decorative class); guidedMode/tone reflect the user's actual choice and persist
// via userPrefs (ws:user-prefs). Honesty-over-polish: every value here is a real, user-set signal.
interface AdaptiveUIState {
  fontScale: 'standard' | 'large';
  guidedMode: boolean;
  tone: 'encouraging' | 'neutral';
  layout: string;                 // derived label the hubs render — now from a real preference
  emotionalAdjustment: string;    // derived label the hubs render — now from a real preference
  setFontScale: (v: 'standard' | 'large') => void;
  setGuidedMode: (v: boolean) => void;
  setTone: (v: 'encouraging' | 'neutral') => void;
}

const AdaptiveUIContext = createContext<AdaptiveUIState | undefined>(undefined);

function readState() {
  const p = getPrefs();
  const fontScale = p.fontScale === 'large' ? 'large' : 'standard';
  const guidedMode = p.guidedMode !== false;         // default on
  const tone = p.tone === 'neutral' ? 'neutral' : 'encouraging';
  return { fontScale, guidedMode, tone } as const;
}

export const AdaptiveUIProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [ui, setUi] = useState(readState);

  // stay in sync when preferences change anywhere (Settings, another tab component)
  useEffect(() => {
    const h = () => setUi(readState());
    window.addEventListener('ws:user-prefs', h);
    return () => window.removeEventListener('ws:user-prefs', h);
  }, []);

  //  W1776 (merged round M29) - high contrast on the document's root, and the practice reminder this browser
  //  shows while the tab is open, each from the saved preferences and followed when they change
  //  review 1: only while hold H27 opens for the account signed in now (the server's answer, read again at each change,
  //  a sign-in or sign-out included); preferences that ask for neither read no hold and apply nothing
  useEffect(() => {
    let stop: () => void = () => undefined;
    let live = true;
    let asked = 0;
    const follow = () => {
      const p = getPrefs();
      const ask = ++asked;
      if (p.highContrast !== true && !reminderOf(p.reminder).on) { applyHighContrast(false); stop(); stop = () => undefined; return; }
      void readDeviceHold().then(h => {
        if (!live || ask !== asked) return;
        const open = h.open === true;
        applyHighContrast(open && p.highContrast === true); stop(); stop = open ? startReminders(reminderOf(p.reminder)) : () => undefined;
      });
    };
    follow();
    window.addEventListener('ws:user-prefs', follow);
    return () => { live = false; window.removeEventListener('ws:user-prefs', follow); stop(); };
  }, []);

  const persist = (patch: Partial<ReturnType<typeof readState>>) => {
    setPrefs({ ...getPrefs(), ...patch });   // fires ws:user-prefs → the effect re-reads
  };

  const value: AdaptiveUIState = {
    fontScale: ui.fontScale,
    guidedMode: ui.guidedMode,
    tone: ui.tone,
    layout: ui.guidedMode ? 'Guided' : 'Advanced',
    emotionalAdjustment: ui.tone === 'neutral' ? 'Neutral' : 'Encouraging',
    setFontScale: (v) => persist({ fontScale: v }),
    setGuidedMode: (v) => persist({ guidedMode: v }),
    setTone: (v) => persist({ tone: v }),
  };

  return (
    <AdaptiveUIContext.Provider value={value}>
      {/* the font scale is a REAL rendered effect, not a label */}
      <div className="adaptive-ui-root" style={{ fontSize: ui.fontScale === 'large' ? '1.15rem' : undefined }}>
        {/* W2402 (P11.6) - every framer-motion animation follows the device's reduced-motion setting */}
        <MotionConfig reducedMotion="user">{children}</MotionConfig>
        <Toaster />
      </div>
    </AdaptiveUIContext.Provider>
  );
};

export const useAdaptiveUI = () => {
  const context = useContext(AdaptiveUIContext);
  if (!context) throw new Error('useAdaptiveUI must be used within AdaptiveUIProvider');
  return context;
};
