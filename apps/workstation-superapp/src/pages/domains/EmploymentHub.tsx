import KeptQuestions from '../../components/KeptQuestions';   // W1758 (M18)
import React from 'react';
import { Card, Badge, Button } from '@workstation/ui';
import { Layers, Briefcase, History } from 'lucide-react';
import { motion } from 'framer-motion';
import { useAdaptiveUI } from '../../components/AdaptiveUIProvider';
import { ApplicationStudio } from '../../components/employment/ApplicationStudio';
import { DomainTool } from '../../components/DomainTool';
import { toolsFor } from '../../lib/toolRegistry';
import { useTab } from '../../lib/useTab';   // W1027 - the tab is in the address

const EMPLOYMENT_TABS = ['studio', 'cv', 'cover', 'application', 'interview', 'path', 'salary'] as const;

export const EmploymentHub: React.FC = () => {
  const T = toolsFor('/employment');   // W470 — the one tool registry the front doors count from
  const { layout, emotionalAdjustment } = useAdaptiveUI();
  // W454 (P1.6, ledger 1.6) — the hub opens on the CV tools; the Application Studio (whose job search is
  // AI-synthesised examples, not a live board) is one click away and says what it is.
  //  W1027 - and the tab is in the address: a tab the hub does not have opens the CV tools
  const [activeTab, setActiveTab] = useTab(EMPLOYMENT_TABS, 'cv');

  //  W1056 - the deferred scroll is cancelled when the hub is closed: left pending, it ran after the page was gone,
  //  and in a rendered test after its document was torn down, which failed the whole run
  const pendingScroll = React.useRef<{ frame?: number; timer?: ReturnType<typeof setTimeout> }>({});
  React.useEffect(() => {
    const pending = pendingScroll.current;
    return () => {
      if (pending.frame !== undefined) cancelAnimationFrame(pending.frame);
      if (pending.timer !== undefined) clearTimeout(pending.timer);
    };
  }, []);
  const scrollToSection = (id: string) => {
    // Defer until the tab's content has mounted.
    pendingScroll.current.frame = requestAnimationFrame(() => {
      pendingScroll.current.timer = setTimeout(() => {
        document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 50);
    });
  };

  // W491 (sweep S9.11, C10) — a control's label names what the control does. This one was called
  // "Career Path" and opened the Application Studio's input-materials block, while the hub's OWN
  // Career Path tool (tab 'path', /api/v1/employment/career-path) sat one tab away. It opens that.
  const handleCareerPath = () => {
    setActiveTab('path');
  };

  const handleNewOpportunity = () => {
    setActiveTab('studio');
    scrollToSection('job-search-engine-section');
  };

  return (
    <div className="space-y-12 pb-24">
      <header className="flex flex-col @[480px]:flex-row @[480px]:justify-between @[480px]:items-end gap-6">
        <div className="min-w-0">
          <h1 className="text-3xl @[480px]:text-4xl @[680px]:text-6xl font-black mb-1 text-white tracking-tighter uppercase break-words">Nexus of Talent</h1>
          <div className="flex flex-wrap items-center gap-y-2 gap-x-4">
             <p className="text-aura font-black uppercase text-[10px] tracking-[0.3em]">Workforce Orchestration • Skill Mesh • Employment Hub</p>
             {/* W493 (FU-154, sweep S10.5, C4) - saved preferences, not adaptations: only these
                 badges read the values; no affordance is gated on the mode and no request carries
                 the tone. */}
             <Badge color="highlight" className="text-[8px] shrink-0"
                    title="a saved preference - no affordance on this hub is gated on it yet">{layout} MODE (saved pref.)</Badge>
             <Badge color="aura" className="text-[8px] shrink-0"
                    title="a saved preference - no request from this hub carries it yet">{emotionalAdjustment} TONE (saved pref.)</Badge>
          </div>
        </div>
        <div className="flex flex-wrap gap-4 shrink-0">
           <Button variant="outline" onClick={handleCareerPath}><History size={18} /> Career Path</Button>
           <Button onClick={handleNewOpportunity} className="bg-aura text-sovereign shadow-xl shadow-aura/20">
              <Briefcase size={18} /> New Opportunity
           </Button>
        </div>
      </header>

      <Card className="p-10 space-y-10">
         <div className="flex flex-col @[480px]:flex-row @[480px]:justify-between @[480px]:items-center gap-6 border-b border-white/5 pb-8">
            <h3 className="text-2xl font-black text-white flex items-center gap-4 uppercase tracking-tight min-w-0 shrink-0">
               <Layers size={24} className="text-aura shrink-0" />
               <span className="truncate">Employment Engines</span>
            </h3>
            <div className="flex gap-2 @[480px]:gap-4 p-1 rounded-2xl bg-slate-900 border border-slate-800 max-w-full overflow-x-auto custom-scrollbar">
               {([['studio', T['studio'].title], ['cv', 'CV Tailor'], ['cover', 'Cover Letter'], ['application', 'Application Form'], ['interview', 'Interview Prep'], ['path', 'Career Path'], ['salary', 'Salary Negotiation']] as [string, string][]).map(([id, label]) => (
                 <button key={id} type="button" onClick={() => setActiveTab(id)} className={`shrink-0 whitespace-nowrap px-3 @[480px]:px-4 py-2 rounded-xl text-[10px] font-black uppercase tracking-widest transition-all ${activeTab === id ? 'bg-slate-800 text-aura shadow-lg' : 'text-slate-500 hover:text-white'}`}>{label}</button>
               ))}
            </div>
         </div>

         <div className="space-y-12">
            {activeTab === 'studio' ? (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
                 <ApplicationStudio title={T['studio'].title} />
              </motion.div>
            ) : activeTab === 'cv' ? (
              <DomainTool
                title={T['cv'].title}
                description={<>Tailor your CV to a target role — Workstation's <span className="text-aura">own</span> AI rewrites it as achievement-led, ATS-friendly bullets, in-house.</>}
                endpoint="/api/v1/employment/cv"
                resultKey="cv"
                submitLabel="Tailor CV"
                fields={[
                  { name: 'target_role', label: 'Target role', type: 'text', placeholder: 'e.g. Senior Data Engineer' },
                  { name: 'experience', label: 'Experience summary', type: 'textarea', placeholder: 'your career history, achievements, and context' },
                  { name: 'skills', label: 'Key skills (one per line)', type: 'list', placeholder: 'Python\nSpark\nAWS' },
                  { name: 'seniority', label: 'Seniority', type: 'select', options: ['entry', 'mid', 'senior', 'lead', 'executive'], default: 'mid' },
                ]}
              />
            ) : activeTab === 'cover' ? (
              <DomainTool
                title={T['cover'].title}
                description={<>Draft a focused, tailored cover letter — Workstation's <span className="text-aura">own</span> AI, in-house, no generic filler.</>}
                endpoint="/api/v1/employment/cover-letter"
                resultKey="cover_letter"
                submitLabel="Draft cover letter"
                fields={[
                  { name: 'target_role', label: 'Target role', type: 'text', placeholder: 'e.g. Product Manager' },
                  { name: 'company', label: 'Company (optional)', type: 'text', placeholder: 'e.g. Acme Ltd' },
                  { name: 'highlights', label: 'What to emphasise', type: 'textarea', placeholder: 'key achievements / motivation' },
                  { name: 'tone', label: 'Tone', type: 'select', options: ['professional', 'warm', 'concise', 'enthusiastic'], default: 'professional' },
                ]}
              />
            ) : activeTab === 'application' ? (
              <DomainTool
                title={T['application'].title}
                description={<>Paste the person specification and your experience — Workstation's <span className="text-aura">own</span> AI drafts a criterion-by-criterion supporting statement and answers your form questions, in-house, never inventing experience.</>}
                endpoint="/api/v1/employment/application"
                resultKey="statement"
                submitLabel="Draft application"
                fields={[
                  { name: 'target_role', label: 'Target role', type: 'text', placeholder: 'e.g. Band 5 Staff Nurse' },
                  { name: 'organisation', label: 'Organisation (optional)', type: 'text', placeholder: 'e.g. NHS Trust / charity name' },
                  { name: 'person_spec', label: 'Person specification / selection criteria', type: 'textarea', placeholder: 'paste the essential & desirable criteria' },
                  { name: 'experience', label: 'Your relevant experience', type: 'textarea', placeholder: 'your evidence, achievements, and context' },
                  { name: 'questions', label: 'Application-form questions (one per line)', type: 'list', placeholder: 'Describe a time you handled a deteriorating patient.\nWhy this organisation?' },
                  { name: 'word_limit', label: 'Word limit (0 = none)', type: 'text', default: '0' },
                ]}
              />
            ) : activeTab === 'interview' ? (
              <DomainTool
                title={T['interview'].title}
                description={<>Prepare for an interview — Workstation's <span className="text-aura">own</span> AI gives likely questions + STAR frameworks, in-house.</>}
                endpoint="/api/v1/employment/interview-prep"
                resultKey="prep"
                submitLabel="Prepare"
                fields={[
                  { name: 'target_role', label: 'Target role', type: 'text', placeholder: 'e.g. Backend Engineer' },
                  { name: 'seniority', label: 'Seniority', type: 'select', options: ['entry', 'mid', 'senior', 'lead', 'executive'], default: 'mid' },
                  { name: 'competencies', label: 'Focus competencies (one per line)', type: 'list', placeholder: 'system design\nownership' },
                ]}
              />
            ) : activeTab === 'path' ? (
              <DomainTool
                title={T['path'].title}
                description={<>Map a development roadmap from your current to your target role — Workstation's <span className="text-aura">own</span> AI, in-house, with an honest assessment.</>}
                endpoint="/api/v1/employment/career-path"
                resultKey="roadmap"
                submitLabel="Map roadmap"
                fields={[
                  { name: 'current_role', label: 'Current role', type: 'text', placeholder: 'e.g. QA Analyst' },
                  { name: 'target_role', label: 'Target role', type: 'text', placeholder: 'e.g. SDET' },
                  { name: 'experience_years', label: 'Years of experience', type: 'text', default: '3' },
                  { name: 'constraints', label: 'Constraints (optional)', type: 'text', placeholder: 'e.g. evenings only, 12-month horizon' },
                ]}
              />
            ) : activeTab === 'salary' ? (
              <DomainTool
                title={T['salary'].title}
                description={<>Build a compensation strategy — Workstation's <span className="text-aura">own</span> AI gives market positioning, a target range, negotiation scripts, non-salary levers and BATNA, in-house. Reasoned guidance, not live salary data.</>}
                endpoint="/api/v1/employment/salary-negotiation"
                resultKey="plan"
                submitLabel="Build strategy"
                fields={[
                  { name: 'target_role', label: 'Target role', type: 'text', placeholder: 'e.g. Senior Software Engineer' },
                  { name: 'location', label: 'Location (optional)', type: 'text', placeholder: 'e.g. London, UK' },
                  { name: 'seniority', label: 'Seniority', type: 'select', options: ['entry', 'mid', 'senior', 'lead', 'executive'], default: 'mid' },
                  { name: 'experience_years', label: 'Years of experience', type: 'text', default: '3' },
                  { name: 'current_salary', label: 'Current salary (optional)', type: 'text', placeholder: 'e.g. £55,000' },
                  { name: 'offered_salary', label: 'Offer on the table (optional)', type: 'text', placeholder: 'e.g. £70,000' },
                  { name: 'leverage', label: 'Leverage (optional)', type: 'textarea', placeholder: 'e.g. competing offer, scarce skills, strong performance' },
                ]}
              />
            ) : null /* W1027 - an address naming a tab the hub does not have opens the CV tools, so none is left
                        unchosen ("Select an engine to begin." stood here with no tab chosen) */}
         </div>
      </Card>
      {/* W1758 (M18; P4.2) - what is kept of your questions on this page, seen and deleted by you (signed in) */}
      <Card className="p-6"><KeptQuestions page="employment" title="What is kept of your Employment questions" /></Card>
    </div>
  );
};
