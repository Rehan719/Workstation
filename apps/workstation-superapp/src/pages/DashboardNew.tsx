import React, { useState, useEffect } from 'react';
import { Card, Button } from '@workstation/ui';
import { useStore } from '@workstation/shared';
import { SearchMeshModal } from '../components/SearchMeshModal';
import {
  MessageSquare, ArrowRight, Search, Layers, Rocket, Cpu, Boxes,
  Building2, ShieldCheck, Coins, Activity, Clock,
} from 'lucide-react';
import { motion } from 'framer-motion';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { getPrefs } from '../lib/userPrefs';
import { listOutputs, type OutputRecord } from '../lib/outputHistory';
import { useT } from '../lib/i18n';
import { ServingNow } from '../components/ServingNow';   // W737 (FU-967)
import { ReadFailures, useReadFailures, describeReadFailure } from '../components/ReadFailures';   // W928; W984
import WaitingPanel from '../components/WaitingPanel';   // W1087 (P5.14 clause 4)
import { useIdentity } from '../lib/useIdentity';   // W2407 first-impression pass: who is signed in, from the session
import { seesAdminPages } from '../lib/roles';

// The unified front door (§3A + §17). It orients every user to the two ways Workstation IDBO serves
// them — (1) work now with AI across a domain, or (2) take a challenge Concept→Commercialisation into a
// living VSB enterprise — and maps the platform's capability pillars. All status is real (no fabricated
// metrics): vitals + projects from the live stats endpoint, organism health from /organism/status.

interface ActivityItem { id: string; type: string; msg: string; time: string; }
interface Vitals { cpu: number | null; memory: number | null; totalProjects: number; cpuWindow?: number | null; }

// §3A — the two distinct, complementary ways the platform serves each user.
const JOURNEYS = [
  {
    id: 'domains', icon: Layers, route: '/domains', k: 'home.journey1',
    eyebrow: 'Offering 1 · Work now',
    title: 'Work in a Domain',
    desc: 'AI-mediated tools & resources across Religion · Science · Education · Law · Employment · Care — research, analyse, generate, plan, author and review, on Workstation’s own native AI.',
    cta: 'Open Domains',
  },
  {
    id: 'genesis', icon: Rocket, route: '/genesis', k: 'home.journey2',
    eyebrow: 'Offering 2 · Build an enterprise',
    title: 'Concept → Commercialisation',
    // W492 (FU-188) - this described the Chief as a trained twin model, which does not exist
    // W493 (refutation) - 'self-running' survived here and below, on the same screen that now says
    // none of the levers is on
    desc: 'Take any challenge through the full end-to-end lifecycle into a living VSB IDBO enterprise — bespoke and autonomous in design, run by the heartbeat levers you turn on, led by your Chief (your standing charter — no twin model is trained).',
    cta: 'Start a Genesis',
  },
] as const;

// §3 — what Workstation IDBO IS: ONE living organism that is simultaneously these five things at once.
// Each identity links to where it's realised in the product.
const IDENTITIES = [
  { n: '1', what: 'A service', desc: 'End-to-end AI-mediated Concept → Commercialisation for anybody’s challenge.', route: '/genesis' },
  { n: '2', what: 'A factory of living enterprises', desc: 'Each output is itself a living VSB IDBO entity, run on the heartbeat levers you enable.', route: '/vsb-cockpit' },
  { n: '3', what: 'A living organisation', desc: 'Chief → Board → AI CEO → C-Suite → CoE → BTO → Build-to-Order.', route: '/ceo' },
  { n: '4', what: 'A reconfigurable resource fabric', desc: 'Engines · reactors · labs · factories + its own AI swarm/models/orchestration.', route: '/resource-fabric' },
  { n: '5', what: 'An economic organism', desc: 'A hybrid Waqf/Trust/Multinational entity (virtual WST; autonomous cycles are opt-in); the living-entities list shows §11 screen status, including never screened.', route: '/economy' },
];

// The platform's capability pillars (the vision map) — each a real, reachable surface.
const PILLARS = [
  { name: 'Native AI Fabric',       desc: 'Our own swarm · models · orchestration', icon: Cpu,        route: '/native-ai' },
  { name: 'Resource Fabric',        desc: 'Engines · reactors · labs · factories',   icon: Boxes,      route: '/resource-fabric' },
  // W693 — this card and the identity above it opened the Projects page, which lists no entity and says a
  // project never becomes one. Both now open the page that lists the entities.
  { name: 'Living Enterprises',     desc: 'Your VSB IDBO entities',                  icon: Building2,  route: '/vsb-cockpit' },
  { name: 'Governance & Compliance',desc: 'Solution-quality bar · live compliance',  icon: ShieldCheck,route: '/governance-hub' },
  { name: 'Economic Organism',      desc: 'The VSB economy (virtual WST)',           icon: Coins,      route: '/economy' },
  { name: 'Living Organism',        desc: 'The biomimetic body & live vitals',       icon: Activity,   route: '/organism' },
];

export const DashboardNew: React.FC = () => {
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();   // W928 - a read that fails is said
  const { user, setCurrentTab } = useStore();
  const navigate = useNavigate();
  const { t, rtl } = useT();
  const [searchOpen, setSearchOpen] = useState(false);
  const [activity, setActivity] = useState<ActivityItem[]>([]);
  const [vitals, setVitals] = useState<Vitals | null>(null);
  //  W984 - undefined: not read yet; null: could not be read. It started at null, so every load said the levers'
  //  state "could not be read" while it was being read.
  const [levers, setLevers] = useState<{ on: string[]; total: number; beating: boolean | null } | null | undefined>(undefined);
  const [health, setHealth] = useState<{
    composite: number; mode: string;
    measuredOnly: number | null; unmeasuredShare: number; unmeasuredTerms: string[];
  } | null>(null);
  //  W2407 first-impression pass (2026-12-05; the page audit's B1) - THE HEARTBEAT'S AND THE ORGANISM'S STATUS ARE AN
  //  ADMINISTRATOR'S READS (both routes answer 403 to any other account). The home page asked them for everyone, so
  //  every signed-in account that is not an administrator was greeted by a red "Could not read the organism's health
  //  ... HTTP 403". They are asked once the session says an administrator (or sign-in off, the one person); for any
  //  other account they are not asked, and the card says whose they are
  const identity = useIdentity();
  const adminReads = seesAdminPages(identity);

  // E5 — personalisation: greet by the stored name and surface recent work from My Work history.
  const prefs = getPrefs();
  const greetName = prefs.displayName?.trim() || user?.displayName;
  const genesisRoute = `/genesis${prefs.defaultRealm || prefs.defaultDomain
    ? `?${[prefs.defaultRealm ? `realm=${encodeURIComponent(prefs.defaultRealm)}` : '', prefs.defaultDomain ? `domain=${encodeURIComponent(prefs.defaultDomain)}` : ''].filter(Boolean).join('&')}`
    : ''}`;
  const [recent, setRecent] = useState<OutputRecord[]>([]);
  useEffect(() => {
    const refresh = () => setRecent(listOutputs().slice(0, 3));
    refresh();
    window.addEventListener('ws:output-history', refresh);
    return () => window.removeEventListener('ws:output-history', refresh);
  }, []);

  // §14 (W317) — failures are surfaced honestly, not swallowed: the home says when the backend
  // is unreachable (or the session expired → the auth layer redirects to /login) instead of
  // rendering eternal empty skeletons.
  const [backendDown, setBackendDown] = useState(false);
  //  W984 (FU-399 part 16) - a REFUSAL IS NOT AN UNREACHABLE SERVER. Any failed read of the projects set backendDown,
  //  so a 500 or a 403 was said as "Backend unreachable - start the backend server". A refusal says its status and the
  //  server's reason; only a request that reached no server is said to be unreachable.
  const [projectsErr, setProjectsErr] = useState('');
  useEffect(() => {
    axios.get('/api/v1/projects/').then(({ data }) => {
      const projects: any[] = data ?? [];
      const items: ActivityItem[] = projects.slice(0, 5).map(p => ({
        id: p.id,
        type: `${p.realm ?? 'project'} · ${p.stage ?? ''}`.trim(),
        msg: p.title,
        time: p.updated_at ? new Date(p.updated_at * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : 'recently',
      }));
      if (items.length > 0) setActivity(items);
      setBackendDown(false); setProjectsErr('');
    }).catch(e => {
      if (e?.response) { setProjectsErr(describeReadFailure(e)); setBackendDown(false); }
      else setBackendDown(true);
    });

    axios.get('/api/v1/projects/stats/summary').then(({ data }) => {
      // W746 - an unread host figure arrives as null and stays null; coalescing it to zero printed an idle machine
      setVitals({ cpu: typeof data.cpu_percent === 'number' ? data.cpu_percent : null,
                  cpuWindow: typeof data.cpu_window_seconds === 'number' ? data.cpu_window_seconds : null,   // W756 (FU-1136)
                  memory: typeof data.memory_percent === 'number' ? data.memory_percent : null,
                  totalProjects: data.total_projects ?? 0 });
    }).catch(noteRead("this machine's figures"));
  }, []);

  useEffect(() => {
    if (!identity) return;                 // the session is being read: neither is asked yet
    if (!adminReads) { setLevers(null); setHealth(null); return; }
    // W493 (FU-205) - the autonomy levers the identity copy claims, read rather than assumed
    axios.get('/api/v1/heartbeat/status').then(({ data }) => {
      // W493 (refutation) - a lever set to true does nothing while the heartbeat is STOPPED, so
      // reading the levers alone can report 'self-running' for an organism that is not beating.
      const keys = ['auto_evolve', 'auto_economy', 'auto_align', 'auto_compliance', 'auto_ship'];
      const present = keys.filter(k => typeof data?.[k] === 'boolean');
      if (!present.length) { setLevers(null); return; }
      setLevers({ on: present.filter(k => data[k]).map(k => k.replace('auto_', '')),
                  total: present.length,
                  beating: typeof data?.running === 'boolean' ? data.running : null });
    }).catch(() => setLevers(null));

    axios.get('/api/v1/organism/status').then(({ data }) => {
      // W491 (refutation) - this page reads the SAME endpoint as the organism hub and discarded the two
      // fields that say the figure is part simulated, so the first page a user sees printed the blend as
      // a measured percentage. FU-172 fixed the hub; this is the more reachable surface.
      const terms = (data.composite_health_terms || {}) as Record<string, { weight?: number; measured?: boolean }>;
      const unmeasured = Object.entries(terms).filter(([, t]) => t && t.measured === false);
      setHealth({
        composite: data.composite_health ?? 0,
        mode: String(data.mode ?? '').replace(/_/g, ' '),
        measuredOnly: typeof data.composite_health_measured_only === 'number'
          ? data.composite_health_measured_only : null,
        unmeasuredShare: unmeasured.reduce((a, [, t]) => a + (Number(t.weight) || 0), 0),
        unmeasuredTerms: unmeasured.map(([k]) => k.replace(/_/g, ' ')),
      });
    }).catch(noteRead("the organism's health"));
  }, [identity, adminReads]);
  //  W2407 - said in place of the levers and the health for an account that is not an administrator
  const notTheirs = !!identity && !adminReads;

  const displayActivity = activity.length > 0 ? activity
    : [{ id: 'placeholder', type: 'System',
         msg: backendDown ? 'Backend unreachable — start the backend server to see live status'
            : projectsErr ? `Your projects could not be read (${projectsErr}), so this is not a list of none.`
            : 'No projects yet — start a Genesis or open a Domain tool', time: '' }];

  return (
    <>
      <SearchMeshModal open={searchOpen} onClose={() => setSearchOpen(false)} />
      <ReadFailures failures={readFailures} />
      <div dir={rtl ? 'rtl' : undefined} className="space-y-12 animate-in fade-in duration-700">

        {/* Header — honest, vision-framed */}
        <header className="flex flex-col gap-6">
          <div className="space-y-3 min-w-0">
            <p className="text-[10px] font-black uppercase tracking-[0.3em] text-aura">{t('home.eyebrow')}</p>
            <h1 className="text-3xl @[480px]:text-4xl @[680px]:text-6xl font-black tracking-tighter text-white uppercase italic break-words">
              {t('home.title.concept')} <span className="text-aura">&rarr;</span> {t('home.title.commercialisation')}
            </h1>
            <p className="text-slate-400 font-bold text-lg max-w-2xl leading-relaxed">
              {t('home.welcome')}{greetName ? <>, <span className="text-white">{greetName}</span></> : ''}. {t('home.intro')}{' '}
              <span className="text-white">{t('home.intro.work')}</span>, {t('home.intro.or', 'or')}
              <span className="text-white"> {t('home.intro.build')}</span> {t('home.intro.tail')}
            </p>
            {/* W737 (FU-967) - the front door carries what serves, as every tool does */}
            <ServingNow className="text-[11px] text-amber-400/80 font-bold max-w-2xl leading-relaxed" />
          </div>
          <div className="flex flex-wrap gap-4 shrink-0">
            <Button onClick={() => setSearchOpen(true)} variant="outline" className="bg-slate-900 border-slate-800">
              <Search size={18} /> {t('home.searchMesh')}
            </Button>
            <Button onClick={() => { setCurrentTab('ceo'); navigate('/ceo'); }} className="bg-aura text-sovereign shadow-2xl shadow-aura/20">
              <MessageSquare size={18} /> {t('home.consultCEO')}
            </Button>
          </div>
        </header>

        {/* W1087 (P5.14 clause 4, FU-1269) - the one list of what waits on you, reached from the first screen */}
        <Card className="p-6 border-slate-900 bg-slate-950/40">
          <WaitingPanel />
        </Card>

        {/* §3A — the two primary journeys */}
        <section className="grid grid-cols-1 @[720px]:grid-cols-2 gap-6">
          {JOURNEYS.map((j, i) => (
            <motion.div key={j.id} initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.1 }}>
              <Card
                className="p-8 group cursor-pointer hover:border-aura/50 transition-all bg-slate-950/40 border-slate-900 flex flex-col h-full"
                onClick={() => { setCurrentTab(j.id); navigate(j.id === 'genesis' ? genesisRoute : j.route); }}
              >
                <div className="flex items-center justify-between mb-6">
                  <div className="w-14 h-14 rounded-2xl bg-aura/10 text-aura flex items-center justify-center group-hover:scale-110 transition-transform">
                    <j.icon size={28} />
                  </div>
                  <span className="text-[9px] font-black uppercase tracking-[0.25em] text-slate-500">{t(`${j.k}.eyebrow`, j.eyebrow)}</span>
                </div>
                <h3 className="text-2xl font-black text-white mb-3 uppercase tracking-tight">{t(`${j.k}.title`, j.title)}</h3>
                <p className="text-sm text-slate-400 font-semibold leading-relaxed mb-6 flex-1">{j.desc}</p>
                <div className="flex items-center gap-2 text-[11px] font-black uppercase text-aura tracking-widest">
                  {t(`${j.k}.cta`, j.cta)} <ArrowRight size={14} className="group-hover:translate-x-1 transition-transform" />
                </div>
              </Card>
            </motion.div>
          ))}
        </section>

        {/* §3 — what Workstation IDBO IS: one living organism, five things at once */}
        <section>
          <h3 className="text-[10px] font-black uppercase tracking-[0.25em] text-slate-400 mb-1">{t('home.whatItIs', 'What Workstation IDBO is')}</h3>
          {/* W493 (FU-205, sweep S6.18, C4) - "self-running" described levers that are all OFF by
              default (auto_evolve, auto_economy, auto_align, auto_compliance, auto_ship) and this page
              read none of them. It reads them now and says which are on. */}
          <p className="text-[11px] text-slate-500 mb-4 max-w-2xl">One living, biomimetic organism that is <span className="text-aura">simultaneously</span> all five — generated end-to-end, in-house.</p>
          <p className="text-[10px] text-slate-600 mb-4 max-w-2xl" data-testid="autonomy-levers">
            {notTheirs
              ? "Self-running is a set of heartbeat levers, which only an administrator's account reads and sets."
              : levers === undefined
              ? 'Reading the heartbeat levers…'
              : levers === null
              ? 'Self-running is a set of heartbeat levers; their state could not be read.'
              : levers.on.length === 0
              ? `Self-running is a set of ${levers.total} heartbeat levers and none is on: the organism runs
                 when you turn them on (Organism → Heartbeat).`
              : levers.beating === false
              ? `${levers.on.length} of ${levers.total} heartbeat levers are set (${levers.on.join(', ')}), but the
                 heartbeat is STOPPED, so none of them is running.`
              : `Self-running levers on: ${levers.on.join(', ')} — ${levers.on.length} of ${levers.total}`
                + (levers.beating === null ? ' (whether the heartbeat is beating could not be read).' : ', and the heartbeat is beating.')}
          </p>
          <div className="grid grid-cols-1 @[560px]:grid-cols-2 @[900px]:grid-cols-5 gap-3">
            {IDENTITIES.map(it => (
              <button key={it.n} type="button" onClick={() => navigate(it.route)}
                className="group text-left p-4 rounded-2xl bg-slate-900 border border-slate-800 hover:border-aura/50 transition-all">
                <div className="w-7 h-7 rounded-lg bg-aura/10 text-aura flex items-center justify-center font-black text-xs mb-2">{it.n}</div>
                <p className="font-black text-white text-xs leading-tight">{it.what}</p>
                <p className="text-[10px] text-slate-500 leading-snug mt-1">{it.desc}</p>
              </button>
            ))}
          </div>
        </section>

        {/* E5 — personalised "continue" strip: your recent outputs (from My Work), if any */}
        {recent.length > 0 && (
          <section>
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-[10px] font-black uppercase tracking-[0.25em] text-slate-400">{t('home.recent')}</h3>
              <button type="button" onClick={() => navigate('/my-work')} className="text-[10px] font-black uppercase tracking-widest text-slate-500 hover:text-white">{t('home.myWork')} &rarr;</button>
            </div>
            <div className="grid grid-cols-1 @[560px]:grid-cols-3 gap-3">
              {recent.map(r => (
                <button key={r.id} type="button" onClick={() => navigate('/my-work')}
                  className="text-left p-4 rounded-2xl bg-slate-900 border border-slate-800 hover:border-aura/50 transition-all">
                  <p className="font-black text-white text-xs truncate">{r.title}</p>
                  <p className="text-[9px] font-black uppercase tracking-widest text-slate-600 mt-1 truncate">
                    {new Date(r.ts).toLocaleDateString()}{r.domain ? ` · ${r.domain}` : ''}
                  </p>
                  {r.input && <p className="text-[10px] text-slate-500 mt-1.5 line-clamp-2">{r.input}</p>}
                </button>
              ))}
            </div>
          </section>
        )}

        {/* Capability pillars — the platform map */}
        <section>
          <h3 className="text-[10px] font-black uppercase tracking-[0.25em] text-slate-400 mb-4">{t('home.platform')}</h3>
          <div className="grid grid-cols-2 @[560px]:grid-cols-3 @[900px]:grid-cols-6 gap-3">
            {PILLARS.map(p => (
              <button key={p.route} type="button" onClick={() => navigate(p.route)}
                className="group text-left p-4 rounded-2xl bg-slate-900 border border-slate-800 hover:border-aura/50 transition-all">
                <div className="w-9 h-9 rounded-xl bg-aura/10 flex items-center justify-center mb-3"><p.icon size={15} className="text-aura" /></div>
                <p className="font-black text-white text-xs leading-tight">{p.name}</p>
                <p className="text-[10px] text-slate-500 leading-snug mt-1">{p.desc}</p>
              </button>
            ))}
          </div>
        </section>

        {/* Live status — all real data */}
        <div className="grid grid-cols-1 @[720px]:grid-cols-12 gap-10">
          <div className="@[720px]:col-span-8 space-y-10">
            <Card className="p-10 border-slate-900 bg-slate-950/20">
              <div className="flex justify-between items-center mb-8">
                <h3 className="text-2xl font-black text-white uppercase tracking-tight flex items-center gap-4">
                  <Clock size={24} className="text-highlight" /> Recent Activity
                </h3>
                <button type="button" onClick={() => navigate('/projects')} className="text-[10px] font-black uppercase tracking-widest text-slate-500 hover:text-white">All projects &rarr;</button>
              </div>
              <div className="space-y-4">
                {displayActivity.map(act => (
                  <div key={act.id} className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800 flex items-center justify-between gap-4 group hover:border-aura/20 transition-all">
                    <div className="flex items-center gap-6 min-w-0">
                      <div className="w-2 h-2 rounded-full bg-aura shrink-0" />
                      <div className="min-w-0">
                        <p className="text-sm font-bold text-white truncate">{act.msg}</p>
                        <p className="text-[10px] font-black text-slate-600 uppercase tracking-widest truncate">{act.type}{act.time ? ` • ${act.time}` : ''}</p>
                      </div>
                    </div>
                    {act.id !== 'placeholder' && (
                      <button type="button" onClick={() => navigate('/projects')}
                        className="text-[8px] py-1 px-3 border border-slate-700 rounded-lg text-slate-400 hover:text-white shrink-0 uppercase font-black tracking-widest">View</button>
                    )}
                  </div>
                ))}
              </div>
            </Card>
          </div>

          <div className="@[720px]:col-span-4 space-y-10">
            <Card className="p-10 bg-aura/5 border-aura/20 space-y-8">
              <div className="flex items-center gap-4">
                <div className="w-12 h-12 rounded-2xl bg-aura flex items-center justify-center text-sovereign shadow-xl shadow-aura/20"><Activity size={24} /></div>
                <div>
                  <h4 className="text-lg font-black text-white uppercase">{t('home.organism')}</h4>
                  {/* W494 (FU-110/FU-116) — this printed the mode beside the BLENDED figure as
                      "health". The blend cannot fall below 0.6 while no circuit is tracked, and the
                      mode is now decided on the measured part, so the two must agree: the measured
                      figure is what is shown. */}
                  <p className="text-[10px] font-black text-slate-500 uppercase tracking-widest"
                     data-testid="home-vitals-line">{notTheirs
                       ? "the organism's health is the administrator's to read"
                       : health
                       ? (health.measuredOnly === null
                         /* W494 (refutation) - `?? health.composite` fell back to the BLEND and labelled
                            it "measured health". On the organism's error path that blend is the constant
                            0.9 with nothing measured at all, so the most reachable page in the product
                            printed a fallback constant as a measurement. Absence is a third state. */
                         ? `${health.mode} · health not measured`
                         : `${health.mode} · ${Math.round(health.measuredOnly * 100)}% measured health`)
                       : 'reading vitals…'}</p>
                </div>
              </div>
              <div className="space-y-6 pt-6 border-t border-aura/10">
                <Vital label="Measured Health"
                       value={!health ? '—' : health.measuredOnly === null ? 'not measured'
                              : `${Math.round(health.measuredOnly * 100)}%`}
                       pct={health && health.measuredOnly !== null ? health.measuredOnly * 100 : null} tone="aura" />
                {/* the blend is not hidden: it is stated as the blend, beside the measured figure */}
                {health && health.unmeasuredShare > 0 && (
                  <p className="text-[10px] text-amber-400/80 font-bold -mt-4" data-testid="home-composite-health-basis">
                    {/* W494 — the figure above is now the MEASURED one, so this sentence describes the
                        BLEND instead of calling the displayed number part-unmeasured. */}
                    The blended composite is {Math.round(health.composite * 100)}%, of which
                    {' '}{Math.round(health.unmeasuredShare * 100)}% is not measured
                    ({health.unmeasuredTerms.join(', ')}).
                  </p>
                )}
                {/* W746 - these are the HOST's figures (every program on the machine), and an unread one says so */}
                <Vital label="Host CPU" value={!vitals ? '—' : vitals.cpu != null ? `${vitals.cpu.toFixed(1)}%${vitals.cpuWindow != null ? ` over ${vitals.cpuWindow} s` : ''}` : 'not measured'} pct={vitals?.cpu ?? null} tone="highlight" />
                <Vital label="Host memory" value={!vitals ? '—' : vitals.memory != null ? `${vitals.memory.toFixed(1)}%` : 'not measured'} pct={vitals?.memory ?? null} tone="highlight" />
                <div className="flex justify-between items-center text-[10px] font-black uppercase text-slate-500 tracking-widest">
                  <span>Projects</span><span className="text-emerald-400">{vitals?.totalProjects ?? '—'}</span>
                </div>
                {/* W2407 - the organism page is the administrator's: not offered to another account */}
                {!notTheirs && (
                <Button onClick={() => navigate('/organism')} variant="outline" className="w-full text-[10px] py-4 uppercase font-black border-aura/20 text-aura">
                  {t('home.openOrganism')}
                </Button>
                )}
              </div>
            </Card>
          </div>
        </div>
      </div>
    </>
  );
};

// W746 - pct is null for a figure that was not read, and then no meter is drawn: an empty bar reads as 0%
const Vital: React.FC<{ label: string; value: string; pct: number | null; tone: 'aura' | 'highlight' }> = ({ label, value, pct, tone }) => (
  <div className="space-y-2">
    <div className="flex justify-between items-center text-[10px] font-black uppercase text-slate-500 tracking-widest">
      <span>{label}</span><span className={tone === 'aura' ? 'text-aura' : 'text-highlight'}>{value}</span>
    </div>
    {pct !== null && (
      <div className="w-full h-1.5 bg-slate-900 rounded-full overflow-hidden">
        <div className={`h-full ${tone === 'aura' ? 'bg-aura' : 'bg-highlight'} transition-all duration-1000`} style={{ width: `${Math.min(100, Math.max(0, pct))}%` }} />
      </div>
    )}
  </div>
);
