import React, { useCallback, useEffect, useState, useRef } from 'react';
import { useLocation } from 'react-router-dom';
import { isTrustedPage } from '@workstation/ui/catalogue';
import { useWorkstationBiometrics } from '../../hooks/useWorkstationBiometrics';
import { useIdentity } from '../../lib/useIdentity';   // W2407 first-impression pass (D4): who is signed in
import { BiometricStatus } from '../BiometricStatus';
import { Sidebar } from './Sidebar';
import { Header } from './Header';
import { CommandPalette } from './CommandPalette';
import { Dock } from './Dock';   // W2406 (merged round G12, D04; P11.12) - the one contextual dock
import { useStore } from '@workstation/shared';
import { useResilientWebSocket } from '../../hooks/useResilientWebSocket';
import { getToken } from '../../lib/auth';
import { Panel, PanelGroup, PanelResizeHandle, type ImperativePanelGroupHandle, type ImperativePanelHandle } from 'react-resizable-panels';
import { AvatarWidget } from '../avatar/AvatarWidget';
import { VoiceVisualizer } from '../avatar/VoiceVisualizer';
import { ConversationPanel } from '../avatar/ConversationPanel';
import { atDataComplaint } from '../FirstRunTour';   // G176 review 2
import { ClearConversationButton } from '../avatar/ClearConversationButton';   // G58 (FU-2703) - asked by its words
import { ConversationView } from '../conversation/ConversationView';   // W2404 (P11.8) - the Output column's conversation
import { Dialog } from '../ui/Dialog';   // W2405 (P11.9) - the phone's menu drawer and Output sheet trap and return focus
import { ReviewBand } from '../ReviewBand';                                 // W1950 - a review account's band
import { HelpLine } from '../HelpLine';                                     // G190 review 1 - the way to help, on every page
import { SafeguardingLeadNotice } from '../SafeguardingLeadNotice';         // G162 (FU-3475) - no safeguarding lead is known
import { WhyStayedHere } from '../WhyStayed';                              // FU-3774 - why an answer was not sent outside
import { KeptContent, KeptPlace, useKept } from './KeptPage';               // G194 (FU-3582) - one mounted page under both trees
import { PageFoot } from './PageFoot';                                     // G185 review 2 - the two open pages, linked from every page
import { PreviewBanner } from '../PreviewBanner';                           // W3400 - the Owner's local preview's banner
import { useAvatarSession } from '../../hooks/useAvatarSession';
import { heightClass, footerStep, FOOTER_MIN_HEIGHT_PX, FOOTER_MAX_HEIGHT_PX } from '../../lib/progressWidth';
//  W2406 (P11.12 clause 3) - the layout, kept per sign-in and cleared at a change of who is signed in (held with H41)
import { DEFAULT_LAYOUT, forgetOtherLayouts, layoutKey, LAYOUT_PREFIX, readLayout, resetLayout, saveLayout,
         startLayout, statedLayout, useLayoutsOpen, useSignInKey, type ShellLayout } from '../../lib/layoutMemory';

interface ShellProps {
  children: (activeTab: string) => React.ReactNode;
}

// §2 (W312) — the democratised journey must genuinely work on a phone: below 768px the
// 4-column cockpit (which left 124px of content and a 53px Genesis textarea at 375×812)
// collapses into a single column with drawer navigation. Desktop is untouched.
function useIsMobile(): boolean {
  const [mobile, setMobile] = useState<boolean>(
    () => typeof window !== 'undefined' && window.matchMedia('(max-width: 767px)').matches,
  );
  React.useEffect(() => {
    const mq = window.matchMedia('(max-width: 767px)');
    const onChange = (e: MediaQueryListEvent) => setMobile(e.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);
  return mobile;
}

//  W1712 (FU-1896) - the stream socket's protocols: the fixed one the server selects, and the access token beside it
//  (never in the URL), read at every connect so a reconnect sends the token held now. Sign-in off: the token, if any,
//  is not asked for and the server selects the fixed protocol all the same.
export const STREAM_PROTOCOL = 'workstation.streams.v1';
export const streamProtocols = (): string[] => {
  const token = getToken();
  return token ? [STREAM_PROTOCOL, token] : [STREAM_PROTOCOL];
};

export const Shell: React.FC<ShellProps> = ({ children }) => {
  const activeTab = useStore(state => state.currentTab);
  const setActiveTab = useStore(state => state.setCurrentTab);
  const [commandOpen, setCommandOpen] = useState(false);
  const { updateSystemVitals } = useStore();

  //  G62 (FU-2256, P2.40) - before anyone signs in (the session answered 401) the avatar's status is not asked: the
  //  identity is read first (it was read further down, for the vitals; one read serves both)
  const identity = useIdentity();
  const avatar = useAvatarSession(identity !== null && identity.mode !== 'anonymous');

  //  W2406 (merged round G12, D04; P11.12) - THE LAYOUT: the navigation's share, the dock (width, fold, tab) and the
  //  footer's height. Kept under the sign-in held now where saved layouts open (H41, the appearance hold: the Owner's
  //  review accounts until the release), read again at each change of who is signed in, and never written elsewhere;
  //  for everyone else it lives for this visit, and a change of who is signed in puts the defaults back
  const layoutsOpen = useLayoutsOpen();
  const signIn = useSignInKey();
  const [layout, setLayoutState] = useState<ShellLayout>(DEFAULT_LAYOUT);
  const layoutNow = useRef<ShellLayout>(DEFAULT_LAYOUT);
  const groupRef = useRef<ImperativePanelGroupHandle>(null);
  const navRef = useRef<ImperativePanelHandle>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const updateLayout = useCallback((part: Partial<ShellLayout>) => {
    const next = { ...layoutNow.current, ...part };
    layoutNow.current = next;
    setLayoutState(next);
    if (layoutsOpen) saveLayout(next);
  }, [layoutsOpen]);
  const drawNav = (share: number | null) => {
    const s = share ?? 20;   // 0: folded (focus mode)
    const group = groupRef.current;
    //  only once both panels are in the group (on a phone there is no group; at the first mount its panels are not yet in)
    if (group && group.getLayout().length === 2) group.setLayout([s, 100 - s]);
  };
  useEffect(() => {
    forgetOtherLayouts();                       // the last sign-in's layout goes at once, whatever is held
    const next = layoutsOpen ? readLayout() : startLayout();
    layoutNow.current = next;
    setLayoutState(next);
    drawNav(next.sidebar);
  }, [signIn, layoutsOpen]);
  const reset = () => {
    resetLayout();
    layoutNow.current = startLayout();
    setLayoutState(layoutNow.current);
    drawNav(null);
  };
  //  G143 (P6.2 clause 4) - the layout worked out from what the person stated, read when they save it in Settings: simple
  //  folds the dock to its rail, standard opens it; a save that leaves it as it was moves nothing the person set by hand
  const stated = useRef(statedLayout());
  useEffect(() => {
    const now = () => {
      const next = statedLayout();
      if (next === stated.current) return;
      stated.current = next;
      //  who is signed in has just changed (the last person's preferences are gone): the effect above reads the newcomer's
      //  layout, and nothing of the last one's is kept under them
      if (layoutKey() !== LAYOUT_PREFIX + signIn) return;
      updateLayout({ dockCollapsed: next === 'simple' });
    };
    window.addEventListener('ws:user-prefs', now);
    return () => window.removeEventListener('ws:user-prefs', now);
  }, [updateLayout, signIn]);

  //  W2406 (P11.12 clause 5) - FOCUS MODE hides the navigation and the dock: presentation only, nothing is closed or
  //  remounted (the navigation's panel folds and the dock is not drawn). Held with the light theme (H41): offered only
  //  where saved layouts open
  const [focusAsked, setFocusAsked] = useState(false);
  //  a change of who is signed in leaves focus mode: it is the last person's choice, not the next one's
  useEffect(() => { setFocusAsked(false); }, [signIn]);
  const focus = layoutsOpen && focusAsked;
  const wasFocus = useRef(false);
  useEffect(() => {
    if (focus === wasFocus.current) return;   // nothing to do at the first mount: the panels draw their own sizes
    wasFocus.current = focus;
    drawNav(focus ? 0 : layoutNow.current.sidebar);
  }, [focus]);
  const onPanels = (sizes: number[]) => {
    const share = sizes[0];
    const width = rootRef.current?.getBoundingClientRect().width ?? 0;
    //  the dock's default width reads the navigation's drawn width (index.css .ws-dock-default)
    if (width > 0) rootRef.current?.style.setProperty('--ws-nav', `${Math.round((share / 100) * width)}px`);
    if (!focus && typeof share === 'number' && share > 0 && share !== layoutNow.current.sidebar) updateLayout({ sidebar: share });
  };

  //  W2406 (P11.12 clause 4) - the dock's history is read again at a change of who is signed in or of the entity the
  //  page is on (the cockpit's ?vsb=), and nothing of the last one stays on screen
  const location = useLocation();
  //  merged round G22 (W3318; P17.18 ACCEPT 6) - a trusted page (sign-in, payment, approval, decision, constitution ...:
  //  the A2UI rules' static list) carries the shell marker no A2UI component can draw, so a surface placed inside it
  //  refuses to draw (A2UISurface's runtime check)
  const trustedShell = isTrustedPage(location.pathname) ? '' : undefined;
  //  G176 review 2 - no AI box under the page a complaint about data is typed on: on a small phone it covered a quarter
  //  of the page, and words typed there went to the avatar and to no administrator
  const noComposer = atDataComplaint(location.pathname);
  const entity = new URLSearchParams(location.search).get('vsb') ?? '';
  const readKey = `${signIn}|${entity}`;

  const footerHeightPx = layout.footer;
  const setFooterHeightPx = (px: number) => updateLayout({ footer: px });
  const footerDragState = useRef<{ startY: number; startHeight: number } | null>(null);

  const handleFooterResizeStart = (e: React.MouseEvent) => {
    footerDragState.current = { startY: e.clientY, startHeight: footerHeightPx };
    const handleMove = (moveEvent: MouseEvent) => {
      if (!footerDragState.current) return;
      const delta = footerDragState.current.startY - moveEvent.clientY;
      const next = Math.max(FOOTER_MIN_HEIGHT_PX, Math.min(FOOTER_MAX_HEIGHT_PX, footerDragState.current.startHeight + delta));
      setFooterHeightPx(next);
    };
    const handleUp = () => {
      footerDragState.current = null;
      document.removeEventListener('mousemove', handleMove);
      document.removeEventListener('mouseup', handleUp);
    };
    document.addEventListener('mousemove', handleMove);
    document.addEventListener('mouseup', handleUp);
  };
  //  W2406 (P11.12 clause 2) - and by keyboard: the arrow keys a step at a time, Home and End its lowest and highest
  const handleFooterKey = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowUp') setFooterHeightPx(footerStep(footerHeightPx, 1));
    else if (e.key === 'ArrowDown') setFooterHeightPx(footerStep(footerHeightPx, -1));
    else if (e.key === 'Home') setFooterHeightPx(FOOTER_MIN_HEIGHT_PX);
    else if (e.key === 'End') setFooterHeightPx(FOOTER_MAX_HEIGHT_PX);
    else return;
    e.preventDefault();
  };

  //  W2407 first-impression pass (D4) - the vitals are asked once the session says a signed-in account or sign-in off,
  //  never on the sign-in page before anyone signs in
  //  W2708 (an adviser demo) - asked ONCE per session (0: no polling), not every six seconds on every page
  const biometrics = useWorkstationBiometrics(0, identity?.mode === 'authenticated' || identity?.mode === 'auth-off');

  // W382 — default to the CURRENT ORIGIN, not a hardcoded localhost:8000. The old default was baked
  // in at BUILD time, so any deployment built without VITE_API_BASE_URL opened a WebSocket to
  // 'ws://localhost:8000' — i.e. to the VIEWER's own machine, which fails for every real user.
  // Found by the browser smoke on its first CI run (the backend there listens on 8010, so every
  // route logged ERR_CONNECTION_REFUSED). Same-origin is correct wherever the backend serves the
  // SPA; an explicit VITE_API_BASE_URL still wins for split dev hosts.
  const _wsBase = (import.meta.env.VITE_API_BASE_URL ?? window.location.origin).replace(/^http/, 'ws');
  //  W2704 - opened only once the vitals say this server serves the stream (no 404 handshake on every page where it
  //  has no WebSocket library), and so, as the vitals, only once the session says a signed-in account or sign-in off
  useResilientWebSocket(`${_wsBase}/api/v154/ws/streams`, (data) => {
    if (data.type === 'SYSTEM_VITALS') {
      updateSystemVitals(data.payload);
    }
  }, streamProtocols, biometrics.streamsServed === true);

  const isMobile = useIsMobile();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [mobileOutputOpen, setMobileOutputOpen] = useState(false);
  const page = useKept();
  //  drawn beside whichever tree is drawn, at one place of this component: never unmounted by the change from one to the other
  //  (what is typed to the assistant is kept by useAvatarSession above, so its box may be drawn anew)
  const kept = <KeptContent kept={page}>{children(activeTab)}</KeptContent>;

  // One Sovereign Output body, rendered in the desktop panel AND the mobile sheet
  const sovereignOutput = (
    <div className="flex flex-col h-full bg-slate-900/30 min-w-0" data-testid="dock-assistant">
      <div className="shrink-0 px-8 pt-8 pb-4 flex items-center justify-between gap-3">
        {/* W2708 (an adviser demo) - plain words for the panel and its idle lines, not internal labels */}
        <h3 className="text-xs font-black uppercase tracking-widest text-aura truncate">Output</h3>
        {avatar.messages.length > 0 && (
          <ClearConversationButton
            onClear={avatar.clearConversation}
            className="shrink-0 text-[9px] font-black uppercase tracking-widest text-slate-600 hover:text-slate-400 transition-colors"
          >
            Clear
          </ClearConversationButton>
        )}
      </div>

      {/* W2404 (merged round D03, P11.8) - the one conversation view (the footer's and the header's): each reply with who
          answered it and what it could not do, and the reply that did not come; the idle lines are this column's own */}
      <div className="flex-1 min-h-0 px-6 pb-6">
        <ConversationView
          avatar={avatar}
          data-testid="sovereign-output"
          thinking="Synthesizing…"
          listClassName="space-y-4"
          empty={(
            <div className="space-y-6 px-2 pb-2">
              <div className="rounded-2xl border border-slate-800 bg-slate-950 p-4">
                <p className="mb-2 text-[10px] font-bold uppercase text-slate-500">Ready</p>
                <p className="text-xs italic text-slate-300">What you ask, and its answers, appear here.</p>
              </div>
              <div className="rounded-2xl border border-slate-800/50 bg-slate-950/40 p-4 space-y-3">
                <p className="text-[10px] font-black uppercase tracking-widest text-slate-600">Avatar</p>
                <p className="text-xs text-slate-500 leading-relaxed">
                  Type a query in the footer below to talk to your avatar. Responses appear here too.
                </p>
                <div className="flex items-center gap-2 pt-1">
                  <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                  <span className="text-[9px] font-black text-slate-600 uppercase tracking-widest">Ready</span>
                </div>
              </div>
            </div>
          )}
        />
      </div>
    </div>
  );

  // §2 (W312) — MOBILE: one column. Sidebar becomes a drawer, Sovereign Output a bottom sheet,
  // the avatar conversation keeps a fixed touch-friendly footer (no mouse-only drag).
  const tree = () => {
  if (isMobile) {
    return (
      <div className="ws-short-scrolls font-inter flex flex-col h-screen overflow-hidden bg-sovereign text-white">
        <CommandPalette open={commandOpen} setOpen={setCommandOpen} setActiveTab={setActiveTab} />
        <Header avatar={avatar} />
        <div className="flex flex-wrap items-center gap-2 px-3 py-2 border-b border-slate-800/60 bg-sovereign/80 shrink-0">
          <button type="button" onClick={() => setMobileNavOpen(true)} aria-expanded={mobileNavOpen}
            className="px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 text-[10px] font-black uppercase tracking-widest text-slate-300">
            ☰ Menu
          </button>
          <button type="button" onClick={() => setMobileOutputOpen(o => !o)} aria-expanded={mobileOutputOpen}
            className={`px-3 py-2 rounded-lg border text-[10px] font-black uppercase tracking-widest ${mobileOutputOpen ? 'bg-aura/15 border-aura/30 text-aura' : 'bg-slate-900 border-slate-800 text-aura/80'}`}>
            Output{avatar.messages.length > 0 ? ` (${avatar.messages.length})` : ''}
          </button>
          <HelpLine short />
        </div>
        <main className="custom-scrollbar relative flex-1 overflow-y-auto overflow-x-hidden p-4 min-w-0 @container">
          <div className="mx-auto max-w-full min-w-0" data-trusted-shell={trustedShell}>
            <PreviewBanner />
            <ReviewBand />
            <SafeguardingLeadNotice identity={identity} />
            <KeptPlace kept={page} />
            <PageFoot />
            <WhyStayedHere />
          </div>
        </main>
        {!noComposer && <div className="shrink-0 min-h-24 border-t border-slate-800/60 bg-sovereign/60 backdrop-blur-sm flex items-center @container">
          <ConversationPanel avatar={avatar} />
        </div>}
        {/* W2405 (merged round D03, P11.9) - the menu is a drawer at the reading start (left; right in Arabic and Urdu) and
            the Output a bottom sheet, each the shared Dialog: focus moves in and stays in, Escape or a click on the shade
            closes it, and focus goes back to the button that opened it */}
        <Dialog open={mobileNavOpen} onClose={() => setMobileNavOpen(false)} title="Menu" hideTitle variant="drawer-start"
          data-testid="mobile-nav-drawer"
          panelClassName="w-72 max-w-[85%] bg-sovereign border-e border-slate-800 overflow-y-auto @container">
          <div className="h-full" onClick={() => setMobileNavOpen(false)}>
            <Sidebar activeTab={activeTab} setActiveTab={(t: string) => { setActiveTab(t); setMobileNavOpen(false); }} />
          </div>
        </Dialog>
        {/* review 1 of D03: the Output sheet is not modal - it sits above the footer, as it did, and the composer below
            it stays usable while it is open (Escape inside it, or Output again, closes it). G79 (FU-3029, P11.9): it is
            still a dialog, so it holds Tab - focus moves in as it opens and Tab never leaves it while focus is inside;
            a tap on the composer moves focus out */}
        <Dialog open={mobileOutputOpen} onClose={() => setMobileOutputOpen(false)} title="Output" hideTitle variant="sheet-bottom"
          modal={false} holdTab frameClassName="inset-x-0 top-1/4 bottom-24 w-full h-auto"
          data-testid="mobile-output-sheet"
          panelClassName="bg-sovereign border-t border-slate-800 rounded-t-2xl @container shadow-2xl">
          {sovereignOutput}
        </Dialog>
      </div>
    );
  }

  return (
    <div ref={rootRef} className="font-inter flex flex-col h-screen overflow-hidden bg-sovereign text-white">
      <CommandPalette
        open={commandOpen}
        setOpen={setCommandOpen}
        setActiveTab={setActiveTab}
      />

      <Header avatar={avatar} focus={focus} onFocus={layoutsOpen ? () => setFocusAsked(f => !f) : undefined} />
      <HelpLine />

      {/* W2406 (P11.12) - navigation | the page with its footer | the one dock. Resizing, folding the dock, switching its
          tab and focus mode change classes and sizes only: the page below is never remounted (a draft survives) */}
      <div className="flex flex-1 min-h-0 overflow-hidden">
      <PanelGroup ref={groupRef} direction="horizontal" className="h-full flex-1 min-w-0" onLayout={onPanels}>
        <Panel ref={navRef} id="shell-nav" order={1} defaultSize={20} minSize={12} collapsible className="flex @container min-w-0">
          {/* focus mode: the navigation's panel folds (above) and draws nothing; it stays mounted */}
          <div className={focus ? 'hidden' : 'contents'} data-testid="shell-nav">
            <Sidebar activeTab={activeTab} setActiveTab={setActiveTab} />
          </div>
        </Panel>

        {/* react-resizable-panels' handle: arrow keys, Home and End move it; it is labelled */}
        <PanelResizeHandle aria-label="Resize the navigation" className="w-1 cursor-col-resize bg-slate-900 transition-colors hover:bg-aura/30 focus-visible:bg-aura/40" />

        {/* The page, and the footer below it */}
        <Panel id="shell-page" order={2} defaultSize={80} minSize={30} className="flex flex-col min-h-0 min-w-0 overflow-hidden">
          <div className="flex flex-col flex-1 min-h-0 min-w-0 @container">
            <main className="custom-scrollbar relative flex-1 overflow-y-auto overflow-x-hidden p-8 min-w-0">
              <div className="mx-auto max-w-full min-w-0" data-trusted-shell={trustedShell}>
                <PreviewBanner />
                <ReviewBand />
                <SafeguardingLeadNotice identity={identity} />
                <KeptPlace kept={page} />
                <PageFoot />
                <WhyStayedHere />
              </div>
            </main>
          </div>

          {/* Drag handle to resize footer height */}
          <div
            onMouseDown={handleFooterResizeStart}
            onKeyDown={handleFooterKey}
            tabIndex={0}
            className="h-1 shrink-0 cursor-row-resize bg-slate-900 transition-colors hover:bg-aura/30 focus-visible:bg-aura/40"
            role="separator"
            aria-orientation="horizontal"
            aria-label="Resize footer height"
            aria-valuenow={footerHeightPx}
            aria-valuemin={FOOTER_MIN_HEIGHT_PX}
            aria-valuemax={FOOTER_MAX_HEIGHT_PX}
            data-testid="footer-resize"
          />

          {/* Footer — the composer and the avatar (the vitals moved into the dock's expert view) */}
          <div className={`flex ${heightClass(footerHeightPx)} shrink-0 border-t border-slate-800/60 bg-sovereign/60 backdrop-blur-sm`}>
            <div className="flex-1 h-full flex items-center justify-center @container min-w-0">
              {noComposer
                ? <p data-testid="no-composer-here" className="px-4 text-xs text-ink-muted">The assistant is not on this page. Type your complaint in the form above.</p>
                : <ConversationPanel avatar={avatar} />}
            </div>

            <div className="w-44 h-full shrink-0 flex items-center justify-center gap-3 px-3 border-s border-slate-800/40 min-w-0 overflow-hidden">
              <div className="h-[78%] aspect-square shrink-0 min-h-0">
                <AvatarWidget avatar={avatar} />
              </div>
              <div className="h-full w-[28%] max-w-[80px] min-w-[44px] shrink-0 py-1.5">
                <VoiceVisualizer avatar={avatar} />
              </div>
            </div>
          </div>

        </Panel>
      </PanelGroup>

      <Dock
        assistant={sovereignOutput}
        expert={<BiometricStatus biometrics={biometrics} compact={true} />}
        layout={layout}
        onLayout={updateLayout}
        onReset={reset}
        readKey={readKey}
        hidden={focus}
      />
      </div>
    </div>
  );
  };
  return <>{tree()}{kept}</>;
};
