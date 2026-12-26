import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { ChevronDown, Pin, Search } from 'lucide-react';
import { useStore } from '@workstation/shared';
import { useT } from '../../lib/i18n';
import { getPinned, togglePinned } from '../../lib/userPrefs';
import { clearToken } from '../../lib/auth';
import { useIdentity } from '../../lib/useIdentity';
//  W2407 (P11.13) - the pages, their sections, roles and holds are the navigation registry's (lib/navRegistry.ts);
//  this file draws them and keeps nothing of its own
import { NAV_BY_ID, OPEN_PALETTE_EVENT, inNavFor, sidebarSections, type NavEntry } from '../../lib/navRegistry';
import { forgetGenesisAtSignOut } from '../../lib/genesisIdea';   // G185 (FU-9601)
import { rememberOpened } from '../../lib/recents';
import { FeedbackBox } from '../FeedbackBox';

//  W2407 (merged round D05; the Owner's ruling of 5 Dec 2026 ~12:00) - THE MAIN NAVIGATION IS THE REGISTRY'S SECTIONS:
//  Home, Work and organisation, Learning, Law and care, Money, Science and tools, Settings and governance, and
//  Administration where the account's role admits it. A section lists the in-nav pages that open for the account (its
//  role admits the page, its hold opens for it, it is built); a held or not-built page is not here: it keeps its
//  address and is listed in the palette (Ctrl/Cmd+K, or "Find a page" below) under "Held or not built yet", with its
//  sentence. A section with no page for the account is not drawn. Keyboard: the arrow keys move between the
//  navigation's buttons, Home and End to the first and last, Enter or Space opens a section or a page.

const IDBOIcon = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" className="w-7 h-7">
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

interface SidebarProps {
  activeTab: string;
  setActiveTab: (tab: string) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ activeTab, setActiveTab }) => {
  const { user } = useStore();
  const navigate = useNavigate();
  const { t } = useT();
  const [openGroups, setOpenGroups] = useState<Set<string>>(new Set());

  // §14 (W317) — the real session state (auth-off / anonymous / authenticated)
  //  W1237 - read again on every sign-in and sign-out, in this tab or another: read once on mount, the sidebar still
  //  offered "Sign in" after a sign-in made in the page, which does not reload it
  const identity = useIdentity();

  // §9 — user-customisable interface: a personal "Pinned" quick-access section (persisted locally).
  const [pinned, setPinned] = useState<string[]>(getPinned());
  useEffect(() => {
    const refresh = () => setPinned(getPinned());
    window.addEventListener('ws:user-prefs', refresh);
    return () => window.removeEventListener('ws:user-prefs', refresh);
  }, []);
  //  W1672 - an administrator's pages are shown only to an administrator, pinned or not (src/lib/roles.ts); W2407 - a
  //  pinned page is shown only while it is in the navigation for this account (its role, its hold, built)
  const pinnedItems = pinned.map(id => NAV_BY_ID[id]).filter(Boolean).filter(e => inNavFor(identity, e));
  const onPin = (e: React.MouseEvent, id: string) => { e.stopPropagation(); togglePinned(id); };
  const sections = sidebarSections(identity);

  const toggleGroup = (id: string) => {
    setOpenGroups(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  };

  const open = (e: NavEntry) => {
    setActiveTab(e.id);
    rememberOpened(e.id);
    navigate(e.path);
  };

  //  the arrow keys move between the navigation's buttons (sections, pages and pins, in the order drawn)
  const onNavKey = (ev: React.KeyboardEvent<HTMLElement>) => {
    if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(ev.key)) return;
    const all = Array.from(ev.currentTarget.querySelectorAll<HTMLButtonElement>('button[data-nav-key]'));
    if (all.length === 0) return;
    const at = all.indexOf(document.activeElement as HTMLButtonElement);
    const to = ev.key === 'Home' ? 0 : ev.key === 'End' ? all.length - 1
      : ev.key === 'ArrowDown' ? Math.min(all.length - 1, at + 1) : Math.max(0, at < 0 ? 0 : at - 1);
    ev.preventDefault();
    all[to].focus();
  };

  return (
    <aside className={`w-full min-w-0 flex flex-col px-3 pt-3 pb-4 h-full transition-all duration-500 border-e bg-slate-950 border-slate-900 z-30`}>

      <div className="shrink-0 px-2 pt-3 pb-4 space-y-2">
        <p className="text-[9px] font-black uppercase tracking-[0.25em] text-slate-600 hidden @[110px]:block">Navigation</p>
        <button type="button" data-testid="nav-find-page"
          onClick={() => window.dispatchEvent(new CustomEvent(OPEN_PALETTE_EVENT))}
          className="w-full flex items-center gap-2 px-2 py-1.5 rounded-lg border border-slate-800 text-slate-500 hover:text-white hover:bg-slate-900/50 text-[10px] font-bold">
          <Search size={12} className="shrink-0" />
          <span className="truncate hidden @[110px]:inline">Find a page</span>
          <kbd className="ms-auto hidden @[160px]:inline text-[9px] text-slate-600">Ctrl K</kbd>
        </button>
      </div>

      <nav aria-label="Main navigation" onKeyDown={onNavKey} className="flex-1 space-y-0.5 overflow-y-auto pe-1 custom-scrollbar">
        {/* §9 — user-pinned quick access (customise the interface) */}
        {pinnedItems.length > 0 && (
          <div className="mb-2 pb-2 border-b border-slate-800/60">
            <p className="px-4 py-1 text-[9px] font-black uppercase tracking-[0.2em] text-aura/60 flex items-center gap-1.5"><Pin size={10} /> Pinned</p>
            {pinnedItems.map((p: NavEntry) => (
              <div key={p.id} className="group flex items-center">
                <button type="button" data-nav-key onClick={() => open(p)}
                  className={`flex-1 flex items-center gap-2.5 py-1.5 px-4 rounded-lg text-[10px] font-black uppercase tracking-[0.12em] transition-all ${activeTab === p.id ? 'text-aura bg-aura/5' : 'text-slate-500 hover:text-white hover:bg-slate-900/40'}`}>
                  <p.icon size={12} className="shrink-0 text-aura/70" />
                  <span className="truncate">{t(p.labelKey, p.label)}</span>
                </button>
                <button type="button" onClick={(e) => onPin(e, p.id)} title="Unpin" className="px-1.5 text-aura/70 hover:text-aura shrink-0"><Pin size={11} /></button>
              </div>
            ))}
          </div>
        )}
        {sections.map(({ group, entries }) => {
          const isOpen = openGroups.has(group.id);
          return (
            <div key={group.id}>
              <button
                type="button"
                data-nav-key
                aria-expanded={isOpen}
                aria-controls={`nav-section-${group.id}`}
                onClick={() => toggleGroup(group.id)}
                className="w-full flex items-center gap-3 px-4 py-2.5 rounded-xl transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-aura/60 group text-slate-500 hover:text-white hover:bg-slate-900/50"
              >
                <group.icon size={16} className="shrink-0 transition-transform group-hover:scale-110 text-aura/70" />
                <span className="flex-1 text-start text-[10px] font-black uppercase tracking-widest truncate">{t(`navsec.${group.id}`, group.label)}</span>
                <ChevronDown size={12} className={`shrink-0 transition-transform duration-200 ${isOpen ? 'rotate-180' : ''} text-slate-600`} />
              </button>
              {isOpen && (
                <div id={`nav-section-${group.id}`} className="ms-5 mt-0.5 mb-1 space-y-0.5 border-s border-slate-800 ps-3">
                  {entries.map((sub: NavEntry) => {
                    const isPinned = pinned.includes(sub.id);
                    return (
                    <div key={sub.id} className="group flex items-center">
                      <button
                        type="button"
                        data-nav-key
                        aria-current={activeTab === sub.id ? 'page' : undefined}
                        onClick={() => open(sub)}
                        className={`flex-1 min-w-0 flex items-center gap-2.5 py-1.5 px-2 rounded-lg text-[10px] font-black uppercase tracking-[0.12em] transition-all ${
                          activeTab === sub.id ? 'text-aura bg-aura/5' : 'text-slate-600 hover:text-slate-300 hover:bg-slate-900/40'
                        }`}
                      >
                        <sub.icon size={12} className={`shrink-0 transition-opacity ${activeTab === sub.id ? 'opacity-100' : 'opacity-40 group-hover:opacity-80'}`} />
                        <span className="truncate">{t(sub.labelKey, sub.label)}</span>
                      </button>
                      <button type="button" onClick={(e) => onPin(e, sub.id)}
                        title={isPinned ? 'Unpin from quick access' : 'Pin to quick access'}
                        className={`px-1.5 shrink-0 transition-opacity ${isPinned ? 'text-aura/80 opacity-100' : 'text-slate-600 opacity-0 group-hover:opacity-100 focus:opacity-100 hover:text-aura'}`}>
                        <Pin size={11} />
                      </button>
                    </div>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </nav>

      {/* W1672 - feedback, left from the page it is on, by a person signed in or the one person with sign-in off */}
      {(identity?.mode === 'authenticated' || identity?.mode === 'auth-off') && <FeedbackBox />}

      {/* §14 (W317) — the profile block shows the REAL session state (previously inert copy):
          auth-off says so plainly; anonymous-under-auth gets the Sign-in front door; a signed-in
          user sees who they are and can sign out. */}
      <div className="shrink-0 border-t border-slate-800/60 mt-2 py-3 flex items-center">
        <div className="flex items-center gap-2.5 min-w-0 w-full @[110px]:justify-start justify-center">
          <div className="w-8 h-8 @[130px]:w-9 @[130px]:h-9 rounded-xl bg-slate-900 border border-slate-800 flex items-center justify-center font-black text-[9px] text-aura uppercase tracking-widest shrink-0">
            {(identity?.mode === 'authenticated'
              ? (identity.username ?? 'U').substring(0, 2)
              : (user?.displayName?.substring(0, 2) || 'CO')).toUpperCase()}
          </div>
          <div className="min-w-0 hidden @[110px]:block">
            {identity?.mode === 'authenticated' ? (
              <>
                <p className="text-[10px] @[160px]:text-[11px] font-black text-white uppercase tracking-wider break-words leading-tight">{identity.username}</p>
                <button type="button"
                  onClick={() => { forgetGenesisAtSignOut(); clearToken(); window.location.assign('/login'); }}
                  className="text-[8px] text-vital/70 hover:text-vital uppercase font-black tracking-[0.2em]">
                  Sign out
                </button>
              </>
            ) : identity?.mode === 'anonymous' ? (
              <button type="button" onClick={() => navigate('/login')}
                className="text-[10px] font-black text-aura uppercase tracking-wider hover:text-white transition-colors">
                Sign in →
              </button>
            ) : identity?.mode === 'auth-off' ? (
              <>
                <p className="text-[10px] @[160px]:text-[11px] font-black text-white uppercase tracking-wider break-words leading-tight">{user?.displayName || 'Sovereign'}</p>
                <p className="text-[8px] text-aura/50 uppercase font-black tracking-[0.2em] truncate">Single-user · auth off</p>
              </>
            ) : (
              //  W930 - "auth off" is said only when the server said it: while reading, and when the read failed, not
              <p data-testid="session-not-known" title={identity?.basis}
                className="text-[8px] text-amber-400/80 uppercase font-black tracking-[0.2em] break-words">
                {identity ? 'Session not known' : 'Reading the session…'}
              </p>
            )}
          </div>
        </div>
      </div>

    </aside>
  );
};
