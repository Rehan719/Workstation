import React, { useEffect, useRef, useState } from 'react';
import { HoldMark } from './HoldMark';   // G81 - this section names its hold
import { Monitor, Moon, Sun } from 'lucide-react';
import { useThemeIfProvided, type Appearance } from '../theme/ThemeContext';

//  W2402 (P11.5; merged round D02) - THE APPEARANCE SWITCH, in the header beside the technical-details switch (W1257).
//  A button that opens a menu of three choices with radio semantics: Light, Dark, Follow this device (plain words,
//  W1257; DQ5). It writes the one appearance state (theme/ThemeContext.tsx), so a typed draft or an open panel survives
//  a change. It is drawn only where the light theme's hold opens for the account signed in (the provider's `available`
//  holds light only then, from GET /api/v1/appearance/hold); for every other account, before the answer is read and
//  outside an appearance provider, nothing is drawn and the default, light, is. Keyboard: Enter, Space or ArrowDown opens
//  it on the current choice; ArrowUp and ArrowDown move, Home and End jump, Enter or Space chooses, Escape and Tab
//  close it, and focus returns to the button. A press anywhere outside it closes it too (review of D02: it stayed open
//  until Escape or a choice).
const CHOICES: { value: Appearance; label: string; Icon: typeof Sun }[] = [
  { value: 'light', label: 'Light', Icon: Sun },
  { value: 'dark', label: 'Dark', Icon: Moon },
  { value: 'system', label: 'Follow this device', Icon: Monitor },
];

export const AppearanceToggle: React.FC = () => {
  const theme = useThemeIfProvided();
  const available = theme?.available ?? [];
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const button = useRef<HTMLButtonElement>(null);
  const wrap = useRef<HTMLDivElement>(null);
  const items = useRef<(HTMLButtonElement | null)[]>([]);
  const offered = CHOICES.filter(c => available.includes(c.value));

  useEffect(() => { if (open) items.current[active]?.focus(); }, [open, active]);
  //  a press outside the switch closes its menu (focus stays where the press put it)
  useEffect(() => {
    if (!open) return undefined;
    const away = (e: Event) => { if (!wrap.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener('pointerdown', away);
    return () => document.removeEventListener('pointerdown', away);
  }, [open]);

  if (theme === null || !available.includes('light')) return null;   // held: nothing is drawn, and the default (light) is
  const { appearance, resolved, setAppearance } = theme;

  const current = Math.max(0, offered.findIndex(c => c.value === appearance));
  const close = () => { setOpen(false); button.current?.focus(); };
  const choose = (value: Appearance) => { setAppearance(value); close(); };
  const openAt = (i: number) => { setActive(i); setOpen(true); };
  const Now = (CHOICES.find(c => c.value === resolved) ?? CHOICES[1]).Icon;

  const onButtonKey = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); openAt(current); }
  };
  const onMenuKey = (e: React.KeyboardEvent) => {
    const last = offered.length - 1;
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive(i => (i >= last ? 0 : i + 1)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(i => (i <= 0 ? last : i - 1)); }
    else if (e.key === 'Home') { e.preventDefault(); setActive(0); }
    else if (e.key === 'End') { e.preventDefault(); setActive(last); }
    else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(offered[active].value); }
    else if (e.key === 'Escape') { e.preventDefault(); close(); }
    else if (e.key === 'Tab') { setOpen(false); }
  };

  return (
    <div ref={wrap} className="relative" onKeyDown={open ? onMenuKey : undefined}>
      <HoldMark id="H41" />
      <button ref={button} type="button" aria-haspopup="menu" aria-expanded={open} aria-controls="appearance-menu"
        aria-label="Appearance" title="Appearance: Light, Dark or Follow this device" data-testid="appearance-toggle"
        onClick={() => (open ? close() : openAt(current))} onKeyDown={onButtonKey}
        className="flex items-center gap-2 py-2 px-2.5 rounded-xl border bg-surface border-subtle text-ink-muted hover:text-ink transition-all">
        <Now size={14} aria-hidden="true" />
      </button>
      {open && (
        <div id="appearance-menu" role="menu" aria-label="Appearance" data-testid="appearance-menu"
          className="absolute right-0 mt-2 w-56 p-1 rounded-xl border bg-surface border-subtle z-[110]">
          {offered.map(({ value, label, Icon }, i) => (
            <button key={value} ref={el => { items.current[i] = el; }} type="button" role="menuitemradio"
              aria-checked={appearance === value} tabIndex={i === active ? 0 : -1}
              onClick={() => choose(value)} onFocus={() => setActive(i)}
              className={`w-full flex items-center gap-2 px-3 py-2 rounded-lg text-xs text-left ${appearance === value ? 'bg-surface-raised text-accent' : 'text-ink-secondary hover:bg-surface-raised'}`}>
              <Icon size={14} aria-hidden="true" />
              <span>{label}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
};
