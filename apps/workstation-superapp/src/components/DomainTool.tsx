import { silenceIsRight } from './ReadFailures';   // W961 (FU-1181)
import React, { useEffect, useState } from 'react';
import { provenanceBadge, qmsChip, provenanceLine, axiosDetail, apiJson, errorMessage } from '../lib/api';
import { FallbackFold, NoModelDetails, NoModelNotice, everyCallFloorServed } from './NoModelNotice';   // W1975
import { sha256Hex } from '../lib/fingerprint';   // W965 (FU-1190)
import { useT } from '../lib/i18n';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { Card, Button } from '@workstation/ui';
import { Loader2, Sparkles, Copy, Download, Check, Rocket } from 'lucide-react';
import { AttachDocument, appendDocBlock } from './AttachDocument';
import { DictateButton } from './DictateButton';
import { isSignedIn, listOutputs, saveOutput } from '../lib/outputHistory';
import { ANSWER_SET_ASIDE, signInNow, stillSignedIn } from '../lib/outputHistory';   // W1690 - kept for who asked
import { getPrefs } from '../lib/userPrefs';
import { ServingNow } from './ServingNow';   // W737 (FU-1020, FU-1013)
import { ReviewOptions } from './ReviewOptions';   // W925 (P5.15 release)
import { WhyStayed } from './WhyStayed';   // FU-3774
import { unquoted } from '../lib/whyStayed';
import { SendOutside } from './SendOutside';   // FU-3771 - the person's own tick, for this one request
import { AdultLearnersConfirm } from './AdultLearnersConfirm';   // W1261 (the Owner's ruling 4 of 2026-11-27)
import { RichText } from './RichText';   // W1255 - an answer is rendered as formatted text, never as raw markdown

export interface DomainField {
  name: string;
  label: string;
  type?: 'text' | 'textarea' | 'select' | 'keyvalue' | 'list' | 'claims' | 'number';
  options?: string[];
  optionLabels?: Record<string, string>;   // W816 (FU-835) - what a select shows for an option; its value is sent
  placeholder?: string;
  default?: string;
  min?: number;   // W1256 - a number field's range, said under it and checked before anything is sent
  max?: number;
}

// A `keyvalue` field is edited as "key: value" lines and posted as an object under the field name.
function parseKeyValue(raw: string): Record<string, string> {
  const obj: Record<string, string> = {};
  (raw || '').split('\n').forEach((line) => {
    const i = line.indexOf(':');
    if (i > 0) {
      const k = line.slice(0, i).trim();
      if (k) obj[k] = line.slice(i + 1).trim();
    }
  });
  return obj;
}

// A `list` field is edited one-item-per-line and posted as an array of strings.
function parseList(raw: string): string[] {
  return (raw || '').split('\n').map((s) => s.trim()).filter(Boolean);
}

// A `claims` field is edited one-claim-per-line as "claim text | confidence | reputation" and posted
// as an array of {claim, confidence, reputation} objects (for the collective truth-consensus engine).
function parseClaims(raw: string): { claim: string; confidence: number; reputation: number }[] {
  return (raw || '').split('\n').map((line) => {
    const parts = line.split('|').map((p) => p.trim());
    const claim = parts[0] || '';
    const confidence = parts[1] !== undefined && parts[1] !== '' ? parseFloat(parts[1]) : 0.8;
    const reputation = parts[2] !== undefined && parts[2] !== '' ? parseFloat(parts[2]) : 1.0;
    return { claim, confidence: isNaN(confidence) ? 0.8 : confidence, reputation: isNaN(reputation) ? 1.0 : reputation };
  }).filter((c) => c.claim);
}

//  W1256 - A NUMBER FIELD SAYS ITS RANGE, AND A NUMBER IT CANNOT TAKE IS SAID BEFORE ANYTHING IS SENT. The Education
//  hub's duration was a text box: a duration typed as words went to the route, which answered with its field check.
const rangeWords = (f: DomainField): string =>
  f.min !== undefined && f.max !== undefined ? ` from ${f.min} to ${f.max}`
    : f.min !== undefined ? ` of ${f.min} or more` : f.max !== undefined ? ` of ${f.max} or less` : '';
export const numberRange = (f: DomainField): string => `A whole number${rangeWords(f)}.`;
export function numberProblem(f: DomainField, raw: string, submitLabel: string): string {
  const typed = String(raw ?? '').trim();
  const again = `Nothing was sent: change it and press ${submitLabel} again.`;
  if (!/^-?\d+$/.test(typed)) {
    return `“${f.label}” needs a whole number${rangeWords(f)}${typed ? `, and “${typed}” is not one` : ''}. ${again}`;
  }
  const n = Number(typed);
  if ((f.min !== undefined && n < f.min) || (f.max !== undefined && n > f.max)) {
    return `“${f.label}” needs a whole number${rangeWords(f)}, and ${n} is outside that. ${again}`;
  }
  return '';
}

//  W1256 - A FIELD THE SERVER REFUSED IS SAID BY THE NAME THE FORM GIVES IT. A 422 carries the server's field check, a
//  list of {loc, msg, type}, and it was shown as it came: "duration_minutes: Input should be a valid integer, unable
//  to parse string as an integer". Each refused field is named by the form's label for it (its own name, spaced, where
//  the form has none), with what it needs in plain words and what to do next; a check with no plain reading keeps the
//  server's words. Any other refusal is said as before.
const FIELD_NEEDS: Record<string, string> = {
  int_parsing: 'a whole number', int_type: 'a whole number', int_from_float: 'a whole number',
  float_parsing: 'a number', float_type: 'a number', bool_parsing: 'yes or no', bool_type: 'yes or no',
  string_type: 'some text', list_type: 'a list, one item per line', dict_type: 'one entry per line, as key: value',
  missing: 'to be filled in', string_too_short: 'more text', string_too_long: 'less text',
};
export function fieldCheckSentence(e: unknown, fields: DomainField[], submitLabel: string): string {
  const r = (e as { response?: { status?: number; data?: { detail?: unknown } } } | null)?.response;
  const checks: any[] = r?.status === 422 && Array.isArray(r.data?.detail) ? (r.data?.detail as any[]) : [];
  const said = checks.map(c => {
    const names = (Array.isArray(c?.loc) ? c.loc : []).filter((p: unknown) => typeof p === 'string' && p !== 'body');
    const name = names.length ? String(names[names.length - 1]) : '';
    const label = fields.find(f => f.name === name)?.label ?? name.replace(/_/g, ' ');
    const who = label ? `“${label}”` : 'A field';
    const ctx = c?.ctx ?? {};
    const need = c?.type === 'greater_than_equal' ? `a value of ${ctx.ge} or more`
      : c?.type === 'less_than_equal' ? `a value of ${ctx.le} or less`
      : c?.type === 'greater_than' ? `a value above ${ctx.gt}`
      : c?.type === 'less_than' ? `a value below ${ctx.lt}`
      : FIELD_NEEDS[String(c?.type ?? '')];
    return need ? `${who} needs ${need}`
      : `${who} was not accepted${typeof c?.msg === 'string' && c.msg ? ` (the server said: ${c.msg})` : ''}`;
  });
  if (said.length === 0) return '';
  return `The form was not accepted: ${said.join('; ')}. Change ${said.length === 1 ? 'it' : 'them'} and press ${submitLabel} again.`;
}

interface DomainToolProps {
  title: string;
  description: React.ReactNode;
  endpoint: string;          // e.g. /api/v1/science/synthesise
  fields: DomainField[];     // form fields -> POST body
  resultKey: string;         // response key holding the text result (falls back to JSON)
  submitLabel?: string;
  // W456 — a tool whose response carries MORE than its text (sourced scripture, a range cap, a floor
  // note) renders it here, above the text; the study notes tab was dropping all of it on the floor.
  renderExtra?: (result: any) => React.ReactNode;
  // W1816 (P5.13 clause 3) - what is drawn before anything else of an answer: the Care page's urgent routes, above the
  // result's heading, its badge, its score and its text. Every form that passes none keeps its order.
  renderFirst?: (result: any) => React.ReactNode;
  // W2300 (SC01, P10.1) - what is drawn right beneath the answer's text: the Science page's line saying what the answer
  // is. Every form that passes none draws nothing there.
  renderAfter?: (result: any) => React.ReactNode;
  // W965 (FU-1190) - a person can say an answer is wrong (a claim, P5.3). Off only where the route declares no
  // tool, as the Resource Fabric's engine runs do: there is no tool for a claim to name.
  claimable?: boolean;
  // W1261 (the Owner's ruling 4 of 2026-11-27) - an Education form: the person's confirmation that the learners are
  // adults and no child's details were entered, unticked by default, sent with one request and unticked as it goes
  adultLearners?: boolean;
  // W1733 (FU-1824, P5.13) - an answer whose text opens with the emergency line: the text is drawn first, and the
  // provenance badge, the tier box and the other notes after it. Every other form keeps its order.
  emergencyFirst?: boolean;
  //  F02 (W1971; M29's microphone ruling, the row W1775 found) - the browser's voice dictation beside the form's main
  //  box: off where the form takes religious text (the religion hub's tools), so religious text is never taken by voice
  dictation?: boolean;
  // W1708 review 1 (FU-2006) - "Refine this output" is offered, or a sentence in its place says it is not: off where the
  // route refuses every refine of the form's answer, as for the Care page's four tools (POST /api/v1/refine sends a Care
  // tool's draft back to its form), so the card never offers an act that always refuses
  refinable?: boolean;
}

/**
 * Reusable domain-tool form: renders fields, POSTs them to an in-house domain endpoint, and shows
 * the result with the in-house provenance badge (and any disclaimer). Used to make the solid
 * domain backends (Science/Care/Education/Law…) genuinely reachable by users — DRY across hubs.
 */
/**
 * W506 (P2.4/FU-161, sweep S9.2 + S9.8) - the output WITH every disclosure the response carries.
 *
 * The save path composed score + output + floor note + disclaimer; the copy and download paths composed
 * score + output and dropped the other two. So the text a person keeps lost the very statements that
 * qualify it: a fatwa research output left without "It is NOT a fatwa and does not constitute a religious
 * ruling", a care or legal output without its review requirement. A disclosure that does not travel with
 * the text is a decoration on a screen the reader has already left.
 *
 * One function now, used by the save, the copy and every download format.
 */
//  FU-456 — `screen_note` is appended here, in the channel every DomainTool surface already shares, so a
//  route that returns a screen result renders it without its own wiring. It is appended to the TEXT rather
//  than rendered beside it because this same text is what `saveOutput` persists: a note that is not in the
//  body is absent from the saved record, which is the W490 rule (provenance travels with the output).
//  Before this, `religious_subject_screen` was returned by the education route under a comment saying it
//  travelled with the output, and nothing on any surface read it.
// W631 (FU-547) — the §11 verdict, wherever the response carries it; a FAIL or REVIEW travels into every export
const complianceOf = (data: any): string | undefined => {
  const qa = data?.ai_provenance?.quality_assurance ?? data?.quality_assurance;
  return qa?.compliance_overall ?? qa?.quality?.compliance_overall ?? qa?.quality?.compliance?.overall;
};
// W643 (FU-620) — the server's reason when a REVIEW is only the person's own words repeated by the floor
const echoBasisOf = (data: any): string | undefined => {
  const qa = data?.ai_provenance?.quality_assurance ?? data?.quality_assurance;
  return qa?.compliance_echo_only && qa?.compliance_basis ? String(qa.compliance_basis) : undefined;
};
const withDisclosures = (body: string, data: any): string =>
  ((complianceOf(data) === 'fail' || complianceOf(data) === 'review')
    ? `[§11 COMPLIANCE: ${String(complianceOf(data)).toUpperCase()} — ${echoBasisOf(data) ?? (complianceOf(data) === 'fail' ? 'this output did not pass the constitutional screen' : 'the screen could not clear this output')}]\n\n` : '')
  + (data?.score_summary ? `${data.score_summary}\n\n` : '')
  + body
  + (data?.screen_note ? `\n\n[${data.screen_note}]` : '')
  + (data?.floor_note ? `\n\n[${data.floor_note}]` : '')
  + (!data?.floor_note && data?.ai_provenance?.floor_note ? `\n\n[${data.ai_provenance.floor_note}]` : '')
  // W688 (Owner ruling 2026-10-12) — the tier of review travels with the text a person keeps, as the floor note does
  + (data?.ai_provenance?.review?.label ? `\n\n[Review: ${data.ai_provenance.review.label} — ${data.ai_provenance.review.basis}]` : '')
  // W842 (FU-1092) — which model and which build answered travels with the text a person keeps
  + (data?.ai_provenance?.served_identity?.model
      ? `\n\n[Answered by: ${data.ai_provenance.served_identity.model} — build ${data.ai_provenance.served_identity.build_digest || 'not known'} — ran on ${data.ai_provenance.served_identity.processor || 'not known'}]` : '')
  // REL (Owner ruling 2026-10-11) — the scholar gate's statement travels with the text a person keeps, exactly as
  // the floor note does: why a model's answer is withheld, or who approved the text that is shown
  + (typeof data?.review_note === 'string' && data.review_note ? `\n\n[${data.review_note}]` : '')
  + (data?.scholar_review?.state === 'approved' && typeof data?.scholar_review?.basis === 'string'
      ? `\n\n[scholar review: ${data.scholar_review.basis}]` : '')
  + (data?.ai_provenance?.profile_state === 'not_usable_by_floor' && data?.ai_provenance?.profile_basis
      ? `\n\n[profile: ${data.ai_provenance.profile_basis}]` : '')
  + (data?.disclaimer ? `\n\n_${data.disclaimer}_` : '');

//  W1169 (P5.11 clause 9; the Owner's rulings of 2026-10-12, which W952 keeps on the server) - ON THE ADVICE SURFACE A
//  PERSON'S OWN MATTER WAITS FOR SIGN-IN: until a person is signed in, a Law form keeps nothing they typed, and no
//  answer composed from it, in this browser - not in My Work, and not handed to another page - and says so first
export const ADVICE_SURFACE = '/api/v1/law/';
//  W1171 (P5.12's and P5.13's boundaries) - the Education and Care forms are the same: nothing a person types is
//  stored before authentication, and no person's care record is
export const OWN_MATTER_SURFACES = [ADVICE_SURFACE, '/api/v1/education/', '/api/v1/care/'];
export const keepsNothing = (endpoint: string) =>
  OWN_MATTER_SURFACES.some(s => endpoint.startsWith(s)) && !isSignedIn();
export const KEEPS_NOTHING = ('Nothing typed into this form is kept, and neither is its answer: a person\'s own '
  + 'matter is kept only for someone signed in.');
//  W1708 review 1 (FU-2006) - said in the place of "Refine this output" on a form whose route refuses every refine of its
//  answer (the Care page's tools: a refine would rewrite the draft with none of the checks the tool's form applies)
export const REFINE_NOT_OFFERED = ('Refine is not offered for this tool\'s answer: a refine would rewrite it with none of '
  + 'the checks this form applies, and with the refiner\'s tier of review, not this tool\'s. To change it, change what '
  + 'you supply on the form above and run it again.');

const DomainToolForm: React.FC<DomainToolProps> = ({ title, description, endpoint, fields, resultKey, submitLabel = 'Generate', renderExtra, claimable = true, renderFirst, renderAfter, emergencyFirst = false, dictation = true, adultLearners = false, refinable = true }) => {
  //  P3.6 clause (1) — this surface READS the translation; the fallback is the English it hardcoded
  const { t } = useT();
  const navigate = useNavigate();
  const [form, setForm] = useState<Record<string, string>>(() =>
    Object.fromEntries(fields.map(f => [f.name, f.default ?? ''])));
  // Offering-1 -> Offering-2 bridge (WHOLE_VISION §3A): the domain segment is the endpoint's 4th part
  // (/api/v1/<domain>/...), used to deep-link a seeded Genesis Concept->Commercialisation journey.
  const domainSeed = endpoint.match(/\/api\/v1\/([a-z0-9-]+)\//)?.[1] ?? '';
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Record<string, any> | null>(null);
  const [error, setError] = useState('');
  //  W1261 - the confirmation for the next request only: unticked by default, unticked again as each request is sent
  //  and when the form's route changes, and never saved or handed on. W1505: since W1256 each tool is its own form,
  //  keyed by the route it posts to (DomainTool below), so a hub's tabs never share one and each starts unticked
  const [adultOk, setAdultOk] = useState(false);
  useEffect(() => { setAdultOk(false); }, [endpoint]);

  // W457 — the primary field is the first textarea OR key-value field in declaration order: the Care risk
  // tool's observations are a key-value field and its textarea is the OPTIONAL clinical context, so the
  // Assess button stayed disabled for a user who had entered every observation (the probe found it).
  const primary = fields.find(f => f.type === 'textarea' || f.type === 'keyvalue')?.name ?? fields[0]?.name;
  const canSubmit = !primary || (form[primary] || '').trim().length > 0;

  // §9/§4.1 multimodal "bring your own data" — attach a text document; its content is inserted into the
  // primary field (via the shared AttachDocument control), so it flows into the tool within the contract.
  const primaryField = fields.find(f => f.name === primary);
  const canAttach = !!primary && (primaryField?.type === undefined || primaryField?.type === 'text' || primaryField?.type === 'textarea');

  const [copied, setCopied] = useState(false);
  const [refineText, setRefineText] = useState('');
  const [refining, setRefining] = useState(false);
  const [refineNote, setRefineNote] = useState('');   // W671 - why a rewrite was withheld, in the server's words
  // W806 (FU-840) - the refine's own response: its review note and scholar review travel with the refined text
  const [refineData, setRefineData] = useState<any>(null);
  const [refinedText, setRefinedText] = useState<string | null>(null);
  const [refineProv, setRefineProv] = useState<Record<string, any> | null>(null);
  const [refineCount, setRefineCount] = useState(0);
  const [historyId, setHistoryId] = useState<string | null>(null);   // W337 — the My Work record refines update
  // W965 (FU-1190) - a claim that this answer is wrong: what was raised, what the claim holds, or why not
  const [claimWrong, setClaimWrong] = useState('');
  const [claimBusy, setClaimBusy] = useState(false);
  const [claimDone, setClaimDone] = useState('');
  const [claimBasis, setClaimBasis] = useState('');
  const [claimRefused, setClaimRefused] = useState('');
  //  W1690 - an answer or a rewrite set aside because who is signed in changed while it was on its way, said beside the
  //  button that asked for it
  const [aside, setAside] = useState('');
  const [refineAside, setRefineAside] = useState('');

  const run = async () => {
    //  W1256 - a number field is checked here, before anything is sent
    const unfit = fields.filter(f => f.type === 'number').map(f => numberProblem(f, form[f.name] ?? '', submitLabel)).find(Boolean);
    if (unfit) { setError(unfit); return; }
    setBusy(true); setError(''); setResult(null);
    setClaimDone(''); setClaimBasis(''); setClaimRefused('');   // W965 - a claim spoke of the answer it was raised on
    setRefinedText(null); setRefineProv(null); setRefineText(''); setRefineCount(0);
    setAside(''); setRefineAside('');   // W1690
    try {
      const body: Record<string, any> = {};
      // W505 (P2.5) — the user's default REALM travels with every Offering-1 request. taxonomy.py states
      // that realm changes the DEPTH and REGISTER of what is generated, and no domain tool had ever sent
      // one, so `realm_directive` never reached the surfaces users actually type into. Sent FIRST so a
      // tool that declares its own `realm` field below still wins; the server treats an empty realm as
      // "unchanged", so a user who has set no default gets exactly the previous behaviour.
      const prefRealm = (getPrefs().defaultRealm ?? '').trim();
      if (prefRealm) body.realm = prefRealm;
      for (const f of fields) {
        body[f.name] = f.type === 'keyvalue' ? parseKeyValue(form[f.name])
          : f.type === 'list' ? parseList(form[f.name])
          : f.type === 'claims' ? parseClaims(form[f.name])
          : f.type === 'number' ? Number(String(form[f.name] ?? '').trim())   // W1256 - checked above
          : form[f.name];
      }
      //  W1261 - the tick goes with this one request, and is cleared as it is sent
      if (adultLearners) { body.adult_learners_confirmed = adultOk; setAdultOk(false); }
      const askedAs = signInNow();   // W1690 - the sign-in this answer is asked under, kept as its request goes
      //  P3.6 clause (2) — the reader's own language, sent the standard way. A body field would
      //  have to be declared on each of the six tools' Pydantic models or it is silently dropped;
      //  a header needs none, and the middleware captures it once for every route.
      const r = await axios.post(endpoint, body, {
        headers: { 'Accept-Language': getPrefs().language || 'en-US' },
      });
      //  W1690 - an answer that comes after a change of who is signed in is set aside: not shown, not kept, not pushed
      if (!stillSignedIn(askedAs)) { setAside(ANSWER_SET_ASIDE); setBusy(false); return; }
      setResult(r.data);
      // E3 — save to "My Work" history so the output is revisitable (not lost on navigate).
      try {
        // W456 — the §11 disclosures (a floor note, a disclaimer) travel WITH the saved text, so My Work
        // never shows floor study notes under a title with the disclosures dropped
        // W457 — a computed score block (Care) is persisted WITH the narrative it interprets
        // W506 (FU-161) - ONE composition for the save, the copy and every download. The export used to
        // build its own without the floor note or the disclaimer, so a downloaded fatwa research lost
        // "It is NOT a fatwa", and a care or legal output lost its review requirement.
        const text = withDisclosures(
          String(r.data?.[resultKey] ?? r.data?.deliverable ?? JSON.stringify(r.data, null, 2)),
          r.data);
        //  W1169 - on the advice surface, nothing is kept before sign-in
        if (!keepsNothing(endpoint)) {
          const rec = saveOutput({ kind: 'domain-tool', title, domain: domainSeed, endpoint,
            input: primary ? form[primary] : undefined, output: text, provenance: r.data?.ai_provenance ?? null },
            askedAs);   // W1690 - kept only for the sign-in it was asked under
          if (rec) setHistoryId(rec.id);   // W337 — refines update THIS record in place
        }
      } catch { silenceIsRight('the local history of outputs is browser storage is a per-browser convenience that nothing else depends on')(); }
    } catch (e: any) {
      //  W1256 - a field check (422) is said as a sentence naming each field by the form's label
      const refusedField = fieldCheckSentence(e, fields, submitLabel);
      if (refusedField) setError(refusedField);
      else setError(axiosDetail(e, errorMessage(e)));   // W1042 - by what it was: the fallback guessed at a backend that was down
    }
    setBusy(false);
  };

  const prov = result?.ai_provenance;
  const resultText = result ? String(result[resultKey] ?? result.deliverable ?? JSON.stringify(result, null, 2)) : '';
  // Iterative refinement: each refine builds on the currently-displayed text (in-house /api/v1/refine).
  const displayText = refinedText ?? resultText;
  //  W1255 - an answer that held no text field is shown as the server's whole answer in JSON: data, shown as typed
  const resultIsJson = !!result && result[resultKey] == null && result.deliverable == null;
  // W457 - copy/download carry the computed score line (the on-screen block is rendered separately)
  // W506 (FU-161) - ...AND the disclosures, through the same composition the save uses. `displayText` is
  // the refined text when a refine has run, so a refine no longer strips them either (S9.8).
  // W806 (FU-840) - after a refine, the review fields are the REFINE's: the original's note described other text
  const exportText = withDisclosures(displayText, refineData
    ? { ...result, review_note: refineData.review_note, scholar_review: refineData.scholar_review,
        ai_provenance: refineData.ai_provenance ?? result?.ai_provenance }
    : result);
  const effectiveProv = refineProv ?? prov;
  // W965 (FU-1190, P5.20 clause 6) - say this answer is wrong. The claim names the answer by the sha256 of the one
  // composition the save, the copy and every download carry (exportText, refined or not), the route that gave it and
  // what served it. The text itself is never sent. What was raised and what the claim holds are the server's words.
  const raiseClaim = async () => {
    setClaimBusy(true); setClaimDone(''); setClaimBasis(''); setClaimRefused('');
    let fingerprint = '';
    try {
      fingerprint = await sha256Hex(exportText);
    } catch {
      setClaimRefused('Not raised: this browser could not compute the answer\'s fingerprint here (it needs a secure connection), so nothing was sent.');
      setClaimBusy(false);
      return;
    }
    try {
      const c = await apiJson<any>('/api/v1/support/claims', { method: 'POST', body: {
        artefact_kind: 'answer', artefact_id: fingerprint, endpoint,
        served_by: (effectiveProv as any)?.served_by ?? undefined, what_is_wrong: claimWrong } });
      setClaimDone(`Raised: ${c.claim_id} — ${c.state}.`);
      setClaimBasis(c.artefact?.basis ?? '');
      setClaimWrong('');
    } catch (e) {
      setClaimRefused(errorMessage(e));
    }
    setClaimBusy(false);
  };

  const refine = async () => {
    if (!refineText.trim() || refining) return;
    setRefining(true);
    setRefineAside('');   // W1690
    try {
      const askedAs = signInNow();   // W1690 - the sign-in this rewrite is asked under, kept as its request goes
      const r = await axios.post('/api/v1/refine', { previous: displayText, instruction: refineText, context: title, source_endpoint: endpoint });
      //  W1690 - a rewrite that comes after a change of who is signed in is set aside: not shown, not kept, not pushed
      if (!stillSignedIn(askedAs)) { setRefineAside(ANSWER_SET_ASIDE); setRefining(false); return; }
      // W671 (Owner ruling 2026-10-11) - a rewrite of religious content a scholar has not approved is not shown:
      // the server returns the draft as it was, with the reason, and that reason is what the person is told.
      setRefineNote(r.data.refine_withheld ? String(r.data.review_note || 'The rewrite was withheld pending scholar review.') : '');
      const newText = String(r.data.refined ?? displayText);
      setRefinedText(newText);
      setRefineProv(r.data.ai_provenance ?? null);
      setRefineData(r.data ?? null);
      setRefineCount(c => c + 1);
      setRefineText('');
      // §3A (W337) — the refined version PERSISTS: My Work previously kept only v1, so every
      // refinement evaporated on navigation despite the page's 'nothing is lost' promise.
      try {
        if (historyId && !keepsNothing(endpoint)) {   // W1169 - nothing kept before sign-in on the advice surface
          const prior = listOutputs().find(x => x.id === historyId);
          saveOutput({ ...(prior ?? { kind: 'domain-tool' as const, title, domain: domainSeed, endpoint }),
            id: historyId, output: newText, provenance: r.data.ai_provenance ?? prior?.provenance ?? null,
            versions: [...(prior?.versions ?? []), { output: displayText, refinedAt: Date.now() }],
            refineCount: (prior?.refineCount ?? 0) + 1 }, askedAs);   // W1690 - kept only for the sign-in it was asked under
        }
      } catch { silenceIsRight('the local history of a refined output is browser storage is a per-browser convenience that nothing else depends on')(); }
    } catch (e: any) {
      //  W337 - never a silent click; W1042 - by what it was, not a guess at a backend that was down
      setError(axiosDetail(e, `${errorMessage(e)} (your current output is unchanged)`));
    }
    setRefining(false);
  };

  // W485 (sweep S7.8, the class) — text that LEAVES the platform carries its provenance. The badge
  // beside the result is not a label on a copied or downloaded file; only the json export carried it.
  // W495 (FU-127, S4.2) — a count-map provenance carries `any_external`, not `is_external`; reading
  // only the latter meant an external accelerant could go unnamed in the exported header.
  const provExternal = (effectiveProv as any)?.is_external ?? (effectiveProv as any)?.any_external;
  //  W1975 (F05) - how many calls the fallback served when it served every call of this answer (0 otherwise)
  const floorCalls = result && effectiveProv ? everyCallFloorServed([(effectiveProv as any)?.served_by]) : 0;
  const provHeader = () => provenanceLine((effectiveProv as any)?.served_by, provExternal);
  /* W439 audit catch: floor-served output wore the same GREEN badge as a real model, so a deterministic scaffold
     read as scholarship. provenanceBadge is the class-kill — every badge in the app routes through it. W1733
     (FU-1824) - built once: drawn in the result's header, or after the text where the emergency line comes first. */
  const provBadge = effectiveProv ? (() => {
    const b = provenanceBadge(effectiveProv.served_by, provExternal);
    return <span className={`text-xs font-black uppercase px-2 py-1 rounded ${b.cls}`} title={b.title}>{b.label}</span>;
  })() : null;

  const copyResult = async () => {
    try { await navigator.clipboard.writeText(provHeader() + exportText); setCopied(true); setTimeout(() => setCopied(false), 1500); } catch { silenceIsRight('the button shows Copied only when the copy succeeded, so a failed copy is seen as no confirmation')(); }
  };
  // E4 — output-format selection (§4.9): export the result in any real, in-house-producible text format.
  const downloadAs = (fmt: 'md' | 'txt' | 'html' | 'json') => {
    const slug = title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '') || 'result';
    let content = provHeader() + exportText, mime = 'text/plain';
    if (fmt === 'md') { mime = 'text/markdown'; }
    else if (fmt === 'html') {
      mime = 'text/html';
      const esc = (provHeader() + exportText).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
      content = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${title}</title><style>body{font:16px/1.6 system-ui,-apple-system,sans-serif;max-width:48rem;margin:2rem auto;padding:0 1rem;color:#0f172a}h1{font-size:1.4rem}pre{white-space:pre-wrap;word-wrap:break-word;font-family:inherit}</style></head><body><h1>${title}</h1><pre>${esc}</pre></body></html>`;
    } else if (fmt === 'json') {
      mime = 'application/json';
      content = JSON.stringify({ title, output: exportText, provenance: effectiveProv ?? null, generated_at: new Date().toISOString() }, null, 2);
    }
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = `${slug}.${fmt}`;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      <div>
        <h4 className="text-lg font-black text-ink uppercase tracking-tight flex items-center gap-2"><Sparkles size={18} className="text-accent" /> {title}</h4>
        <p className="text-xs text-ink-muted font-bold mt-1 max-w-2xl leading-relaxed">{description}</p>
        {/* W655 (FU-657) - said ONCE, for every tool: what "own AI" delivers depends on what is serving */}
        <p data-testid="tool-serving-note" className="text-xs text-ink-muted mt-1 max-w-2xl leading-relaxed">
          "Own AI" means an owned model when one is serving. When none is, the result is a structured frame built
          from what you typed, not model-written work, and the result says which it was.
        </p>
        {/* W737 - and which of the two it is on this deployment NOW, from the server's status, before the form */}
        <ServingNow />
        {/* W925 (P5.15 release, the Owner's ruling of 2026-10-12) - BOTH OPTIONS, before the form: the tier of review
            this tool has reached and the option of a qualified person with when one is warranted, in the server's words */}
        <ReviewOptions endpoint={endpoint} />
        {/* W1169 (P5.11 clause 9) - said before the form: on the advice surface nothing typed is kept before sign-in */}
        {keepsNothing(endpoint) && (
          <p data-testid="tool-keeps-nothing" className="text-xs text-ink-muted mt-1 max-w-2xl leading-relaxed">{KEEPS_NOTHING}</p>
        )}
      </div>

      {fields.map(f => (
        <div key={f.name}>
          <label className="text-xs font-semibold text-ink-muted">{f.label}</label>
          {f.type === 'select' ? (
            <select aria-label={f.label} data-testid="tool-select" value={form[f.name]} onChange={e => setForm({ ...form, [f.name]: e.target.value })}
              className="block mt-1 text-xs font-black uppercase bg-surface border border-subtle rounded-lg text-ink-secondary px-3 py-2">
              {(f.options || []).map(o => <option key={o} value={o}>{f.optionLabels?.[o] ?? o}</option>)}
            </select>
          ) : (f.type === 'textarea' || f.type === 'keyvalue' || f.type === 'list' || f.type === 'claims') ? (
            <textarea aria-label={f.label} value={form[f.name]} onChange={e => setForm({ ...form, [f.name]: e.target.value })} rows={3}
              placeholder={f.placeholder || (f.type === 'keyvalue' ? 'one per line — key: value' : f.type === 'list' ? 'one item per line' : f.type === 'claims' ? 'one per line — claim | confidence | reputation' : undefined)}
              className={`block w-full mt-1 text-xs bg-overlay border border-subtle rounded-2xl p-3 text-ink-secondary ${(f.type === 'keyvalue' || f.type === 'list' || f.type === 'claims') ? 'font-mono' : ''}`} />
          ) : f.type === 'number' ? (
            <>
              {/* W1256 - a number is typed into a number field, held to the range the route works in */}
              <input type="number" inputMode="numeric" step={1} min={f.min} max={f.max} aria-label={f.label} value={form[f.name]}
                onChange={e => setForm({ ...form, [f.name]: e.target.value })} placeholder={f.placeholder}
                className="block w-full mt-1 text-xs bg-overlay border border-subtle rounded-xl p-2.5 text-ink-secondary" />
              <p className="text-xs text-ink-muted mt-1">{numberRange(f)}</p>
            </>
          ) : (
            <input aria-label={f.label} value={form[f.name]} onChange={e => setForm({ ...form, [f.name]: e.target.value })}
              placeholder={f.placeholder}
              className="block w-full mt-1 text-xs bg-overlay border border-subtle rounded-xl p-2.5 text-ink-secondary" />
          )}
        </div>
      ))}

      {canAttach && primary && (
        <div className="flex items-start gap-2 flex-wrap">
          <AttachDocument
            hint="your own data — research, reviews, notes (read in-browser, stays with this request)"
            onText={block => setForm(prev => ({ ...prev, [primary]: appendDocBlock(prev[primary], block) }))} />
          {dictation && <DictateButton lang={getPrefs().dictationLanguage || getPrefs().language || 'en-US'} subject={domainSeed} onTranscript={text => setForm(prev => ({ ...prev, [primary]: (prev[primary] ? prev[primary] + ' ' : '') + text }))} />}
        </div>
      )}

      {/* W1261 - before the button: the confirmation an Education request may leave the platform on */}
      {adultLearners ? <AdultLearnersConfirm checked={adultOk} onChange={setAdultOk} doors={[endpoint]} what="request" />
        : <SendOutside doors={[endpoint]} />}
      <Button type="button" onClick={run} disabled={busy || !canSubmit} className="bg-accent text-accent-ink flex items-center gap-2 text-xs">
        {busy ? <Loader2 size={14} className="animate-spin" /> : <Sparkles size={14} />} {submitLabel}
      </Button>
      {/* W1690 - beside the button: its answer was set aside, because who is signed in changed while it was on its way */}
      {aside && <p role="status" className="text-xs font-bold text-warn leading-relaxed">{aside}</p>}
      {/* W1256 - a disabled button says what it needs */}
      {!busy && !canSubmit && primaryField && (
        <p data-testid="tool-needs-input" className="text-xs text-ink-muted">Type in “{primaryField.label}” first: the “{submitLabel}” button works once that box has something in it.</p>
      )}
      {error && <p data-testid="tool-error" className="text-danger text-xs font-bold">{error}</p>}

      {result && (
        <Card className="p-6 space-y-3">
          {/* W1816 (P5.13 clause 3) - drawn before anything else of the answer, where a form passes it */}
          {renderFirst && renderFirst(result)}
          {/* W1975 (F05) - every call floor-served: said first after what a form draws first, in plain words */}
          {floorCalls > 0 && <NoModelNotice calls={floorCalls} what="this form" />}
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <h4 className="text-sm font-black text-ink uppercase tracking-wide">{t('tool.result', 'Result')}</h4>
            {/* P3.6 clause (2) — THE LABEL A READER SEES. The item names the defect as "silent
                English": an answer in English to a request made in another language, with nothing
                saying so. A field in the API is not a label, which is why this is rendered here and
                not left in the provenance payload. */}
            {(effectiveProv as any)?.language_basis
              && (effectiveProv as any)?.language_delivered !== (effectiveProv as any)?.language_requested && (
              <p data-testid="tool-language-note" title={(effectiveProv as any).language_basis}
                 className="basis-full text-xs font-bold text-warn leading-relaxed">
                {(effectiveProv as any).language_basis}
              </p>
            )}
            <div className="flex items-center gap-2">
              {refineCount > 0 && (
                <span className="text-xs font-black uppercase px-2 py-1 rounded bg-accent/15 text-accent">refined ×{refineCount}</span>
              )}
              {!emergencyFirst && <NoModelDetails fold={floorCalls > 0}>{provBadge}</NoModelDetails>}
              {/* §10×§11 (W308) — every Offering-1 response carries its real QMS + compliance posture */}
              {(() => {
                /* W449 (P1.1) — three states through one helper: a floor-served response is 'QMS —'
                   (not assessable, basis in the title), never green 'pass' beside the amber floor badge. */
                /* W495 (FU-127, S4.2) — several §7 engines (reactor/experiment, petri, factory) return
                   `quality_assurance` at the TOP LEVEL of the response, not inside ai_provenance, so
                   this chip silently never appeared for them even though a gate had run. A refine is a
                   different call: its own provenance may carry a gate, but the original result's gate
                   verdict is not a verdict on refined text, so it is not borrowed. */
                const qaRaw = (effectiveProv as any)?.quality_assurance
                  ?? (refineProv ? undefined : (result as any)?.quality_assurance);
                /* assure_delivery returns {quality, biomimetic}; the gate lives on `.quality`. Passing
                   the WRAPPER to qmsChip reads qms_gate_passed as undefined, which is its "no gate ran"
                   answer - so the chip stayed hidden for a gate that had in fact run and returned
                   "not assessable". Probed live on /api/v1/reactor/experiment. */
                const qa = qaRaw?.qms_gate_passed !== undefined ? qaRaw : qaRaw?.quality;
                const c = qmsChip(qa);
                return c && (
                  <span title={`${c.title} · compliance ${qa?.compliance_overall ?? 'n/a'}`}
                    className={`text-xs font-black uppercase px-2 py-1 rounded ${c.cls}`}>{c.label}</span>
                );
              })()}
              <button type="button" onClick={copyResult} aria-label="Copy result"
                className="text-xs font-black uppercase px-2 py-1 rounded bg-surface-raised text-ink-secondary hover:text-ink flex items-center gap-1">
                {copied ? <Check size={11} className="text-ok" /> : <Copy size={11} />} {copied ? 'Copied' : 'Copy'}
              </button>
              <span className="inline-flex items-center rounded bg-surface-raised overflow-hidden">
                <span className="text-xs font-black uppercase px-1.5 text-ink-muted flex items-center"><Download size={10} /></span>
                {(['md', 'txt', 'html', 'json'] as const).map(fmt => (
                  <button key={fmt} type="button" onClick={() => downloadAs(fmt)} aria-label={`Download as ${fmt.toUpperCase()}`}
                    className="text-xs font-black uppercase px-1.5 py-1 text-ink-secondary hover:text-ink hover:bg-slate-700">
                    {fmt}
                  </button>
                ))}
              </span>
            </div>
          </div>
          {(() => {
            /* W1733 (FU-1824, P5.13) - what is drawn around the answer's text, and the text. Under a safeguarding
               answer the emergency line opens the text and is the first thing a person reporting a concern is to
               read, so there the text comes first and the badge, the tier box and the notes after it; every other
               form keeps this order. */
            const around = (<>
          {renderExtra && renderExtra(result)}
          {(complianceOf(result) === 'fail' || complianceOf(result) === 'review') && (
            <p data-testid="domain-compliance-chip" className={`text-xs font-semibold rounded-lg p-2 border ${complianceOf(result) === 'fail' ? 'text-danger border-danger/40 bg-danger/10' : 'text-warn border-warn/30'}`}>
              §11 compliance {String(complianceOf(result)).toUpperCase()} — {complianceOf(result) === 'fail' ? 'this output did not pass the constitutional screen' : 'the screen could not clear this output'}
              {/* W643 (FU-620) — when the only match was the person's own words repeated by the floor, the
                  server says so and the reason is printed with the verdict, not left behind it */}
              {echoBasisOf(result) && (
                <span data-testid="domain-compliance-echo" className="block normal-case tracking-normal font-normal mt-1">{echoBasisOf(result)}</span>
              )}
            </p>
          )}
          {/* W688 (Owner ruling 2026-10-12) — the tier of review this tool has reached, in the server's words,
              where the answer is. With no record the server says there is none, and that is what shows. */}
          {(effectiveProv as any)?.review?.label && (
            <p data-testid="domain-review-tier" className="text-xs text-ink-muted leading-relaxed border border-subtle rounded-lg p-2">
              <span className="font-black uppercase tracking-widest text-xs text-ink-secondary">Review: {(effectiveProv as any).review.label}</span>
              {' — '}{(effectiveProv as any).review.basis}.
            </p>
          )}
          {/* W842 (FU-1092) — which model and which build answered, in the server's words. The floor names no
              model, and its own note below says what it did not do. */}
          {(effectiveProv as any)?.served_identity?.model && (
            <p data-testid="domain-served-identity" className="text-xs text-ink-muted leading-relaxed border border-subtle rounded-lg p-2">
              <span className="font-black uppercase tracking-widest text-xs text-ink-secondary">Answered by: {(effectiveProv as any).served_identity.model}</span>
              {' — build '}{(effectiveProv as any).served_identity.build_digest || 'not known'}
              {' — ran on '}<span data-testid="domain-served-processor">{(effectiveProv as any).served_identity.processor || 'not known'}</span>
              {' — '}{(effectiveProv as any).served_identity.basis}.
            </p>
          )}
          {/* W627 (FU-536) — floor output says what was NOT done, where the output is, not only in a badge */}
          {(effectiveProv as any)?.floor_note && !result.floor_note && (
            <p data-testid="domain-floor-note" className="text-xs text-warn leading-relaxed border border-warn/30 rounded-lg p-2">
              {(effectiveProv as any).floor_note}
            </p>
          )}
          {/* W1261 - whether this request could be sent to an external AI model, and why, in the route's own words */}
          {typeof result.external_ai?.said === 'string' && result.external_ai.said && (
            <p data-testid="domain-external-ai" className="text-xs text-ink-muted leading-relaxed border border-subtle rounded-lg p-2">{unquoted(result.external_ai.said)}</p>
          )}
          {/* G181 review 1, FU-3774 - why this request was not sent to an outside AI model when one could be asked */}
          <WhyStayed reply={{ kept_on_platform: (effectiveProv as any)?.kept_on_platform }} testid="domain-kept-on-platform"
            className="text-xs text-ink-muted leading-relaxed border border-subtle rounded-lg p-2" />
          {(effectiveProv as any)?.profile_state === 'not_usable_by_floor' && (
            <p data-testid="domain-profile-not-usable" className="text-xs text-warn leading-relaxed border border-warn/30 rounded-lg p-2">
              profile: {(effectiveProv as any).profile_basis || 'the structured floor served this and does not read a saved profile'}
            </p>
          )}
            </>);
            const body = (<>
          {/* W1255 - the answer is rendered by the shared renderer (components/RichText.tsx): set in a <pre> as it came,
              the floor's frame reached the reader as raw markdown on every form of /science, /education, /employment,
              /care and the Law page. An answer that held no text field is the server's whole answer in JSON, which is
              data: it is shown as typed, in a <pre>. A refined text is always prose. */}
          {resultIsJson && refinedText === null ? (
            <pre data-testid="tool-result-json" className="text-xs text-ink-secondary whitespace-pre-wrap font-mono leading-relaxed bg-overlay border border-subtle rounded-xl p-4 max-h-[420px] overflow-y-auto">
              {displayText}
            </pre>
          ) : (
            <div data-testid="tool-result-text" className="text-xs text-ink-secondary leading-relaxed bg-overlay border border-subtle rounded-xl p-4 max-h-[420px] overflow-y-auto space-y-1">
              <RichText text={displayText} />
            </div>
          )}
            </>);
            //  W1975 (F05) - what the fallback produced is folded when it served every call; never under a safeguarding
            //  answer, whose text opens with the emergency line and is the first thing to read
            return emergencyFirst
              ? <>{body}<div data-testid="domain-after-text" className="space-y-3">{provBadge}{around}</div></>
              : <>{around}<FallbackFold fold={floorCalls > 0}>{body}</FallbackFold></>;
          })()}
          {renderAfter && renderAfter(result)}
          {result.disclaimer && <p className="text-xs text-ink-muted italic leading-relaxed">{result.disclaimer}</p>}

          {/* Iterative refinement — advance/develop/refine this output in-house, each step builds on the last.
              W1708 review 1 - not offered where the route refuses every refine of this form's answer: said instead */}
          {/* G184 (W3543) - under the Qur'an passage page's answer, which is no text of a model's, there is nothing to refine or to say of it */}
          {!(result.refused === true && !refinable) && (<>
          {!refinable ? (
            <p data-testid="refine-not-offered" className="pt-3 border-t border-slate-800/60 text-xs text-ink-muted leading-relaxed">{REFINE_NOT_OFFERED}</p>
          ) : (
          <div className="pt-3 border-t border-slate-800/60 space-y-2">
            <label className="text-xs font-semibold text-ink-muted">Refine this output</label>
            {refineNote && <p role="status" data-testid="refine-withheld" className="text-xs text-warn font-semibold leading-relaxed">{refineData?.refused === true ? 'Not rewritten: ' : 'Scholar review — the rewrite is withheld: '}{refineNote}</p>}
            {/* W806 (FU-840) - an approved rewrite says who approved it, as the original answer's note did */}
            {!refineNote && refineData?.scholar_review?.state === 'approved' && typeof refineData?.scholar_review?.basis === 'string' && (
              <p role="status" data-testid="refine-approved" className="text-xs text-ok font-semibold leading-relaxed">Scholar review — this rewrite was approved: {refineData.scholar_review.basis}</p>
            )}
            <div className="flex items-center gap-2 flex-wrap">
              <input aria-label="Refinement instruction" value={refineText} onChange={e => setRefineText(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter') refine(); }}
                placeholder="e.g. make it more concise · add a risks section · adjust tone for a lay reader"
                className="flex-1 min-w-[220px] text-xs bg-overlay border border-subtle rounded-xl p-2.5 text-ink-secondary" />
              <Button type="button" onClick={refine} disabled={refining || !refineText.trim()} className="bg-surface-raised text-accent flex items-center gap-2 text-xs">
                {refining ? <Loader2 size={14} className="animate-spin" /> : <Sparkles size={14} />} Refine
              </Button>
            </div>
            {/* W1690 - beside the button: the rewrite was set aside, because who is signed in changed while it was on its way */}
            {refineAside && <p role="status" className="text-xs font-bold text-warn leading-relaxed">{refineAside}</p>}
          </div>
          )}
          </>)}

          {/* W965 (FU-1190) - say this answer is wrong: a claim a person decides, raised on the answer as it is shown */}
          {claimable && (
            <div data-testid="domain-claim" className="pt-3 border-t border-slate-800/60 space-y-2">
              <label className="text-xs font-semibold text-ink-muted">Say this answer is wrong</label>
              <div className="flex items-center gap-2 flex-wrap">
                <input aria-label="What is wrong with this answer" value={claimWrong} onChange={e => setClaimWrong(e.target.value)}
                  className="flex-1 min-w-[220px] text-xs bg-overlay border border-subtle rounded-xl p-2.5 text-ink-secondary" />
                <Button type="button" onClick={raiseClaim} disabled={claimBusy || !claimWrong.trim()} className="bg-surface-raised text-ink-secondary text-xs">
                  Raise a claim about this answer
                </Button>
              </div>
              {claimDone && <p role="status" data-testid="domain-claim-done" className="text-xs text-ok">{claimDone}</p>}
              {claimBasis && <p data-testid="domain-claim-basis" className="text-xs text-ink-muted leading-relaxed">{claimBasis}</p>}
              {claimRefused && <p role="alert" data-testid="domain-claim-refused" className="text-xs text-danger">{claimRefused}</p>}
            </div>
          )}

          {/* Offering 1 -> Offering 2 (§3A): take this work end-to-end into a living VSB IDBO enterprise */}
          {/* W1169 - on the advice surface nothing typed is handed on before sign-in */}
          {/* W1742 (P5.15) - no Law answer is handed to Genesis, signed in or not: a person's legal question is not
              raw material for an enterprise */}
          {primary && (form[primary] || '').trim() && !endpoint.startsWith(ADVICE_SURFACE) && !keepsNothing(endpoint) && (
            <div className="pt-3 border-t border-slate-800/60 flex items-center justify-between gap-3 flex-wrap">
              <p className="text-xs text-ink-muted leading-relaxed max-w-sm">
                Want to take this further? Commercialise it end-to-end into your own <span className="text-accent-2 font-bold">VSB IDBO enterprise</span>, run by the heartbeat levers you turn on.
              </p>
              <Button type="button"
                onClick={() => { const sid = `seed_${Date.now().toString(36)}`; try { sessionStorage.setItem(`ws_genesis_${sid}`, JSON.stringify({ title, domain: domainSeed, input: primary ? form[primary] : '', output: String(result?.[resultKey] ?? result?.deliverable ?? ''), output_withheld: (!String(result?.[resultKey] ?? result?.deliverable ?? '').trim() && typeof result?.review_note === 'string' && result.review_note ? result.review_note : '') })); } catch { silenceIsRight('the seed handed to the Genesis journey is browser storage is a per-browser convenience that nothing else depends on')(); } navigate(`/genesis?seed=${sid}${domainSeed ? `&domain=${encodeURIComponent(domainSeed)}` : ''}`); }}
                className="bg-highlight text-accent-ink flex items-center gap-2 text-xs shrink-0">
                <Rocket size={14} /> Commercialise via Genesis
              </Button>
            </div>
          )}
        </Card>
      )}
    </div>
  );
};

//  W1256 - ONE FORM PER TOOL. A hub's tabs each render a DomainTool in the same place, so React kept one form for all
//  of them: what was typed, the answer and the busy state of one tool stayed on the next. On the Religion hub a tafsir
//  still being composed left the Dialogue tab's button disabled with its question typed in, and a lens chosen for a
//  hadith was sent as the madhab of a fiqh question. Each tool is its own form now, keyed by the route it posts to.
export const DomainTool: React.FC<DomainToolProps> = (props) => <DomainToolForm key={props.endpoint} {...props} />;
