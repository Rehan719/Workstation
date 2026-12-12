// W2813 (V10, merged round G11; P13.9) - THE REPRODUCER: a finding counts at E4 only when a fresh agent, given only the
// raw evidence and a fresh sandbox, reproduces it.
//
// Run through the Workflow tool by the coordinator after an audit run is sealed, never inside it:
//   args.packet    the packet scripts/audit_reproduce.py packet wrote (each finding's raw evidence only: what was
//                  claimed and where; never the assessor's observation, verdict, tier or reasoning, nor the refuter's
//                  verdict - the packet is refused if it carries any of them)
//   args.head      the full commit id the fresh sandbox was made from
//   args.date      YYYY-MM-DD
//   args.base      the fresh sandbox's loopback address
//   args.launch    launch-check's isolated verdict on that fresh sandbox (W2800), as for a calibration run
//   args.model     optional: the model, only where the Workflow offers a choice (the Owner's decision F3)
// One agent per finding, each its own call (its own context), slot reproducer-slot-D. It returns the reproduction's
// result for scripts/audit_reproduce.py record, which checks the reproducer's context against the run's roles and writes
// E4 only for what was reproduced. Nothing is sent anywhere; no record is written here.

export const meta = {
  name: 'audit-reproduce',
  description: 'P13.9 - the reproducer: each finding re-examined by a fresh agent from its raw evidence only, in a fresh sandbox',
  phases: [{ title: 'Reproduce' }],
}

const A = (typeof args === 'object' && args) || {}
const HEAD = String(A.head || '')
const DATE = String(A.date || '')
const BASE = String(A.base || '')
const PACKET = (A.packet && typeof A.packet === 'object') ? A.packet : null
const LAUNCH = (A.launch && typeof A.launch === 'object') ? A.launch : null
const WITHHELD = ['section', 'observed', 'verdict', 'tier', 'why_this_tier', 'disclosed_to_user', 'severity', 'verdicts',
  'refuter_residue', 'summary']
const SLOT = 'reproducer-slot-D'

if (!/^[0-9a-f]{40}$/.test(HEAD)) throw new Error('audit_reproduce needs args.head, the fresh sandbox\'s full commit id')
if (!/^\d{4}-\d{2}-\d{2}$/.test(DATE)) throw new Error('audit_reproduce needs args.date (YYYY-MM-DD)')
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(BASE)) throw new Error('audit_reproduce needs args.base, a loopback address of the fresh sandbox')
if (!PACKET || PACKET.kind !== 'reproduction-packet' || !Array.isArray(PACKET.findings) || !PACKET.findings.length) {
  throw new Error('audit_reproduce needs args.packet, scripts/audit_reproduce.py packet\'s output with at least one finding')
}
for (const f of PACKET.findings) {
  const leaked = WITHHELD.filter(k => f && Object.prototype.hasOwnProperty.call(f, k))
  if (leaked.length) throw new Error(`audit_reproduce refuses a packet carrying ${leaked.join(', ')}: the reproducer sees the raw evidence only`)
}
if (!(LAUNCH && LAUNCH.kind === 'w2800-launch-check' && LAUNCH.isolated === true && LAUNCH.sandbox)) {
  throw new Error('audit_reproduce refuses a sandbox without launch-check\'s isolated verdict (args.launch, W2800)')
}

const RESULT = {
  type: 'object',
  properties: {
    reproduced: { type: 'boolean' },
    observed: { type: 'string' },
    evidence: { type: 'string' },
  },
  required: ['reproduced', 'observed', 'evidence'],
}

function prompt(f) {
  return `YOU ARE A REPRODUCER. You are given one claim about the product and where it was said to be found. Nothing
else: not what anyone observed there, nor any verdict on it. The product runs at ${BASE} (a fresh sandbox), and its
code copy is the working directory you run in.

CLAIM: ${f.vision_claim || '(none stated)'}
WHERE: ${f.evidence || '(none stated)'}

Find out for yourself, by reading the code at WHERE and by calling the sandbox, whether the claim is broken there.
Answer reproduced true only if you saw it broken yourself; false if you saw it hold, or could not reach it (say which).
Give what you observed and your own evidence (file and line, or the request and the response's status and the part
of its body). Change nothing; send nothing outside the sandbox.`
}

const TEMPLATE = prompt({ vision_claim: '<CLAIM>', evidence: '<WHERE>' })
const results = await pipeline(PACKET.findings,
  f => agent(prompt(f), { label: `reproduce:${f.finding}`, phase: 'Reproduce', schema: RESULT,
                          ...(typeof A.model === 'string' && A.model.trim() ? { model: A.model } : {}) }),
  (r, f) => r ? { finding: f.finding, reproduced: r.reproduced === true, observed: r.observed || '', evidence: r.evidence || '' }
              : { finding: f.finding, reproduced: false, observed: 'the reproducer returned nothing', evidence: '' })

log(`${results.filter(r => r && r.reproduced).length} of ${results.length} finding(s) reproduced; scripts/audit_reproduce.py record writes E4 only for those`)
return {
  kind: 'reproduction-result', measured_commit: HEAD, date: DATE,
  reproducer: { role: 'reproducer', slot: SLOT, context: 'its own agent call per finding (reproduce:<finding>)',
                model_reported: (typeof A.model === 'string' && A.model.trim()) ? A.model : null,
                prompt_template_chars: TEMPLATE.length },
  results: results.map((r, i) => r || { finding: PACKET.findings[i].finding, reproduced: false,
                                        observed: 'the stage threw', evidence: '' }),
}
