import { useEffect } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { ErrorBoundary } from './components/ErrorBoundary';
import { Shell } from './components/layout/Shell';
import { ThemeProvider } from './theme/ThemeContext';
import { AdaptiveUIProvider } from './components/AdaptiveUIProvider';
import type { Step } from 'react-joyride';
import { FirstRunTour } from './components/FirstRunTour';   // W2407 first-impression pass (E): the first-run tour

// ── 1. Home / organism overview ──────────────────────────────────────────
import { DashboardNew as Dashboard } from './pages/DashboardNew';
// GrandOpsDashboard + IntrospectionDashboard archived — fabricated static infra/reasoning metrics
// (no backend); redundant with /organism + the real cognition pages.
import { MyWork } from './pages/MyWork';
import { MyWeek } from './pages/MyWeek';   // W1802 (M18; P5.8 clause 3) - held from the public (hold H07)
import { ComposedViews } from './pages/ComposedViews';   // merged round G22 (W3318-W3320) - A2UI surfaces, composed
import { Settings } from './pages/Settings';
import { Pricing } from './pages/Pricing';                 // W1785 (M34) - the terms from the backend
// Organism · Heartbeat · Cognition consolidated into one tabbed OrganismHub (§8 living organism).
import { OrganismHub } from './pages/organism/OrganismHub';

// ── 2. Native AI Fabric ──────────────────────────────────────────────────
import { NativeAI } from './pages/developers/NativeAI';
import { AIToolsCatalogue } from './pages/AIToolsCatalogue';
// AI CEO · Board · Swarm consolidated into one tabbed LivingOrganisationHub (§5 + §6 swarm); the retired
// Visual Composer's routes land on the real cascade designer on /native-ai (W460).
import { LivingOrganisationHub } from './pages/LivingOrganisationHub';

// ── 3. Domains ───────────────────────────────────────────────────────────
import { DomainsHub } from './pages/domains/DomainsHub';
import { ReligionHub } from './pages/domains/ReligionHub';
import { ScienceHub } from './pages/domains/ScienceHub';
import { LawHub } from './pages/domains/LawHub';
import { EducationHub } from './pages/domains/EducationHub';
import { CareHub } from './pages/domains/CareHub';
import { EmploymentHub } from './pages/domains/EmploymentHub';
import { QEPReligionHub } from './pages/domains/QEPReligionHub';
// QEP sprawl (engine/community/observatory/governance/oversight) archived to _archive/frontend-pages —
// grandiose/mock/fabricated-metrics; the genuine Qur'an Education Platform (QEPReligionHub, /qep) is kept.

// ── 4. VSB Enterprises ───────────────────────────────────────────────────
import { VSBSpawnStudio } from './pages/enterprise/VSBSpawnStudio';
import { VSBCockpit } from './pages/enterprise/VSBCockpit';
// EnterpriseRealm archived — grandiose "Forest of Collaboration" shell over the same projects; /enterprise → /projects.
import { GenesisJourney } from './pages/synthesis/GenesisJourney';
import { BusinessPlan } from './pages/enterprise/BusinessPlan';
import { ManagementSystemsHub } from './pages/enterprise/ManagementSystemsHub';
import { ChangeControlAgency } from './pages/enterprise/ChangeControlAgency';
import { DigitalTwins } from './pages/developers/DigitalTwins';
import { ProjectsHub } from './pages/projects/ProjectsHub';

// ── 5. Resource Fabric ───────────────────────────────────────────────────
import { ResourceFabric } from './pages/synthesis/ResourceFabric';
import { SynthesisStudio } from './pages/synthesis/SynthesisStudio';
import { SynthesisNexus } from './pages/synthesis/SynthesisNexus';
import { ForgePipeline } from './pages/developers/ForgePipeline';
import { DigitalReactor } from './pages/developers/DigitalReactor';
import { Incubator } from './pages/developers/Incubator';
import { ReactorStudio } from './pages/synthesis/ReactorStudio';
import { Factory } from './pages/developers/Factory';
import { Generator } from './pages/developers/Generator';
import { IntelligenceLab } from './pages/IntelligenceLab';
import { AuthorshipEngine } from './pages/synthesis/AuthorshipEngine';
import { DesignDevEngine } from './pages/developers/DesignDevEngine';
import { SolutionsPlatform } from './pages/SolutionsPlatform';
import { BTOCatalog } from './pages/BTOCatalog';

// ── 6. Transformation & Economy ──────────────────────────────────────────
import { TransformationDashboard } from './pages/TransformationDashboard';
// Economy · Capital Fund · Wallet consolidated into one tabbed EconomyCenter (§12 economic organism).
import { EconomyCenter } from './pages/enterprise/EconomyCenter';
import { LivingMarketplace } from './pages/marketplace/LivingMarketplace';
import { Deliverables } from './pages/Deliverables';
// PredictionMarket archived — fabricated betting market (gambling-adjacent, conflicts halal ethics).
// ProductCatalog archived — duplicate of the Marketplace's live products view; /product-catalog → /marketplace.
// Wallet folded into EconomyCenter (/economy?tab=wallet).
// UserImpact archived — thin personal aggregate (organism signals/projects/swarm); /impact → /organism.
// SoulRecordExplorer archived — grandiose off-vision "multi-dimensional identity" page.

// ── 7. Governance & Operations ───────────────────────────────────────────
// Governance Hub · Constitution · Compliance consolidated into one tabbed GovernanceCenter (§11).
import { GovernanceCenter } from './pages/governance/GovernanceCenter';
//  merged round G41 (W3121 BM-20, W3333 AP-34): the one Centre page (migration, collaboration, MCP grants, capability)
import { Centre } from './pages/centre/Centre';
import { OperationalExcellence } from './pages/OperationalExcellence';
import { SovereignEvolution } from './pages/evolution/SovereignEvolution';
import { KnowledgeHub } from './pages/coe/KnowledgeHub';
// ABTestingPanel + LearningDashboard archived — fabricated experiment/"evolutionary impact" metrics;
// LearningDashboard was redundant with /impact.
// AuditDashboard archived — duplicate of the Governance Hub's "Audit" tab (same GAAS Audit Center); /audit-dashboard → /governance-hub.

// ── 8. Developer Portal & system ─────────────────────────────────────────
// DevPortal archived — grandiose placeholder (fabricated "PQC-MANDATORY / CRYSTALS-Dilithium / third-party
// reactors" claims), no backend, no real third-party developer ecosystem.
import { Contribute } from './pages/Contribute';
import { Accounts } from './pages/Accounts';      // W1672 - an administrator's page: the accounts, and revoking access
import { AdminConsole } from './pages/qep/AdminConsole';   // W1900 - the Quran platform's admin console (P6.2 clause 1)
import { Safeguarding } from './pages/Safeguarding';   // G162 (FU-3475) - the safeguarding lead's page
import { FeedbackInbox } from './pages/FeedbackInbox';   // W1674 - an administrator's page: the feedback inbox and triage
import { SoleTrader } from './pages/SoleTrader';   // W1692 - the Owner's own sole-trader pack (P5.9), an administrator's page
import { Notifications } from './pages/Notifications';   // W2205 - the notification centre (P9.5), held
import { Messages } from './pages/Messages';   // W2204 - an entity's channels and messages (P9.4), held: review accounts only
// AdminPanel archived (W314) — fabricated security theater (fake PQC status, hardcoded "0.04%
// failure probability" / "12,450 samples", a setTimeout "Retrain Model", invented "Article 1107");
// real administration = Owner-curated registration via /login + the auth API.
import { CreatorStudio } from './pages/create/CreatorStudio';
// PublicRoadmap archived — grandiose hardcoded roadmap ("Workstation civilization, Guardian resonance"),
// no backend; the real living roadmap is the Living Plan (/api/v1/plan).
// LandingPage archived (W314) — fabricated front door ("1,042,000 Concurrent Guardians",
// "PQC-mandatory", AI advertised as sourced FROM OpenAI/Google/Meta/NVIDIA — the inversion of the
// §6 native mandate); the real, honest home is DashboardNew at "/" (no fabricated metrics).

// ── Extended (wired, reachable by URL — not in primary nav) ───────────────
// ScholarRealm archived to _archive/frontend-pages — grandiose research hub with fabricated "50+ federated nodes".
import { Introspection as CognitiveIntrospection } from './pages/cognitive/Introspection';
import { Support } from './pages/support/Support';
import { HorizonGuardrails } from './pages/governance/HorizonGuardrails';
import { HorizonCompanion } from './pages/governance/HorizonCompanion';
//  W1813 (P5.21 clause 4) - each children's tool's screen, held behind the gate: closed, it draws only the gate's sentence
import { MemorisationPractice } from './pages/children/MemorisationPractice';
import { OwnPastChallenge } from './pages/children/OwnPastChallenge';
import { TeachingAids } from './pages/children/TeachingAids';
import { PrivateReflection } from './pages/children/PrivateReflection';
import { SelfCheckIn } from './pages/children/SelfCheckIn';
//  M36 (W1814, W1815) - the tajwid companion's and the circle total's screens, held like the others
import { TajwidCompanion } from './pages/children/TajwidCompanion';
import { CircleTotal } from './pages/children/CircleTotal';
import { Login } from './pages/Login';
import { SetPassword } from './pages/SetPassword';   // W1671 - the page an invitation's link opens
import { DataComplaint } from './pages/DataComplaint';   // G176 (FU-3489) - anyone's complaint about how their data is used
import { KeptHere } from './pages/KeptHere';   // G185 (FU-3513) - what this browser keeps; no account asked
import { Accessibility } from './pages/Accessibility';   // G185 (FU-3514) - what is hard to use, and how to say so
import { OutsideSignInCallback } from './pages/OutsideSignInCallback';   // G58 (FU-2862) - outside sign-in's return (H10)
import { TrustedPayment } from './pages/payments/TrustedPayment';   // merged round G36 (W3329) - the trusted payment surface (never A2UI)
import { installAuth, sendSignedOutToLogin } from './lib/auth';
import { WorkspaceSync } from './components/layout/WorkspaceSync';   // W1687 - the server workspace, once per sign-in
import { SendOutsideSync } from './components/layout/SendOutsideSync';   // FU-3771 - what the one tick box reads
import { PageSignInShell } from './components/PageSignInShell';   // W1750 - a page left open across another tab's sign-in
import { HelpFirst } from './components/HelpFirst';   // G190 (FU-3610) - the platform's reviewed help, before any answer
import { ChildModeGate } from './components/ChildModeGate';   // W1958 - a child's account sees child mode, not the app
import { applyDocumentDirection } from './lib/i18n';

// W296 - the bearer token rides on every /api call app-wide (honest no-op when auth is off)
installAuth();
// W1233 - with sign-in on, a signed-out visitor is sent to /login at boot instead of the shell
void sendSignedOutToLogin();

function App() {
  // §2/§9 (W-tour) — the first-run onboarding was permanently dead (run={false}, no setter). It runs once for a new
  // visitor and again on Settings' "Take the tour"; W2407's first-impression pass (2026-12-05) moved it
  // into components/FirstRunTour.tsx, clear of the top bar and closed by Escape; its steps are written here, each placed
  // (a centred welcome; none over the top bar), and name the Owner's sections and Find a page.
  const steps: Step[] = [
    { target: 'body', placement: 'center', disableBeacon: true,
      content: 'Welcome to Workstation IDBO, your in-house AI workstation. Press Escape to close this tour at any step.' },
    { target: 'aside nav', placement: 'right',
      content: 'The main navigation: Home, Work and organisation, Learning, Law and care, Money, Science and tools, and '
        + 'Settings and governance. Every other page is in Find a page (Ctrl or Cmd and K).' },
    { target: '.gaas-audit-btn', placement: 'bottom',
      content: 'Opens the constitutional audit: the tamper-evident UEG ledger — recorded gate decisions, §11 screens, '
        + 'Change Control decisions and Board ratifications, and the governance bypasses the board and economy paths log (flagged).' },
  ];
  useEffect(() => {
    //  §9 — the signed-in person's server-side workspace is adopted by <WorkspaceSync /> below, at boot and once at each
    //  change of who is signed in (W1687, FU-1962). Adopted here on every 'ws:user-prefs', it ran at a sign-in before
    //  the token was stored, and adopting preferences fires 'ws:user-prefs' itself, so it was read again without end.
    applyDocumentDirection();      // §14 (W370) — genuine RTL layout for Arabic/Urdu
    const onPrefs = () => { applyDocumentDirection(); };
    window.addEventListener('ws:user-prefs', onPrefs);
    return () => {
      window.removeEventListener('ws:user-prefs', onPrefs);
    };
  }, []);

  return (
    //  W1958 (P6.19) - a made-up child's review account is drawn child mode in place of everything below
    //  G190 (FU-3610) - help first, over every page and a child's: one component, mounted once
    <>
    <HelpFirst />
    <ChildModeGate>
    <ThemeProvider>
    <AdaptiveUIProvider>
    <ErrorBoundary>
    {/* W793 (FU-984 R5[6]) - PlayfulEffectsManager is archived: it fetched XP from a stub router nothing else used */}
    <FirstRunTour steps={steps} />
    <WorkspaceSync />
    <SendOutsideSync />
    <Shell>
      {() => (
        //  W1750 (FU-2031) - around the routed pages, not a route: after another tab's sign-in as someone else, or out,
        //  the page is replaced by one notice, so nothing it read for the last person is shown
        <PageSignInShell>
        <ErrorBoundary>
        <Routes>
          {/* ── 1. Home / organism overview ─────────────────────────── */}
          <Route path="/"               element={<Dashboard />} />
          <Route path="/dashboard"      element={<Navigate to="/" replace />} />
          <Route path="/my-work"        element={<MyWork />} />
          <Route path="/my-week"        element={<MyWeek />} />
          <Route path="/composed"       element={<ComposedViews />} />
          <Route path="/payments/trusted" element={<TrustedPayment />} />
          <Route path="/organism"       element={<OrganismHub />} />
          <Route path="/heartbeat"      element={<Navigate to="/organism?tab=heartbeat" replace />} />
          <Route path="/cognition"      element={<Navigate to="/organism?tab=cognition" replace />} />

          {/* ── 2. Native AI Fabric ─────────────────────────────────── */}
          <Route path="/native-ai"          element={<NativeAI />} />
          <Route path="/ai-tools"           element={<AIToolsCatalogue />} />
          <Route path="/ceo"                element={<LivingOrganisationHub />} />
          <Route path="/board"              element={<Navigate to="/ceo?tab=board" replace />} />
          <Route path="/visual-composer"    element={<Navigate to="/native-ai?focus=cascade-designer" replace />} />
          <Route path="/swarm-intelligence" element={<Navigate to="/ceo?tab=swarm" replace />} />

          {/* ── 3. Domains ──────────────────────────────────────────── */}
          <Route path="/domains"    element={<DomainsHub />} />
          <Route path="/religion"   element={<ReligionHub />} />
          <Route path="/science"    element={<ScienceHub />} />
          <Route path="/law"        element={<LawHub />} />
          <Route path="/education"  element={<EducationHub />} />
          <Route path="/care"       element={<CareHub />} />
          <Route path="/employment" element={<EmploymentHub />} />
          <Route path="/qep"            element={<QEPReligionHub />} />
          <Route path="/qep-religion"   element={<QEPReligionHub />} />

          {/* ── 4. VSB Enterprises ──────────────────────────────────── */}
          <Route path="/vsb"            element={<VSBSpawnStudio />} />
          <Route path="/vsb-spawn"      element={<VSBSpawnStudio />} />
          <Route path="/vsb-cockpit"    element={<VSBCockpit />} />
          <Route path="/enterprise"     element={<Navigate to="/projects" replace />} />
          <Route path="/genesis"        element={<GenesisJourney />} />
          <Route path="/business-plan"  element={<BusinessPlan />} />
          <Route path="/management"     element={<ManagementSystemsHub />} />
          <Route path="/change-control" element={<ChangeControlAgency />} />
          <Route path="/digital-twins"  element={<DigitalTwins />} />
          <Route path="/capital"        element={<Navigate to="/economy?tab=capital" replace />} />
          <Route path="/projects"       element={<ProjectsHub />} />

          {/* ── 5. Resource Fabric ──────────────────────────────────── */}
          <Route path="/resource-fabric" element={<ResourceFabric />} />
          <Route path="/synthesis"       element={<SynthesisStudio />} />
          <Route path="/nexus"           element={<SynthesisNexus />} />
          <Route path="/forge-pipeline"  element={<ForgePipeline />} />
          <Route path="/reactor"         element={<DigitalReactor />} />
          <Route path="/incubator"       element={<Incubator />} />
          <Route path="/reactor-studio"  element={<ReactorStudio />} />
          <Route path="/factory"         element={<Factory />} />
          <Route path="/generator"       element={<Generator />} />
          <Route path="/intelligence"    element={<IntelligenceLab />} />
          <Route path="/authorship"      element={<AuthorshipEngine />} />
          <Route path="/design-dev"      element={<DesignDevEngine />} />
          <Route path="/solutions"       element={<SolutionsPlatform />} />
          <Route path="/bto"             element={<BTOCatalog />} />
          <Route path="/products"        element={<Navigate to="/bto" replace />} />

          {/* ── 6. Transformation & Economy ─────────────────────────── */}
          <Route path="/transformation"    element={<TransformationDashboard />} />
          <Route path="/economy"           element={<EconomyCenter />} />
          <Route path="/marketplace"       element={<LivingMarketplace />} />
          <Route path="/dev-marketplace"   element={<Navigate to="/marketplace" replace />} />
          <Route path="/deliverables"      element={<Deliverables />} />
          <Route path="/product-catalog"   element={<Navigate to="/marketplace" replace />} />
          <Route path="/wallet"            element={<Navigate to="/economy?tab=wallet" replace />} />
          <Route path="/impact"            element={<Navigate to="/organism" replace />} />

          {/* ── 7. Governance & Operations ──────────────────────────── */}
          <Route path="/governance-hub"     element={<GovernanceCenter />} />
          <Route path="/centre"             element={<Centre />} />
          <Route path="/constitution"       element={<Navigate to="/governance-hub?tab=constitution" replace />} />
          <Route path="/compliance"         element={<Navigate to="/governance-hub?tab=compliance" replace />} />
          <Route path="/operations"         element={<OperationalExcellence />} />
          <Route path="/sovereign-evolution" element={<SovereignEvolution />} />
          <Route path="/coe"                element={<KnowledgeHub />} />
          <Route path="/audit-dashboard"    element={<Navigate to="/governance-hub" replace />} />
          <Route path="/audit"              element={<Navigate to="/governance-hub" replace />} />
          <Route path="/transparency"       element={<Navigate to="/governance-hub" replace />} />
          <Route path="/vault"              element={<Navigate to="/governance-hub" replace />} />

          {/* ── 8. Developer Portal & system ────────────────────────── */}
          <Route path="/contribute" element={<Contribute />} />
          <Route path="/creator"    element={<CreatorStudio />} />
          <Route path="/admin"      element={<Navigate to="/" replace />} />
          <Route path="/accounts"   element={<Accounts />} />
          <Route path="/admin-console" element={<AdminConsole />} />
          <Route path="/safeguarding" element={<Safeguarding />} />
          <Route path="/feedback-inbox" element={<FeedbackInbox />} />
          <Route path="/sole-trader" element={<SoleTrader />} />
          <Route path="/messages" element={<Messages />} />
          <Route path="/notifications" element={<Notifications />} />
          <Route path="/landing"    element={<Navigate to="/" replace />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/pricing" element={<Pricing />} />
          <Route path="/login"    element={<Login />} />
          <Route path="/set-password" element={<SetPassword />} />
          <Route path="/data-complaint" element={<DataComplaint />} />
          <Route path="/kept-in-your-browser" element={<KeptHere />} />
          <Route path="/accessibility" element={<Accessibility />} />
          <Route path="/signin/outside/callback" element={<OutsideSignInCallback />} />

          {/* ── Extended (wired, reachable by URL) ───────────────────── */}
          <Route path="/cognitive-introspection" element={<CognitiveIntrospection />} />
          <Route path="/support" element={<Support />} />
          <Route path="/horizon-guardrails" element={<HorizonGuardrails />} />
          <Route path="/horizon-companion" element={<HorizonCompanion />} />

          {/* ── W1813 - the children's tools' screens, each held behind the one gate (approval_pack) ── */}
          <Route path="/children/memorisation-practice" element={<MemorisationPractice />} />
          <Route path="/children/own-past-challenge"    element={<OwnPastChallenge />} />
          <Route path="/children/teaching-aids"         element={<TeachingAids />} />
          <Route path="/children/private-reflection"    element={<PrivateReflection />} />
          <Route path="/children/self-check-in"         element={<SelfCheckIn />} />
          <Route path="/children/tajwid-companion"      element={<TajwidCompanion />} />
          <Route path="/children/circle-total"          element={<CircleTotal />} />
          {/* Off-vision experimental pages (Cosmic/Reality/AR-VR/Wearables/Embodiment/Civilization)
              archived to _archive/frontend-pages — not part of the Workstation IDBO vision. */}

          {/* ── 404 ─────────────────────────────────────────────────── */}
          <Route path="*" element={
            <div className="flex items-center justify-center h-full text-center p-10">
              <div>
                <h2 className="text-2xl font-black text-slate-600 uppercase tracking-widest mb-3">Page Not Found</h2>
                <p className="text-slate-500 text-sm">Navigate using the sidebar or return to the dashboard.</p>
              </div>
            </div>
          } />
        </Routes>
        </ErrorBoundary>
        </PageSignInShell>
      )}
    </Shell>
    </ErrorBoundary>
    </AdaptiveUIProvider>
    </ThemeProvider>
    </ChildModeGate>
    </>
  );
}

export default App;
