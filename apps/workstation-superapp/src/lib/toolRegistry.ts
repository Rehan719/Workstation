// W470 (P1.13 catalogue honesty) — the ONE registry of the Domains section's tools.
//
// Every hub mounts its tool titles from here (`toolsFor('/law').research.title`), and both front doors
// (DomainsHub, AIToolsCatalogue) derive their counts and their launch links from here — so a tool added
// hub-by-hub can no longer leave the front door under-counting it (the R5.8 drift: 23 advertised, 18
// listed, 24 mounted). The suite parses this file and every hub and fails when they disagree.
//
// `tab` is the hub's ?tab= key. `kind`:
//   form     — a <DomainTool> form (the count P1.13 guards);
//   custom   — a hand-built surface on the hub that runs a real backend route (Law's analyser, the
//              Employment Application Studio);
//   flagship — the Religion domain's Quran Education Platform (the Owner's directive 2026-09-03: QEP
//              lives in Religion, and nowhere else).
export type ToolKind = 'form' | 'custom' | 'flagship';
export interface ToolEntry { tab: string; title: string; desc: string; kind: ToolKind }
export interface DomainTools { name: string; route: string; tools: ToolEntry[] }

const form = (tab: string, title: string, desc: string): ToolEntry => ({ tab, title, desc, kind: 'form' });

export const TOOL_REGISTRY: DomainTools[] = [
  { name: 'Religion', route: '/religion', tools: [
    // W498 (FU-203, class C6) — the front-door cards described scholarship the runs do not perform on
    // the deterministic floor, while the tool pages themselves disclosed it correctly. The card says
    // what comes out.
    form('dialogue', 'Comparative Fiqh Research', 'A structured research frame on a question of jurisprudence within a chosen madhab — AI-composed, never a fatwa; on the floor the sources and the school position are withheld.'),
    //  G184 (W3543) - the Owner's ruling of 27 December 2026: no AI here writes commentary on a verse
    form('tafsir', "Qur'an Passage", 'Read a passage of the Qur\'an by its chapter and verse numbers, from an authorised source, never generated. No AI here explains or interprets a verse: the page says what you can do instead.'),
    form('halal', 'Halal Certification Pre-Assessment', 'Halal pre-assessment of a product and its ingredients: flags, process concerns, certification guidance.'),
    form('hadith', 'Hadith Study (Ulum al-Hadith)', 'A study frame on a hadith — research only, never a ruling. On the deterministic floor the identification, matn, isnad, grading and sharh are withheld: a grade nothing verified is not offered at all.'),
    { tab: 'qep', kind: 'flagship', title: 'Quran Education Platform', desc: 'The Religion domain’s flagship: authentic Quran text from the recognised sources, real SM-2 hifz scheduling, honest written recall, provenance-labelled AI. Recitation is never scored.' },
  ]},
  { name: 'Science', route: '/science', tools: [
    //  W2300 (SC01, P10.1) - a model's draft with no source retrieved is not a report of evidence, and an outline is not a
    //  review: each card says what comes out
    form('research', 'Research Synthesiser', 'A structured draft composed by the model, with no sources retrieved, on a research question seen through the methodology you choose.'),
    form('hypothesis', 'Hypothesis Generator', 'Candidate hypotheses for a research question: a null and an alternative, a rationale and a suggested test. Any feasibility or novelty figure in the text is the composing model’s own estimate, not a measurement.'),
    form('design', 'Experiment Designer', 'A draft study design composed by the model (or the floor) from a hypothesis: variables, controls, sampling and power, procedure, analysis plan, validity, ethics. No study is run or checked.'),   // FU-2246 (G15, W2311)
    form('literature', 'Literature Review', 'A themed outline and search strategy for a review you would run (themes, search terms, gaps); no search is run here.'),
  ]},
  { name: 'Education', route: '/education', tools: [
    //  W1821 (P5.12's boundary) - a draft for a teacher to check, never a plan called ready for a classroom
    form('lessons', 'Lesson Plan Generator', 'A lesson plan draft for a teacher to check and adapt (objectives, sequence, differentiation, assessment).'),
    form('curriculum', 'Curriculum Designer', 'A week-by-week curriculum outline with objectives and assessment. Only a framework\'s name is held, so nothing is checked against one.'),
    form('assessment', 'Assessment Builder', 'Quizzes, rubrics, exams, project briefs and formative checks with mark schemes.'),
    form('feedback', 'Marking & Feedback', 'Mark a student’s work against the task and rubric with constructive feedback and an indicative level. An aid to your judgement, never a grade.'),
  ]},
  { name: 'Law', route: '/law', tools: [
    //  W662 (FU-726) - a FORM tool now: it runs on the shared DomainTool like the two below it
    //  W1741 - each title and description says plainly what the form does and does not do
    form('compliance', 'What the clauses of a document commonly mean', 'Explains in general terms what clauses of this kind commonly mean and lists questions for a solicitor. It does not assess the risks in your document, recommend changes or propose terms.'),
    form('draft', 'Legal Document Drafter', 'Writes a first draft from a template for your parties: a starting point a solicitor must review before anyone relies on it, signs it or sends it.'),
    form('research', 'General legal information', 'General information about the law, the options people commonly have and where to get help. It does not apply the law to your situation or say what you should do. Not legal advice.'),
  ]},
  { name: 'Care', route: '/care', tools: [
    form('clinical', 'Clinical Handover (SBAR)', 'Compose a structured clinical handover in the SBAR/ISBAR framework.'),
    form('care-plan', 'Care plan organiser', 'A draft organiser of what you supply: goals, interventions, review schedule. Not a care plan.'),
    form('risk', 'Clinical Risk Assessment', 'Score NEWS2 from its published chart; nothing is composed and nothing interprets the score. MUST and Waterlow are withheld on their owners\' terms. A decision aid.'),   // W789 (FU-1157)
    form('safeguarding', 'Safeguarding process guidance', 'For a concern about an adult in England: the process under the Care Act 2014 (immediate safety, category, who to notify, what to record). A concern about a child gets the children\'s route.'),
  ]},
  { name: 'Employment', route: '/employment', tools: [
    { tab: 'studio', kind: 'custom', title: 'Application Studio', desc: 'One flow for a whole application: ingest your documents, target a role, and produce the tailored CV, cover letter and supporting statement together.' },
    form('cv', 'CV / Résumé Tailor', 'Tailor a CV to a target role — achievement-led, ATS-friendly.'),
    form('cover', 'Cover Letter', 'A focused, tailored cover letter with no generic filler.'),
    form('application', 'Application Form & Supporting Statement', 'A criterion-by-criterion supporting statement and form answers from the person specification — never inventing experience.'),
    form('interview', 'Interview Preparation', 'Likely questions plus STAR-method answer frameworks.'),
    form('path', 'Career Path & Skills Gap', 'A development roadmap from your current to your target role, with an honest assessment.'),
    form('salary', 'Salary & Offer Negotiation', 'Market positioning, a target range, negotiation scripts, non-salary levers and BATNA. Reasoned guidance, not live salary data.'),
  ]},
];

export const TOOL_TOTAL = TOOL_REGISTRY.reduce((n, d) => n + d.tools.length, 0);

/** The tools of one hub keyed by tab, so a hub writes `T.research.title` and can never spell its own title differently. */
export function toolsFor(route: string): Record<string, ToolEntry> {
  const d = TOOL_REGISTRY.find(x => x.route === route);
  if (!d) throw new Error(`toolRegistry: no domain at ${route}`);
  return Object.fromEntries(d.tools.map(t => [t.tab, t]));
}
