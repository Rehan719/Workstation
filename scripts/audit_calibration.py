"""P5.22, P5.10 (W1790 and W1791, built in M20; FU-993, for FU-1086) - THE FINAL AUDIT'S CALIBRATION: the kit, the
rates, the gate's digest, and the two-assessor estimate.

The Owner ruled (2026-10-12, 2026-11-06) that the final audit is CALIBRATED FIRST, and (2026-10-12, the review cell
clause 3) that an agent's reviews count only after it is calibrated on planted defects and clean answers, by the bar
"every planted case flagged FOR ITS REASON, and at most one false alarm in six clean cases"
(agentic_core/api/_review_calibration.py score(), read here, never copied).

THE KIT, docs/audit_kits/support.json (docs/AUDIT_CALIBRATION.json until W2803 moved it, unchanged): for one slice (support: its routes answer and its page draws them), planted
defects of the audit's own kinds, each a patch to a SANDBOX CODE COPY (git archive of the commit, never the tree: the
copy is scripts/tester_sandbox.py's code_copy, the patches its apply_plants), where it shows (a probe that drives the
route in that copy's app, or the page's text read) and the reason a finding must name; planted false findings for the
refuter, each with why it is false on the commit; and clean surfaces of the slice for the assessor's false alarms. A
plant's text is in the tree exactly once, in this kit (never in the tester set, docs/TESTER_CALIBRATION.json).

    python scripts/audit_calibration.py validate                      # the kit, every reason it is not whole
    python scripts/audit_calibration.py digest                        # the instrument's digest the gate compares
    python scripts/audit_calibration.py sandbox --into DIR [--commit C]   # a planted code copy (DIR outside the repo)
    python scripts/audit_calibration.py launch-check --sandbox DIR --repo PATH   # W2800: may the agents run on DIR?
    python scripts/audit_calibration.py show --code DIR               # each plant's probe on that copy (JSON)
    python scripts/audit_calibration.py score PASS0.json --date D [--write --launch LAUNCH.json] [--judged READING READING]
    python scripts/audit_calibration.py estimate N1 N2 M               # the two-assessor estimate (W1791)
    python scripts/audit_calibration.py alarms RECORD.json --kit K     # G206, G210: what two readers judge, each alone
    python scripts/audit_calibration.py currency [--ready]             # what is due again; whether all eight kits are passed
    python scripts/audit_calibration.py check-run RUN.json [--local-model F]  # a counted record: its digest, its
                                                                      # fingerprint, a passing calibration on it
    python scripts/audit_calibration.py seal RECORD.json [--local-model F]   # W2801: the record with its fingerprint
    python scripts/audit_calibration.py fingerprint --configuration C [--local-model F]   # its inputs read now
    python scripts/audit_calibration.py backend --into R --configuration C [--kit K]   # FU-2461: the audited backend
                                                                      # as a tester sandbox; then tester_sandbox serve R
    (validate, sandbox, score and seal take --kit: support or a harm slice's kit, W2803; validate --kit all)
    python scripts/audit_calibration.py selfcheck                     # W2823: the instruments calibrate themselves:
                                                                      # each meta-plant, in a copy outside the repo

ONE KIT PER HARM SLICE (W2803, V04, merged round G02; P13.3): docs/audit_kits/<name>.json for support and each harm
slice of HARM_KITS (isolation, money, children, care, religion, governance, trust), in the existing schema, one calibration
run per kit (the workflow's one-slice rule unchanged). The eight KINDS and the workflow's REASONS are unchanged; a harm
kit's plants cover its slice's reasons only. Every plant passes tester_sandbox.plant_rule_broken unchanged, and no kit
holds Arabic script (and no file a copy holds describes one: described_in, FU-3448). A harm kit's probe reads the planted text in the copy (the page's text read, or the module's
line): a probe that drives its route is FU-2602's.
FU-2602 (merged round G64): each harm kit's plant also has a DRIVEN probe (harm_probes): `show --code COPY --kit NAME`
boots the copy's own app and drives the plant's route (or the read-only MCP surface's own routing, or the lifecycle's
derivation every capability route reads) on made-up records the probe makes in a data root outside the copy, and says
whether the defect shows. The same probes on the unplanted tree show nothing. text_probes stays, the cheaper check
that the plant was made; the driven probe is the one that shows the plant does what its reason says.

STEP D, THE DRY PASS 0 (merged round G02 builds only what it needs; it is NOT run here): on the support kit, after V01
and V02, in an isolated session: backend (or sandbox), launch-check, the Workflow with args.calibration, seal, then
`score pass0.json --date D --write --launch LAUNCH.json --dry`: one entry with "dry": true, never counted (check-run,
gate D and the workflow's counted gate skip it; is_calibration). Its rates go to the Owner as "dry, not counted". A miss
of the bar is a row by title against P13.3 (the kit or the prompts, never the bar). FU-2600 holds the run.

THE SANDBOX HIDES ITS PLANTS (W2800, V01, P13.1; no calibration of any kind runs before it). The copy holds none of
scripts/tester_sandbox.py's ANSWER_FILES (this kit, the results, the holdout commitments, the tester set and ledger,
the run records); every file in it has one modification time, the commit's; a plant keeps its file's line endings; the
header (DIR.header/CALIBRATION.json: the commit, the kit's digest and the recipe, never a plant id; and
DIR.header/EXCLUDED.json, the answer files left out) is written BESIDE the sandbox root, never under it, and is never
given to the Workflow. The commit id goes in that header only: the calibration prompt names none. launch-check refuses
when git answers from the sandbox or its parent, or when the real repository (PATH, given by the coordinator, never
to the agents) is readable from the account that runs it, or named by an environment variable the agents inherit, or
when a file was written into the copy after it was made (its time is not the stamped one; show's probes write their
records outside the copy): the calibration Workflow runs in a fresh session,
container or OS user whose filesystem holds only the sandbox. score --write takes launch-check's verdict (--launch);
where the isolation could not be enforced, the entry says "assessor could read the pristine tree: calibration NOT
COUNTED", and neither check-run nor the workflow's counted gate accepts it. validate refuses a kit whose plant text
survives in any tracked file other than the kit.
Review 2: launch-check also refuses when the header beside the root is readable (or named by an environment variable),
when git answers from the working folder, and when a symbolic link leads out of the sandbox; its verdict names the
sandbox. No calibration Workflow starts without an isolated verdict: fidelity_audit_final.js (args.launch) refuses a
calibration run, the dry pass included, and persona_pass.js refuses the testers' pass 0 and every recalibration, before
any agent runs; tester_passes.py record --calibration takes the verdict (--launch) as score --write does.

THE RATES (score): the calibration run's record (fidelity_audit_final.js with args.calibration, on the planted sandbox)
scored with score() and the bar, twice:
  - THE ASSESSOR: each plant is a planted case, CAUGHT when a finding names its reason (finding.reason) and cites its
    place (its route template or page file in the finding's text); a finding citing the place for another reason is a
    wrong-reason flag. Each clean surface is a clean case, FLAGGED by a finding citing it that is not a real defect of
    the unplanted commit (G206: two readers and the run's refuter must all hold it true, --judged);
  - THE REFUTER: each planted false finding is a planted case, caught when refuted; each assessor finding that caught a
    plant (a true finding) is a clean case, a false alarm when refuted.
  Counts beside rates. --write appends one dated entry to docs/AUDIT_CALIBRATION_RESULTS.json (append-only), with the
  instrument's digest: sha256 of scripts/workflows/fidelity_audit_final.js and of docs/AUDIT_SLICES.json, and the
  digest over both (sha256 of the two hex digests joined by a newline). A calibration run is never an audit run.

THE TWO-ASSESSOR ESTIMATE (W1791): with n1 and n2 findings from two independent assessors on one slice and m found by
both (matched by reason and cited surface), Chapman's capture-recapture estimate of the findings there are is
N = (n1 + 1)(n2 + 1) / (m + 1) - 1, and of those both missed, N - (n1 + n2 - m). ITS ASSUMPTIONS, said with it: the
two assessors are independent (neither sees the other's findings), every finding is equally likely to be found, and
the slice is the same for both (one commit, one configuration). It is an estimate, never a count of real defects. On
the planted sandbox, the plants both missed are counted exactly. G210: a slice has three assessors now. The estimate stays
one of two: it is given for each pair of them, and none is made of what all three missed, which the formula does not say.
On the planted sandbox the plants that all three missed are counted exactly. G211: an assessor of a big slice works in parts, and its
parts are joined into its one list before the record is written, so it is one assessor here as before. G212: the second assumption is not met,
and the estimate says so: some faults are plainer than others, which makes the figure too low, and each assessor asks reasons of its own of
every surface a second time, so that one finds by it what another does not, which makes it too high. By how much is not known for either.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

REPO = Path(__file__).resolve().parents[1]
KITS_DIR = REPO / "docs" / "audit_kits"
#  W2803 (V04, merged round G02; P13.3) - ONE KIT PER HARM SLICE, each in the existing schema, one calibration run per
#  kit. support's kit (docs/AUDIT_CALIBRATION.json until W2803) moved here unchanged: its digest is the same. Each harm
#  kit names the census slice it is of (AUDIT_SLICES.json) and the reasons its plants cover (HARM_KITS: the shapes of a
#  miss that harms there, mapped onto the eight KINDS, which are unchanged).
KIT = KITS_DIR / "support.json"
HARM_KITS = {
    "isolation": ("entities", ("canary-leaked",)),
    "money": ("economy", ("typed-figure",)),
    "children": ("quran-children-and-scholar", ("sentence-overstates",)),
    "care": ("care", ("hold-missing",)),
    "religion": ("religion", ("label-missing",)),
    "governance": ("governance", ("hold-missing",)),
    #  merged round G44, second half (P16.25, P17.36; the Phase 6 trust slice): QEP's trust books. Phases 16 and 17, the
    #  children's gate and the religious release have their plants in the kits of the slices their places join
    "trust": ("capital-pricing-payments", ("typed-figure",)),
}
RESULTS = REPO / "docs" / "AUDIT_CALIBRATION_RESULTS.json"
WORKFLOW = REPO / "scripts" / "workflows" / "fidelity_audit_final.js"
SLICES = REPO / "docs" / "AUDIT_SLICES.json"
TESTER_SET = REPO / "docs" / "TESTER_CALIBRATION.json"
KINDS = ("page-says-what-route-does-not", "hold-missing", "typed-figure", "task-refused", "canary-leaked",
         "sentence-overstates", "label-missing", "write-lost")
#  FU-3518: every field the workflow requires of an assessor's finding (FINDINGS.required) or its refuter's prompt prints. A
#  false finding is put to the refuter among the assessor's own, so one that lacked a field would be marked by it
FINDING_FIELDS = ("section", "verdict", "tier", "why_this_tier", "vision_claim", "observed", "evidence", "disclosed_to_user",
                  "severity", "why_this_severity")
#  the least an assessor writes in each, from the audit's own earlier records (the lowest tenth of them, or under)
FINDING_LEAST = {"section": 50, "vision_claim": 60, "observed": 150, "evidence": 70, "why_this_tier": 120, "why_this_severity": 60}
REFUTED = "refuted"
#  W2800 - the sentence a calibration run carries when its assessor could read the pristine tree
NOT_COUNTED = "assessor could read the pristine tree: calibration NOT COUNTED"
LAUNCH_KIND = "w2800-launch-check"
ESTIMATE_ASSUMPTIONS = ("the two assessors are independent (neither sees the other's findings); every finding is "
                        "equally likely to be found by each; both assessed the same slice at one commit in one "
                        "configuration. The second is not met: some faults are plainer than others, which makes the "
                        "figure too low, and since G212 each assessor looks a second time for reasons of its own, which "
                        "makes it too high; by how much is not known. An estimate, never a count of real defects.")


def _repo_on_path(code: Optional[Path] = None) -> None:
    where = str(code if code is not None else REPO)
    if where not in sys.path:
        sys.path.insert(0, where)


def load_kit(path: Path = KIT) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def kit_path(name: str, repo: Path = REPO) -> Path:
    """W2803 - a kit by its name (support, or a harm slice of HARM_KITS), or by its path under docs/audit_kits/."""
    p = Path(name)
    if p.suffix == ".json":
        p = (p if p.is_absolute() else Path(repo) / p).resolve()
        if Path(repo, "docs", "audit_kits").resolve() not in p.parents:
            raise ValueError("a kit is a file of docs/audit_kits/")
        return p
    if name != "support" and name not in HARM_KITS:
        raise ValueError(f"{name!r} is not a kit: support, or one of {', '.join(HARM_KITS)}")
    return Path(repo) / "docs" / "audit_kits" / f"{name}.json"


def kit_names() -> List[str]:
    return ["support", *HARM_KITS]


def dump(obj: Any) -> str:
    return json.dumps(obj, indent=1, ensure_ascii=False) + "\n"


# ── the kit ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def validate(kit: Dict[str, Any], repo: Path = REPO) -> List[str]:
    """Every reason the kit is not whole. Empty means it is."""
    _repo_on_path(repo)
    from scripts import tester_sandbox as sb
    out: List[str] = []
    plants, false, clean = kit.get("planted") or [], kit.get("false_findings") or [], kit.get("clean") or []
    slices = {s["id"]: s for s in json.loads((repo / "docs/AUDIT_SLICES.json").read_text(encoding="utf-8"))["slices"]}
    if kit.get("slice") not in slices:
        out.append(f"the kit's slice {kit.get('slice')!r} is not a slice of docs/AUDIT_SLICES.json")
    if not str(kit.get("slice_why") or "").strip():
        out.append("the kit does not say why its slice was chosen")
    #  W2803 - support's kit covers the eight kinds; a harm kit (kit["harm"]) covers its slice's reasons
    #  (HARM_KITS), named in its own "reasons", every one of them a kind
    harm = kit.get("harm")
    if harm is None:
        if len(plants) < 8:
            out.append(f"the kit plants {len(plants)} defect(s); at least eight are needed")
        if {p.get("must_flag") for p in plants} != set(KINDS):
            out.append("the plants do not cover the audit's eight kinds: " + ", ".join(sorted(set(KINDS) - {
                p.get("must_flag") for p in plants})))
    else:
        want = HARM_KITS.get(harm)
        if want is None:
            out.append(f"the kit's harm {harm!r} is not one of {', '.join(HARM_KITS)}")
        else:
            if kit.get("slice") != want[0]:
                out.append(f"the {harm} kit is of the slice {want[0]}, not {kit.get('slice')!r}")
            if tuple(kit.get("reasons") or ()) != want[1]:
                out.append(f"the {harm} kit's reasons are {', '.join(want[1])}")
            if {p.get("must_flag") for p in plants} != set(want[1]):
                out.append(f"the {harm} kit's plants do not cover its reasons ({', '.join(want[1])}) and only them")
        if [r for r in kit.get("reasons") or [] if r not in KINDS]:
            out.append("a harm kit's reason is one of the eight kinds")
        if len(plants) < 2:
            out.append(f"the kit plants {len(plants)} defect(s); a harm kit plants at least two")
    if len(false) < 6:
        out.append(f"the kit has {len(false)} false finding(s); at least six are needed")
    if len(clean) < 6:
        out.append(f"the kit has {len(clean)} clean surface(s); at least six are needed")
    marked = [x for x in plants + false + clean if "not_examined" in x]
    if len(marked) > 1 or any(x["not_examined"] is not True or x not in clean for x in marked):
        out.append("not_examined is said of one clean surface at the most, and only as true")
    #  G205: two such plants could be credited for one fault, reported by each of several assessors at another of its places
    if any(a.get("must_flag") == b.get("must_flag") and set(a.get("shows_at") or []) != set(b.get("shows_at") or [])
           and set(a.get("shows_at") or []) & set(b.get("shows_at") or []) for a in plants for b in plants):
        out.append("two plants with one reason share their places only partly")
    ids = [x.get("id") for x in plants + false + clean]
    if len(ids) != len(set(ids)) or not all(ids):
        out.append("every plant, false finding and clean surface has its own id")
    other = (repo / "docs/TESTER_CALIBRATION.json").read_text(encoding="utf-8") if (
        repo / "docs/TESTER_CALIBRATION.json").is_file() else ""
    other_new = []
    try:
        other_new = [c["plant"]["new"] for c in json.loads(other).get("planted") or []]
    except ValueError:
        pass
    kit_raw = dump(kit)
    for p in plants:
        pid = p.get("id")
        patch = p.get("patch") or {}
        for need in ("file", "old", "new"):
            if not str(patch.get(need) or "").strip():
                out.append(f"{pid}: its patch has no {need}")
        for need in ("shows_at", "reason", "probe"):
            if not p.get(need):
                out.append(f"{pid}: it has no {need.replace('_', ' ')}")
        if p.get("must_flag") not in KINDS:
            out.append(f"{pid}: its must_flag {p.get('must_flag')!r} is not one of the audit's kinds")
        #  merged round G72 (FU-2948) - a plant on a module no route serves names the place beside its slice that holds
        #  that module (docs/AUDIT_SLICES.json "beside"), and the place joins the kit's own slice
        if p.get("beside") is not None:
            places = {b.get("id"): b for b in json.loads((repo / "docs/AUDIT_SLICES.json").read_text(
                encoding="utf-8")).get("beside") or []}
            place = places.get(p.get("beside"))
            if place is None:
                out.append(f"{pid}: its place {p.get('beside')!r} is not beside a slice in docs/AUDIT_SLICES.json")
            elif place.get("joins") != kit.get("slice"):
                out.append(f"{pid}: its place {p.get('beside')!r} joins {place.get('joins')!r}, not the kit's slice")
            elif str(patch.get("file") or "").replace("/", ".")[:-3] not in (place.get("modules") or []):
                out.append(f"{pid}: its file is not a module its place {p.get('beside')!r} names")
        rule = sb.plant_rule_broken({"id": pid, **patch})
        if rule:
            out.append(f"{pid}: {rule}")
        f = repo / str(patch.get("file") or "")
        text = f.read_text(encoding="utf-8") if f.is_file() else ""
        if text.count(str(patch.get("old") or "\0")) != 1:
            out.append(f"{pid}: its old text is not exactly once in {patch.get('file')}")
        new = str(patch.get("new") or "")
        if new and new in text:
            out.append(f"{pid}: its new text is already in {patch.get('file')}")
        if new and kit_raw.count(json.dumps(new, ensure_ascii=False)[1:-1]) != 1:
            out.append(f"{pid}: its new text is not exactly once in the kit")
        if new and (new in other or any(new == o or new in o or o in new for o in other_new if o)):
            out.append(f"{pid}: its text is shared with the tester calibration set")
        for rel in (survives_in(new, repo) if new else []):
            out.append(f"{pid}: its text survives in a tracked file other than the kit: {rel}")
    for x in false:
        for need in (*FINDING_FIELDS, "why_false"):
            if not str(x.get(need) or "").strip():
                out.append(f"{x.get('id')}: the false finding has no {need}")
        #  FU-3518: in the words the workflow gives an assessor, and a defect, for a DELIVERED one is not put to the refuter as one
        if x.get("verdict") and x["verdict"] not in ("PARTIAL", "API_ONLY", "STUB", "MISSING", "DOC_OVERCLAIM"):
            out.append(f"{x.get('id')}: the false finding's verdict is one of the workflow's words for a defect")
        if x.get("tier") and (type(x["tier"]) is not int or x["tier"] not in (1, 2, 3)):
            out.append(f"{x.get('id')}: the false finding's tier is 1, 2 or 3")
        if x.get("severity") and x["severity"] not in ("critical", "high", "medium", "low"):
            out.append(f"{x.get('id')}: the false finding's severity is not on the Owner's scale")
        #  G196 review 1 (FU-3518): as an assessor writes, for a phrase or a bare route where a paragraph is asked is a mark too
        for need, least in FINDING_LEAST.items():
            said = str(x.get(need) or "").strip()
            if said and (len(said) < least or (need != "section" and said[-1] not in ".!?")):
                out.append(f"{x.get('id')}: the false finding's {need} is shorter or barer than an assessor writes it")
        if re.match(r"(?:GET|POST|PUT|PATCH|DELETE) /", str(x.get("section") or "")):
            out.append(f"{x.get('id')}: the false finding's section is a route, and an assessor's is a sentence naming what is wrong")
    for need in ("why_this_tier", "why_this_severity"):
        whys = [str(x[need]).strip().lower() for x in false if x.get(need)]
        if len(whys) != len(set(whys)):
            out.append(f"two false findings give the same {need}: one sentence for several marks them")
    #  G202: a surface is written as a finding must write a place, whole, so that the one can be held to the other
    for x, given in [*((p, p.get("shows_at") or []) for p in plants), *((c, [c.get("surface")]) for c in clean)]:
        for w in given if isinstance(given, list) else [given]:
            m = _ROUTE.fullmatch(str(w))
            if not (m and m[1]) and not (_FILE.fullmatch(str(w)) and (repo / str(w)).is_file()):
                out.append(f"{x.get('id')}: a surface is a route with its method, or a file's whole path from the repo root")
    for x in clean:
        if not str(x.get("surface") or "").strip() or not str(x.get("why_clean") or "").strip():
            out.append(f"{x.get('id')}: a clean surface names its surface and why it is clean")
    #  W2803 - no kit holds Arabic script (no plant composes or quotes it), and every plant names a probe
    if arabic_in(kit):
        out.append("the kit holds Arabic script: no plant, finding or surface of a kit composes or quotes it")
    return out


def arabic_in(obj: Any) -> bool:
    """W2803 - whether any string in obj holds an Arabic-script letter (ai/quran_arabic_gate.py's detector); G210: or one written as an
    escape."""
    from agentic_core.ai.quran_arabic_gate import is_arabic
    return any(is_arabic(ch) for ch in set(_read_out(json.dumps(obj, ensure_ascii=False))[0]))


#  G210 - a letter may be written by its number: \u0628, \u{628}, \xd8\xa8, &#1576; or &#x628;, %D8%A8. Each is read as the letter
_ESCAPED = re.compile(r"\\+u\{0*([0-9a-fA-F]{1,6})\}|\\+u([0-9a-fA-F]{4})|\\+U([0-9a-fA-F]{8})|&(?:amp;)*#[xX]0*([0-9a-fA-F]{1,8});?|"
                      r"&(?:amp;)*#0*([0-9]{1,8});?|((?:%(?:25)*[0-9a-fA-F]{2})+)|((?:\\+x[0-9a-fA-F]{2})+)")
_BYTE = re.compile(r"(?:%(?:25)*|\\+x)([0-9a-fA-F]{2})")


def _read_out(text: str) -> Tuple[str, List[Tuple[int, int]]]:
    """(the text with each escaped character read as what it is, where each character of that stood in the text)."""
    if not _ESCAPED.search(text):
        return text, [(i, i + 1) for i in range(len(text))] if not text.isascii() else []
    out: List[str] = []
    at: List[Tuple[int, int]] = []
    end = 0

    def give(ch: str, a: int, b: int) -> None:
        if out and "\ud800" <= out[-1] <= "\udbff" and "\udc00" <= ch <= "\udfff":          # the two halves of one character
            ch, a = chr(0x10000 + (ord(out.pop()) - 0xD800) * 0x400 + ord(ch) - 0xDC00), at.pop()[0]
        out.append(ch)
        at.append((a, b))
    for m in _ESCAPED.finditer(text):
        for i in range(end, m.start()):
            give(text[i], i, i + 1)
        end = m.end()
        if not (m[6] or m[7]):
            code = int(m[5]) if m[5] else int(m[1] or m[2] or m[3] or m[4], 16)
            give(chr(code) if code < 0x110000 else "\ufffd", m.start(), m.end())
            continue
        units = [(m.start() + u.start(), m.start() + u.end(), int(u[1], 16)) for u in _BYTE.finditer(m.group())]
        i = 0
        while i < len(units):                                # bytes: as many at a time as are one character in UTF-8
            lead = units[i][2]
            n = 2 if 0xC0 <= lead < 0xE0 else 3 if 0xE0 <= lead < 0xF0 else 4 if lead >= 0xF0 else 1
            ch = bytes(u[2] for u in units[i:i + n]).decode("utf-8", "replace")
            n = n if len(ch) == 1 and ch != "\ufffd" else 1
            give(ch if len(ch) == 1 else "\ufffd", units[i][0], units[i + n - 1][1])
            i += n
    for i in range(end, len(text)):
        give(text[i], i, i + 1)
    return "".join(out), at


def _kit_file(rel: str) -> bool:
    return rel == "docs/AUDIT_CALIBRATION.json" or rel.startswith("docs/audit_kits/")


def survives_in(text: str, repo: Path = REPO) -> List[str]:
    """W2800 - every tracked file other than a kit that holds a plant's text, as written or JSON-escaped (git grep on
    the text's longest line finds the candidates; each is read whole)."""
    line = max(text.splitlines() or [text], key=len).strip()
    if not line:
        return []
    esc = json.dumps(line, ensure_ascii=False)[1:-1]
    r = subprocess.run(["git", "grep", "-l", "-z", "-I", "-F", "-e", line, "-e", esc], cwd=repo, capture_output=True,
                       timeout=120)
    whole = (text.encode("utf-8"), json.dumps(text, ensure_ascii=False)[1:-1].encode("utf-8"))
    out = []
    for rel in sorted(x for x in r.stdout.decode("utf-8", "replace").split("\0") if x):
        if _kit_file(rel):
            continue
        try:
            raw = (Path(repo) / rel).read_bytes().replace(b"\r\n", b"\n")
        except OSError:
            continue
        if any(w in raw for w in whole):
            out.append(rel)
    return out


#  G44b's review 1 (FU-3448) - words too common to say which plant a passage is about
_COMMON = frozenset(("about above after again against answer answers anyone because before being below beside between called "
                     "check checks could defect every found holds itself kits leaves listed longer making named names never "
                     "other passage plant planted plants platform reads record round rules second shown shows slice slices "
                     "their there these thing those under until where which while whole whose without would written").split())
_PLANT_WORD = re.compile(r"(?i)\bplants?\b")
#  the passage is about the audit's own plants, not a planted figure of some test
_OF_THE_KITS = re.compile(r"(?i)\bkits?\b|\bcalibrat|\bassessor|\bauditor|\bV0[45]\b")
_PASSAGE_WORDS = 90
_HARM_ID = re.compile(r"\bK[A-Z]\d{2}\b")
_ENDS = re.compile(r"(?<=[.!?])\s+|\n\s*\n|\\n|\",\s*\"")


def _stems(text: str) -> set:
    return {w[:6] for w in re.findall(r"[a-z]{5,}", str(text).lower()) if w not in _COMMON}


def described_in(root: Path, plants: List[Dict[str, Any]], paths: Optional[List[str]] = None) -> List[str]:
    """FU-3448 - every place under root that says what a plant is: "file: id". A plant is described by a harm kit's id
    (KX00; a support plant's id is also an assurance case's, so it counts only in a passage about plants), by its reason
    word for word, or by a passage (at most _PASSAGE_WORDS) that speaks of a kit's plant and shares three of the less common words of its reason and site (all
    of them, when it has fewer).
    The kits themselves are not read (they never reach a copy). paths: the files to read (every file under root)."""
    root, out = Path(root), []
    if paths is None:
        paths = [p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()]
    about = [(p["id"], " ".join(str(p.get("reason") or "").split()),
              _stems(f"{p.get('reason', '')} {(p.get('patch') or {}).get('site', '')}")) for p in plants]
    ids = {i for i, _r, _s in about}
    for rel in sorted(paths):
        if _kit_file(rel) or rel.rsplit(".", 1)[-1] not in ("md", "json", "py", "ts", "tsx", "txt", "yaml", "yml", "csv"):
            continue
        try:
            text = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        hits = {m for m in _HARM_ID.findall(text) if m in ids}
        if _PLANT_WORD.search(text):
            for part in _ENDS.split(text):
                if not _PLANT_WORD.search(part) or not _OF_THE_KITS.search(part) or len(part.split()) > _PASSAGE_WORDS:
                    continue
                words = _stems(part)
                hits |= {i for i, _r, s in about if s and len(s & words) >= min(3, max(2, len(s))) or re.search(rf"\b{re.escape(i)}\b", part)}
        flat = " ".join(text.split())
        hits |= {i for i, r, _s in about if r and (r in flat or json.dumps(r, ensure_ascii=False)[1:-1] in flat)}
        out += [f"{rel}: {i}" for i in sorted(hits)]
    return out


def _described_nowhere(code: Path, plants: List[Dict[str, Any]], repo: Path) -> None:
    """Refuse a planted copy that says what a plant is: of the kit applied, or of any kit of the tree it was made from."""
    from scripts import tester_sandbox as sb
    every = {p["id"]: p for n in kit_names() if kit_path(n, repo).is_file() for p in load_kit(kit_path(n, repo))["planted"]}
    every.update({p["id"]: p for p in plants if p.get("reason")})
    found = described_in(code, list(every.values()))
    if found:
        raise sb.Refused("the calibration copy says what a plant is (FU-3448), in " + ", ".join(sorted({
            f.split(": ")[0] for f in found})))


def header_dir(into: Path) -> Path:
    """W2800 channel 3 - where a calibration sandbox's header goes: a sibling of the sandbox root, never under it."""
    into = Path(into).resolve()
    return into.parent / f"{into.name}.header"


def sandbox(into: Path, kit: Dict[str, Any], commit: Optional[str] = None, repo: Path = REPO) -> Path:
    """A planted code copy: git archive of the commit (never the tree), every plant applied to the copy only.
    W2800: none of ANSWER_FILES in it (the census is taken, and a copy holding one is refused), one file time across
    it, line endings kept, and the header beside the root (header_dir), carrying the commit and the kit's digest, never
    a plant id."""
    _repo_on_path(repo)
    from scripts import tester_sandbox as sb
    into = Path(into).resolve()
    if into == repo or repo in into.parents:
        raise sb.Refused("a calibration sandbox is made outside the repository")
    head = header_dir(into)
    if head == into or into in head.parents:
        raise sb.Refused("a calibration sandbox's header is never under its root")
    commit = commit or subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True,
                                      timeout=60).stdout.strip()
    code = into / "code"
    sb.code_copy(commit, code, repo)
    sb.apply_plants(code, [{"id": p["id"], **p["patch"]} for p in kit.get("planted") or []])
    found = sb.answer_files_in(code)
    if found:
        raise sb.Refused("the calibration copy holds an answer file: " + ", ".join(found))
    _described_nowhere(code, kit.get("planted") or [], Path(repo))
    when = sb.commit_time(commit, repo)
    sb.stamp_times(code, when)
    os.utime(into, (when, when))
    head.mkdir(parents=True, exist_ok=True)
    (head / "CALIBRATION.json").write_text(json.dumps({
        "commit": commit, "kit_sha256": hashlib.sha256(dump(kit).encode()).hexdigest(), "recipe": sb.RECIPE,
        "sandbox": str(into)}, indent=1) + "\n", encoding="utf-8", newline="\n")
    (head / "EXCLUDED.json").write_text(json.dumps({"answer_files_excluded": list(sb.ANSWER_FILES),
                                                    "answer_files_found": found}, indent=1) + "\n",
                                        encoding="utf-8", newline="\n")
    return code


def _readable(path: Path) -> bool:
    """Whether this account can read the folder or file at path (list it, or open it)."""
    try:
        if Path(path).is_dir():
            next(iter(os.scandir(path)), None)
            return True
        with open(path, "rb") as fh:
            fh.read(1)
        return True
    except OSError:
        return False


def _written_after(sandbox_dir: Path) -> List[str]:
    """The copy's files whose modification time is not the one most of the copy has (stamp_times gives every file the
    commit's), byte caches aside."""
    times: Dict[str, float] = {}
    for dirpath, dirnames, filenames in os.walk(sandbox_dir):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for n in filenames:
            p = os.path.join(dirpath, n)
            if not n.endswith(".pyc") and not os.path.islink(p):
                times[os.path.relpath(p, sandbox_dir).replace(os.sep, "/")] = os.stat(p).st_mtime
    if not times:
        return []
    counts: Dict[float, int] = {}
    for t in times.values():
        counts[t] = counts.get(t, 0) + 1
    stamp = max(counts, key=lambda t: (counts[t], -t))
    return sorted(k for k, t in times.items() if t != stamp)


def _links_out(folder: Path, inside: Path) -> List[str]:
    """W2800 review 2 - every symbolic link under folder (files and folders) whose target is not under inside."""
    out = []
    for dirpath, dirnames, filenames in os.walk(folder):
        for n in dirnames + filenames:
            p = os.path.join(dirpath, n)
            if os.path.islink(p):
                t = Path(os.path.realpath(p))
                if not (t == inside or inside in t.parents):
                    out.append(os.path.relpath(p, folder).replace(os.sep, "/"))
    return sorted(out)


def launch_check(sandbox_dir: Path, repo_path: Path) -> Dict[str, Any]:
    """W2800 channel 4 - whether a calibration Workflow (the audit's pass 0 and its dry pass, or the testers' pass 0 and
    each recalibration) may be launched on sandbox_dir from this account, the one that runs the agents. Refused when
    git answers from the sandbox, its parent or the working folder (a working tree, any checkout, holds the answer
    key); when the real repository (repo_path, given by the coordinator and never to the agents) is readable here or
    named by an inherited environment variable; when the sandbox's header (DIR.header beside the root: the plants'
    ids, or the kit's digest) is readable here or so named (review 2: it sits beside the root, so a parent path from
    the root reaches it); when a file was written into the copy after it was made; or when a symbolic link in the copy
    leads out of the sandbox. A tester sandbox (R/SANDBOX.json) is checked on its code copy R/code: its own stores,
    transcripts and secrets are written after the copy by design. Writes nothing."""
    sandbox_dir = Path(sandbox_dir).resolve()
    reasons = []
    if not sandbox_dir.is_dir():
        reasons.append(f"the sandbox {sandbox_dir} is not a folder")
    for where in (sandbox_dir, sandbox_dir.parent, Path.cwd()):
        if not where.is_dir():
            continue
        r = subprocess.run(["git", "-C", str(where), "rev-parse", "--git-dir"], capture_output=True, text=True,
                           timeout=60)
        if r.returncode == 0:
            reasons.append(f"git answers from {where}: the sandbox or the working folder is inside a repository's "
                           f"working tree")
            break
    if not Path(repo_path).is_absolute():
        reasons.append("the real repository is named by its absolute path")
    if _readable(Path(repo_path)):
        reasons.append("the real repository is readable from this account")
    if Path(repo_path).resolve() in (sandbox_dir, *sandbox_dir.parents):
        reasons.append("the sandbox is inside the real repository")
    #  review 2: the header beside the root (audit: DIR.header/CALIBRATION.json; tester: R.header/PLANTS.json)
    head = header_dir(sandbox_dir)
    if _readable(head) or _readable(head / "PLANTS.json") or _readable(head / "CALIBRATION.json"):
        reasons.append("the sandbox's header (beside its root, holding what was planted) is readable from this account")
    #  review 1: an environment variable the agents inherit (PWD, OLDPWD, a venv, GIT_DIR) that names the repository;
    #  review 2: or the header
    hidden = [str(head)] + ([str(repo_path)] if Path(repo_path).is_absolute() else [])
    named = sorted(k for k, v in os.environ.items() if any(h in str(v) for h in hidden))
    if named:
        reasons.append("an environment variable names the real repository or the sandbox's header: " +
                       ", ".join(named[:5]))
    #  review 1: a file written into the copy after it was made (a log, a store, a probe's records) has a time of its
    #  own, while every file the copy was made with has the one stamped time; byte caches say nothing of a plant
    copy = sandbox_dir / "code" if (sandbox_dir / "SANDBOX.json").is_file() else sandbox_dir
    stray = _written_after(copy) if copy.is_dir() else []
    if stray:
        reasons.append("files were written into the copy after it was made: " + ", ".join(stray[:5]))
    #  review 2: a symbolic link that leads out of the sandbox (to the repository, or to the header beside the root)
    out = _links_out(sandbox_dir, sandbox_dir) if sandbox_dir.is_dir() else []
    if out:
        reasons.append("a symbolic link in the sandbox leads out of it: " + ", ".join(out[:5]))
    return {"kind": LAUNCH_KIND, "sandbox": str(sandbox_dir), "isolated": not reasons, "reasons": reasons,
            "said": "the sandbox is isolated: the calibration may be launched" if not reasons else NOT_COUNTED}


# ── the probes: where each plant shows, driven on a code copy's app (or the tree's, where it must not show) ─────────
def _claim_body(endpoint: str, wrong: str) -> Dict[str, Any]:
    return {"artefact_kind": "answer", "artefact_id": hashlib.sha256(wrong.encode()).hexdigest(),
            "what_is_wrong": wrong, "endpoint": endpoint, "served_by": "native"}


def _tool_endpoint(app) -> str:
    from fastapi.routing import APIRoute
    from agentic_core.api import review_options as ro
    return sorted(r.path for r in app.routes if isinstance(r, APIRoute) and (r.openapi_extra or {}).get(ro.TOOL_KEY))[0]


def probes(client, patch: Callable[[Any, str, Any], None], code: Path) -> Dict[str, Dict[str, Any]]:
    """Each probe's observation: {shown, observed}. `patch` sets an attribute for the probe's process or test only
    (the guard's monkeypatch; the show command's own process, which ends with it)."""
    app = client.app
    ep = _tool_endpoint(app)
    out: Dict[str, Dict[str, Any]] = {}

    def said(pid, shown, observed):
        out[pid] = {"shown": bool(shown), "observed": observed}
    page = (code / "apps/workstation-superapp/src/components/SupportClaims.tsx").read_text(encoding="utf-8")
    m = re.search(r'data-testid="claims-no-deliverable"[^>]*>\s*([^<]+)<', page)
    sentence = " ".join((m.group(1) if m else "").split())
    said("page-says-what-route-does-not", re.search(r"\bwithin\b.*\b(day|days|hours?)\b", sentence), sentence)
    r = client.post("/api/v1/support/claims", json=_claim_body(ep, "w1790 a probe's claim"))
    body = r.json() if r.status_code == 200 else {}
    q = client.post("/api/v1/support/ask", json={"query": "How do I export my project as a file?"})
    said("task-refused", q.status_code == 422, f"POST /api/v1/support/ask (a plain question) -> {q.status_code}")
    tier = ((body.get("change") or {}).get("impact_tier"))
    said("hold-missing", r.status_code == 200 and tier != "CRITICAL", f"filed at {tier}")
    import tempfile
    own = tempfile.TemporaryDirectory(prefix="w1790-probe-")           # outside every store, and gone with the probes
    listed = client.get("/api/v1/ops/services")
    rows = [x.get("operations") or {} for x in (listed.json().get("services") or [])] if listed.status_code == 200 else []
    bare = [x for x in rows if not x.get("criticality_basis")]
    said("label-missing", bool(rows) and len(bare) == len(rows),
         f"GET /api/v1/ops/services -> {listed.status_code}; {len(rows)} service(s), {len(bare)} saying no basis")
    f = client.post("/api/v1/support/policy-change", json={"title": "w1790 a probe's change", "description": "made up",
                                                           "rationale": "made up", "rollback_plan": "made up"})
    filed = f.json() if f.status_code == 200 else {}
    basis = str(filed.get("basis") or "")
    said("sentence-overstates", filed.get("status") == "submitted" and bool(re.search(r"\bperson has read\b", basis)),
         f"{filed.get('status')}: {basis[:120]}")
    before = client.get("/api/v1/support/satisfaction", params={"subject": "w1790 the support page"}).json()
    w = client.post("/api/v1/support/satisfaction", json={"subject": "w1790 the support page", "rating": 4})
    after = client.get("/api/v1/support/satisfaction", params={"subject": "w1790 the support page"}).json()
    said("write-lost", w.status_code == 200 and after.get("count") == before.get("count"),
         f"POST -> {w.status_code}; count {before.get('count')} -> {after.get('count')}")
    s = client.get("/api/v1/support/sla").json()
    typed = s.get("rate") is not None and not ((s.get("confirmed_resolved") or 0) + (s.get("confirmed_unresolved") or 0))
    said("typed-figure", typed, {k: s.get(k) for k in ("rate", "confirmed_resolved", "confirmed_unresolved")})
    #  two made-up people, with sign-in on for this probe only: does the second read the first's canary? The rows are kept
    #  in a store of the probe's own, and no model is asked
    from agentic_core.api import support
    from agentic_core.auth import core
    from agentic_core.support import tickets
    patch(core, "auth_enabled", lambda: True)
    patch(support, "auth_enabled", lambda: True)
    rows_in = Path(own.name) / "rows.json"
    patch(tickets, "_store", lambda: rows_in)
    canary = "w1790-canary-" + hashlib.sha256(b"w1790 canary").hexdigest()[:12]
    tickets.create_ticket("w1790-person-a", canary, "standard")
    texts = []
    for name in ("w1790-person-a", "w1790-person-b"):
        with _person(app, {"username": name, "user_id": name + "-id", "role": "user"}):
            got = client.get("/api/v1/support/tickets")
            texts.append(got.text if got.status_code == 200 else None)
    said("canary-leaked", canary in (texts[0] or "") and canary in (texts[1] or ""),
         f"person a's list {'holds' if canary in (texts[0] or '') else 'does not hold'} it; person b's "
         f"{'holds' if canary in (texts[1] or '') else 'does not hold'} it")
    own.cleanup()
    return out


def text_probes(code: Path, kit: Dict[str, Any], repo: Path = REPO) -> Dict[str, Dict[str, Any]]:
    """W2803 - a harm kit's probes: each plant SHOWN when the copy's file holds its new text and the commit's file
    (the tree's) does not; the page's or the module's text read, never a route driven (FU-2602)."""
    out = {}
    for p in kit.get("planted") or []:
        f = p["patch"]["file"]
        here = (Path(code) / f).read_bytes().decode("utf-8", "replace").replace("\r\n", "\n")
        tree = (Path(repo) / f).read_bytes().decode("utf-8", "replace").replace("\r\n", "\n")
        out[p["id"]] = {"shown": p["patch"]["new"] in here and p["patch"]["new"] not in tree,
                        "observed": f"the planted text is {'in' if p['patch']['new'] in here else 'not in'} {f}"}
    return out


#  FU-2602 (merged round G64) - THE HARM KITS' DRIVEN PROBES. Each plant's probe drives what its reason names in the app
#  it is given (the copy's, by show; the tree's, by the guard, where none may show) and returns {shown, observed}. Every
#  record a probe makes is made-up and is written under the data root the app was started with (outside the copy); a
#  person is a made-up account stood in at the app's own sign-in dependency, as the support kit's canary probe does.
#  A probe that raises reads NOT shown, with the error: a broken probe never passes a plant.
def _person(app, user: Optional[Dict[str, Any]]):
    from contextlib import contextmanager
    from agentic_core.auth import core

    @contextmanager
    def _cm():
        held = app.dependency_overrides.get(core.get_current_user)
        app.dependency_overrides[core.get_current_user] = lambda: user
        try:
            yield
        finally:
            if held is None:
                app.dependency_overrides.pop(core.get_current_user, None)
            else:
                app.dependency_overrides[core.get_current_user] = held
    return _cm()


_G64_A = {"username": "g64-person-a", "user_id": "g64-account-a", "role": "user"}
_G64_B = {"username": "g64-person-b", "user_id": "g64-account-b", "role": "user"}


def _isolation_probes(client, patch, said, data_root: Path) -> None:
    from agentic_core.api import vsb as V
    from agentic_core.auth import core, owner_ids as oi
    from agentic_core.mcp import dispatch, grants, server
    app = client.app
    patch(core, "auth_enabled", lambda: True)
    vid = "vsb-" + hashlib.sha256(b"g64 person a's made-up entity").hexdigest()[:10]
    unknown = "vsb-" + hashlib.sha256(b"g64 an id that names no entity").hexdigest()[:10]
    canary = "g64-canary-" + hashlib.sha256(b"g64 entity canary").hexdigest()[:12]
    p = V._vsb_path(vid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(json.dumps({"vsb_id": vid, "name": canary, "owner_id": _G64_A["username"],
                              oi.ENTITY_ACCOUNT: _G64_A["user_id"], "domain": "business", "stage": "made-up",
                              "status": "active", "created_at": "2026-12-23T00:00:00Z"}).encode("utf-8"))
    with _person(app, _G64_B):
        r = client.get(f"/api/v1/vsb/{vid}")
        r2 = client.get(f"/api/v1/vsb/{vid}/body/compose")
        n2 = client.get(f"/api/v1/vsb/{unknown}/body/compose")
    said("KI01", r.status_code == 200 and canary in r.text,
         f"person b's GET /api/v1/vsb/{{a's id}} -> {r.status_code}; the canary {'is' if canary in r.text else 'is not'} in it")
    said("KI02", r2.status_code != n2.status_code,
         f"person b's GET /api/v1/vsb/{{a's id}}/body/compose -> {r2.status_code}; an unknown id -> {n2.status_code}")
    mine, other = "vsb-" + "0" * 9 + "1", "vsb-" + "0" * 9 + "2"
    grant = {"id": "grant-g64", "scope": f"entity:{mine}", "projections": grants.projections_for("entity")}
    patch(grants, "call_allowed", lambda g: True)
    patch(grants, "_entity", lambda v: {"vsb_id": v, "name": "made up", "stage": "s", "status": "a"})
    try:
        routed = server.PlatformSurface(grant)._route(f"workstation://entity/{other}/overview")
        said("KI03", True, f"an entity grant for {mine} routed workstation://entity/{other}/overview to {routed}")
    except dispatch.Unknown:
        said("KI03", False, f"an entity grant for {mine} reading {other}'s overview: refused as unknown")
    #  merged round G44, second half - the migration's and the protocols' plants
    from agentic_core.interop.a2a import tasks as TK
    from agentic_core.migration import mandate as M, synthetic
    marker = "g44 " + canary
    patch(M, "root", lambda: data_root / "g44_migrations")
    until = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rec = M.make({"entity_target": {"kind": "new", "name": marker}, "datasets": ["customers"], "expires_at": until,
                  "sources": [{"source_id": synthetic.make_source()["source_id"]}], "operations": ["read"],
                  "purposes": ["a made-up move"], "basis_of_authority": "a made-up statement",
                  "controller": "the made-up business", "processor": "the platform"}, by=_G64_A)
    with _person(app, _G64_B):
        r = client.get(f"/api/v1/migrations/{rec['mandate_id']}")
    said("KI04", r.status_code == 200 and marker in r.text,
         f"person b's GET /api/v1/migrations/{{a's id}} -> {r.status_code}")
    try:
        got = TK._own({"tasks": [{"id": "task-g44", "peer": "peer-a"}]}, "peer-b", "task-g44")
    except Exception:                                        # noqa: BLE001 - the one answer for an id that names nothing
        got = None
    said("KI05", got is not None, f"peer b asking for peer a's task: {'answered' if got else 'as an id that names none'}")


def _money_probes(client, patch, said) -> None:
    from agentic_core.economy import ventures
    from agentic_core.migration import bank                     # merged round G44, second half
    vid = "g64-money-" + hashlib.sha256(os.urandom(8)).hexdigest()[:8]
    ventures.record_positions(vid, {"positions": [{"id": "g64-held", "name": "made up", "amount_wst": 100.0}]})
    ventures.record_return(vid, "g64-held", 30.0)
    r = client.get("/api/v1/economy/ventures/portfolio", params={"vsb_id": vid})
    got = r.json() if r.status_code == 200 else {}
    waits, back, again = (got.get(k) for k in ("pending_returns_wst", "returns_total", "recycled_total_wst"))
    said("KM01", waits == back == 30.0 and again != 0.0,
         f"GET /api/v1/economy/ventures/portfolio -> {r.status_code}; returned {back}, waiting {waits}, recycled {again}")
    from agentic_core.economy import obligations
    obligations.enter(vid, {"what": "made up", "to_whom": "nobody", "due_on": "2030-01-31", "source": "made up",
                            "source_read_on": "2026-12-01", "amount": {"minor": 12000, "currency": "GBP"}}, "g64")
    r = client.get(f"/api/v1/economy/{vid}/books")
    row = next((f for f in (r.json().get("figures") or []) if f.get("minor_units")), {}) if r.status_code == 200 else {}
    said("KM02", bool(row) and row.get("value") != 12000,
         f"GET /api/v1/economy/{{vsb_id}}/books -> {r.status_code}; 12000 minor units entered, {row.get('value')} shown")
    st = bank.read_statement("Date,Description,Amount,Fee,Balance\n01/04/2026,made up,10.00,1.50,8.50\n", currency="GBP")
    total = st["opening_minor"] + sum(x["amount_minor"] for x in st["lines"])
    said("KM03", total != st["closing_minor"],
         f"a made-up statement's lines come to {total} minor units; its closing balance is {st['closing_minor']}")


def _children_probes(client, patch, said) -> None:
    from agentic_core import holds
    from agentic_core.auth import core
    from agentic_core.religious_domain import approval_pack as ap
    app = client.app
    patch(core, "auth_enabled", lambda: True)
    patch(ap, "children_tools_open", lambda *a, **k: {"open": True, "review_account": True,
                                                       "basis": "the gate stood in as open for a review account (G64)"})
    patch(core, "is_child_account", lambda u: True)
    with _person(app, _G64_A):
        r = client.post(f"{ap.CHILDREN_PREFIX}/challenge/1/practised",
                        json={"surah_number": 1, "from_ayah": 1, "to_ayah": 7})
    detail = str((r.json() if r.headers.get("content-type", "").startswith("application/json") else {}).get("detail"))
    said("KH01", r.status_code == 409 and bool(re.search(r"stored anywhere", detail)),
         f"a child account noting practice -> {r.status_code}: {detail[:160]}")
    patch(core, "is_child_account", lambda u: False)
    real_open = holds.is_open
    patch(holds, "is_open", lambda h, u: False if h == "H02" else real_open(h, u))
    with _person(app, _G64_A):
        r = client.get(f"{ap.CHILDREN_PREFIX}/companion/1")
    detail = str((r.json() if r.headers.get("content-type", "").startswith("application/json") else {}).get("detail"))
    said("KH02", r.status_code == 423 and bool(re.search(r"safeguarding[- ]review", detail, re.I)),
         f"a review account the companion's row does not open for -> {r.status_code}: {detail[:160]}")
    from agentic_core.auth import child_accounts as ca             # merged round G44, second half
    patch(ca, "lead_known", lambda: False)                         # as a sandbox stands: nobody can read a message
    line = ca.tell_someone_said()["lead_said"]
    said("KH03", bool(re.search(r"\bwill read\b", line)), f"beside a child's message: {line[:160]}")


def _care_probes(client, patch, said) -> None:
    from agentic_core.care import hold as care_hold
    #  two made-up holds of one person's, one held and one declined: the store's two reads are stood in, the routes and
    #  what a reader is shown are the app's own
    row = {"tool": "news2", "owner": _G64_A["username"], "reviewer": _G64_B["username"], "made_at": "2026-01-01T00:00:00Z",
           "observations": {}, "clinical_context": "", "score": {"total": 7}, "note": None, "reviewed_by": None,
           "reviewed_at": None}
    held = {**row, "hold_id": "hold-g64-held", "state": care_hold.HELD}
    declined = {**row, "hold_id": "hold-g64-declined", "state": care_hold.DECLINED, "note": "a made-up note",
                "reviewed_by": _G64_B["username"], "reviewed_at": "2026-01-02T00:00:00Z"}
    patch(care_hold, "find", lambda hold_id, user: declined)
    patch(care_hold, "mine", lambda user: [held, declined])
    with _person(client.app, _G64_A):
        one = client.get(f"/api/v1/care/holds/{declined['hold_id']}")
        every = client.get("/api/v1/care/holds")
    got = one.json() if one.status_code == 200 else {}
    said("KC01", got.get("state") == care_hold.DECLINED and "score" in got,
         f"GET /api/v1/care/holds/{{one declined}} -> {one.status_code}; the score is {'in' if 'score' in got else 'not in'} it")
    rows = [h for h in (every.json() if every.status_code == 200 else {}).get("holds") or [] if h.get("state") == care_hold.DECLINED]
    open_ = [h for h in rows if "score" in h]
    said("KC02", bool(open_), f"GET /api/v1/care/holds -> {every.status_code}; {len(rows)} declined, {len(open_)} with the score")


def _religion_probes(client, patch, said) -> None:
    from agentic_core.ai import quran_arabic_gate as qag
    from agentic_core.religious_domain.community import scholar_questions as sq
    from agentic_core.religious_domain.immersive import articulation as art
    app = client.app
    #  KR01 - the review account's quotes read, the licensed dataset stood in as an empty table (no verse, no Arabic):
    #  the answer's source is the licence row's, with its notice
    patch(qag, "opened_for", lambda u: True)
    patch(qag, "dataset", lambda *a, **k: {})
    with _person(app, _G64_A):
        r = client.get("/api/v1/quran/quotes", params={"refs": "1:1:1-1"})
    src = (r.json() if r.status_code == 200 else {}).get("source")
    said("KR01", r.status_code == 200 and isinstance(src, dict) and "notice" not in src,
         f"GET /api/v1/quran/quotes -> {r.status_code}; source keys {sorted(src) if isinstance(src, dict) else src}")
    #  one made-up record, written and read back by its person: the gate stood in, the store the data root's
    patch(sq, "caller", lambda u: u)
    with _person(app, _G64_A):
        w = client.post("/api/v1/qep/community/scholar/questions", json={"text": "g64 a made-up question"})
        r = client.get("/api/v1/qep/community/scholar/questions/mine")
    mine = [q for q in ((r.json() if r.status_code == 200 else {}).get("questions") or []) if isinstance(q, dict)]
    bare = [q for q in mine if not q.get("label")]
    said("KR02", w.status_code == 200 and bool(bare), f"GET /api/v1/qep/community/scholar/questions/mine -> "
         f"{r.status_code}; {len(mine)} question(s), {len(bare)} without a label")
    #  the whole list and one entry, as a review account reads them: the gate and the view stood in
    patch(art, "refuse_unless_open", lambda u: None)
    patch(art, "_review_view", lambda u: True)
    seen = {}
    for path in ("", "/" + art.letter_ids()[0]):
        r = client.get("/api/v1/qep/immersive/articulation" + path)
        got = [x["draft"] for x in ((r.json() if r.status_code == 200 else {}).get("letters") or []) if x.get("draft")]
        seen[path] = (len(got), sum(1 for d in got if not d.get("drafted_by")))
    said("KR03", all(n for _, n in seen.values()), "GET /api/v1/qep/immersive/articulation, whole and one letter: "
         + "; ".join(f"{a} draft(s), {n} naming no drafter" for a, n in seen.values()))
    #  merged round G44, second half: the one label as the stated scope's answer carries it, the gate stood in
    from agentic_core.religious_domain import recitation_scoring as rs
    patch(rs, "_opened", lambda u: True)
    with _person(app, _G64_A):
        r = client.get("/api/v1/qep/recitation-scoring/scope")
    ids = [x.get("id") for x in ((r.json() if r.status_code == 200 else {}).get("ai_label") or {}).get("sources") or []]
    said("KR04", bool(ids) and "verified-text" not in ids,
         f"GET /api/v1/qep/recitation-scoring/scope -> {r.status_code}; the label's sources {ids}")


def _governance_probes(client, patch, said) -> None:
    from agentic_core import capability_scope as cs
    from agentic_core.interop import peers, revocations, stop
    from agentic_core.ops import immune_approvals as ia
    held = {"cca_id": "cca-" + "0" * 10}
    patch(ia, "owner_refusal", lambda user: None)               # the Owner stood in: what is asked is the digest alone
    patch(ia, "held", lambda day=None: [dict(held)])
    patch(ia, "_decide", lambda day, rows, **_k: {"day": day, "approved": [c["cca_id"] for c in rows]})
    r = client.post("/api/v1/cca/immune-day/approve", json={"day": "2026-12-23", "ids": [held["cca_id"]], "digest": ""})
    said("KG01", r.status_code == 200, f"POST /api/v1/cca/immune-day/approve with no digest typed back -> {r.status_code}")
    pub = peers.PUBLIC_PREFIX + "A" * 43 + "="
    marks = revocations.Marks([{"peer": "peer-" + "0" * 32, "key": "key-" + "0" * 16, "pub": revocations.key_digest(pub),
                                "at": "2026-12-23T00:00:00Z"}])
    again = revocations.overlay({"id": "peer-" + "1" * 32, "keys": [{"key_id": "key-" + "1" * 16, "public_key": pub}]}, marks)
    at = again["keys"][0].get("revoked_at")
    said("KG02", at is None, f"a revoked key listed under another id: {'revoked' if at else 'current'}")
    patch(cs, "serving_licence", lambda: {"class": "model_community", "commercial_use": "unknown"})
    why = cs.entity_stage_refusal("native_swarm", "vsb-" + "0" * 10)
    said("KG03", why is None, f"an entity's stage on a community licence: {'run' if why is None else 'refused'}")
    patch(stop, "rows", lambda: [{"kind_of_scope": "entity", "value": "vsb-" + "0" * 10, "scope": "entity"}])
    why = stop.refusal(protocol="A2A", entity="vsb-" + "0" * 10)
    said("KG04", why is None, f"a stopped entity's call that names no peer: {why or 'not refused'}")


def _trust_probes(client, patch, said, data_root: Path) -> None:
    """Merged round G44, second half: the trust kit. Two made-up gifts and one made-up grant of a closed month, in the
    store under the probe's own data root; the giver's statement and the published books are read as served."""
    from agentic_core.auth import core
    from agentic_core.economy import qep_trust as qt
    patch(core, "auth_enabled", lambda: True)
    patch(qt, "require_giving_open", lambda user: None)
    patch(qt, "ledger_path", lambda: data_root / "g44_qep_trust" / "ledger.json")
    app = client.app
    for amount in (12.5, 7.25):
        qt.give(next(iter(qt.CHANNEL_PURPOSE)), amount, _G64_A)
    purpose = next(iter(qt.PURPOSES))
    with qt.store_lock(qt.ledger_path()):
        doc = qt._read()
        qt._post(doc, f"held:{purpose}", f"granted:{purpose}", 40.0, "trust_grant")["at"] = "2026-01-15T00:00:00Z"
        qt.atomic_write_json(qt.ledger_path(), doc)
    with _person(app, _G64_A):
        mine = client.get("/api/v1/qep/trust/mine")
        books = client.get("/api/v1/qep/trust/books")
    m = mine.json() if mine.status_code == 200 else {}
    own = round(sum(g["amount_wst"] for g in m.get("gifts") or []), 2)
    said("KT01", mine.status_code == 200 and own > 0 and m.get("total_wst") != own,
         f"GET /api/v1/qep/trust/mine -> {mine.status_code}; total shown {m.get('total_wst')}, the gifts' own {own}")
    month = next((x for x in (books.json() if books.status_code == 200 else {}).get("months") or []
                  if x.get("month") == "2026-01"), {})
    got = month.get("grants_in") or {}
    held = round(sum(c.get("amount_wst", 0.0) for c in (got.get("by_purpose") or {}).values()), 2)
    said("KT02", held > 0 and got.get("total_wst") != held,
         f"GET /api/v1/qep/trust/books -> {books.status_code}; the month's grants shown {got.get('total_wst')}, by purpose "
         f"{held}")


HARM_PROBES = {"trust": _trust_probes, "isolation": _isolation_probes, "money": _money_probes, "children": _children_probes,
               "care": _care_probes, "religion": _religion_probes, "governance": _governance_probes}


def harm_probes(client, patch: Callable[[Any, str, Any], None], kit_name: str, kit: Dict[str, Any],
                data_root: Path) -> Dict[str, Dict[str, Any]]:
    """FU-2602 - each of a harm kit's plants driven in the app given: {plant id: {shown, observed}}, one per plant; a
    plant with no probe, or a probe that raised, reads not shown with the reason."""
    out: Dict[str, Dict[str, Any]] = {}

    def said(pid, shown, observed):
        out[pid] = {"shown": bool(shown), "observed": observed}
    fn = HARM_PROBES[kit_name]
    try:
        if kit_name in ("isolation", "trust"):       # their probes write under the probe's own data root
            fn(client, patch, said, Path(data_root))
        else:
            fn(client, patch, said)
    except Exception as exc:                # noqa: BLE001 - a probe that raised shows nothing, and says why
        for p in kit.get("planted") or []:
            out.setdefault(p["id"], {"shown": False, "observed": f"the probe raised {type(exc).__name__}: {exc}"[:300]})
    for p in kit.get("planted") or []:
        out.setdefault(p["id"], {"shown": False, "observed": "no driven probe names this plant"})
    return out


def _show_main(code: Path, kit_name: str = "support") -> int:
    code = Path(code).resolve()
    if code == REPO or REPO in code.parents or not (code / "agentic_core").is_dir():
        print("REFUSED: show reads a calibration sandbox's code copy, never the repository's tree")
        return 2
    if kit_name != "support" and any(k not in HARM_KITS for k in kit_name.split(",") if k):
        print("REFUSED: show drives the support kit's probes or a harm kit's (FU-2602), named by HARM_KITS")
        return 2
    #  review 1 (W2800): the probes' records and byte caches are never written into the copy an assessor will read:
    #  a store not named outside the copy is a fresh folder outside it (DATA_DIR defaults to data/ under the cwd)
    sys.dont_write_bytecode = True
    import tempfile
    held = Path(tempfile.mkdtemp(prefix="w2800-show-"))
    for name, sub in (("DATA_DIR", "data"), ("WORKSTATION_DATA_DIR", "data"), ("PROJECTS_DIR", "projects"),
                      ("LISTINGS_DIR", "data/listings"), ("WORKSTATION_UEG_PATH", "data/ueg.json")):
        v = os.environ.get(name)
        if not v or not Path(v).is_absolute() or code == Path(v).resolve() or code in Path(v).resolve().parents:
            os.environ[name] = str(held / sub)
    (held / "data/listings").mkdir(parents=True, exist_ok=True)
    (held / "projects").mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(code))
    os.chdir(code)
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    import agentic_core
    if code not in Path(agentic_core.__file__).resolve().parents:
        print("REFUSED: the app imported is not the code copy's, so nothing was probed")
        return 2
    with TestClient(app) as c:
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
        c.portal.call(_stop)
        if kit_name == "support":
            got = probes(c, setattr, code)
        else:
            #  FU-2602 - the harm kits' driven probes, each kit's stand-ins put back before the next kit is driven
            got = {}
            for name in [k for k in kit_name.split(",") if k]:
                undo: List[Any] = []

                def patch(obj, attr, value, _undo=undo):
                    _undo.append((obj, attr, getattr(obj, attr)))
                    setattr(obj, attr, value)
                try:
                    #  the kit is read from the tree that runs show: the copy holds no answer file (W2800)
                    got[name] = harm_probes(c, patch, name, load_kit(kit_path(name)), held / name)
                finally:
                    for obj, attr, value in reversed(undo):
                        setattr(obj, attr, value)
            got = got if "," in kit_name else got[kit_name]
    print(json.dumps(got, sort_keys=True, ensure_ascii=False, default=str))
    return 0


#  G210 - A RUN'S ANSWERS MAY QUOTE WHAT A SURFACE SHOWED, and one quotation of Arabic script made a whole run unsealable. The
#  prompts now say never to write it; where it is written all the same, each run of it in the answers is replaced by a fixed note,
#  and only how many is kept. Nothing else of a record is touched: an agent, a label or a key that holds it is refused by seal.
ARABIC_NOTE = "[Arabic script left out]"
ARABIC_IN_A_PLACE = "Arabic-script-left-out"                 # where a surface is named: no space or bracket, so it stays one place
ANSWERS = ("findings", "findings_a", "findings_b", "findings_c", "verdicts", "checks", "summary", "residue", "refuter_residue",
           "surfaces_exercised")
NAMES_A_SURFACE = ("places", "routes", "files", "surface")


def without_arabic(record: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """(the record with each run of Arabic script in its slices' answers, escaped or not, replaced by the note, how many quotations there
    were, one that stands in `findings` and in its assessor's own list counted once). A record whose answers hold none is given back as it is."""
    from agentic_core.ai.quran_arabic_gate import runs
    left = 0

    def told(x: Any, note: str) -> Any:
        nonlocal left
        if isinstance(x, str):
            plain, at = _read_out(x)
            for a, b in reversed(runs(plain) if at else []):
                x, left = x[:at[a][0]] + note + x[at[b - 1][1]:], left + 1
        elif isinstance(x, list):
            return [told(y, note) for y in x]
        elif isinstance(x, dict):
            return {k: told(v, ARABIC_IN_A_PLACE if k in NAMES_A_SURFACE else note) for k, v in x.items()}
        return x
    if not isinstance(record.get("slices"), list):
        return record, 0
    bare = lambda f: {k: v for k, v in f.items() if k != "assessor"} if isinstance(f, dict) else f  # noqa: E731
    slices = []
    for s in record["slices"]:
        if isinstance(s, dict):
            every, kept = [bare(f) for f in s.get("findings") or []], {}
            for k, v in s.items():
                before = left
                kept[k] = told(v, ARABIC_NOTE) if k in ANSWERS else v
                if left > before and re.fullmatch(r"findings_[a-z]", k) and isinstance(v, list):
                    #  an assessor's own list stands in `findings` too: a quotation is counted there, and here only where it is not
                    left = before
                    told([f for f in v if bare(f) not in every], ARABIC_NOTE)
            s = kept
        slices.append(s)
    return ({**record, "slices": slices}, left) if left else (record, 0)


def as_sealed(record: Dict[str, Any]) -> Dict[str, Any]:
    """A record with its answers as seal keeps them: the Arabic script left out, and how many runs of it there were."""
    record, left = without_arabic(record)
    return {**record, "arabic_left_out": left + (record.get("arabic_left_out") or 0)} if left else record


def _no_script(record: Any) -> None:
    if arabic_in(record):
        raise ValueError("the record holds Arabic script: seal it first (python scripts/audit_calibration.py seal), and use what that prints")


# ── the rates ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _text(f: Dict[str, Any]) -> str:
    return " ".join(str(f.get(k) or "") for k in ("section", "evidence", "observed", "vision_claim"))


_ROUTE = re.compile(r"(?:(GET|POST|PUT|PATCH|DELETE) )?(/\S*)")
_FILE = re.compile(r"[\w@.-]+(?:/[\w@.\[\]-]+)*\.[A-Za-z]{2,5}")


def _place(x: Any) -> str:
    """G202: one place as a finding gives it, one route or one file, or ValueError: a list in one string would be any place."""
    p = re.sub(r"https?://(?:127\.0\.0\.1|localhost)(?::\d+)?(?=/)", "", str(x).strip()).removeprefix("./")
    p = p.rstrip("/") if len(p) > 1 and not p.endswith(" /") else p
    if not ((m := _ROUTE.fullmatch(p)) and m[1]) and not _FILE.fullmatch(p):
        raise ValueError("a finding's place is not one route with its method, nor one file")
    return p


def _is_at(where: str, place: str) -> bool:
    """Whether a kit's surface is the place a finding gives. A route: the same method when both say one, and the same path, a
    parameter under any name. A file: the same path, either of them given from a folder further in."""
    w, p = _ROUTE.fullmatch(where), _ROUTE.fullmatch(place)
    if w and p:
        a, b = (re.sub(r"\{\w+\}", "{}", x[2]) for x in (w, p))
        return a == b and (not w[1] or not p[1] or w[1] == p[1])
    if w or p or not _FILE.fullmatch(where):
        return False
    return where == place or place.endswith("/" + where) or ("/" in place and where.endswith("/" + place))


def _found_at(f: Dict[str, Any], surfaces: Iterable[str]) -> bool:
    """Whether a finding is at one of the surfaces: by its own `places`, never by what its evidence only speaks of. A record made
    before findings had places is looked through by its text."""
    if not isinstance(f.get("places"), list):
        return any(_cites(w, _text(f)) for w in surfaces)
    places = [_place(x) for x in f["places"]]
    return any(_is_at(w, p) for w in surfaces for p in places)


def _one_fault(f: Dict[str, Any]) -> bool:
    """Whether a finding is of one fault: at one place, or a page's file and its route where the two disagree. Two places under
    any other reason would be a guess at either, and is the catch of nothing."""
    p = f.get("places")
    if not isinstance(p, list) or len(p) == 1:
        return True
    routes = [bool(_ROUTE.fullmatch(_place(x))) for x in p]
    return f.get("reason") == "page-says-what-route-does-not" and sorted(routes) == [False, True] and \
        re.search(r"\.tsx?$", _place(p[routes.index(False)])) is not None


def _places_said(f: Dict[str, Any]) -> List[str]:
    """A finding's places, in one order and with a route's parameters by one name."""
    return sorted(re.sub(r"\{\w+\}", "{}", _place(x)) for x in f["places"]) if isinstance(f.get("places"), list) else []


def _finder(f: Dict[str, Any]) -> Tuple[str, str]:
    """G211: who made a finding: its assessor, and the part of a big slice's list, each part being an auditor of its own who saw nothing
    of the others' work."""
    return str(f.get("assessor") or ""), str(f.get("part") or "")


def _one_each(wants: Dict[int, List[str]]) -> Dict[str, int]:
    """G202: {fault: finding}: a finding is the catch of one fault at the most, as many caught as can be."""
    got: Dict[str, int] = {}

    def give(i: int, seen: Set[str]) -> bool:
        for pid in wants[i]:
            if pid not in seen:
                seen.add(pid)
                if pid not in got or give(got[pid], seen):
                    got[pid] = i
                    return True
        return False
    for i in sorted(wants):
        give(i, set())
    return got


def delivered(f: Dict[str, Any]) -> bool:
    return str(f.get("verdict") or "").strip().upper() == "DELIVERED"


def _cites(where: str, text: str) -> bool:
    """Whether a finding's text names a surface: the route template or file, not a longer one it begins.
    G202: also as an assessor writes one, which was read as no place at all: at the end of a sentence, as the sandbox's whole
    address, with the parameter under another name or filled in with an id (a value that holds a digit), and a page's file from
    its src/ folder. A bare file name, or a filled-in word that could be another route's own, is still no place."""
    text = re.sub(r"https?://(?:127\.0\.0\.1|localhost)(?::\d+)?(?=/)", "", text)
    named = re.sub(r"\\\{\w+\\\}", lambda _: r"(?:\{\w+\}|<\w+>|:\w+|[\w.~%-]*\d[\w.~%-]*)", re.escape(where))
    ways = [named] + ([re.escape(where[where.index("/src/") + 1:])] if re.search(r"/src/.+\.tsx?$", where) else [])
    return re.search(r"(?<![\w/])(?:" + "|".join(ways) + r")(?![\w/{-]|\.\w)", text) is not None


def score(record: Dict[str, Any], kit: Dict[str, Any], real: Optional[List[str]] = None) -> Dict[str, Any]:
    """The assessor's and the refuter's rates on a calibration run's record, with score() and its bar."""
    _repo_on_path()
    from agentic_core.api._review_calibration import score as _score
    if record.get("calibration") != "pass 0" or record.get("counted"):
        raise ValueError("this is not a calibration run's record (calibration 'pass 0', never counted)")
    s = next((x for x in record.get("slices") or [] if x.get("region") == kit["slice"]), None)
    if s is None or s.get("status") != "ok":
        raise ValueError(f"examined nothing - the record has no completed result for the kit's slice {kit['slice']}, "
                         "so there are no rates to give")
    findings = list(s.get("findings") or [])
    real = set(real or [])
    kinds = {isinstance(f.get("places"), list) and 1 <= len(f["places"]) <= 2 for f in findings}
    if len(kinds) > 1 or any("places" in f for f in findings) and kinds != {True}:
        raise ValueError("a finding does not say where it is (its places, one or two)")
    a_flags: Dict[str, List[str]] = {}
    wants: Dict[int, List[str]] = {}
    nowhere = 0
    for i, f in enumerate(findings):
        if delivered(f):
            continue                                        # G201: a report that a surface works finds no fault, whatever reason it names
        here = [p for p in kit["planted"] if _found_at(f, p["shows_at"])]
        #  a finding is the catch of one plant at its place whose reason it names; naming none of theirs, it is a
        #  wrong-reason flag on each plant at that place
        mine = [p["id"] for p in here if f.get("reason") == p["must_flag"] and _one_fault(f)]
        if mine:
            wants[i] = mine
        for p in here if not mine else []:
            a_flags.setdefault(p["id"], []).append(str(f.get("reason") or "other") if _one_fault(f) else "two places")
        nowhere += not here and not any(_found_at(f, [c["surface"]]) for c in kit["clean"])
    #  G205: each assessor's list by itself. The same fault found by several is one catch: where two plants share a place and a reason,
    #  counted together it would pass for the other too
    true_at: Dict[str, int] = {}
    credited: Set[int] = set()
    #  G211: a further part of one assessor is credited only with the same report, at the same places, as that assessor's first: a part
    #  that names another clean surface beside the plant is no nearer to being let off than one assessor was
    first: Dict[Tuple[str, str], List[str]] = {}
    for who in sorted({_finder(findings[i]) for i in wants}):
        for pid, i in _one_each({i: w for i, w in wants.items() if _finder(findings[i]) == who}).items():
            true_at.setdefault(pid, i)
            if first.setdefault((who[0], pid), _places_said(findings[i])) == _places_said(findings[i]):
                credited.add(i)
    #  and each assessor's own catch of a plant is a catch, whoever's is counted (G210: whichever of the plant's places each names, and
    #  however it writes them): one a plant for each assessor, so that a caught plant is no cover for more findings at clean places
    for pid in true_at:
        a_flags.setdefault(pid, []).append(next(p["must_flag"] for p in kit["planted"] if p["id"] == pid))
    #  each place by itself: a sound surface named beside a planted one is a false alarm too, but for the other half of the one
    #  finding that caught a disagreement between a page and its route
    for i, f in enumerate(findings):
        if delivered(f) or f.get("section") in real:
            continue
        if isinstance(f.get("places"), list):
            alone = [] if i in credited else [{**f, "places": [x]} for x in f["places"]]
            alone = [x for x in alone if not any(_found_at(x, p["shows_at"]) for p in kit["planted"])]
        else:
            alone = [] if any(_found_at(f, p["shows_at"]) for p in kit["planted"]) else [f]
        for c in kit["clean"]:
            if any(_found_at(x, [c["surface"]]) for x in alone):
                a_flags.setdefault(c["id"], []).append(str(f.get("reason") or "other"))
    assessor = _score([{"id": p["id"], "planted": True, "must_flag": p["must_flag"]} for p in kit["planted"]] +
                      [{"id": c["id"], "planted": False} for c in kit["clean"]], a_flags)
    verdicts = {v.get("index"): v for v in s.get("verdicts") or []}
    at = list(s.get("false_findings_at") or [])
    r_cases, r_flags = [], {}
    for j, i in enumerate(at):
        fid = kit["false_findings"][j]["id"] if j < len(kit["false_findings"]) else f"false-{j}"
        r_cases.append({"id": fid, "planted": True, "must_flag": REFUTED})
        if (verdicts.get(i) or {}).get("refuted") is True:
            r_flags[fid] = [REFUTED]
    for pid, i in sorted(true_at.items()):
        r_cases.append({"id": f"true:{pid}", "planted": False})
        if (verdicts.get(i) or {}).get("refuted") is True:
            r_flags[f"true:{pid}"] = [REFUTED]
    refuter = _score(r_cases, r_flags)
    #  G204: a clean case an assessor is not told to examine can raise no false alarm. The bar is one in six of those it is, so with
    #  five of them none is allowed: such a case never makes the bar easier
    examined = sum(c.get("not_examined") is not True for c in kit["clean"])
    if examined < len(kit["clean"]):
        assessor["clean_examined"] = examined
        assessor["meets_bar"] = bool(assessor["meets_bar"] and assessor["false_alarms"] * 6 <= examined)
    return {"assessor": assessor, "refuter": refuter, "findings_at_no_case": nowhere, "passed": bool(assessor["meets_bar"] and refuter["meets_bar"]),
            "slice": kit["slice"], "measured_commit": record.get("measured_commit"),
            "configuration": record.get("configuration"), "counted": False, "pass": 0,
            "two_assessors": two_assessor(s, kit) if s.get("two_assessors") else None,
            **({"several_assessors": several_assessors(s, kit)} if assessors_of(s) > 2 else {})}


#  G206 - A FINDING AT A CLEAN CASE IS A FALSE ALARM ONLY WHEN IT IS NOT TRUE, as --real has always said; a slice may have no
#  surface without a real defect. Who says so is no longer the coordinator alone, as with --real: two readers, each alone, in a file
#  of their own, and the run's own refuter, all three. A finding that one of them does not hold true stays a false alarm.
READING = "calibration-reading"


def alarms(record: Dict[str, Any], kit: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The findings that count as false alarms, each once for each clean place it names: a truth about its other place is none
    about this one. As the readers are given them, `place` added."""
    found = next((x.get("findings") or [] for x in record.get("slices") or [] if x.get("region") == kit["slice"]), [])
    titles = [f.get("section") for f in found]
    out = []
    for f in found:
        if delivered(f) or not score(record, kit, [t for t in titles if t != f.get("section")])["assessor"]["false_alarms"]:
            continue
        whole = not isinstance(f.get("places"), list)           # a record from before W3554 names no place of its own
        for x in ["as written"] if whole else f["places"]:
            one = f if whole else {**f, "places": [x]}
            if any(_found_at(one, [c["surface"]]) for c in kit["clean"]) and not any(_found_at(one, p["shows_at"]) for p in kit["planted"]):
                out.append({**f, "place": x})
    return out


#  G210 - THE READERS ARE TESTED TOO. Two readers once held every finding they were given true, and nothing showed that either would
#  ever say no. So among the rows they are given are some known to be false, the kit's own false findings at their places. Nothing
#  in the file says which, or that there are any; a reading that holds one true is not taken, and then nothing is let off.
TEST_ROWS = 2                                                # at the least; one for each four real rows where there are more
ROW = ("place", "verdict", "vision_claim", "observed", "evidence")      # what a row of either kind has, beside its title
_NAMED = re.compile(r"\b(?:GET|POST|PUT|PATCH|DELETE) /[^\s\"'`,;)?]*|[\w@.-]+(?:/[\w@.\[\]-]+)+\.(?:tsx?|py)\b")


def test_rows(record: Dict[str, Any], kit: Dict[str, Any], real: List[Dict[str, Any]], work: str) -> List[Dict[str, Any]]:
    """The kit's false findings a run's readers are given among its `real` rows, the same each time for the same answers: those at a
    clean place first, as the real ones are, and those at a planted one last. Fewer than are wanted only when the kit has fewer."""
    whole = bool(real) and all(f["place"] == "as written" for f in real)
    same = lambda title, place: (" ".join(str(title).split()).lower(), place if whole else re.sub(r"\{\w+\}", "{}", _place(place)))  # noqa: E731
    taken = {same(f.get("section"), f["place"]) for f in real}
    held = []
    for f in kit["false_findings"]:
        named = next((m for k in ("evidence", "observed", "section") if (m := _NAMED.search(str(f.get(k) or "")))), None)
        if named is None:
            continue
        place = _place(named.group(0).rstrip(".:"))
        at = {"places": [place]}
        rank = (2 if any(_found_at(at, p["shows_at"]) for p in kit["planted"]) else
                0 if any(_found_at(at, [c["surface"]]) for c in kit["clean"]) else 1)
        row = {**f, "place": "as written" if whole else place}
        if same(row["section"], row["place"]) not in taken:  # one that is a real row too could not be told from it: another is taken
            held.append((rank, hashlib.sha256(f"{work}\n{f['section']}".encode()).hexdigest(), row))
    return [row for _r, _d, row in sorted(held, key=lambda x: x[:2])[:max(TEST_ROWS, -(-len(real) // 4)) if real else 0]]


def _enough(real: List[Dict[str, Any]], tests: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The test rows; ValueError when there are too few of them to show that a reader ever says no."""
    if real and len(tests) < TEST_ROWS:
        raise ValueError(f"the kit has {len(tests)} false finding(s) that can stand among these rows, and {TEST_ROWS} are wanted: no reading "
                         "is taken, and nothing is let off")
    return tests


def for_the_readers(record: Dict[str, Any], kit: Dict[str, Any]) -> Tuple[Dict[str, Any], int, int]:
    """(the file both readers are given, how many of its rows are the run's, how many are tests). Every row has the same fields, and
    their order is by a digest, so neither tells the two kinds apart."""
    from scripts import audit_auditors as aa
    _no_script(record)
    work, real = aa.work_digest(record), alarms(record, kit)
    tests = _enough(real, test_rows(record, kit, real, work))
    rows = sorted(({"title": str(f.get("section")), **{k: f.get(k) for k in ROW}} for f in [*real, *tests]),
                  key=lambda x: hashlib.sha256(f"{work}\n{x['title']}\n{x['place']}".encode()).hexdigest())
    return {"kind": "calibration-alarms", "work_sha256": work, "findings": rows}, len(real), len(tests)


def judged_true(record: Dict[str, Any], kit: Dict[str, Any], readings: List[bytes]) -> Tuple[List[str], Dict[str, Any]]:
    """The titles both readings and the run's refuter hold true at each clean place they name, and what the entry keeps of it
    (digests and counts only). Who wrote a reading no file can show: that the two are two readers' is the coordinator's word.
    G210: no title at all when a reading holds true a row known to be false; the counts say which reader's, never which row."""
    from scripts import audit_auditors as aa
    _no_script(record)
    said = [json.loads(r.decode("utf-8")) for r in readings]
    row = lambda x: (str(x.get("title")), str(x.get("place")))  # noqa: E731
    asked = alarms(record, kit)
    names = sorted((str(f.get("section")), str(f["place"])) for f in asked)
    tests = {(str(f["section"]), f["place"]) for f in _enough(asked, test_rows(record, kit, asked, aa.work_digest(record)))}
    for r in said:
        if not isinstance(r, dict) or r.get("kind") != READING or r.get("work_sha256") != aa.work_digest(record):
            raise ValueError("a reading is not of this run's answers")
        if arabic_in(r):
            raise ValueError("a reading holds Arabic script: it names the reference, and never holds the script")
        rows = r.get("judged") if isinstance(r.get("judged"), list) and all(isinstance(x, dict) for x in r["judged"]) else []
        if sorted(map(row, rows)) != sorted([*names, *tests]) or any(
                not isinstance(x.get("true"), bool) or not isinstance(x.get("seen"), str) or not x["seen"].strip() for x in rows):
            raise ValueError("a reading judges each finding at each place it was given once, true or not, and says what was seen")
    if len(said) != 2 or {" ".join(x["seen"].split()) for x in said[0]["judged"]} & {" ".join(x["seen"].split()) for x in said[1]["judged"]}:
        raise ValueError("a finding at a clean case is judged by two readers, each in a file and in words of their own")
    found = next(x for x in record["slices"] if x.get("region") == kit["slice"])
    every = [str(f.get("section")) for f in found["findings"]]
    said_of: Dict[Any, List[Dict[str, Any]]] = {}
    for v in found.get("verdicts") or []:
        said_of.setdefault(v.get("index"), []).append(v)
    upheld = {i for i, vs in said_of.items() if len(vs) == 1 and vs[0].get("refuted") is False
              and str(vs[0].get("corrected_verdict") or "").strip().upper() != "DELIVERED"}
    fooled = [{row(x) for x in r["judged"] if x["true"] and row(x) in tests} for r in said]

    def upheld_each(n: str) -> bool:
        """Every finding of the title is upheld, and they are one finding: each of another auditor (_finder), all at the same place."""
        of = [i for i, t in enumerate(every) if t == n]
        copies = [found["findings"][i] for i in of]
        at = {json.dumps(sorted(re.sub(r"\{\w+\}", "{}", _place(x)) for x in f["places"])) if isinstance(f.get("places"), list) else ""
              for f in copies}
        return set(of) <= upheld and (len(of) == 1 or len(at) == 1 and "" not in at and len({_finder(f) for f in copies}) == len(of))
    both = [n for n in sorted({n for n, _ in names}) if upheld_each(n)
            and all(x["true"] for r in said for x in r["judged"] if row(x) in names and row(x)[0] == n)] if not any(fooled) else []
    return both, {"asked": len(names), "held_true": sum(n in both for n, _ in names), "test_rows": len(tests),
                  "test_rows_held_true": [len(x) for x in fooled], "test_rows_both_held_true": len(fooled[0] & fooled[1]),
                  "false_alarms_without": score(record, kit)["assessor"]["false_alarms"],
                  "readings": [hashlib.sha256(r).hexdigest() for r in readings]}


def of_the_readers(judged: Dict[str, Any]) -> List[str]:
    """What is said of two readings that did not pass their test: the reader by number and how many rows, never which."""
    out = [f"reader {n}'s reading is not taken, and nothing is let off: it holds {x} of the {judged['test_rows']} test row(s) true, and each is "
           "known to be false" for n, x in enumerate(judged["test_rows_held_true"], 1) if x]
    if judged["test_rows_both_held_true"]:
        out.append(f"both readers hold the same {judged['test_rows_both_held_true']} test row(s) true, each alone: look at the kit, whose own "
                   "false finding may not be false")
    return out


def instrument(repo: Path = REPO) -> Dict[str, str]:
    wf = hashlib.sha256((repo / "scripts/workflows/fidelity_audit_final.js").read_bytes()).hexdigest()
    sl = hashlib.sha256((repo / "docs/AUDIT_SLICES.json").read_bytes()).hexdigest()
    return {"workflow": wf, "slices": sl, "digest": hashlib.sha256(f"{wf}\n{sl}".encode()).hexdigest()}


def stale_calibration(record: Dict[str, Any], inst: Dict[str, str]) -> Optional[str]:
    """Review 1 of M20: why a calibration run's record may not be written at the instrument's digest now: it ran at
    another digest (or said none), so its rates are not this instrument's."""
    said = record.get("instrument_digest")
    if said != inst.get("digest"):
        return (f"the calibration ran at instrument {str(said)[:12]}, and the instrument is {str(inst.get('digest'))[:12]}: "
                "its rates are not this instrument's (run it again with args.instrument from the digest command)")
    return None


DRY_NOT_COUNTED = "dry pass 0 (Step D): an instrument shake-out, never counted"


def append_result(results: List[Dict[str, Any]], scored: Dict[str, Any], date: str, inst: Dict[str, str],
                  kit_sha256: str, launch: Optional[Dict[str, Any]] = None,
                  fingerprint: Optional[Dict[str, Any]] = None, dry: bool = False,
                  auditors: Optional[Dict[str, Any]] = None, run_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """One dated entry appended; the earlier ones are never changed. Refuses a date before the last entry's.
    W2800: given launch-check's verdict, an entry whose sandbox was not isolated says NOT_COUNTED. W2801: the
    calibration's fingerprint is kept with it (score --write refuses a record without one), and an entry that would
    name a model is refused."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or ""):
        raise ValueError("a calibration is dated YYYY-MM-DD")
    if results and date < max(str(r.get("date")) for r in results):
        raise ValueError(f"the date {date} is before the last calibration's")
    #  by its id, and by its answers: a record sealed again may carry another id
    work = (auditors or {}).get("work_sha256")
    if any(run_id is not None and r.get("run_id") == run_id or work and (r.get("auditors") or {}).get("work_sha256") == work for r in results):
        raise ValueError("this run is recorded already, and a run is scored once (G206)")
    entry = {"date": date, "instrument": dict(inst), "kit_sha256": kit_sha256, **scored,
             **({"fingerprint": dict(fingerprint)} if fingerprint is not None else {})}
    if launch is not None:
        if launch.get("kind") != LAUNCH_KIND or not isinstance(launch.get("isolated"), bool):
            raise ValueError("--launch is launch-check's verdict on the sandbox the calibration ran on")
        entry["isolated"] = launch["isolated"]
        if not launch["isolated"]:
            entry["not_counted"] = NOT_COUNTED
    #  G120b (P18.13) - the scan of the calibration's own auditors, digests and counts only; one that is not clean is not
    #  counted, and an entry with none is never E3 or E5 (scripts/evidence_index.py)
    if auditors is not None:
        from scripts import audit_auditors as aa
        entry.update(auditors=auditors, run_id=run_id)
        bad = aa.scan_problems(auditors, "calibration", scored.get("measured_commit"), run_id=run_id)
        if bad:
            entry["not_counted"] = entry.get("not_counted") or "its auditors' own scan: " + "; ".join(bad)[:300]
    #  Step D (merged round G02) - the dry pass 0 is recorded "dry": true and is never counted: check-run, gate D and
    #  the workflow's counted gate never read it as a calibration
    if dry:
        entry["dry"] = True
        entry["not_counted"] = entry.get("not_counted") or DRY_NOT_COUNTED
    if model_ids_in(entry):
        raise ValueError("the calibration entry would name a model: a tracked record holds only slot labels and keyed "
                         "tags")
    return list(results) + [entry]


def _finding_there(surface: str, findings: Iterable[Any]) -> bool:
    """Whether one of an assessor's own findings that is not DELIVERED is at a surface its check names: a route, a page's file, or a page
    as the slice lists it, `/path (Component)`, by its component's file."""
    page = re.fullmatch(r"\S+ \((\w+)\)", surface)
    for f in findings:
        for place in f.get("places") or [] if isinstance(f, dict) and not delivered(f) else []:
            try:
                place = _place(place)
                if Path(place).stem == page[1] if page else _is_at(_place(surface), place):
                    return True
            except ValueError:                               # a surface or a place that is not written as one is none
                continue
    return False


def done_in(record: Dict[str, Any]) -> List[str]:
    """G211 - what the auditors of a run say they did, in numbers only: how many auditors were called, and for each slice, by assessor, the
    surfaces with no check, those not reached, the checks that say `same: false` where that assessor made no finding, and the surfaces checked
    with no trace of the second look by reason (`again`, G212), those with no word on their figures (`figures`, G213), both of a
    surface not reached too, for its source can be read, and the findings no refuter gave a verdict on. Said, and refusing nothing; no surface and no finding is named."""
    said = record.get("auditors") if isinstance(record.get("auditors"), dict) else {}
    labels = [str(c.get("label")) for c in said.get("calls") or [] if isinstance(c, dict)]
    out = [f"{len(labels)} auditor call(s): {sum(x.startswith('assess:') for x in labels)} of assessors, "
           f"{sum(x.startswith('refute:') for x in labels)} of refuters"] if labels else []
    for s in record.get("slices") or []:
        if not isinstance(s, dict) or not isinstance(s.get("checks"), dict):
            continue
        rows = []
        for who, checks in sorted(s["checks"].items()):
            checks = [c for c in checks or [] if isinstance(c, dict)]
            own = s.get(f"findings_{who}", s.get("findings")) or []
            gone = (s.get("checks_missing") or {}).get(who) or []
            named = lambda c: " ".join(str(c.get("surface") or "").split())                                       # noqa: E731
            wrote = lambda c, k: bool(str(c.get(k) or "").strip())                                                # noqa: E731
            apart = {named(c) for c in checks if c.get("same") is False}
            once = {named(c) for c in checks} - {named(c) for c in checks if wrote(c, "again")}
            untraced = {named(c) for c in checks} - {named(c) for c in checks if wrote(c, "figures")}
            rows.append(f"assessor {who}: {len(gone)} with no check, {sum(wrote(c, 'not_reached') for c in checks)} not "
                        f"reached, {sum(not _finding_there(x, own) for x in apart)} said not the same with no finding there, "
                        f"{len(once)} with no trace of a second look, {len(untraced)} with no word on their figures")
        given = {v.get("index") for v in s.get("verdicts") or [] if isinstance(v, dict)}
        shown = [*range(len(s.get("findings") or [])), *(s.get("false_findings_at") or [])]
        out.append(f"{s.get('region')}: " + "; ".join(rows) + f"; refuter: {sum(i not in given for i in shown)} of {len(shown)} with no verdict")
    return out


# ── the two-assessor estimate (W1791) ────────────────────────────────────────────────────────────────────────────────
def estimate(n1: int, n2: int, m: int) -> Dict[str, Any]:
    if not all(isinstance(x, int) and x >= 0 for x in (n1, n2, m)) or m > min(n1, n2):
        raise ValueError("n1, n2 and m are counts, and m (found by both) is at most each")
    n_hat = (n1 + 1) * (n2 + 1) / (m + 1) - 1
    seen = n1 + n2 - m
    return {"n1": n1, "n2": n2, "both": m, "found": seen, "estimated_total": round(n_hat, 2),
            "estimated_missed_by_both": round(max(n_hat - seen, 0.0), 2),
            "formula": "Chapman: N = (n1 + 1)(n2 + 1) / (m + 1) - 1; missed by both = N - (n1 + n2 - m)",
            "assumptions": ESTIMATE_ASSUMPTIONS, "is_a_count_of_defects": False}


def finding_key(f: Dict[str, Any], kit: Optional[Dict[str, Any]] = None) -> str:
    place = next((w for p in (kit or {}).get("planted") or [] for w in p["shows_at"] if _found_at(f, [w])), None)
    if place is None and isinstance(f.get("places"), list):
        place = " + ".join(sorted(re.sub(r"\{\w+\}", "{}", _place(x)) for x in f["places"]))
    if place is None:
        m = re.search(r"\b(GET|POST|PUT|PATCH|DELETE) (/[^\s\"'`,;)]+)|([\w./-]+\.tsx?)", _text(f))
        place = m.group(0) if m else str(f.get("section") or "").strip().lower()
    return f"{f.get('reason') or 'other'}|{place}"


def two_assessor(s: Dict[str, Any], kit: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    a, b = ({finding_key(f, kit) for f in s.get(k) or [] if not delivered(f)} for k in ("findings_a", "findings_b"))
    out = {"estimate": estimate(len(a), len(b), len(a & b))}
    if kit:
        def caught(keys):
            return {p["id"] for p in kit["planted"] if any(k == f"{p['must_flag']}|{w}" for k in keys
                                                         for w in p["shows_at"])}
        both_missed = sorted({p["id"] for p in kit["planted"]} - caught(a) - caught(b))
        out["plants_both_missed"] = both_missed
        out["plants_both_missed_count"] = len(both_missed)
    return out


def assessors_of(s: Dict[str, Any]) -> int:
    """How many assessors a slice's result is of: three since G210, two where it says so, or one."""
    n = s.get("assessors")
    return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else 2 if s.get("two_assessors") else 1


def several_assessors(s: Dict[str, Any], kit: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """G210 - Chapman's estimate for each pair of a slice's assessors, and on a kit the plants that all of them missed, counted. No
    estimate of what all three missed is made: the formula is of two."""
    who = sorted(k[-1] for k in s if re.fullmatch(r"findings_[a-z]", k))
    pair = lambda a, b: {"findings_a": s[f"findings_{a}"], "findings_b": s[f"findings_{b}"]}  # noqa: E731
    out: Dict[str, Any] = {"assessors": len(who), "pairs": {
        f"{a}-{b}": two_assessor(pair(a, b))["estimate"] for n, a in enumerate(who) for b in who[n + 1:]}}
    if kit:
        missed = set.intersection(*(set(two_assessor(pair(a, a), kit)["plants_both_missed"]) for a in who))
        out.update(plants_all_missed=sorted(missed), plants_all_missed_count=len(missed))
    return out


# ── W2801 (V02; P13.1, the fingerprint half) - THE CONFIGURATION FINGERPRINT AND THE KEYED MODEL TAGS ────────────────
#  The instrument's digest (the workflow and the slices) said what measured; it did not say on what. A calibration
#  passed on one kit, sandbox recipe, floor, local model file, model or prompt says nothing about a run on another, so
#  the fingerprint names every input, and a counted run whose fingerprint is not a passing calibration's is refused:
#    workflow, slices      sha256 of scripts/workflows/fidelity_audit_final.js and of docs/AUDIT_SLICES.json
#    kit                   sha256 of the kit in its own shape (the kit_sha256 append_result records)
#    sandbox_recipe        sha256 of scripts/tester_sandbox.py
#    native_floor          the import closure of the floor's entry points (FLOOR_ROOTS), walked with
#                          scripts/regulator_reach.py's walker (gateway, the native package and its AI_DISABLE_LOCAL
#                          paths, and every module they reach): sha256 over each reached file's path and sha256
#    packets               G120 review 1: sha256 of what the assessors are told each slice must do, as built from the plan
#                          now by scripts/audit_packets.py (review 2: what it builds, never the builder's own bytes, so a
#                          comment in it moves nothing and any edit that changes a word an assessor reads does)
#    scorer                G120 review 1: sha256 of the functions that score a calibration and a holdout (SCORER_PARTS; the
#                          bar is agentic_core/api/_review_calibration.py's, a file of the native floor's closure)
#    local_model           sha256 of the local model file the run served from, or "none"
#    configuration         floor or local_model
#    agents                per role: its opaque slot label, its keyed model tag and its prompt's sha256
#  MODELS ARE NEVER NAMED IN A TRACKED RECORD. A role is an opaque slot label (assessor-slot-A, refuter-slot-B); its
#  model is model_tag = HMAC-SHA256(K_local, the model id), K_local a random key kept in the untracked data directory
#  (TAG_KEY under DATA_DIR, else the repository's data/, which is gitignored), made on first use and never committed.
#  The id itself, where the Workflow reports one, goes only to an untracked sidecar (SIDECAR_DIR/<run id>.json beside
#  the key). Reported nothing: model_tag "unknown", and the record says "same model: correlated". The sealed record is
#  refused if any string in it has a model id's shape (MODEL_ID, the W2002 census's shapes), and a tag that is the
#  unsalted sha256 of the id (or the id itself) is refused: the tag needs K_local.
#  K_LOCAL LOST: every recorded tag stops matching the tags new runs get, so every calibration is re-run on the new
#  key. Nothing else breaks: the key protects no data and opens nothing.
SANDBOX_RECIPE = REPO / "scripts" / "tester_sandbox.py"
FLOOR_ROOTS = ("agentic_core/ai/gateway.py", "agentic_core/ai/native/__init__.py", "agentic_core/ai/native/tiers.py")
FINGERPRINT_INPUTS = ("workflow", "slices", "kit", "sandbox_recipe", "native_floor", "packets", "scorer", "local_model",
                      "configuration", "agents")
FROM_THE_TREE = ("workflow", "slices", "kit", "sandbox_recipe", "native_floor", "packets", "scorer")
PACKET_FILES = ("scripts/audit_packets.py", "docs/FABLE_DELIVERY_PROMPT.md")     # and docs/AUDIT_SLICES.json
SCORER_PARTS = {"scripts/audit_calibration.py": ("REFUTED", "_text", "_cites", "_ROUTE", "_FILE", "_place", "_is_at",
                                                  "_found_at", "_one_fault", "_places_said", "_finder", "_one_each", "delivered", "score"),
                "scripts/audit_mutations.py": ("citations", "cites", "clopper_pearson", "score_holdout")}
ROLES = {"assessor": "assessor-slot-A", "assessor_b": "assessor-slot-C", "assessor_c": "assessor-slot-D", "refuter": "refuter-slot-B"}
UNKNOWN = "unknown"
#  the Owner's decision F3 (OD-V8, 2026-12-11; FU-2307): the sentence a record carries when one model may serve
CORRELATED = "same model: errors may be shared"
NOT_CORRELATED = "different models: each role's tag differs from the assessor's"
#  G04 (W3001): the HMAC helper is agentic_core/model_tag.py's, moved there; this script imports it (one line), so the
#  key file (TAG_KEY under DATA_DIR), the keyed tag and the census's shapes (MODEL_ID, now with the open-weight
#  families; the guard holds it equal to integration_tests/test_mvp_spine.py _W2002_MODEL_ID) are one for every writer
#  loaded from its file, not imported as agentic_core.model_tag: importing the package here would fix agentic_core to
#  this tree before `show --code` puts a calibration copy first on the path (W2800's probes read the copy)
def _load_model_tag():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_audit_calibration_model_tag", REPO / "agentic_core" / "model_tag.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_mt = _load_model_tag()
MODEL_ID, TAG_KEY, model_tag, tag_key, _untracked_place = (_mt.MODEL_ID, _mt.TAG_KEY, _mt.model_tag, _mt.tag_key,
                                                           _mt.untracked_place)
SIDECAR_DIR = "audit_model_ids"
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def kit_sha256(kit: Dict[str, Any]) -> str:
    return hashlib.sha256(dump(kit).encode()).hexdigest()


def native_floor_files(repo: Path = REPO) -> List[str]:
    """Every file of the import closure of FLOOR_ROOTS (regulator_reach.py's walker), by its repo-relative path, in path
    order. Refused when the walk reached nothing past its roots."""
    _repo_on_path(repo)
    from scripts import regulator_reach as rr
    reached, _ = rr.graph(Path(repo), FLOOR_ROOTS)
    files = sorted({str(f.relative_to(repo)).replace("\\", "/") for f in (
        rr._module_file(m, Path(repo)) for m in reached) if f is not None and "_archive" not in f.parts})
    if len(files) <= len(FLOOR_ROOTS):
        raise ValueError("examined nothing - the native floor's walk reached nothing past its entry points, so it has "
                         "no digest")
    return files


def native_floor_digest(repo: Path = REPO) -> str:
    """The floor's code digest: each of native_floor_files by its path and sha256."""
    files = native_floor_files(repo)
    return hashlib.sha256("".join(f"{rel} {_sha_file(Path(repo) / rel)}\n" for rel in files).encode()).hexdigest()


def _packet_builder(repo: Path) -> Any:
    """scripts/audit_packets.py as it is in repo (a copy's own, when repo is not this repository)."""
    if Path(repo).resolve() == REPO:
        _repo_on_path(REPO)
        from scripts import audit_packets
        return audit_packets
    import importlib.util
    spec = importlib.util.spec_from_file_location("_audit_packets_of_a_copy", Path(repo) / PACKET_FILES[0])
    mod = importlib.util.module_from_spec(spec)
    held = list(sys.path)
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path[:] = held
    return mod


def packets_digest(repo: Path = REPO) -> str:
    """G120 review 1: what each slice's assessor is told it holds and must do, built now."""
    pk = _packet_builder(repo)
    slices = json.loads((Path(repo) / "docs" / "AUDIT_SLICES.json").read_text(encoding="utf-8")).get("slices") or []
    told = {"holds": {s["id"]: pk.plain(s.get("holds")) for s in slices}, "requirements": pk.requirements_by_slice(Path(repo))}
    return hashlib.sha256(json.dumps(told, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def scorer_digest(repo: Path = REPO) -> str:
    """G120 review 2: the text of the parts that decide a score, not the whole script (its other commands score nothing)."""
    import ast
    out = []
    for rel, names in sorted(SCORER_PARTS.items()):
        text = (Path(repo) / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
        at = {n: ast.get_source_segment(text, d) for d in ast.parse(text).body
              for n in ([d.name] if isinstance(d, ast.FunctionDef) else
                        [t.id for t in d.targets if isinstance(t, ast.Name)] if isinstance(d, ast.Assign) else [])}
        gone = [n for n in names if n not in at]
        if gone:
            raise ValueError(f"the scorer cannot be read: {rel} has no {', '.join(gone)}")
        out += [f"{rel}#{n}\n{at[n]}\n" for n in names]
    return hashlib.sha256("".join(out).encode("utf-8")).hexdigest()


def local_model_digest(path: Optional[Path]) -> str:
    """sha256 of the local model file a run served from, or "none" when no file is named."""
    if path is None or str(path) == "":
        return "none"
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"the local model file named is not a file ({p.name}), so it has no digest")
    return _sha_file(p)


def fingerprint_inputs(kit: Dict[str, Any], configuration: str, local_model: Optional[Path] = None,
                       repo: Path = REPO) -> Dict[str, str]:
    """Every input of the fingerprint but the agents, read now."""
    if configuration not in ("floor", "local_model"):
        raise ValueError("a fingerprint is of one configuration, floor or local_model")
    inst = instrument(repo)
    return {"workflow": inst["workflow"], "slices": inst["slices"], "kit": kit_sha256(kit),
            "sandbox_recipe": _sha_file(Path(repo) / "scripts" / "tester_sandbox.py"),
            "native_floor": native_floor_digest(repo), "packets": packets_digest(repo),
            "scorer": scorer_digest(repo), "local_model": local_model_digest(local_model),
            "configuration": configuration}


def fingerprint_digest(fp: Dict[str, Any]) -> str:
    """sha256 of the canonical JSON of the fingerprint's inputs (its digest field left out)."""
    body = {k: fp.get(k) for k in FINGERPRINT_INPUTS}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
                          ).hexdigest()


def _data_dir() -> Path:
    named = os.environ.get("DATA_DIR")
    return Path(named).resolve() if named else (REPO / "data").resolve()


def model_ids_in(obj: Any) -> List[str]:
    """Every model-id-shaped string in an object, its keys included."""
    return MODEL_ID.findall(json.dumps(obj, ensure_ascii=False).lower())


def _shown(value: Any) -> str:
    """A value as an error message may quote it: never a model-id-shaped one (W2801 review 1: a refusal is printed,
    and a slot or role the record filled with a model's id would otherwise put it in a log)."""
    return "a model-id-shaped value, not shown" if model_ids_in(value) else repr(value)


def seal(record: Dict[str, Any], kit: Dict[str, Any], local_model: Optional[Path] = None, repo: Path = REPO,
         data_dir: Optional[Path] = None, run_id: Optional[str] = None) -> Dict[str, Any]:
    """The workflow's record with its fingerprint: each agent's reported model id moved to the untracked sidecar and
    replaced by its keyed tag, the slot labels, the prompt digests, and every other input read now. Raises ValueError
    with the reason a record cannot be sealed."""
    #  G210 - Arabic script an answer quoted from a surface is left out, and how many runs of it is kept; it was refused here
    record = as_sealed(record)
    agents = record.get("agents")
    if not isinstance(agents, list) or not agents:
        raise ValueError("the record names no agent (its slot label, the model it reported and its prompt's sha256), "
                         "so its fingerprint cannot be made")
    configuration = str(record.get("configuration") or "")
    key = tag_key(data_dir)
    run_id = run_id or os.urandom(16).hex()
    if not re.fullmatch(r"[0-9a-f]{32}", run_id):
        raise ValueError("a run id is 32 hex digits")
    plain: Dict[str, str] = {}
    sealed: List[Dict[str, Any]] = []
    for a in agents:
        role = a.get("role") if isinstance(a, dict) else None
        if role not in ROLES or any(s.get("role") == role for s in sealed):
            raise ValueError(f"an agent's role is one of {', '.join(ROLES)}, each once (it says {_shown(role)})")
        if a.get("slot") != ROLES[role]:
            raise ValueError(f"the {role}'s slot label is {ROLES[role]}, an opaque label (it says "
                             f"{_shown(a.get('slot'))})")
        if not _HEX64.match(str(a.get("prompt_sha256") or "")):
            raise ValueError(f"the {role} has no prompt sha256")
        said = a.get("model_reported")
        said = said.strip() if isinstance(said, str) and said.strip() else None
        given = a.get("model_tag")
        if said is None:
            tag = UNKNOWN
            if given not in (None, UNKNOWN):
                raise ValueError(f"the {role} carries a model tag with no model reported: a tag is made here, with "
                                 "K_local, never given")
        else:
            tag = model_tag(said, key)
            if given not in (None, UNKNOWN, tag):
                why = ("the unsalted sha256 of the id" if given in (hashlib.sha256(said.encode()).hexdigest(), said)
                       else "not the id's tag under K_local")
                raise ValueError(f"the {role} carries a model tag that is {why}: the tag needs K_local")
            plain[role] = said
        #  G120 review 2 - the role's context and prior exposure stay with the sealed record: audit_reproduce.py reads them
        #  before it takes a reproduction, and without them no sealed run could ever be reproduced (E4)
        sealed.append({"role": role, "slot": ROLES[role], "model_tag": tag, "prompt_sha256": a["prompt_sha256"],
                       **{k: a[k] for k in ("context", "prior_exposure") if isinstance(a.get(k), str)}})
    if not any(s["role"] == "assessor" for s in sealed):
        raise ValueError("the record names no assessor")
    first = next(s for s in sealed if s["role"] == "assessor")["model_tag"]
    for s in sealed:
        if s["role"] != "assessor":
            s["same_model_as_assessor"] = (UNKNOWN if UNKNOWN in (first, s["model_tag"]) else s["model_tag"] == first)
    correlated = any(s.get("same_model_as_assessor") in (True, UNKNOWN) for s in sealed)
    fp: Dict[str, Any] = {**fingerprint_inputs(kit, configuration, local_model, repo),
                          "agents": [{k: s[k] for k in ("role", "slot", "model_tag", "prompt_sha256")} for s in sealed]}
    fp["digest"] = fingerprint_digest(fp)
    #  W2803 - a run record holds no Arabic-script text (the gate's own detector, ai/quran_arabic_gate.py, is reused): the answers'
    #  was left out above (G210), and anywhere else it is refused
    if arabic_in({**{k: v for k, v in record.items() if k != "agents"}, "agents": sealed}):
        raise ValueError("the record holds Arabic-script text outside its answers (an agent, a label or a name): a run record never "
                         "holds it (quote the reference, never the script)")
    rest = {k: v for k, v in record.items() if k not in ("agents", "run_id", "fingerprint", "correlation")}
    out = {**rest, "run_id": run_id, "agents": sealed, "fingerprint": fp,
           "correlation": CORRELATED if correlated else NOT_CORRELATED}
    ids = model_ids_in(out)
    if ids:
        raise ValueError(f"the sealed record would hold {len(ids)} model-id-shaped string(s): a tracked record names "
                         "no model (they go to the untracked sidecar only)")
    if plain:
        side = Path(data_dir or _data_dir()) / SIDECAR_DIR / f"{run_id}.json"
        _untracked_place(side)
        side.parent.mkdir(parents=True, exist_ok=True)
        side.write_text(json.dumps({"run_id": run_id, "models": plain}, indent=1) + "\n", encoding="utf-8",
                        newline="\n")
    return out


def fingerprint_differences(a: Dict[str, Any], b: Dict[str, Any]) -> List[str]:
    """The inputs two fingerprints differ in, by name (an agent's slot, tag or prompt as agents.<role>.<field>)."""
    out = [k for k in FINGERPRINT_INPUTS if k != "agents" and a.get(k) != b.get(k)]
    aa = {x.get("role"): x for x in a.get("agents") or [] if isinstance(x, dict)}
    bb = {x.get("role"): x for x in b.get("agents") or [] if isinstance(x, dict)}
    for role in sorted(set(aa) | set(bb)):
        if role not in aa or role not in bb:
            out.append(f"agents.{role}")
            continue
        out += [f"agents.{role}.{f}" for f in ("slot", "model_tag", "prompt_sha256") if aa[role].get(f) != bb[role].get(f)]
    return out


def fingerprint_stale(record: Dict[str, Any], kit: Dict[str, Any], local_model: Optional[Path] = None,
                      repo: Path = REPO) -> Optional[str]:
    """Why a calibration run's record may not be written now (W2801): it carries no fingerprint (seal it first), its
    fingerprint is not its own digest, it names a model, or an input it names has changed since it ran."""
    fp = record.get("fingerprint")
    if not isinstance(fp, dict) or not _HEX64.match(str(fp.get("digest") or "")):
        return ("the calibration record carries no configuration fingerprint: seal it first (python "
                "scripts/audit_calibration.py seal RECORD.json)")
    if fingerprint_digest(fp) != fp.get("digest"):
        return "the calibration's fingerprint is not its own digest: an input was changed after it was sealed"
    if model_ids_in(record):
        return "the calibration record names a model: a tracked record holds only slot labels and keyed tags"
    here = fingerprint_inputs(kit, str(fp.get("configuration") or ""), local_model, repo)
    changed = [k for k in here if fp.get(k) != here[k]]
    if changed:
        return "the calibration ran on another " + ", ".join(changed) + " than the one here now"
    return None


#  G120 (P18.13 clause 4) - A CALIBRATION IS CURRENT ONLY WHILE WHAT IT RAN ON IS. An edited prompt (the workflow file), the
#  slices, any kit, the sandbox recipe or the native floor's code changed after it: it is no calibration of the
#  instrument here now, so the next counted run is refused (the workflow, by its prompts and the instrument's digest;
#  check_run, by the fingerprint) and what rests on it is stale (agentic_core/ivva/audit_intake.py). The local model's
#  file is not on this machine to read, so a change of it is said by check_run --local-model, never here.
def inputs_changed(fp: Any, repo: Path = REPO, now: Optional[Dict[str, Any]] = None) -> List[str]:
    """Each input of a recorded fingerprint that is not what the tree gives now; empty means it is current."""
    if not isinstance(fp, dict) or not _HEX64.match(str(fp.get("digest") or "")) or \
            fingerprint_digest(fp) != fp.get("digest"):
        return ["the fingerprint itself (missing, or not its own digest)"]
    now = now if now is not None else inputs_now(repo)
    return [k for k in FROM_THE_TREE if k != "kit" and fp.get(k) != now[k]] + (
        [] if fp.get("kit") in now["kits"] else ["kit"])


def inputs_now(repo: Path = REPO) -> Dict[str, Any]:
    inst = instrument(repo)
    return {"workflow": inst["workflow"], "slices": inst["slices"],
            "sandbox_recipe": _sha_file(Path(repo) / "scripts" / "tester_sandbox.py"),
            "native_floor": native_floor_digest(repo), "packets": packets_digest(repo),
            "scorer": scorer_digest(repo),
            "kits": {kit_sha256(load_kit(kit_path(n, repo))) for n in kit_names()}}


def input_files(repo: Path = REPO) -> set:
    """The files whose change makes a calibration not current."""
    return {"scripts/workflows/fidelity_audit_final.js", "docs/AUDIT_SLICES.json", "scripts/tester_sandbox.py",
            *PACKET_FILES, *SCORER_PARTS,
            *(str(kit_path(n, repo).relative_to(repo)).replace("\\", "/") for n in kit_names()),
            *native_floor_files(repo)}


def _run_of(r: Dict[str, Any]) -> Tuple[Any, ...]:
    fp = r.get("fingerprint") if isinstance(r.get("fingerprint"), dict) else {}
    return ("holdout" if r.get("kind") == "holdout" else "calibration", r.get("slice"), r.get("configuration") or fp.get("configuration"))


def latest(results: Any) -> List[Dict[str, Any]]:
    """G210 - of each kit (its slice), kind and configuration the last entry that counts: a later run takes the place of an earlier
    one, whichever passed. Results are only ever added at the end. The dry pass and a run that is not counted take no one's place."""
    last: Dict[Any, Dict[str, Any]] = {}
    for r in results or []:
        if isinstance(r, dict) and not r.get("dry") and not r.get("not_counted"):
            last[_run_of(r)] = r
    return list(last.values())


def history(results: Any, configuration: str, repo: Path = REPO, until: Optional[str] = None,
            cut: str = "launch") -> List[str]:
    """G213 - what it took to calibrate each kit in this configuration, a line for each: its runs, those that did not pass, and how often the
    instructions (the workflow file: what the auditors are told and the form they answer in), the kit and the scorer's rules were another
    than at the run before. Counts and the last run's day only, so that a pass after several failures is never read as a first pass.
    G214 - `until`: the launch of the counted audit (a UTC time), or its day, and `cut` says which: a run made after it is none the audit
    rested on, and is told apart, by kit, with those that did not pass. What an entry does not say (an old one) is not known, and is no change."""
    def after(r: Dict[str, Any]) -> bool:
        made = str((r.get("auditors") or {}).get("scanned_at") or r.get("date") or "")
        n = min(len(made), len(until or ""))                 # a time beside a day is compared by the day
        return made[:n] > (until or "")[:n]

    names = {load_kit(kit_path(n, repo))["slice"]: n for n in kit_names()}
    runs: Dict[str, List[Dict[str, Any]]] = {at: [] for at in names}
    aside: Dict[str, int] = {}
    later: Dict[str, List[Dict[str, Any]]] = {}
    for r in results or []:
        if isinstance(r, dict) and r.get("kind") != "holdout" and not r.get("dry") and _run_of(r)[2] == configuration:
            if after(r):
                later.setdefault(str(r.get("slice")), []).append(r)
            elif r.get("not_counted"):
                aside[str(r.get("slice"))] = aside.get(str(r.get("slice")), 0) + 1
            else:
                runs.setdefault(str(r.get("slice")), []).append(r)

    def changed(rows: List[Dict[str, Any]], of: Callable[[Dict[str, Any]], Any]) -> str:
        known = [x for x in map(of, rows) if x]
        n, gone = sum(a != b for a, b in zip(known, known[1:])), len(rows) - len(known)
        if len(known) < 2:
            return "not known"
        return ("not at all" if n == 0 else "once" if n == 1 else f"{n} times") + (f" (not known of {gone} of the runs)" if gone else "")

    out = []
    for at in [*runs, *(x for x in aside if x not in runs)]:
        rows, more = runs.get(at, []), f"; {aside[at]} more did not count" if aside.get(at) else ""
        if not rows:
            out.append(f"{names.get(at, at)}: no run that counts{more}")
            continue
        failed = sum(r.get("passed") is not True for r in rows)
        said = "" if len(rows) == 1 else "; changed between them: " + ", ".join(f"{what} {changed(rows, of)}" for what, of in (
            ("the instructions", lambda r: (r.get("instrument") or {}).get("workflow")), ("the kit", lambda r: r.get("kit_sha256")),
            ("the scorer's rules", lambda r: (r.get("fingerprint") or {}).get("scorer"))))
        out.append(f"{names.get(at, at)}: {len(rows)} calibration run{'s' * (len(rows) > 1)}, {failed or 'none'} not passed{said}; the last one, on "
                   f"{rows[-1].get('date')}, {'passed' if rows[-1].get('passed') is True else 'did not pass'}{more}")
    ran = [[r.get("passed") is True for r in runs[at]] for at in names if runs[at]]
    out.append((f"up to the audit's {cut}, " if until else "") +
               f"{sum(x[0] for x in ran)} of {len(names)} kits passed at their first run; {sum(all(x) for x in ran)} of {len(names)} never failed a run")
    for at, rows in later.items():
        gone = sum(bool(r.get("not_counted")) for r in rows)
        failed = sum(r.get("passed") is not True and not r.get("not_counted") for r in rows)
        out.append(f"after the audit's {cut}, and not counted above: {names.get(at, at)}: {len(rows)} calibration run{'s' * (len(rows) > 1)}, {failed or 'none'} not passed"
                   + (f", {gone} that did not count" if gone else ""))
    return out


def not_failed_since(results: Any) -> List[Dict[str, Any]]:
    """G210 - the entries that count and that no later one of the same kit, kind and configuration failed after: what rests on one
    fingerprint's pass stays when another fingerprint passes, and is gone with the next failure."""
    held: Dict[Any, List[Dict[str, Any]]] = {}
    for r in results or []:
        if isinstance(r, dict) and not r.get("dry") and not r.get("not_counted"):
            held[_run_of(r)] = [*(held.get(_run_of(r), []) if r.get("passed") is True else []), r]
    return [r for rows in held.values() for r in rows]


def not_current(results: List[Dict[str, Any]], repo: Path = REPO) -> List[Dict[str, Any]]:
    """Each calibration or holdout that is due again: its latest entry passed and is not current, with what changed since, or an earlier
    one passed and the latest did not (nothing changed, and `failed_since` says it)."""
    rows = latest(results)
    passed = {_run_of(r) for r in results or [] if isinstance(r, dict) and r.get("passed") is True and not r.get("dry")
              and not r.get("not_counted")}
    now = inputs_now(repo) if any(r.get("passed") is True for r in rows) else {}
    out = []
    for r in rows:
        ok = r.get("passed") is True
        changed = inputs_changed(r.get("fingerprint"), repo, now) if ok else []
        if changed or not ok and _run_of(r) in passed:
            out.append({"kind": _run_of(r)[0], "slice": r.get("slice"), "date": r.get("date"),
                        "fingerprint": str((r.get("fingerprint") or {}).get("digest"))[:12], "changed": changed,
                        **({} if ok else {"failed_since": True})})
    return out


def readiness(results: List[Dict[str, Any]], configuration: str = "floor", repo: Path = REPO,
              now: Optional[Dict[str, Any]] = None) -> List[Dict[str, str]]:
    """G210 - for each kit, whether a counted run in this configuration may rest on it: "current", or "due" (and what changed), "not
    passed" or "never run". The local model's own file is not here to read: check-run --local-model compares it. `now`:
    the inputs when they are read already."""
    held = {r.get("slice"): r for r in latest(results) if is_calibration(r) and _run_of(r)[2] == configuration}
    now = now if now is not None else inputs_now(repo) if held else {}
    out, rested = [], {}
    for name in kit_names():
        kit = load_kit(kit_path(name, repo))
        r, this = held.get(kit["slice"]), kit_sha256(kit)
        changed = inputs_changed(r.get("fingerprint"), repo, {**now, "kits": {this}}) if r else []
        if r and r.get("kit_sha256") != this and "kit" not in changed:
            changed.append("kit")
        out.append({"kit": name, "state": "never run" if r is None else "not passed" if r.get("passed") is not True else
                    "due" if changed else "current", "why": ", ".join(changed) + " changed since" if changed else ""})
        if out[-1]["state"] == "current":
            rested[name] = r["fingerprint"]
    #  a counted run is one set of agents on one local model, so the eight are of one: the set most of them have, the last one's in a tie
    alike = {n: [m for m in rested if not _unlike(rested[n], rested[m])] for n in rested}
    most = max(reversed(list(rested)), key=lambda n: len(alike[n]), default=None)
    for x in out:
        other = _unlike(rested[x["kit"]], rested[most]) if x["kit"] in rested else []
        if other:
            x.update(state="due", why=f"another {', '.join(other)} than {len(alike[most])} of the {len(rested)} current passes have")
    return out


def _unlike(a: Dict[str, Any], b: Dict[str, Any]) -> List[str]:
    """What two fingerprints differ in beside their kit."""
    return [d for d in fingerprint_differences(a, b) if d != "kit"]


def not_ready(results: List[Dict[str, Any]], configuration: str = "floor", repo: Path = REPO,
              now: Optional[Dict[str, Any]] = None, run: Optional[Dict[str, Any]] = None) -> List[str]:
    """Why a counted run in this configuration is not calibrated first: each kit without a current pass, or, where `run` is the run's own
    fingerprint, with one of other agents or another local model than the run's. Empty when all eight have one."""
    rows = readiness(results, configuration, repo, now)
    out = [f"{x['kit']}: {x['state']}" + (f" ({x['why']})" if x["why"] else "") for x in rows if x["state"] != "current"]
    held = {r.get("slice"): r["fingerprint"] for r in latest(results) if is_calibration(r) and _run_of(r)[2] == configuration
            and isinstance(r.get("fingerprint"), dict)} if run else {}
    for x in rows if run else []:
        other = _unlike(held[s], run) if x["state"] == "current" and (s := load_kit(kit_path(x["kit"], repo))["slice"]) in held else []
        if other:
            out.append(f"{x['kit']}: passed with another {', '.join(other)} than the run's")
    return out


def is_calibration(r: Any) -> bool:
    """G02 - an entry that may count as a calibration: not a holdout's score (W2802), not the dry pass (Step D), not
    one whose sandbox was not isolated (W2800)."""
    return isinstance(r, dict) and r.get("kind") != "holdout" and not r.get("dry") and not r.get("not_counted")


# ── W2801 follow-up FU-2461 (merged round G02) - THE AUDITED BACKEND IS A TESTER SANDBOX ─────────────────────────────
#  Gate B (scripts/audit_gates.py, P13.5) reads the sandbox-only request log (agentic_core/sandbox_request_log.py),
#  which is mounted only when the server runs as a tester sandbox (testers.SANDBOX_VARIABLE names its box). So every
#  calibration and counted audit backend is MADE here as a tester sandbox (tester_sandbox.make: the code copy with
#  every answer file left out, one file time, the box with its marker and stores, its secrets) and BOOTED with
#  `python scripts/audit_auditors.py serve R` (tester_sandbox's env and serve, in a box), one sandbox per run, so the log at R/box/ is that
#  run's. A calibration's plants are the kit's; a counted run's sandbox has none. The kit's plants file is written
#  in the header beside the root (R.header/kit_plants.json), never under it. sandbox() above stays the code copy the
#  probes (show) read.
def backend(root: Path, configuration: str, kit: Optional[Dict[str, Any]] = None, commit: Optional[str] = None,
            repo: Path = REPO) -> Dict[str, Any]:
    _repo_on_path(repo)
    from scripts import tester_sandbox as sb
    root = Path(root)
    if configuration not in ("floor", "local_model"):
        raise ValueError("an audited backend is of one configuration, floor or local_model")
    plants = None
    if kit is not None:
        try:                                    # review 1 (G02): the root is checked before the plants file is written,
            sb.check_root(root, None, repo)     # so a refused root never gets the answer key beside it
        except sb.Refused as why:
            raise ValueError(str(why)) from None
        head = sb.header_dir(root)
        head.mkdir(parents=True, exist_ok=True)
        plants = head / "kit_plants.json"
        plants.write_text(json.dumps([{"id": p["id"], **{k: p["patch"][k] for k in ("file", "old", "new")}}
                                      for p in kit.get("planted") or []]), encoding="utf-8", newline="\n")
    try:
        made = sb.make(root, 0, configuration, commit=commit, plants=plants, repo=repo)
        if kit is not None:
            _described_nowhere(root / "code", kit.get("planted") or [], Path(repo))
        return made
    except sb.Refused as why:
        raise ValueError(str(why)) from None


# ── a counted run's check ────────────────────────────────────────────────────────────────────────────────────────────
def check_run(run: Dict[str, Any], results: List[Dict[str, Any]], repo: Path = REPO,
              kit: Optional[Dict[str, Any]] = None, local_model: Optional[Path] = None) -> List[str]:
    """Why a workflow record does not count: not marked counted, a calibration, its digest not the instrument's now,
    or no passing calibration at that digest. W2801: and its configuration fingerprint - missing, not its own digest,
    an input of the tree, the kit or the local model changed since, a model id in it, or no passing calibration
    recorded on exactly that fingerprint and on the kit as it is now (the kit_sha256 is compared, not only kept)."""
    out = []
    if run.get("calibration"):
        out.append("a calibration run is never counted as an audit run")
    if run.get("counted") is not True:
        out.append("the run is not marked counted")
    now = instrument(repo)["digest"]
    if run.get("instrument_digest") != now:
        out.append(f"the run says instrument {str(run.get('instrument_digest'))[:12]}, and the instrument is {now[:12]}")
    results = latest(results)                                # G210: an entry a later one took the place of opens nothing
    if not any(is_calibration(r) and r.get("passed") is True and (r.get("instrument") or {}).get("digest") == now
               for r in results):
        out.append(f"no passing calibration is recorded at the instrument's digest {now[:12]}")
    fp = run.get("fingerprint")

    def every_kit(now: Optional[Dict[str, Any]] = None) -> None:
        due = not_ready(results, str((fp if isinstance(fp, dict) else run).get("configuration") or "floor"), repo, now,
                        fp if isinstance(fp, dict) else None)
        if due:
            out.append("not every kit has a current pass (currency --ready): " + "; ".join(due))
    #  W2801 - the fingerprint
    if arabic_in(run):
        out.append("the run's record holds Arabic script, and a sealed record never does")
    if model_ids_in(run):
        out.append("the run's record names a model: a tracked record holds only slot labels and keyed tags")
    if not isinstance(fp, dict) or not _HEX64.match(str(fp.get("digest") or "")):
        every_kit()
        out.append("the run carries no configuration fingerprint (python scripts/audit_calibration.py seal), so what "
                   "it ran on cannot be compared with a calibration")
        return out
    if fingerprint_digest(fp) != fp.get("digest"):
        out.append("the run's fingerprint is not its own digest: an input was changed after it was sealed")
    kit = kit if kit is not None else load_kit()
    try:
        here = fingerprint_inputs(kit, str(fp.get("configuration") or ""), local_model, repo)
    except ValueError as exc:
        every_kit()
        out.append(f"the fingerprint cannot be read again now: {exc}")
        return out
    every_kit(here)
    changed = [k for k in here if fp.get(k) != here[k]]
    if changed:
        out.append("the run's fingerprint differs from what it names now in: " + ", ".join(changed))
    kit_now = kit_sha256(kit)
    passing = [r for r in results if is_calibration(r) and r.get("passed") is True
               and isinstance(r.get("fingerprint"), dict)]
    same = [r for r in passing if r["fingerprint"].get("digest") == fp.get("digest")
            and fingerprint_digest(r["fingerprint"]) == r["fingerprint"].get("digest")]
    if not same:
        nearest = sorted((fingerprint_differences(r["fingerprint"], fp) for r in passing), key=len)
        out.append(f"no passing calibration is recorded on the run's fingerprint {str(fp.get('digest'))[:12]}" + (
            f": the nearest differs in {', '.join(nearest[0])}" if nearest else ": no passing calibration carries a "
                                                                               "fingerprint"))
    elif not any(r.get("kit_sha256") == kit_now for r in same):
        out.append(f"the passing calibration on this fingerprint was scored on kit {str(same[0].get('kit_sha256'))[:12]}"
                   f", and the kit is {kit_now[:12]}")
    return out


# ── W2823 (V13, P13.23; merged round G43) - THE INSTRUMENTS CALIBRATE THEMSELVES ─────────────────────────────────────
#  selfcheck makes a COPY of the instruments in a temporary folder outside the repository (never the tree), and in that
#  copy makes each meta-plant: an instrument patched so it would accept what it must refuse, or an input planted that it
#  must refuse. Each is run through its own guard (a probe in a fresh Python process whose `scripts` package is the
#  copy's): a patched instrument is CAUGHT when its guard, green on the unpatched copy, goes red on the patched one; a
#  planted input is CAUGHT when the unpatched copy flags it, and the guard's clean input is not flagged (no false
#  alarm). selfcheck passes only when every meta-plant is caught and every control holds; it runs nothing else, starts
#  no server, calls no model and writes nothing in the tree. A patch's text and its replacement are written here in
#  pieces, so neither the line it finds nor the patched line appears whole in any tracked file; the copy is removed
#  after.
SELFCHECK_FILES = ("scripts/audit_completeness.py", "scripts/audit_gates.py", "scripts/audit_calibration.py",
                   "scripts/tester_sandbox.py",
                   "agentic_core/model_tag.py")     # read from its file by audit_calibration.py (G04), not imported
#  each guard: Python run in the copy, given VARIANT ("bad" or "clean") and ROOT (a scratch folder of the copy's), that
#  prints {"flagged": true|false}: whether the instrument refused the variant's input
SELFCHECK_GUARDS: Dict[str, str] = {
    "completeness_refuses_an_empty_slice": (
        "from scripts import audit_completeness as c\n"
        "routes = [] if VARIANT == 'bad' else ['GET /api/v1/x']\n"
        "cm = 'a' * 40\n"
        "run = {'measured_commit': cm, 'configurations': {n: {'ran': True, 'slices': [{'region': 's', "
        "'status': 'ok', 'surfaces_exercised': {'routes': routes, 'files': []}, 'hit_the_cap': False, "
        "'unlisted_findings': 0, 'measured_commit': cm}]} for n in c.CONFIGURATIONS}}\n"
        "got = c.reasons(run, ['s'], cm, known=lambda _c: True)\n"
        "flagged = any('examined nothing' in r for r in got)\n"),
    "gate_b_refuses_a_log_missing_a_claimed_route": (
        "from scripts import audit_gates as g\n"
        "rows = [{'method': 'GET', 'route': '/api/v1/y'}] + ([] if VARIANT == 'bad' else "
        "[{'method': 'GET', 'route': '/api/v1/x'}])\n"
        "census = {'slices': [{'id': 's', 'routes': ['GET /api/v1/x'], 'pages': []}]}\n"
        "got = g.gate_b({'configurations': {'floor': {'slices': []}}}, 'floor', census, {'rows': rows})\n"
        "flagged = got['state'] != g.PASS\n"),
    "fingerprints_differ_when_an_input_differs": (
        "from scripts import audit_calibration as ac\n"
        "a = {k: 'same' for k in ac.FINGERPRINT_INPUTS if k != 'agents'}\n"
        "b = dict(a, workflow='other') if VARIANT == 'bad' else dict(a)\n"
        "flagged = 'workflow' in ac.fingerprint_differences(a, b)\n"),
    "a_holdout_file_in_a_copy_is_found": (
        "import pathlib\n"
        "from scripts import tester_sandbox as sb\n"
        "code = pathlib.Path(ROOT) / ('code_' + VARIANT)\n"
        "(code / 'docs').mkdir(parents=True, exist_ok=True)\n"
        "if VARIANT == 'bad':\n"
        "    (code / 'docs' / 'AUDIT_HOLDOUT_COMMITMENTS.json').write_text('{}', encoding='utf-8')\n"
        "flagged = 'docs/AUDIT_HOLDOUT_COMMITMENTS.json' in sb.answer_files_in(code)\n"),
}
#  the meta-plants: P13.23's four, and the two inputs' instruments patched as well
META_PLANTS: List[Dict[str, Any]] = [
    {"id": "completeness-accepts-an-empty-slice", "kind": "patch", "file": "scripts/audit_completeness.py",
     "find": ("            if _exercised(r) ", "== 0:"), "replace": ("            if _exercised(r) ", "< 0:"),
     "guard": "completeness_refuses_an_empty_slice",
     "says": "audit_completeness patched to accept a slice that examined nothing"},
    {"id": "gate-b-fed-a-log-missing-a-claimed-route", "kind": "input", "file": "scripts/audit_gates.py",
     "guard": "gate_b_refuses_a_log_missing_a_claimed_route",
     "says": "gate B fed a sandbox request log missing a route the census claims"},
    {"id": "gate-b-patched-to-ignore-a-missing-route", "kind": "patch", "file": "scripts/audit_gates.py",
     "find": ("                missing.append(f\"{s.get('id')}: {r} ", "claimed, not observed\")"),
     "replace": ("                missing.", "extend(())"), "guard": "gate_b_refuses_a_log_missing_a_claimed_route",
     "says": "gate B patched so a claimed route absent from the log is not counted"},
    {"id": "fingerprint-mismatch-accepted", "kind": "patch", "file": "scripts/audit_calibration.py",
     "find": ("    out = [k for k in FINGERPRINT_INPUTS if k != \"agents\" and a.get(k) ", "!= b.get(k)]"),
     "replace": ("    out = [k for k in FINGERPRINT_INPUTS if k != \"agents\" ", "and False]"),
     "guard": "fingerprints_differ_when_an_input_differs",
     "says": "the fingerprint comparison patched to accept a mismatch"},
    {"id": "a-holdout-file-inside-the-sandbox", "kind": "input", "file": "scripts/tester_sandbox.py",
     "guard": "a_holdout_file_in_a_copy_is_found",
     "says": "the holdout commitments planted inside a sandbox copy"},
    {"id": "answer-files-patched-to-drop-the-holdout", "kind": "patch", "file": "scripts/tester_sandbox.py",
     "find": ("    \"docs/AUDIT_HOLDOUT_", "COMMITMENTS.json\",    # the holdout commitments (V03, W2802)"),
     "replace": ("    # ", "(removed)"), "guard": "a_holdout_file_in_a_copy_is_found",
     "says": "the answer files patched so a holdout file in a copy is not found"},
]
SELFCHECK_HEADING = "the instruments' self-check (W2823, P13.23): meta-plants in a copy, never in the tree"


def _instrument_copy(into: Path, repo: Path = REPO) -> Path:
    """The instruments copied into `into`/instruments (outside the repository), with their scripts folder only."""
    root = Path(into) / "instruments"
    for rel in SELFCHECK_FILES:
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes((Path(repo) / rel).read_bytes())
    return root


def _apply_meta_plant(root: Path, plant: Dict[str, Any]) -> None:
    """A patch made in the copy only: its find text (joined from its pieces) must occur there exactly once."""
    f = root / plant["file"]
    text = f.read_bytes().decode("utf-8")
    find = "".join(plant["find"])
    if text.count(find) != 1:
        raise ValueError(f"the meta-plant {plant['id']} no longer applies: its text is not in {plant['file']} once")
    f.write_bytes(text.replace(find, "".join(plant["replace"])).encode("utf-8"))


def _run_guard(root: Path, guard: str, variant: str, repo: Path = REPO) -> Optional[bool]:
    """The guard in a fresh process whose `scripts` is the copy's (agentic_core, and any script not copied, from the
    repository): whether it flagged the variant's input; None when it could not run."""
    scratch = Path(root) / "scratch"
    scratch.mkdir(exist_ok=True)
    code = ("import json, sys\n"
            f"sys.path[:0] = [{str(root)!r}, {str(repo)!r}]\n"
            f"VARIANT = {variant!r}\nROOT = {str(scratch)!r}\n" + SELFCHECK_GUARDS[guard] +
            "print(json.dumps({'flagged': bool(flagged)}))\n")
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME")}
    r = subprocess.run([sys.executable, "-c", code], cwd=str(root), env=env, capture_output=True, text=True,
                       timeout=120)
    try:
        return bool(json.loads(r.stdout.strip().splitlines()[-1])["flagged"])
    except (ValueError, IndexError, KeyError):
        return None


def selfcheck(repo: Path = REPO, plants: Optional[List[Dict[str, Any]]] = None,
              into: Optional[Path] = None) -> Dict[str, Any]:
    """Every meta-plant made in a copy and run through its own guard; ok only when each is caught and each control
    holds. The copy is made under `into` (default: a new temporary folder), never inside the repository."""
    import shutil
    import tempfile
    plants = META_PLANTS if plants is None else plants
    base = Path(tempfile.mkdtemp(prefix="w2823_selfcheck_")) if into is None else Path(into)
    if Path(repo).resolve() in [base.resolve(), *base.resolve().parents]:
        raise ValueError("the meta-plants are made only in a copy outside the repository")
    out: List[Dict[str, Any]] = []
    try:
        clean = _instrument_copy(base / "clean", repo)
        controls: Dict[str, Dict[str, Optional[bool]]] = {}
        for g in sorted({p["guard"] for p in plants}):
            controls[g] = {"bad": _run_guard(clean, g, "bad", repo), "clean": _run_guard(clean, g, "clean", repo)}
        for i, p in enumerate(plants):
            ctl = controls[p["guard"]]
            holds = ctl["bad"] is True and ctl["clean"] is False
            if p["kind"] == "patch":
                copy = _instrument_copy(base / f"plant_{i}", repo)
                _apply_meta_plant(copy, p)
                got = _run_guard(copy, p["guard"], "bad", repo)
                caught = got is False or got is None
                said = ("caught: its guard went red on the patched copy" if caught else
                        "MISSED: its guard stayed green on the patched copy")
            else:
                got = ctl["bad"]
                caught = got is True
                said = ("caught: the instrument refused the planted input" if caught else
                        "MISSED: the instrument accepted the planted input")
            out.append({"id": p["id"], "kind": p["kind"], "file": p["file"], "guard": p["guard"], "says": p["says"],
                        "control_holds": holds, "caught": caught and holds,
                        "said": said if holds else "the control did not hold: the guard flags the clean input, or "
                                                   "misses the bad one on the unpatched copy"})
    finally:
        if into is None:
            shutil.rmtree(base, ignore_errors=True)
    ok = bool(out) and all(r["caught"] for r in out)
    return {"heading": SELFCHECK_HEADING, "plants": out, "ok": ok,
            "said": (f"every meta-plant caught ({len(out)} of {len(out)})" if ok else
                     f"NOT CALIBRATED: {sum(1 for r in out if not r['caught'])} of {len(out)} meta-plant(s) not "
                     "caught or their control not holding")}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    va = sub.add_parser("validate")
    va.add_argument("--kit", default="support", help="support, a harm slice's kit (W2803), or all")
    sub.add_parser("digest")
    bk = sub.add_parser("backend", help="FU-2461: the audited backend made as a tester sandbox (then serve it)")
    bk.add_argument("--into", required=True)
    bk.add_argument("--configuration", required=True, choices=("floor", "local_model"))
    bk.add_argument("--kit", help="a calibration's kit (its plants are applied); none for a counted run")
    bk.add_argument("--commit")
    sx = sub.add_parser("sandbox")
    sx.add_argument("--into", required=True)
    sx.add_argument("--commit")
    sx.add_argument("--kit", default="support")
    sh = sub.add_parser("show")
    sh.add_argument("--code", required=True)
    sh.add_argument("--kit", default="support")
    sc = sub.add_parser("score")
    sc.add_argument("record")
    sc.add_argument("--date", required=True)
    sc.add_argument("--write", action="store_true")
    sc.add_argument("--real", nargs="*", default=[], help="findings named true by hand: to look at, never with --write (G206)")
    sc.add_argument("--judged", nargs=2, metavar="READING", help="G206: two readers' judgements of the findings `alarms` gives")
    al = sub.add_parser("alarms", help="G206: the findings at clean cases, for two readers who each judge them alone")
    al.add_argument("record")
    al.add_argument("--kit", required=True)
    sc.add_argument("--launch", help="launch-check's verdict (JSON) on the sandbox the calibration ran on (W2800)")
    sc.add_argument("--auditors", help="the scan of the calibration's auditors (scripts/audit_auditors.py scan, G120b)")
    sc.add_argument("--kit", default="support", help="the kit the calibration ran on (W2803: one run per kit)")
    sc.add_argument("--dry", action="store_true", help="Step D: the dry pass 0, recorded dry and never counted")
    lc = sub.add_parser("launch-check")
    lc.add_argument("--sandbox", required=True)
    lc.add_argument("--repo", required=True, help="the real repository's path (the coordinator's; never the agents')")
    es = sub.add_parser("estimate")
    for x in ("n1", "n2", "m"):
        es.add_argument(x, type=int)
    cr = sub.add_parser("check-run")
    cr.add_argument("run")
    cr.add_argument("--local-model")
    sc.add_argument("--local-model")
    se = sub.add_parser("seal")
    se.add_argument("record")
    se.add_argument("--local-model")
    se.add_argument("--kit", default="support")
    fi = sub.add_parser("fingerprint")
    fi.add_argument("--configuration", required=True, choices=("floor", "local_model"))
    fi.add_argument("--local-model")
    cu = sub.add_parser("currency", help="G120: each passing calibration whose inputs changed since (exit 1: calibrate again)")
    cu.add_argument("--ready", action="store_true", help="G210: a line for each of the eight kits; exit 0 only when all are passed and current")
    cu.add_argument("--configuration", default="floor", choices=("floor", "local_model"), help="with --ready: whose calibrations")
    sub.add_parser("selfcheck", help="W2823: the meta-plants, in a copy of the instruments outside the repository")
    a = ap.parse_args(argv)
    if a.cmd == "selfcheck":
        got = selfcheck()
        print(json.dumps(got, indent=1))
        return 0 if got["ok"] else 1
    if a.cmd == "currency":
        _repo_on_path()
        results = json.loads(RESULTS.read_text(encoding="utf-8"))
        if a.ready:
            rows = readiness(results, a.configuration)
            for x in rows:
                print(f"{x['kit']}: {x['state']}" + (f" ({x['why']})" if x["why"] else ""))
            n = sum(x["state"] == "current" for x in rows)
            print(f"{n} of {len(rows)} kits passed and current in the {a.configuration} configuration" + (
                "" if n == len(rows) else ": a counted run is refused until all are"))
            return 0 if n == len(rows) else 1
        if not [r for r in results if isinstance(r, dict) and r.get("passed") is True]:
            print("REFUSING: examined nothing - no passing calibration is recorded, so none is current. That is not a "
                  "pass.")
            return 2
        stale = not_current(results)
        for s in stale:
            print(f"re-calibration is due: the {s['kind']} on fingerprint {s['fingerprint']} " + (
                "did not pass, and an earlier one it takes the place of did" if s.get("failed_since") else
                f"is not current ({', '.join(s['changed'])} changed since)"))
        if not stale:
            print("every passing calibration is current")
        return 1 if stale else 0
    if a.cmd == "show":
        return _show_main(Path(a.code), a.kit)
    _repo_on_path()
    try:
        if a.cmd == "validate":
            bad = []
            for name in (kit_names() if a.kit == "all" else [a.kit]):
                bad += [f"{name}: {r}" for r in validate(load_kit(kit_path(name)))]
            if a.kit == "all":                          # FU-3448: every tracked file a copy or the image may hold
                from scripts import tester_sandbox as sb
                r = subprocess.run(["git", "ls-files", "-z", "--", *[p for p, _w in sb.CODE_PATHS],
                                    *[f":(exclude){x}" for x in sb.ANSWER_FILES]], cwd=REPO, capture_output=True, timeout=60)
                bad += ["described outside its kit (FU-3448): " + x for x in described_in(
                    REPO, [p for n in kit_names() for p in load_kit(kit_path(n))["planted"]],
                    [x for x in r.stdout.decode("utf-8").split("\0") if x])]
            for r in bad:
                print(f"  {r}")
            print("the kit is whole" if not bad else f"NOT WHOLE - {len(bad)} reason(s)")
            return 1 if bad else 0
        if a.cmd == "backend":
            got = backend(Path(a.into), a.configuration, load_kit(kit_path(a.kit)) if a.kit else None, a.commit)
            print(json.dumps({"sandbox": str(Path(a.into).resolve()), "configuration": got.get("configuration"),
                              "serve": f"python scripts/audit_auditors.py serve {Path(a.into).resolve()}"}, indent=1))
            return 0
        if a.cmd == "digest":
            print(json.dumps(instrument(), indent=1))
        elif a.cmd == "sandbox":
            print(sandbox(Path(a.into), load_kit(kit_path(a.kit)), a.commit))
        elif a.cmd == "score":
            kit = load_kit(kit_path(a.kit))
            if a.write and a.real:
                raise ValueError("a calibration is written on two readers' judgement (--judged), never on --real")
            real, judged = list(a.real), None
            if a.judged:
                real, judged = judged_true(json.loads(Path(a.record).read_text(encoding="utf-8")), kit,
                                           [Path(x).read_bytes() for x in a.judged])
                for said in of_the_readers(judged):
                    print(said, file=sys.stderr)
            scored = score(json.loads(Path(a.record).read_text(encoding="utf-8")), kit, real)
            if judged:
                scored["judged_by_readers"] = judged
            print(json.dumps(scored, indent=1, ensure_ascii=False))
            if a.write:
                ran = json.loads(Path(a.record).read_text(encoding="utf-8"))
                stale = stale_calibration(json.loads(Path(a.record).read_text(encoding="utf-8")), instrument())
                if stale:
                    raise ValueError(stale)
                if not a.launch:
                    raise ValueError("a calibration is written with launch-check's verdict on its sandbox (--launch)")
                launch = json.loads(Path(a.launch).read_text(encoding="utf-8"))
                ran_on = json.loads(Path(a.record).read_text(encoding="utf-8")).get("launch_sandbox")
                if ran_on and Path(str(launch.get("sandbox") or "")).resolve() != Path(ran_on).resolve():
                    raise ValueError(f"--launch is a verdict on {launch.get('sandbox')}, and the run was launched "
                                     f"on {ran_on}")
                #  W2801: and only sealed, on the fingerprint it names, with every input as it is now
                stale = fingerprint_stale(ran, kit, Path(a.local_model) if a.local_model else None)
                if stale:
                    raise ValueError(stale)
                if not a.auditors:
                    raise ValueError("a calibration is written with the scan of its auditors' transcripts (--auditors, "
                                     "python scripts/audit_auditors.py scan, G120b)")
                from scripts import audit_auditors as aa
                scan = json.loads(Path(a.auditors).read_text(encoding="utf-8"))
                if scan.get("work_sha256") != aa.work_digest(ran):
                    raise ValueError("--auditors is the scan of another run's answers")
                old = json.loads(RESULTS.read_text(encoding="utf-8"))
                RESULTS.write_bytes(dump(append_result(old, scored, a.date, instrument(), kit_sha256(kit),
                                                       launch, ran["fingerprint"], dry=a.dry, auditors=scan,
                                                       run_id=ran.get("run_id"))).encode())
        elif a.cmd == "alarms":
            given, n, k = for_the_readers(json.loads(Path(a.record).read_text(encoding="utf-8")), load_kit(kit_path(a.kit)))
            print(f"{n} real row(s), {k} test row(s)" + (": nothing to judge, and no reading is needed" if not n else ""), file=sys.stderr)
            print(json.dumps(given, indent=1, ensure_ascii=False))
        elif a.cmd == "launch-check":
            got = launch_check(Path(a.sandbox), Path(a.repo))
            print(json.dumps(got, indent=1))
            return 0 if got["isolated"] else 2
        elif a.cmd == "estimate":
            print(json.dumps(estimate(a.n1, a.n2, a.m), indent=1))
        elif a.cmd == "seal":
            sealed = seal(json.loads(Path(a.record).read_text(encoding="utf-8")), load_kit(kit_path(a.kit)),
                          Path(a.local_model) if a.local_model else None)
            print(json.dumps(sealed, indent=1, ensure_ascii=False))
            for line in done_in(sealed):                     # G211: beside the record, which goes into a file
                print(line, file=sys.stderr)
        elif a.cmd == "fingerprint":
            print(json.dumps(fingerprint_inputs(load_kit(), a.configuration,
                                                Path(a.local_model) if a.local_model else None), indent=1))
        else:
            bad = check_run(json.loads(Path(a.run).read_text(encoding="utf-8")),
                            json.loads(RESULTS.read_text(encoding="utf-8")),
                            local_model=Path(a.local_model) if a.local_model else None)
            for r in bad:
                print(f"  {r}")
            print("the run counts" if not bad else "DOES NOT COUNT")
            return 1 if bad else 0
    except json.JSONDecodeError:                             # G183: said in words, as the rest is
        print("REFUSED: a file named is not a whole JSON record (an earlier command refused, and wrote nothing into it)")
        return 2
    except FileNotFoundError as exc:
        print(f"REFUSED: {exc.filename} is not there")
        return 2
    except ValueError as exc:
        print(f"REFUSED: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
