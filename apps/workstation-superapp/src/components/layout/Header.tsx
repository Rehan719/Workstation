import React, { useEffect, useState } from 'react';
import { Bell, Sparkles, MessageCircle, ShieldCheck, Search, Focus, UserRound } from 'lucide-react';
import { useStore } from '@workstation/shared';
import { useLocation, useNavigate } from 'react-router-dom';
import type { UseAvatarSessionReturn } from '../../hooks/useAvatarSession';
import { TechnicalDetailsToggle } from '../TechnicalDetails';   // W1257 - the one "Show technical details" switch
import { apiJson } from '../../lib/api';   // W2205 - the bell's count, from the notification centre
import { useIdentity } from '../../lib/useIdentity';   // W2205 - asked only for a signed-in session
import { AppearanceToggle } from '../AppearanceToggle';   // W2402 (P11.5) - Light, Dark, Follow this device; held (its hold)
import { Dialog } from '../ui/Dialog';   // W2405 (merged round D03, P11.9) - the assistant traps and returns focus
import { ConversationView } from '../conversation/ConversationView';   // W2404 (P11.8) - one conversation view
//  W2406 (merged round G12, D04; P11.11) - the place (section and page) from the one navigation registry
import { NAV, NAV_GROUPS, OPEN_PALETTE_EVENT, type NavEntry } from '../../lib/navRegistry';
import { useT } from '../../lib/i18n';

interface HeaderProps {
  avatar: UseAvatarSessionReturn;
  //  W2200 - the one-line seam W2205 fills from GET /api/v1/notifications/count; absent = no dot
  unread?: number;
  //  W2406 (P11.12 clause 5) - focus mode, held with the light theme (H41): offered only when the shell passes onFocus
  focus?: boolean;
  onFocus?: () => void;
}

/** W2406 (P11.11 clause 3) - the registry's row for the page at this address: its own path, or the page a second
 *  address shows, or else the longest registered path the address sits under (a detail of that page); a redirect, a
 *  sign-in page or the not-found page is no place. */
export function placeOf(pathname: string): NavEntry | null {
  const path = pathname.replace(/\/+$/, '') || '/';
  const exact = NAV.find(e => e.path === path && (e.kind === 'page' || e.kind === 'alias'));
  if (exact) return exact.aliasOf ? (NAV.find(e => e.path === exact.aliasOf && e.kind === 'page') ?? null) : exact;
  const under = NAV.filter(e => e.kind === 'page' && e.path !== '/' && !e.path.includes(':') && path.startsWith(`${e.path}/`))
    .sort((a, b) => b.path.length - a.path.length);
  return under[0] ?? null;
}

const IDBOIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" className="w-6 h-6">
    {/* Outer field — organic irregular membrane, not a perfect circle */}
    <path d="M12 1 C16 0.5 20 4 21.5 8 C23 12 22 17 19.5 20 C17 23 13 24.5 9.5 23 C6 21.5 3 18 2 14 C1 10 2.5 5.5 5.5 3.5 C7.5 2 10 1.2 12 1 Z" strokeWidth="0.4" opacity="0.28" />
    {/* Dendrites — 6 organic C-bezier branches, asymmetric like real neurites */}
    <path d="M10 8.5 C9 6.5 7.5 4.5 6 2.5" strokeWidth="1.3" />
    <path d="M14 8 C15.5 6 17 4.5 18.5 2.5" strokeWidth="1.25" />
    <path d="M8.5 12 C6 11.5 3.5 11.2 1.5 11.5" strokeWidth="1.25" />
    <path d="M15.5 13.5 C18 14 20.5 14.5 22.5 14" strokeWidth="1.2" />
    <path d="M14 15.5 C15.5 18 17.5 20.5 19 22" strokeWidth="1.2" />
    <path d="M10 15.5 C8.5 18 7 20.5 6 22.5" strokeWidth="1.15" />
    {/* Secondary bifurcation — upper-left dendrite splits naturally */}
    <path d="M6 2.5 C5 1.5 4 0.8 3 0.5" strokeWidth="0.75" opacity="0.6" />
    <path d="M6 2.5 C6.2 1.5 6.8 0.8 7.5 0.5" strokeWidth="0.75" opacity="0.6" />
    {/* Synaptic terminals — filled dots, slightly varied sizes */}
    <circle cx="6" cy="2.5" r="1.35" fill="currentColor" fillOpacity="0.85" strokeWidth="0" />
    <circle cx="18.5" cy="2.5" r="1.35" fill="currentColor" fillOpacity="0.85" strokeWidth="0" />
    <circle cx="1.5" cy="11.5" r="1.2" fill="currentColor" fillOpacity="0.75" strokeWidth="0" />
    <circle cx="22.5" cy="14" r="1.2" fill="currentColor" fillOpacity="0.75" strokeWidth="0" />
    <circle cx="19" cy="22" r="1.25" fill="currentColor" fillOpacity="0.8" strokeWidth="0" />
    <circle cx="6" cy="22.5" r="1.2" fill="currentColor" fillOpacity="0.75" strokeWidth="0" />
    {/* Cell soma — slightly oval, semi-transparent fill */}
    <ellipse cx="12" cy="12" rx="4.5" ry="4.3" strokeWidth="1.55" fill="currentColor" fillOpacity="0.11" />
    {/* Nucleus — slightly off-center for natural asymmetry */}
    <ellipse cx="11.8" cy="12" rx="2" ry="2.65" strokeWidth="1.05" />
    {/* DNA double helix — two interleaving S-curves */}
    <path d="M11 9.8 C12.5 10.7 11 11.5 12.5 12.4 C14 13.2 12 14 13 14.8" strokeWidth="0.65" />
    <path d="M13 9.8 C11.5 10.7 13 11.5 11.5 12.4 C10 13.2 12 14 11 14.8" strokeWidth="0.65" />
    {/* Mitochondrion — small organelle near soma edge */}
    <ellipse cx="18.5" cy="10.5" rx="1.5" ry="0.85" strokeWidth="0.7" transform="rotate(-30 18.5 10.5)" />
  </svg>
);

/** W2205 (merged round R04, P9.5 clause 7) - the bell's count: the `unread` given, else, for a signed-in session only,
 *  GET /api/v1/notifications/count. Sign-in off, a session not known, or a refused count (the hold): undefined, and the
 *  bell stays the Transparency button (no request is made with sign-in off). */
export function useUnreadCount(given?: number): number | undefined {
  const identity = useIdentity();
  const signedIn = identity?.mode === 'authenticated';
  const [count, setCount] = useState<number | undefined>(undefined);
  useEffect(() => {
    if (given !== undefined || !signedIn) { setCount(undefined); return undefined; }
    let live = true;
    apiJson<{ unread: number }>('/api/v1/notifications/count')
      .then(r => { if (live) setCount(typeof r.unread === 'number' ? r.unread : undefined); })
      //  a refusal (the hold, 423) means the centre is not open to this session: the bell is not offered as one
      .catch(() => { if (live) setCount(undefined); });
    return () => { live = false; };
  }, [given, signedIn]);
  return given !== undefined ? given : count;
}

export const Header: React.FC<HeaderProps> = ({ avatar, unread, focus = false, onFocus }) => {
  const counted = useUnreadCount(unread);
  const centre = typeof counted === 'number';
  const { setCurrentTab } = useStore();
  const navigate = useNavigate();
  const location = useLocation();
  const { t } = useT();
  const identity = useIdentity();
  const [showAssistant, setShowAssistant] = useState(false);
  const { input, setInput, sending, sendMessage } = avatar;
  //  W2406 (P11.11) - the Active/Rest/Evolution selector left the header (its only effect was a grey sidebar: MQ34,
  //  ruled 4 Dec), and so did the decorative tagline; the place is said instead
  const place = placeOf(location.pathname);
  const section = place ? NAV_GROUPS.find(g => g.id === place.group) : undefined;
  //  the account: who is signed in, and the page that holds their settings (sign-in off: this install's one person)
  const account = identity?.mode === 'authenticated' ? (identity.username ?? 'Signed in')
    : identity?.mode === 'auth-off' ? 'This install' : null;

  return (
    <header className="h-14 shrink-0 border-b border-slate-800 px-3 sm:px-4 flex items-center gap-2 sm:gap-3 bg-sovereign/50 backdrop-blur-md z-50">

      {/* Left: the mark and the name (the mark is the favicon too: public/favicon.svg) */}
      <div className="shrink-0 flex items-center gap-2.5 pe-2 sm:pe-3 border-e border-slate-800/60" title="Workstation">
        <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-aura to-highlight flex items-center justify-center text-sovereign" aria-hidden="true">
          <IDBOIcon />
        </div>
        {/* at phone width the name gives way so every control on the right stays on screen (no control clipped) */}
        <span className="sr-only sm:not-sr-only text-base font-bold tracking-tight text-ink leading-none">Workstation</span>
      </div>

      {/* Then the place: the section and the page, from the one navigation registry */}
      <nav aria-label="Where you are" className="flex-1 min-w-0 overflow-hidden" data-testid="header-place">
        {place && (
          <ol className="flex items-center gap-1.5 min-w-0 text-sm">
            {section && <li className="text-ink-muted truncate hidden md:block">{section.label}</li>}
            {section && <li className="text-ink-muted hidden md:block" aria-hidden="true">›</li>}
            <li className="text-ink font-semibold truncate" aria-current="page">{t(place.labelKey, place.label)}</li>
          </ol>
        )}
      </nav>

      {/* Right: find a page, technical details and appearance (W2402's order: the switch beside the technical-details
          one), focus (held), the assistant, the audit, notifications, the account. Each control does what it says; none
          is drawn that would do nothing */}
      {/* review of G144 (P11.14): under 360px each control is narrower, so the account, the last one, stays on screen */}
      <div className="shrink-0 flex items-center gap-1 sm:gap-1.5 max-[359px]:[&_button]:px-1.5">
        <button
          type="button"
          onClick={() => window.dispatchEvent(new CustomEvent(OPEN_PALETTE_EVENT))}
          className="flex items-center gap-2 p-2.5 rounded-xl bg-slate-800 text-slate-300 hover:text-white transition-colors"
          title="Find a page (Ctrl+K)"
          aria-label="Find a page"
          data-testid="header-find"
        >
          <Search size={16} />
        </button>
        {/* W1257 - the plain-language view: technical labels are hidden on every page until this is turned on */}
        <TechnicalDetailsToggle />
        {/* W2402 - the appearance switch beside it (held: drawn only where the light theme's hold opens) */}
        <AppearanceToggle />
        {onFocus && (
          <button
            type="button"
            onClick={onFocus}
            aria-pressed={focus}
            className={focus ? 'p-2.5 rounded-xl transition-colors bg-accent text-accent-ink'
                             : 'p-2.5 rounded-xl transition-colors bg-surface-raised text-ink-secondary hover:text-ink'}
            title={focus ? 'Leave focus mode' : 'Focus mode: hide the navigation and the dock'}
            aria-label="Focus mode"
            data-testid="header-focus"
          >
            <Focus size={16} />
          </button>
        )}
        <button
          type="button"
          onClick={() => setShowAssistant(!showAssistant)}
          className={`p-2.5 rounded-xl transition-all ${showAssistant ? 'bg-aura text-sovereign' : 'bg-slate-800 text-aura hover:scale-105'}`}
          aria-expanded={showAssistant}
          title="Toggle Sovereign Assistant"
          aria-label="Toggle Sovereign Assistant"
        >
          <Sparkles size={16} />
        </button>

        <button
          type="button"
          onClick={() => { setCurrentTab('audit'); navigate('/audit'); }}
          className="p-2.5 rounded-xl bg-slate-800 text-slate-300 hover:text-white hover:scale-105 transition-all gaas-audit-btn"
          title="Constitutional Audit"
          aria-label="Constitutional Audit"
        >
          <ShieldCheck size={16} />
        </button>

        {/* W2200 - nothing shows what is not there: no notification store exists, so the button says where it goes
            (the transparency page) and no dot renders. W2205's seam: `unread`, a count read from the centre; absent
            or 0 = no dot. */}
        {/* W2205 - with a count from the centre (a signed-in session it opens for) the bell opens the notices; its dot
            only for a count above 0. Otherwise it stays W2200's Transparency button. */}
        <button
          type="button"
          onClick={() => { if (centre) { navigate('/notifications'); return; } setCurrentTab('transparency'); navigate('/transparency'); }}
          className="relative p-2 text-slate-400 hover:text-white transition-colors"
          title={centre ? 'Notifications' : 'Transparency'}
          aria-label={centre ? ((counted ?? 0) > 0 ? `Notifications: ${counted} unread` : 'Notifications: none unread') : 'Transparency'}
        >
          <Bell size={16} />
          {typeof counted === 'number' && counted > 0 && (
            <span
              data-testid="header-unread-dot"
              className="absolute top-1.5 end-1.5 w-1.5 h-1.5 bg-aura rounded-full shadow-[0_0_8px_rgba(100,255,218,0.8)]"
            ></span>
          )}
        </button>

        {/* the account: who is signed in; it opens their settings. Not drawn before the session is read, or for a
            session not known (nobody is signed in to name) */}
        {account && (
          <button
            type="button"
            onClick={() => { setCurrentTab('settings'); navigate('/settings'); }}
            className="flex items-center gap-1.5 max-w-[10rem] p-2 rounded-xl text-slate-300 hover:text-white transition-colors"
            title={`Account: ${account} — your settings`}
            aria-label={`Account: ${account}`}
            data-testid="header-account"
          >
            <UserRound size={16} className="shrink-0" />
            <span className="truncate text-sm hidden lg:inline">{account}</span>
          </button>
        )}
      </div>

      {/* W2405 (merged round D03, P11.9) - the assistant is the shared Dialog: an end-edge drawer below 1024px and a panel
          below the header above it; focus moves in, stays in, and returns to this button when it closes. W2404 (P11.8):
          its conversation is the one view the footer and the Output column draw, each reply with who answered it. */}
      <Dialog open={showAssistant} onClose={() => setShowAssistant(false)} title="Sovereign Assistant" variant="drawer-end"
        closeLabel="Close assistant" data-testid="assistant-popover"
        panelClassName="w-full max-w-sm bg-slate-900 border-s border-aura/30 shadow-2xl lg:top-24 lg:bottom-auto lg:h-auto lg:mx-8 lg:w-96 lg:rounded-3xl lg:border">
        <ConversationView
          avatar={avatar}
          listClassName="p-6 space-y-4 lg:max-h-80"
          empty={(
            <div className="p-4 bg-slate-800/50 rounded-2xl border border-white/5 text-xs leading-relaxed text-slate-300">
              Ask your avatar anything — this is a quick-access view of the same conversation shown in full at the bottom of the screen.
            </div>
          )}
          composer={(
            <div className="p-4 border-t border-white/10 bg-slate-950 flex gap-2">
              <input
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter') sendMessage(); }}
                placeholder="Ask your avatar..."
                aria-label="Ask your avatar"
                className="flex-1 bg-slate-900 border border-slate-700 rounded-xl px-4 py-2 text-xs text-white"
              />
              <button
                type="button"
                onClick={() => sendMessage()}
                disabled={!input.trim() || sending}
                className="p-2 bg-aura text-sovereign rounded-lg disabled:opacity-40"
                title="Send Message"
                aria-label="Send Message"
              >
                <MessageCircle size={16} />
              </button>
            </div>
          )}
        />
      </Dialog>
    </header>
  );
};
