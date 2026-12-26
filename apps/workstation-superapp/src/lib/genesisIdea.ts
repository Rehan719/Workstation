// W1254 - what the Genesis page checks before it launches a journey, and what it keeps for the person who typed it.
//
// Found on the live site (the Owner's report of 2026-11-27): Genesis took "TEST: something to help people", asked
// nothing, and registered an enterprise from it with its body pending, asking for a name only afterwards; a refresh or
// a visit to another page lost the idea and the result; and the domain started on Science, chosen for the person.
//
// 1. ideaCheck: whether an idea says enough to plan from. A fixed rule over the words typed: no model is asked, so it
//    answers the same on every machine, with or without a model. IDEA_RULE says it in plain words.
// 2. inferDomain: which of the six domains the idea's own words point to, offered for the person to confirm. Nothing
//    is chosen for them.
// 3. recallGenesis / rememberGenesis / forgetGenesis: the idea, its domain, the enterprise's name and the latest
//    result's id in My Work, kept in this browser's localStorage under the account signed in (the token's uid), so they
//    are there again after a refresh, a sign-in or a visit elsewhere. One account's are never read for another.
import { getToken } from './auth';
import { accountOf } from './sameSignIn';   // W1700 - the one reading of the account a token was issued to
import { DOMAINS, DOMAIN_LABELS } from './taxonomy';

export type Aspect = 'who' | 'what' | 'where';
export interface IdeaQuestion { key: Aspect | 'more'; ask: string; example: string; label: string }
export interface IdeaCheck { thin: boolean; ownWords: string[]; missing: Aspect[]; questions: IdeaQuestion[] }

/** The rule, in the words the page shows beside the questions. */
export const IDEA_RULE = 'Genesis asks first when an idea does not yet say enough to plan from: when, leaving aside a '
  + 'label before a colon (such as "TEST:") and words that fit any idea (such as "something", "help" and "people"), it '
  + 'has fewer than three words of its own, or when it leaves out two or more of these: who it is for, what they will '
  + 'get or pay for, and where.';

//  a label typed before a colon to mark a try-out ("TEST:", "Draft:"): one word, so "Help for carers: ..." is kept
const LABEL = /^\s*[\p{L}\p{N}]{1,12}\s*:\s*/u;
//  words that hold an idea together and say nothing about it
const STOP = new Set(('a an the to of for and or but nor in on at by with from into onto about over under that this these '
  + 'those it its is are was were be been being am will would can could should may might must shall do does did has had '
  + 'have i we you they she them us our your their my me so as if then than there here which who whom whose what '
  + 'when where why how not no yes also too only own each such via per test testing').split(' '));
//  words that fit any idea: an idea made of these says nothing a plan could start from
const FILLER = new Set(('something anything everything nothing thing things stuff help helps helping helped helpful '
  + 'people person persons everyone everybody someone somebody anyone anybody others world good better best great '
  + 'nice new make makes making made get gets getting idea ideas project projects way ways life lives all more most '
  + 'very really just some any every many lot lots kind sort etc solution solutions problem problems business '
  + 'businesses startup company venture concept use using improve improving change changing support supporting '
  + 'easier easy simple happy').split(' '));

//  WHO it is for: a group of people named by what they are
const WHO = new Set(('children child kids kid pupils pupil students student learners learner parents parent families '
  + 'family mothers mother mums fathers father dads carers carer caregivers patients patient elderly older pensioners '
  + 'seniors youth young teenagers teens adults women men girls boys refugees refugee migrants immigrants tenants '
  + 'tenant landlords residents resident neighbours neighbors members member workers worker employees employers staff '
  + 'jobseekers unemployed volunteers customers customer clients client users owners shopkeepers traders shops farmers '
  + 'growers drivers teachers schools nurses doctors clinicians charities mosques churches congregations communities '
  + 'community veterans disabled homeless graduates apprentices freelancers makers artists musicians scholars '
  + 'researchers readers writers beginners newcomers survivors widows orphans prisoners commuters cyclists').split(' '));
//  WHAT they will get or pay for: a thing offered, or a word of exchange
const WHAT = new Set(('service services app apps website platform tool tools library libraries course courses class classes '
  + 'lesson lessons tutoring tuition training workshop workshops mentoring coaching advice clinic clinics delivery '
  + 'deliveries meals meal food shop store market marketplace subscription subscriptions membership rental rentals '
  + 'hire lending loan loans repair repairs cleaning transport lifts rides housing rooms childcare check checks '
  + 'reminder reminders booking bookings map directory register kit kits box boxes product products software game '
  + 'games guide guides network club clubs fund grants insurance therapy counselling tracker tracking scheme '
  + 'programme program pay pays paid buy buys sell sells selling rent rents lend lends borrow borrows subscribe fee '
  + 'fees price prices charge charges cost costs donate donation donations swap swaps exchange').split(' '));
//  WHERE: a kind of place, or a place named after "in", "at", "across", "around", "near" or "throughout"
const WHERE = new Set(('street streets road roads neighbourhood neighbourhoods neighborhood estate estates village villages '
  + 'town towns city cities borough county district region area areas local locally nationwide national country '
  + 'countries online remote remotely home homes school schools mosque mosques church churches hospital hospitals '
  + 'centre centres center office offices campus park parks high-street worldwide global uk england scotland wales '
  + 'ireland europe london').split(' '));
const NAMED_PLACE = /\b(?:in|at|across|around|near|throughout)\s+(?:the\s+)?\p{Lu}[\p{L}'-]+/u;

const QUESTIONS: Record<Aspect | 'more', IdeaQuestion> = {
  who: { key: 'who', label: 'Who it is for', ask: 'Who is it for?',
         example: 'For example: older people living alone, parents of young children, or small shops on one high street.' },
  what: { key: 'what', label: 'What they get or pay for', ask: 'What will they get, or pay for?',
          example: 'For example: a weekly class, a repair service, or an app that reminds them.' },
  where: { key: 'where', label: 'Where', ask: 'Where will it happen?',
           example: 'For example: one town, a school, or online across the UK.' },
  more: { key: 'more', label: 'What it does', ask: 'What will it do for them?', example: 'Say it in a sentence or two.' },
};

const words = (text: string): string[] =>
  (text.toLowerCase().match(/[\p{L}\p{N}][\p{L}\p{N}'-]*/gu) ?? []).map(w => w.replace(/'s?$/, ''));

/** Whether an idea says enough to plan from, by IDEA_RULE: its own words, the aspects it leaves out, and the one to
 *  three questions to ask when it is too thin (one per aspect left out, in the order who, what, where). */
export function ideaCheck(text: string): IdeaCheck {
  const body = String(text ?? '').replace(LABEL, '');
  const all = words(body);
  const has = (set: Set<string>) => all.some(w => set.has(w) || w.split('-').some(p => set.has(p)));
  const ownWords = [...new Set(all.filter(w => w.length >= 3 && !/^\d+$/.test(w) && !STOP.has(w) && !FILLER.has(w)))];
  const missing: Aspect[] = [];
  if (!has(WHO)) missing.push('who');
  if (!has(WHAT)) missing.push('what');
  if (!has(WHERE) && !NAMED_PLACE.test(body)) missing.push('where');
  const thin = ownWords.length < 3 || missing.length >= 2;
  const questions = !thin ? [] : missing.length ? missing.map(k => QUESTIONS[k]) : [QUESTIONS.more];
  return { thin, ownWords, missing, questions };
}

/** The idea with the person's answers added, one line each, so the journey is sent what they said. */
export function withAnswers(idea: string, questions: IdeaQuestion[], answers: Record<string, string>): string {
  const lines = questions.filter(q => (answers[q.key] ?? '').trim()).map(q => `${q.label}: ${answers[q.key].trim()}`);
  return lines.length ? `${idea.trim()}\n${lines.join('\n')}` : idea;
}

//  the words in an idea that point to each domain; a guess offered for the person to confirm, never a choice
const DOMAIN_WORDS: Record<string, string[]> = {
  religion: ['faith', 'religion', 'religious', 'mosque', 'mosques', 'church', 'churches', 'temple', 'synagogue', 'prayer',
             'prayers', 'worship', 'congregation', 'congregations', 'imam', 'waqf', 'zakat', 'spiritual', 'scripture'],
  science: ['science', 'scientific', 'research', 'laboratory', 'lab', 'experiment', 'experiments', 'climate', 'energy',
            'solar', 'chemistry', 'physics', 'biology', 'engineering', 'sensor', 'sensors', 'carbon', 'environmental'],
  education: ['school', 'schools', 'pupils', 'pupil', 'students', 'student', 'learners', 'teacher', 'teachers', 'teaching',
              'lesson', 'lessons', 'tutoring', 'tuition', 'curriculum', 'homework', 'literacy', 'maths', 'exam', 'exams',
              'university', 'college', 'classroom', 'education'],
  law: ['law', 'legal', 'lawyer', 'solicitor', 'court', 'courts', 'tribunal', 'rights', 'tenancy', 'contract', 'contracts',
        'eviction', 'immigration', 'visa', 'dispute', 'disputes', 'regulation', 'compliance'],
  employment: ['job', 'jobs', 'employment', 'employer', 'employers', 'employee', 'employees', 'hiring', 'recruitment',
               'career', 'careers', 'cv', 'interview', 'interviews', 'apprenticeship', 'apprenticeships', 'unemployed',
               'jobseekers', 'wages', 'salary', 'workplace'],
  care: ['care', 'carer', 'carers', 'caring', 'elderly', 'patients', 'patient', 'health', 'healthcare', 'nurse', 'nurses',
         'clinic', 'hospital', 'dementia', 'disability', 'disabled', 'wellbeing', 'loneliness', 'lonely', 'respite',
         'nursing'],
};

/** The domain the idea's own words point to most, with those words; null when none do or two point equally. */
export function inferDomain(text: string): { domain: string | null; label: string; words: string[] } {
  const ws = new Set(words(String(text ?? '')));
  const scored = (DOMAINS as readonly string[]).map(d => ({ d, hit: DOMAIN_WORDS[d].filter(w => ws.has(w)) }))
    .sort((a, b) => b.hit.length - a.hit.length);
  const [first, second] = scored;
  if (!first.hit.length || first.hit.length === second.hit.length) return { domain: null, label: '', words: [] };
  return { domain: first.d, label: DOMAIN_LABELS[first.d], words: first.hit };
}

// ── What is kept for the person ─────────────────────────────────────────────────────────────────────────────────

export interface GenesisMemory {
  idea: string; domain: string; name: string;
  resultId?: string;                                  // the latest result's id in My Work (lib/outputHistory)
  seen?: boolean;                                     // whether that result was shown on this page when it came
  running?: { recordId: string; startedAt: number } | null;   // a journey sent and not yet answered
  at: number;
}
const PREFIX = 'ws_genesis_memory_v1:';

/** The account what is kept belongs to: the id the stored sign-in was issued to (the token's uid), '' with no
 *  sign-in (sign-in off), or null when the stored sign-in cannot be read, and then nothing is kept or put back. The
 *  token is read here, not checked: the server checks it on every call. */
export function genesisPerson(): string | null {
  let t: string | null;
  try { t = getToken(); } catch { return null; }
  if (!t) return '';
  return accountOf(t);   // W1700 - read in lib/sameSignIn.ts, where every reading of a token's account is made
}

/** What was kept for an account (the one signed in now, unless another is named), or null. */
export function recallGenesis(by: string | null = genesisPerson()): GenesisMemory | null {
  if (by === null) return null;
  try {
    const raw = localStorage.getItem(PREFIX + by);
    const m = raw ? JSON.parse(raw) : null;
    if (!m || typeof m !== 'object' || typeof m.idea !== 'string') return null;
    return { idea: m.idea, domain: typeof m.domain === 'string' ? m.domain : '', name: typeof m.name === 'string' ? m.name : '',
             resultId: typeof m.resultId === 'string' ? m.resultId : undefined, seen: m.seen !== false,
             running: m.running && typeof m.running.recordId === 'string' ? m.running : null, at: Number(m.at) || 0 };
  } catch { return null; }
}

//  G185 (FU-3513) - SIGNING OUT CLEARS IT. A person who signs out of a shared browser leaves nothing of an idea behind: the
//  memory, a seed handed to the page and every draft kept in this tab go (review 1: an enterprise's message too). (A session that ends by itself is not a sign-out: the
//  person is sent to sign in and finds their idea again, as W1253 and W1254 decided.) A journey's answer that comes back
//  after the sign-out is not kept for that account either, in this tab or in another whose copy was removed.
const signedOut = new Set<string>();
if (typeof window !== 'undefined') {
  window.addEventListener('storage', e => {
    if (e.key && e.key.startsWith(PREFIX) && e.newValue === null) signedOut.add(e.key.slice(PREFIX.length));
  });
}
export function forgetGenesisAtSignOut(): void {
  const by = genesisPerson();
  if (by !== null) signedOut.add(by);
  forgetGenesis();
  try {
    const mine: string[] = [];
    for (let i = 0; i < sessionStorage.length; i += 1) {
      const k = sessionStorage.key(i);
      if (k && (k.startsWith('ws_genesis_') || k.startsWith('ws_draft_'))) mine.push(k);
    }
    mine.forEach(k => sessionStorage.removeItem(k));
  } catch { return; }
}

/** Keep these fields for an account, over what was kept. Says whether it was kept. The account is the one signed in
 *  now, unless another is named: a journey's answer is kept for the account that sent it, even when the sign-in was
 *  cleared or changed while it was out (a session that ended answers 401 and is cleared before the answer is read). */
export function rememberGenesis(part: Partial<GenesisMemory>, by: string | null = genesisPerson()): boolean {
  if (by === null) return false;
  if (signedOut.has(by)) {
    if (by !== genesisPerson()) return false;         // G185 - they signed out: nothing of theirs is kept again
    signedOut.delete(by);
  }
  const was = recallGenesis(by) ?? { idea: '', domain: '', name: '', at: 0 };
  const next: GenesisMemory = { ...was, ...part, at: Date.now() };
  try {
    if (!next.idea.trim() && !next.domain && !next.name.trim() && !next.resultId && !next.running) {
      localStorage.removeItem(PREFIX + by);
      return true;
    }
    localStorage.setItem(PREFIX + by, JSON.stringify(next));
    return true;
  } catch { return false; }
}

/** "Start over": nothing is kept for the account signed in now. */
export function forgetGenesis(): void {
  const by = genesisPerson();
  if (by === null) return;
  try { localStorage.removeItem(PREFIX + by); } catch { return; }
}
