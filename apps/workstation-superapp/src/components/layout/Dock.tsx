// W2406 (merged round G12, D04; P11.12) - THE ONE CONTEXTUAL DOCK.
//
// The Output column (the avatar's conversation) and the fourth column (channels, history, the in-house assistant) were
// two right-hand columns, each with its own fold, one of them resizable only by a pointer. They are one dock now, at the
// reading end of the shell (the right; the left in Arabic and Urdu), with four tabs: Assistant, History, Channels and
// Agents, each drawn only because its content is served (the conversation, the two history routes, the channels and the
// in-house assistant). The footer below the page keeps the composer and the avatar; the vitals moved here, into the
// dock's expert view, drawn while "Show technical details" is on (W1257's switch).
//
// Its width: until the person sets one, clamp(320px, (viewport - navigation) x 0.382, 440px) (index.css
// .ws-dock-default); its handle moves it with a pointer, with the arrow keys (16px a press) and with Home and End (its
// narrowest and widest), and says its width; folded it is a 56px rail of the same tabs. A reset puts the defaults back.
// What it holds is kept per sign-in by the shell (lib/layoutMemory.ts, held with H41); this file keeps nothing.
//
// Nothing here remounts the page: the shell keeps the page where it is, and the dock only changes its own classes.
import React, { useRef } from 'react';
import { Bot, ChevronLeft, ChevronRight, History, MessageSquare, RotateCcw } from 'lucide-react';
import { FourthColumn } from './FourthColumn';
import { useTechnicalDetails } from '../TechnicalDetails';
import { DOCK_DEFAULT_PX, DOCK_MAX_PX, DOCK_MIN_PX, DOCK_STEP_PX, dockWidthClass, dockWidthPx } from '../../lib/progressWidth';
import type { DockTabId, ShellLayout } from '../../lib/layoutMemory';

interface DockProps {
  /** the avatar's conversation, drawn under the Assistant tab (the shell's own Output body) */
  assistant: React.ReactNode;
  /** the vitals (BiometricStatus), drawn in the expert view only */
  expert?: React.ReactNode;
  layout: ShellLayout;
  onLayout: (next: Partial<ShellLayout>) => void;
  onReset: () => void;
  /** who is signed in and the entity the page is on: at a change the history is read again (FourthColumn) */
  readKey: string;
  /** focus mode: the dock is not drawn (it stays mounted, so nothing in it is lost) */
  hidden?: boolean;
}

const TABS: { id: DockTabId; label: string; title: string; icon: React.ReactNode }[] = [
  { id: 'assistant', label: 'Assistant', title: 'Assistant — the conversation with your avatar',
    icon: <MessageSquare size={14} className="shrink-0" aria-hidden="true" /> },
  { id: 'projects', label: 'History', title: 'History — your avatar sessions and the platform commits',
    icon: <History size={14} className="shrink-0" aria-hidden="true" /> },
  { id: 'channels', label: 'Channels', title: 'Channels',
    icon: (
      <span className="flex items-end gap-0.5 h-[14px] w-[14px] shrink-0" aria-hidden="true">
        <span className="w-1 rounded-full bg-current h-[40%]" />
        <span className="w-1 rounded-full bg-current h-[70%]" />
        <span className="w-1 rounded-full bg-current h-[55%]" />
      </span>
    ) },
  //  W488 (sweep S13.3, C5) - the in-house assistant, served by Workstation's own fabric (external is opt-in and off)
  { id: 'agents', label: 'Agents', title: "In-house assistant — served by Workstation's own fabric",
    icon: <Bot size={14} className="shrink-0" aria-hidden="true" /> },
];

/** Whether the dock sits on the left: the shell mirrors for Arabic and Urdu (<html dir="rtl">). */
const mirrored = () => typeof document !== 'undefined' && document.documentElement.getAttribute('dir') === 'rtl';

export const Dock: React.FC<DockProps> = ({ assistant, expert, layout, onLayout, onReset, readKey, hidden = false }) => {
  const [technical] = useTechnicalDetails();
  const aside = useRef<HTMLElement>(null);
  const drag = useRef<{ x: number; w: number } | null>(null);
  const { dockCollapsed: collapsed, dockTab: tab, dockWidth } = layout;

  //  the width now: the person's, else the default's as drawn (measured), else where a resize starts in a test page
  const widthNow = () => dockWidth ?? (aside.current?.getBoundingClientRect().width || DOCK_DEFAULT_PX);
  const setWidth = (px: number) => onLayout({ dockWidth: dockWidthPx(px) });

  //  the handle sits at the dock's start edge: moving it towards the page (left; right when mirrored) widens the dock
  const onHandleKey = (e: React.KeyboardEvent) => {
    const wider = mirrored() ? 'ArrowRight' : 'ArrowLeft';
    const narrower = mirrored() ? 'ArrowLeft' : 'ArrowRight';
    if (e.key === wider) setWidth(widthNow() + DOCK_STEP_PX);
    else if (e.key === narrower) setWidth(widthNow() - DOCK_STEP_PX);
    else if (e.key === 'Home') setWidth(DOCK_MIN_PX);
    else if (e.key === 'End') setWidth(DOCK_MAX_PX);
    else return;
    e.preventDefault();
  };
  const onHandleDown = (e: React.MouseEvent) => {
    drag.current = { x: e.clientX, w: widthNow() };
    const move = (m: MouseEvent) => {
      if (!drag.current) return;
      const delta = mirrored() ? m.clientX - drag.current.x : drag.current.x - m.clientX;
      setWidth(drag.current.w + delta);
    };
    const up = () => {
      drag.current = null;
      document.removeEventListener('mousemove', move);
      document.removeEventListener('mouseup', up);
    };
    document.addEventListener('mousemove', move);
    document.addEventListener('mouseup', up);
  };

  const choose = (id: DockTabId) => onLayout({ dockTab: id, dockCollapsed: false });
  //  the tabs, as a tab list is moved: the arrow keys to the next or the last (mirrored right to left), Home and End
  const onTabKey = (e: React.KeyboardEvent) => {
    const at = TABS.findIndex(t => t.id === tab);
    const next = mirrored() ? 'ArrowLeft' : 'ArrowRight';
    const back = mirrored() ? 'ArrowRight' : 'ArrowLeft';
    const to = e.key === next ? (at + 1) % TABS.length : e.key === back ? (at + TABS.length - 1) % TABS.length
      : e.key === 'Home' ? 0 : e.key === 'End' ? TABS.length - 1 : -1;
    if (to < 0) return;
    e.preventDefault();
    choose(TABS[to].id);
    document.getElementById(`dock-tab-${TABS[to].id}`)?.focus();
  };
  const width = collapsed ? 'w-14' : dockWidth === null ? 'ws-dock-default' : dockWidthClass(dockWidth);

  return (
    <aside
      ref={aside}
      data-testid="shell-dock"
      aria-label="Dock"
      className={`${hidden ? 'hidden' : 'flex'} ${width} relative h-full shrink-0 flex-col border-s border-slate-800/60 bg-sovereign/60 @container min-w-0`}
    >
      {!collapsed && (
        <div
          role="separator"
          aria-orientation="vertical"
          aria-label="Resize the dock"
          aria-valuenow={Math.round(widthNow())}
          aria-valuemin={DOCK_MIN_PX}
          aria-valuemax={DOCK_MAX_PX}
          tabIndex={0}
          data-testid="dock-resize"
          onKeyDown={onHandleKey}
          onMouseDown={onHandleDown}
          className="absolute inset-y-0 start-0 z-10 w-1 cursor-col-resize bg-slate-900 transition-colors hover:bg-aura/30 focus-visible:bg-aura/40"
        />
      )}

      {collapsed ? (
        //  folded: the rail - unfold, or open a tab
        <div className="flex flex-col items-center gap-3 py-4 px-1.5 h-full" data-testid="dock-rail">
          <button type="button" onClick={() => onLayout({ dockCollapsed: false })} aria-label="Expand the dock"
            title="Expand the dock" className="p-2 rounded-lg text-slate-400 hover:text-aura transition-colors">
            <ChevronLeft size={14} className="rtl:rotate-180" aria-hidden="true" />
          </button>
          {TABS.map(t => (
            <button key={t.id} type="button" onClick={() => choose(t.id)} aria-label={t.label} title={t.title}
              className="p-2 rounded-lg text-slate-400 hover:text-aura transition-colors">
              {t.icon}
            </button>
          ))}
        </div>
      ) : (
        <>
          <div className="shrink-0 border-b border-slate-800/60 ps-2 pe-1.5 py-1.5 flex items-center gap-1">
            <div role="tablist" aria-label="Dock" onKeyDown={onTabKey} className="flex flex-1 min-w-0 items-stretch gap-px">
              {TABS.map(t => (
                <button
                  key={t.id}
                  type="button"
                  role="tab"
                  id={`dock-tab-${t.id}`}
                  aria-selected={tab === t.id}
                  tabIndex={tab === t.id ? 0 : -1}
                  aria-controls="dock-tabpanel"
                  title={t.title}
                  onClick={() => choose(t.id)}
                  className={`flex-1 min-w-0 flex items-center justify-center gap-1.5 py-1.5 px-2 rounded-lg text-xs font-semibold transition-colors ${
                    tab === t.id ? 'bg-aura/15 text-aura' : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'}`}
                >
                  {t.icon}
                  <span className="truncate hidden @[300px]:inline">{t.label}</span>
                </button>
              ))}
            </div>
            <button type="button" onClick={onReset} aria-label="Reset the layout" title="Reset the layout"
              data-testid="dock-reset" className="shrink-0 p-2 rounded-lg text-slate-400 hover:text-aura transition-colors">
              <RotateCcw size={14} aria-hidden="true" />
            </button>
            <button type="button" onClick={() => onLayout({ dockCollapsed: true })} aria-label="Fold the dock to its rail"
              title="Fold the dock" className="shrink-0 p-2 rounded-lg text-slate-400 hover:text-aura transition-colors">
              <ChevronRight size={14} className="rtl:rotate-180" aria-hidden="true" />
            </button>
          </div>

          <div id="dock-tabpanel" role="tabpanel" aria-labelledby={`dock-tab-${tab}`} className="flex-1 min-h-0 flex flex-col">
            {tab === 'assistant'
              ? assistant
              : <FourthColumn isCollapsed={false} activeTab={tab} readKey={readKey} />}
          </div>
        </>
      )}

      {/* the expert view: the vitals, with technical details on (they left the footer) */}
      {technical && expert && !collapsed && (
        <div data-testid="dock-expert" className="shrink-0 h-24 border-t border-slate-800/60 flex items-center justify-center">
          {expert}
        </div>
      )}
    </aside>
  );
};
