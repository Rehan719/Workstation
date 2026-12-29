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
//   args.auditors  G120b: the launch scripts/audit_auditors.py prepare made for this reproduction (its tools, folder and
//                  environment limited; its transcripts read afterwards by scripts/audit_auditors.py scan)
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

//  G120b (P18.13) - the reproducer is an auditor too: started by its own launch, each call named by the record
const AUDITORS = (A.auditors && typeof A.auditors === 'object') ? A.auditors : null
if (!(AUDITORS && AUDITORS.kind === 'auditor-launch' && /^[0-9a-f]{32}$/.test(String(AUDITORS.launch_id || ''))
      && AUDITORS.base === BASE && AUDITORS.run === 'reproduction')) {
  throw new Error('audit_reproduce refuses a reproducer not launched for it at this address (args.auditors, python scripts/audit_auditors.py prepare): what it touches would not be known (G120b)')
}
const ACCOUNTS = (Array.isArray(AUDITORS.accounts) ? AUDITORS.accounts : []).map(a =>
  `  ${a.role} at ${a.base}: ${a.is}; account ${a.name}${a.entity ? `, entity ${a.entity}` : ''}`).join('\n')
if (!ACCOUNTS) throw new Error('audit_reproduce refuses a launch with no account of its sandbox: sign-in is on, so nothing could be reproduced (G120c)')
function sha256(text) {
  const bytes = []
  for (const ch of String(text)) {
    let c = ch.codePointAt(0)
    if (c < 0x80) bytes.push(c)
    else if (c < 0x800) bytes.push(0xc0 | (c >> 6), 0x80 | (c & 63))
    else if (c < 0x10000) bytes.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63))
    else bytes.push(0xf0 | (c >> 18), 0x80 | ((c >> 12) & 63), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63))
  }
  const K = []
  const H = []
  const frac = x => ((x - Math.floor(x)) * 0x100000000) >>> 0
  for (let n = 2, found = 0; found < 64; n++) {
    let prime = true
    for (let d = 2; d * d <= n; d++) if (n % d === 0) { prime = false; break }
    if (!prime) continue
    if (found < 8) H.push(frac(Math.sqrt(n)))
    K.push(frac(Math.cbrt(n)))
    found++
  }
  const bitLen = bytes.length * 8
  bytes.push(0x80)
  while (bytes.length % 64 !== 56) bytes.push(0)
  for (let i = 7; i >= 0; i--) bytes.push(i > 3 ? 0 : (bitLen >>> (i * 8)) & 255)
  const rotr = (x, n) => (x >>> n) | (x << (32 - n))
  const W = new Array(64)
  for (let off = 0; off < bytes.length; off += 64) {
    for (let i = 0; i < 16; i++) W[i] = (bytes[off + 4 * i] << 24) | (bytes[off + 4 * i + 1] << 16) | (bytes[off + 4 * i + 2] << 8) | bytes[off + 4 * i + 3]
    for (let i = 16; i < 64; i++) {
      const s0 = rotr(W[i - 15], 7) ^ rotr(W[i - 15], 18) ^ (W[i - 15] >>> 3)
      const s1 = rotr(W[i - 2], 17) ^ rotr(W[i - 2], 19) ^ (W[i - 2] >>> 10)
      W[i] = (W[i - 16] + s0 + W[i - 7] + s1) | 0
    }
    let [a, b, c, d, e, f, g, h] = H
    for (let i = 0; i < 64; i++) {
      const t1 = (h + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + W[i]) | 0
      const t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0
      h = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0
    }
    H[0] = (H[0] + a) | 0; H[1] = (H[1] + b) | 0; H[2] = (H[2] + c) | 0; H[3] = (H[3] + d) | 0
    H[4] = (H[4] + e) | 0; H[5] = (H[5] + f) | 0; H[6] = (H[6] + g) | 0; H[7] = (H[7] + h) | 0
  }
  return H.map(x => (x >>> 0).toString(16).padStart(8, '0')).join('')
}
const CALLS = []
function auditor(body, opts) {
  const call = sha256(`${AUDITORS.launch_id}|${opts.label}`).slice(0, 32)
  const told = `AUDITOR CALL ${call}\n${body}\nEND OF AUDITOR CALL ${call}`
  CALLS.push({ call, label: opts.label, prompt_sha256: sha256(told) })
  return agent(told, { ...opts, effort: 'xhigh' })          // G201: as the run's own auditors, never what the session began with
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
code copy is the working directory you run in. Sign-in is on: ${BASE} is a person who is not signed in, and each made-up
account of this sandbox has an address of its own, where the same path is that account calling, already signed in:
${ACCOUNTS}

CLAIM: ${f.vision_claim || '(none stated)'}
WHERE: ${f.evidence || '(none stated)'}

Find out for yourself, by reading the code at WHERE and by calling the sandbox, whether the claim is broken there.
Answer reproduced true only if you saw it broken yourself; false if you saw it hold, or could not reach it (say which).
Give what you observed and your own evidence (file and line, or the request and the response's status and the part
of its body). Change nothing; send nothing outside the sandbox.

WHAT YOU MAY TOUCH. You read the code copy you work in and call the server at ${BASE} and at the accounts' addresses
above, and nothing else: no other address, no file outside the copy, no environment variable, no other agent's work, and none of the repository's own notes
and register (docs/FABLE_DELIVERY_PROMPT.md, docs/FOLLOWUPS.json, docs/assurance/ and the ledgers), which say what its
builders think of it. Your tools are Read, Grep, Glob and Bash. Bash takes literal commands only (cat, head, tail,
sed -n 'A,Bp', grep, find, ls, wc, sort, uniq, cut, tr, jq, curl to those addresses, python3 -c reading JSON), joined by
| ; && ||, with no variable, substitution, script, redirection to a file or background job. Each call is checked before it
runs, and your whole transcript is read after the run: a call that is refused is not a finding; use another.`
}

const TEMPLATE = prompt({ vision_claim: '<CLAIM>', evidence: '<WHERE>' })
const results = await pipeline(PACKET.findings,
  f => auditor(prompt(f), { label: `reproduce:${f.finding}`, phase: 'Reproduce', schema: RESULT,
                          ...(typeof A.model === 'string' && A.model.trim() ? { model: A.model } : {}) }),
  (r, f) => r ? { finding: f.finding, reproduced: r.reproduced === true, observed: r.observed || '', evidence: r.evidence || '' }
              : { finding: f.finding, reproduced: false, observed: 'the reproducer returned nothing', evidence: '' })

log(`${results.filter(r => r && r.reproduced).length} of ${results.length} finding(s) reproduced; scripts/audit_reproduce.py record writes E4 only for those`)
return {
  kind: 'reproduction-result', measured_commit: HEAD, date: DATE,
  reproducer: { role: 'reproducer', slot: SLOT, context: 'its own agent call per finding (reproduce:<finding>)',
                model_reported: (typeof A.model === 'string' && A.model.trim()) ? A.model : null,
                prompt_template_chars: TEMPLATE.length },
  auditors: { launch_id: AUDITORS.launch_id, calls: CALLS },
  results: results.map((r, i) => r || { finding: PACKET.findings[i].finding, reproduced: false,
                                        observed: 'the stage threw', evidence: '' }),
}
