// W2407 (merged round D05, P11.13; the Owner's ruling of 5 Dec 2026 ~12:00: "too many pages to reasonably navigate and
// not much works") - THE ONE NAVIGATION REGISTRY. Every path App.tsx routes is a row here, once: a page in the main
// navigation, or a row that says why it is not (a detail reached from a named page, a redirect, a second address of a
// page, a child-mode screen, the sign-in pages, the not-found page). The sidebar (components/layout/Sidebar.tsx) and
// the palette (components/layout/CommandPalette.tsx) read it and nothing else; App.tsx is not read at runtime (the
// census test reads it as text: src/lib/navRegistry.test.ts and test_w2407 in the spine).
//
// What a person is shown, decided in one place (opensFor):
//  - ROLES as the sidebar has always applied them: lib/roles.ts shownTo (an administrator's pages, ADMIN_PAGES) and a
//    row's roles: 'admin';
//  - HOLDS through the server's own answer: a held page opens for the Owner's review accounts (GET /api/v1/auth/me
//    says review_account, read once by lib/useIdentity.ts) and, where its route answers with sign-in off, for the one
//    person then; for everyone else it is held. Each hold's words are its row of docs/HOLDS_REGISTER.json, copied and
//    held equal by test_w2407; no new hold is made here;
//  - NOT BUILT YET: a row whose address shows no page of its own says so (planned) and is never in the navigation.
// A page that does not open for the account is not in the main navigation; it stays reachable by its address and is
// listed in the palette under "Held or not built yet" with its sentence, unless its role refuses the account (an
// administrator's page is never listed to anyone else).
//
// A later round that adds a route adds its row here (the census fails until it does: that is the point).
import {
  LayoutDashboard, Package, Settings, ShieldCheck, Heart, Shield, ShoppingBag, Rocket, Plus, Gauge, Sparkles, Activity,
  Palette, FileText, Cpu, GitBranch, Target, BarChart3, Book, Scale, Briefcase, GraduationCap, Trophy, Microscope, Gavel,
  Layers, FolderOpen, HeartPulse, Folders, Building2, Users, Dna, Crown, Coins, Boxes, LifeBuoy, ShieldAlert, Inbox, Brain, Eye,
  KeyRound, LogIn, Baby, Compass, CornerDownRight, Copy, Tag,
  MessageSquare,   // W2204
  Bell,   // W2205
} from 'lucide-react';
import type { WhoAmI } from './auth';
import { seesAdminPages, shownTo } from './roles';

/** The event the sidebar's "Find a page" sends to open the palette. */
export const OPEN_PALETTE_EVENT = 'ws:open-palette';

export type NavGroupId = 'home' | 'work' | 'learning' | 'law-care' | 'money' | 'science-tools' | 'settings' | 'admin';

export interface NavGroup { id: NavGroupId; label: string; icon: any }

/** A hold, in its row's own words (docs/HOLDS_REGISTER.json: what, opens_to_the_public_when). signInOff says whether
 *  the page's routes answer with sign-in off (the Owner's own install): 'open' only where the site's gate asks the hold
 *  only with sign-in on. */
export interface NavHold { id: string; what: string; opensWhen: string; signInOff: 'open' | 'held' }

export type NavKind = 'page' | 'redirect' | 'alias' | 'sign-in' | 'fallback';

export interface NavEntry {
  id: string;                 // the id pinned pages and the recents keep (unique)
  path: string;               // exactly as App.tsx routes it
  label: string;              // the label the sidebar has always shown (the fallback of labelKey)
  labelKey: string;           // the i18n key (lib/i18n.tsx), read with the label as its fallback
  group: NavGroupId;
  icon: any;
  kind: NavKind;
  roles?: 'admin';            // an administrator's page (lib/roles.ts ADMIN_PAGES, and any other admin-only page)
  hold?: NavHold;
  planned?: string;           // not built yet: the sentence the palette shows
  //  W2407 first-impression pass (2026-12-05): in the main navigation only with sign-in off. The sole-trader pack's
  //  routes answer with sign-in on only where the machine's own setting SOLE_TRADER_PACK_ENABLED turns the pack on,
  //  and no route says that setting without refusing (every pack route answers 404 while it is off), so with sign-in
  //  on the page is in the palette (and says plainly when the pack is off), not the sidebar
  signInOffOnly?: string;
  inNav: boolean;             // in the main navigation (when it opens for the account)
  notInNavReason?: string;    // why not, when inNav is false
  reachedFrom?: string[];     // the pages whose own file links this one (held by test_w2407)
  redirectTo?: string;        // a redirect's target, exactly as App.tsx's <Navigate to>
  aliasOf?: string;           // the path of the page this address also shows
}

//  The Owner's sections, in their order: a small set, each opening its pages
export const NAV_GROUPS: NavGroup[] = [
  { id: 'home',          label: 'Home',                    icon: LayoutDashboard },
  { id: 'work',          label: 'Work and organisation',   icon: Briefcase },
  { id: 'learning',      label: 'Learning',                icon: GraduationCap },
  { id: 'law-care',      label: 'Law and care',            icon: Scale },
  { id: 'money',         label: 'Money',                   icon: Coins },
  { id: 'science-tools', label: 'Science and tools',       icon: Microscope },
  { id: 'settings',      label: 'Settings and governance', icon: Settings },
  { id: 'admin',         label: 'Administration',          icon: ShieldCheck },
];

//  The holds the pages answer behind, each in its register row's words (test_w2407 holds them equal)
const H01: NavHold = { id: 'H01', what: "the children's tools, their screens and the approval pack",
  opensWhen: "the current pack approved by a roster scholar, a safeguarding review, a named lead, the regulator's children's-data code row and the Owner's dated release record",
  signInOff: 'held' };
const H02: NavHold = { id: 'H02', what: 'the tajwid companion',
  opensWhen: "a roster scholar's approval of each rule text and the Owner's release",
  signInOff: 'held' };
const H03: NavHold = { id: 'H03', what: 'the circle total for numbered children',
  opensWhen: 'as H01',
  signInOff: 'held' };
const H07: NavHold = { id: 'H07', what: 'my week, the wellbeing record',
  opensWhen: "the solicitor has read the DPIA and the Owner's dated release", signInOff: 'held' };
const H36: NavHold = { id: 'H36',
  what: "the commercial terms stated from the backend: the pricing page and estimator, the entity's terms and its month's AI usage against its allowance",
  opensWhen: "sign-in on for the public, both reviews of M34 passed and the Owner's dated release", signInOff: 'open' };
const H44: NavHold = { id: 'H44', what: 'organisation channels and messages',
  opensWhen: "the solicitor has given a view on it (HQ9), a post no longer costs more as its channel grows, the applicability row uk-osa-user-to-user resolved by a professional's answer (an illegal-content risk assessment and a children's access assessment), and the Owner's dated release",
  signInOff: 'held' };   // W2204 (merged round R03): its row found by its `what`
const H45: NavHold = { id: 'H45', what: 'the notification centre',
  opensWhen: "every registered kind's wording has been read aloud and reviewed (no nudge, guilt, urgency or comparison), the applicability row uk-osa-user-to-user resolved by a professional's answer (an illegal-content risk assessment and a children's access assessment), and the Owner's dated release",
  signInOff: 'held' };   // W2205 (merged round R04): its row found by its `what`
const H66: NavHold = { id: 'H66',
  what: 'the one Centre page: the Command Centre\'s migration states, the Collaboration Centre\'s protocol states and the coverage matrix, as ids, counts and three-valued words',
  opensWhen: "the page reviewed in both themes, the representative's acts on it built (their rows of docs/FOLLOWUPS.json), and the Owner's dated release",
  signInOff: 'held' };   // merged round G41 (W3121, W3333): its row found by its `what`
export const NAV_HOLDS: NavHold[] = [H01, H02, H03, H07, H36, H44, H45, H66];

const page = (id: string, path: string, label: string, group: NavGroupId, icon: any,
  more: Partial<NavEntry> = {}): NavEntry => ({ id, path, label, labelKey: `nav.${id}`, group, icon, kind: 'page',
  inNav: true, ...more });
const detail = (id: string, path: string, label: string, group: NavGroupId, icon: any, notInNavReason: string,
  more: Partial<NavEntry> = {}): NavEntry => page(id, path, label, group, icon, { inNav: false, notInNavReason, ...more });
const redirect = (id: string, path: string, to: string, group: NavGroupId, more: Partial<NavEntry> = {}): NavEntry => ({
  id, path, label: path, labelKey: `nav.${id}`, group, icon: CornerDownRight, kind: 'redirect', inNav: false,
  notInNavReason: `a redirect to ${to}: an older address kept so its bookmarks still open`, redirectTo: to, ...more });

const ENGINE = "an engine launched from Resource Fabric's Studios grid";
//  W2407 first-impression pass (the page audit of 2026-12-05, S/page_audit_2026-12-05.md): out of the main
//  navigation, each with the audit's one-line reason; the palette still lists it and its address still opens it
const FINDER = 'in the palette (Find a page) and by its address: ';
const CHILD = "a child-mode screen: a made-up child's review account is shown it inside child mode";

export const NAV: NavEntry[] = [
  //  Home
  page('dashboard',      '/',             'Dashboard',          'home', LayoutDashboard),
  page('my-work',        '/my-work',      'My Work',            'home', FolderOpen),
  detail('my-week',      '/my-week',      'My week',            'home', FolderOpen,
    FINDER + 'held until the solicitor reads the DPIA (H07); it opens for review accounts', { hold: H07 }),   // W1802 (M18)
  detail('composed',     '/composed',     'Composed views',     'home', LayoutDashboard,
    FINDER + 'the A2UI surfaces the platform composes (merged round G22): a view of the catalogue, not a destination'),
  //  Work and organisation
  page('projects',       '/projects',     'Projects',           'work', Folders),
  page('deliverables',   '/deliverables', 'Deliverables',       'work', FileText),
  page('genesis',        '/genesis',      'Genesis Journey',    'work', Rocket),
  detail('centre',       '/centre',       'Centre',             'work', Compass,
    FINDER + 'held (H66): the Command Centre, the Collaboration Centre, MCP grants and capability, read-only; it opens for review accounts', { hold: H66 }),   // G41 (W3121, W3333)
  detail('vsb-cockpit',  '/vsb-cockpit',  'VSB Cockpit',        'work', Crown,
    FINDER + 'empty until Genesis establishes an enterprise ("No established VSB enterprises yet")', { reachedFrom: ['/genesis', '/'] }),
  detail('vsb',          '/vsb',          'VSB Spawn Studio',   'work', Building2,
    FINDER + 'its own words: "The six engines return fixed markers rather than reading your challenge"'),
  detail('ceo',          '/ceo',          'Living Organisation','work', Crown,
    FINDER + 'a chat that answers from the floor without a model; the Board tab is the administrator\'s', { reachedFrom: ['/'] }),
  detail('management',   '/management',   'Management Systems', 'work', Shield,
    FINDER + 'its own words: "frames to complete, not finished documents"'),
  detail('change-control', '/change-control', 'Change Control', 'work', GitBranch,
    FINDER + 'an empty governance queue on a fresh install'),
  page('business-plan',  '/business-plan','Business Plan',      'work', FileText),
  page('employment',     '/employment',   'Employment',         'work', Briefcase),
  detail('messages',     '/messages',     'Messages',           'work', MessageSquare,
    FINDER + 'held (H44): an entity\'s channels and messages, for its members while signed in; it opens for review accounts', { hold: H44 }),   // W2204 (R03)
  detail('notifications', '/notifications', 'Notices',          'work', Bell,
    FINDER + 'held (H45): a signed-in person\'s own notices, in the platform only; it opens for review accounts', { hold: H45 }),   // W2205 (R04)
  //  Learning
  page('qep',            '/qep',          "Qur'an Platform",    'learning', Book),
  page('religion',       '/religion',     'Religion',           'learning', Heart),
  page('education',      '/education',    'Education',          'learning', GraduationCap),
  //  Law and care
  page('law',            '/law',          'Law',                'law-care', Gavel),
  page('care',           '/care',         'Care',               'law-care', HeartPulse),
  detail('horizon-guardrails', '/horizon-guardrails', 'Horizon Guardrails', 'law-care', ShieldAlert,
    FINDER + 'reference text about three gates, with no task on it'),
  //  Money
  detail('economy',      '/economy',      'Economy',            'money', Coins,
    FINDER + 'simulated WST only: no real money moves, and an account with no enterprise has nothing in it yet', { reachedFrom: ['/'] }),
  page('marketplace',    '/marketplace',  'Marketplace',        'money', ShoppingBag),
  //  merged round G36 (W3329) - the trusted payment surface: a person's requests to sign an AP2 mandate (simulation only)
  detail('trusted-payment', '/payments/trusted', 'Trusted payments', 'money', ShieldCheck,
    FINDER + 'requests to sign a payment mandate, in simulation only; reached from a request, not a destination'),
  page('pricing',        '/pricing',      'Pricing',            'money', Tag, { hold: H36 }),   // W1785 (M34)
  page('sole-trader',    '/sole-trader',  'Sole trader',        'money', Coins, { roles: 'admin',   // W1692
    signInOffOnly: 'with sign-in on the pack answers only where SOLE_TRADER_PACK_ENABLED turns it on, and no route says that setting without refusing' }),
  //  Science and tools
  page('science',        '/science',      'Science',            'science-tools', Microscope),
  detail('ai-tools',     '/ai-tools',     'AI Tools',           'science-tools', Sparkles,
    FINDER + 'the same 27-tool catalogue as Domains overview', { reachedFrom: ['/domains'] }),
  detail('native-ai',    '/native-ai',    'Native AI',          'science-tools', Cpu,
    FINDER + 'the developer console of the fabric; its own words: "answers come from built-in rules"', { reachedFrom: ['/'] }),
  page('resource-fabric','/resource-fabric','Resource Fabric',  'science-tools', Layers),
  detail('digital-twins','/digital-twins','Digital Twins',      'science-tools', Boxes,
    FINDER + 'a floor frame; its own words: "Nothing here is a trained model"'),
  detail('transformation','/transformation','Transformation',   'science-tools', Target,
    FINDER + 'it measures the codebase (a route census, "API surface coverage, not delivery")'),
  detail('coe',          '/coe',          'CoE Hub',            'science-tools', Trophy,
    'not built yet: its own words, "No standing centre of excellence exists on this platform yet"',
    { planned: 'Not built yet: no centre of excellence exists; the page shows insights computed from your projects.' }),
  detail('domains',      '/domains',      'Domains overview',   'science-tools', Layers,
    'reached from the Dashboard and My Work', { reachedFrom: ['/', '/my-work'] }),
  detail('reactor-studio', '/reactor-studio', 'Reactor Studio', 'science-tools', BarChart3,
    "reached from Resource Fabric's Studios grid", { reachedFrom: ['/resource-fabric'] }),
  detail('bto',          '/bto',          'Build to Order',     'science-tools', Package,
    "reached from Resource Fabric's Studios grid", { reachedFrom: ['/resource-fabric'] }),
  detail('synthesis',    '/synthesis',    'Synthesis Studio',   'science-tools', Sparkles, ENGINE, { reachedFrom: ['/resource-fabric'] }),
  detail('nexus',        '/nexus',        'Synthesis Nexus',    'science-tools', Sparkles, ENGINE, { reachedFrom: ['/resource-fabric'] }),
  detail('forge-pipeline','/forge-pipeline','Forge Pipeline',   'science-tools', Cpu, ENGINE, { reachedFrom: ['/resource-fabric'] }),
  detail('reactor',      '/reactor',      'Digital Reactor',    'science-tools', Activity, ENGINE, { reachedFrom: ['/resource-fabric'] }),
  detail('incubator',    '/incubator',    'Incubator',          'science-tools', Rocket, ENGINE, { reachedFrom: ['/resource-fabric'] }),
  detail('factory',      '/factory',      'Factory',            'science-tools', Package, ENGINE, { reachedFrom: ['/resource-fabric'] }),
  detail('generator',    '/generator',    'Generator',          'science-tools', Plus, ENGINE, { reachedFrom: ['/resource-fabric'] }),
  detail('intelligence', '/intelligence', 'Intelligence Lab',   'science-tools', Brain, ENGINE, { reachedFrom: ['/resource-fabric'] }),
  detail('authorship',   '/authorship',   'Authorship Engine',  'science-tools', FileText, ENGINE, { reachedFrom: ['/resource-fabric'] }),
  detail('design-dev',   '/design-dev',   'Design and Development Engine', 'science-tools', Palette, ENGINE, { reachedFrom: ['/resource-fabric'] }),
  detail('solutions',    '/solutions',    'Solutions Platform', 'science-tools', Layers, ENGINE, { reachedFrom: ['/resource-fabric'] }),
  detail('cognitive-introspection', '/cognitive-introspection', 'Introspection', 'science-tools', Brain,
    'not built yet: its own words, "Levels are not measured, so none are shown"',
    { planned: 'Not built yet: nothing is measured; the page shows labels, not signals.' }),
  //  Settings and governance
  page('settings',       '/settings',     'Settings',           'settings', Settings),
  detail('support',      '/support',      'Support',            'settings', LifeBuoy,
    FINDER + 'floor answers, and its own words: "There is no support team"'),
  //  G185 (FU-3513, FU-3514) - the two pages anyone may read without an account (lib/auth.ts OPEN_PAGES)
  detail('accessibility', '/accessibility', 'Accessibility',     'settings', Eye,
    FINDER + 'what is hard to use, and how to report a barrier or ask for another format', { reachedFrom: ['/login', '/support', '/settings'] }),
  detail('kept-here',    '/kept-in-your-browser', 'What this browser keeps', 'settings', FileText,
    FINDER + 'every item kept in this browser, and one button that clears it', { reachedFrom: ['/login', '/settings'] }),
  detail('contribute',   '/contribute',   'Contribute',         'settings', Plus,
    'not built yet: its own words, "Nothing here is wired to a public contribution process yet"',
    { planned: 'Not built yet: no public contribution process is wired; the registry and RFC feed are not connected.' }),
  detail('creator',      '/creator',      'Creator Studio',     'settings', Palette,
    FINDER + 'a floor blueprint canvas, not a settings page'),
  page('governance-hub', '/governance-hub','Governance Hub',    'settings', Shield),
  detail('operations',   '/operations',   'Operational Excellence', 'settings', Gauge,
    FINDER + 'telemetry of the platform\'s own runs (the administrator\'s health)'),
  detail('horizon-companion', '/horizon-companion', 'Horizon Companion', 'settings', Eye,
    FINDER + 'telemetry of recorded requests; its archive is the administrator\'s'),
  //  Administration (an administrator's pages: lib/roles.ts ADMIN_PAGES)
  page('accounts',       '/accounts',     'Accounts',           'admin', Users, { roles: 'admin' }),        // W1672
  page('safeguarding',   '/safeguarding', 'Safeguarding',       'admin', ShieldAlert, { roles: 'admin' }),  // G162 (FU-3475)
  page('feedback-inbox', '/feedback-inbox','Feedback inbox',    'admin', Inbox, { roles: 'admin' }),        // W1674
  detail('organism',     '/organism',     'Organism',           'admin', Activity,
    FINDER + 'the administrator\'s health page; its own words: "ATP here is a SIMULATION"', { roles: 'admin', reachedFrom: ['/'] }),
  detail('sovereign-evolution', '/sovereign-evolution', 'Sovereign Evolution', 'admin', Dna,
    FINDER + 'the administrator\'s health page; a floor frame ("The native floor takes no role")', { roles: 'admin' }),
  detail('admin-console', '/admin-console', 'Admin console',    'admin', ShieldCheck, 'reached from Accounts',
    { roles: 'admin', reachedFrom: ['/accounts'] }),
  //  Entity Control: its address has shown no page since the archived admin panel; never in the navigation
  redirect('admin',      '/admin', '/', 'admin', { label: 'Entity Control', icon: ShieldCheck, roles: 'admin',
    planned: 'Not built yet: the address /admin opens the home page (the entity-control panel was archived). An administrator\'s accounts are on Accounts, and the Quran platform\'s console on Admin console.',
    notInNavReason: 'not built yet: a redirect to the home page, the archived entity-control panel left no page' }),

  //  Second addresses of a page (kept for bookmarks)
  page('qep-religion',   '/qep-religion', "Qur'an Platform",    'learning', Copy,
    { kind: 'alias', aliasOf: '/qep', inNav: false, notInNavReason: "a second address of the Qur'an Platform (/qep)" }),
  page('vsb-spawn',      '/vsb-spawn',    'VSB Spawn Studio',   'work', Copy,
    { kind: 'alias', aliasOf: '/vsb', inNav: false, notInNavReason: 'a second address of the VSB Spawn Studio (/vsb)' }),

  //  Child mode's screens (each answers behind the children's hold)
  detail('children-memorisation-practice', '/children/memorisation-practice', 'Memorisation practice', 'learning', Baby, CHILD, { hold: H01 }),
  detail('children-own-past-challenge',    '/children/own-past-challenge',    'Own past challenge',    'learning', Baby, CHILD, { hold: H01 }),
  detail('children-teaching-aids',         '/children/teaching-aids',         'Teaching aids',         'learning', Baby, CHILD, { hold: H01 }),
  detail('children-private-reflection',    '/children/private-reflection',    'Private reflection',    'learning', Baby, CHILD, { hold: H01 }),
  detail('children-self-check-in',         '/children/self-check-in',         'Self check-in',         'learning', Baby, CHILD, { hold: H01 }),
  detail('children-tajwid-companion',      '/children/tajwid-companion',      'Tajwid companion',      'learning', Baby, CHILD, { hold: H02 }),
  detail('children-circle-total',          '/children/circle-total',          'Circle total',          'learning', Baby, CHILD, { hold: H03 }),

  //  The sign-in pages and the not-found page
  detail('login',        '/login',        'Sign in',            'settings', LogIn, "the sign-in page, reached from the sidebar's Sign in",
    { kind: 'sign-in' }),
  detail('set-password', '/set-password', 'Set a password',     'settings', KeyRound, "reached from an invitation's link",
    { kind: 'sign-in' }),
  //  G176 (FU-3489) - open to anyone, with an account or without
  detail('data-complaint', '/data-complaint', 'Complain about how your data is used', 'settings', ShieldAlert,
    'reached from Settings, Support and the sign-in page', { reachedFrom: ['/settings', '/support', '/login'] }),
  //  G58 (FU-2862) - where an outside provider sends the browser back (held: H10, its switch off)
  detail('outside-signin-callback', '/signin/outside/callback', 'Outside sign-in', 'settings', LogIn,
    'reached from an outside provider only, once outside sign-in is open (hold H10)', { kind: 'sign-in' }),
  detail('not-found',    '*',             'Page not found',     'home', Compass, 'the page any other address shows',
    { kind: 'fallback' }),

  //  Redirects, each to the page (and tab) that replaced it
  redirect('dashboard-address', '/dashboard', '/', 'home'),
  redirect('heartbeat',         '/heartbeat', '/organism?tab=heartbeat', 'admin'),
  redirect('cognition',         '/cognition', '/organism?tab=cognition', 'admin'),
  redirect('board',             '/board', '/ceo?tab=board', 'work'),
  redirect('visual-composer',   '/visual-composer', '/native-ai?focus=cascade-designer', 'science-tools'),
  redirect('swarm-intelligence','/swarm-intelligence', '/ceo?tab=swarm', 'work'),
  redirect('enterprise',        '/enterprise', '/projects', 'work'),
  redirect('capital',           '/capital', '/economy?tab=capital', 'money'),
  redirect('products',          '/products', '/bto', 'science-tools'),
  redirect('dev-marketplace',   '/dev-marketplace', '/marketplace', 'money'),
  redirect('product-catalog',   '/product-catalog', '/marketplace', 'money'),
  redirect('wallet',            '/wallet', '/economy?tab=wallet', 'money'),
  redirect('impact',            '/impact', '/organism', 'admin'),
  redirect('constitution',      '/constitution', '/governance-hub?tab=constitution', 'settings'),
  redirect('compliance',        '/compliance', '/governance-hub?tab=compliance', 'settings'),
  redirect('audit-dashboard',   '/audit-dashboard', '/governance-hub', 'settings'),
  redirect('audit',             '/audit', '/governance-hub', 'settings'),
  redirect('transparency',      '/transparency', '/governance-hub', 'settings'),
  redirect('vault',             '/vault', '/governance-hub', 'settings'),
  redirect('landing',           '/landing', '/', 'home'),
];

export const NAV_BY_ID: Record<string, NavEntry> = Object.fromEntries(NAV.map(e => [e.id, e]));

/** Whether the account's role admits the row: lib/roles.ts shownTo, as the sidebar has always asked it, and a row
 *  that is an administrator's. */
export function roleAdmits(identity: WhoAmI | null, e: NavEntry): boolean {
  return shownTo(identity, e.id) && (e.roles !== 'admin' || seesAdminPages(identity));
}

/** Whether the hold opens for this account: a review account the server named (review_account on /me), or the one
 *  person with sign-in off where the page's routes answer then. While the session is read, or not known: held. */
export function holdOpens(identity: WhoAmI | null, hold: NavHold | undefined): boolean {
  if (!hold) return true;
  if (!identity) return false;
  if (identity.mode === 'auth-off') return hold.signInOff === 'open';
  return identity.mode === 'authenticated' && identity.review === true;
}

/** Whether the page opens for this account: its role admits it, its hold opens and it is built. */
export function opensFor(identity: WhoAmI | null, e: NavEntry): boolean {
  return roleAdmits(identity, e) && holdOpens(identity, e.hold) && !e.planned;
}

/** A row the palette may offer: a page or a not-built row, never a redirect, a second address, a sign-in page or
 *  the not-found page. */
export function inPalette(e: NavEntry): boolean {
  return (e.kind === 'page' || !!e.planned) && !e.aliasOf;
}

export interface NavSection { group: NavGroup; entries: NavEntry[] }

function sectioned(rows: NavEntry[]): NavSection[] {
  return NAV_GROUPS.map(group => ({ group, entries: rows.filter(e => e.group === group.id) }))
    .filter(s => s.entries.length > 0);
}

/** Whether the row is in this account's main navigation: an in-nav page that opens for it and, for a row in the
 *  navigation only with sign-in off (signInOffOnly), only then (W2407 first-impression pass). */
export function inNavFor(identity: WhoAmI | null, e: NavEntry): boolean {
  return e.inNav && opensFor(identity, e) && (!e.signInOffOnly || identity?.mode === 'auth-off');
}

/** The main navigation for this account: the in-nav pages that open for it, by section, empty sections left out. */
export function sidebarSections(identity: WhoAmI | null): NavSection[] {
  return sectioned(NAV.filter(e => inNavFor(identity, e)));
}

/** The palette for this account: every page it may open, by section; and, apart, the pages its role admits that are
 *  held for it or not built yet, each with its sentence. */
export function paletteFor(identity: WhoAmI | null): { sections: NavSection[]; held: NavEntry[] } {
  const offered = NAV.filter(e => inPalette(e) && roleAdmits(identity, e));
  return { sections: sectioned(offered.filter(e => opensFor(identity, e))),
           held: offered.filter(e => !opensFor(identity, e)) };
}

/** What the palette says of a row that is held for this account or not built yet. */
export function heldSentence(e: NavEntry): string {
  if (e.planned) return e.planned;
  if (e.hold) {
    const when = e.hold.opensWhen.startsWith('as ') ? `${e.hold.opensWhen} does` : `when ${e.hold.opensWhen}`;
    return `Held (${e.hold.id}): ${e.hold.what}. Built, held from the public, open for the Owner's review accounts; it opens to the public ${when}.`;
  }
  return '';
}
