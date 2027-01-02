"""Render docs/VISION_FIDELITY_LEDGER.md from a fidelity-audit workflow's final result (v3 by W446; v4 by W474 with
`version=4`, which adds the tier the refuter stands behind and renders none of v3's status map).

Input: a JSON file holding the workflow's return value — a list of
  {region, findings:[...], verdicts:[...], summary}
Output: markdown written to the path given as argv[2] — the destination's existing line endings
are preserved (the committed ledger is CRLF); a new file is written LF. argv[5] (optional) is the
port the audited backend ran on (default 8024).

Nothing load-bearing is clipped: observed/evidence/reason/summary are rendered whole (W446 refuter
catch — the first render cut file:line citations and the refuters' own verdict sentences).

The verdict that STANDS for each finding is the refuter's corrected_verdict when a verdict
exists for that index, else the assessor's verdict (marked 'not individually refuted').
"""
import json
import re
import sys
from collections import Counter

REGION_TITLES = {
    "R1": "§10 + §11 — the solution-quality bar, continuous compliance, and the faith-content constitution",
    "R2": "§4 + §13 — the end-to-end lifecycle (Describe → … → Run forever) and what the output IS",
    "R3": "§5 + §17.3 + §17.4 — the living organisation, the living business system layers, the three integration modes",
    "R4": "§6 + §7 + §17.2 — the native AI mandate, the reconfigurable resource fabric, the seven biomimetic layers",
    "R5": "§1–§3, §3A, §9, §14, §15, §17.1 — the offerings, the avatar/UX, democratisation, the founding principles, the 4×6×4 grid",
    "R6": "§8 + §12 + §17.5 — the biomimetic living organism, the economic organism, the ten architecture invariants",
}
ORDER = ["R1", "R2", "R3", "R4", "R5", "R6"]
# Corrections to the audit text itself, found by later refutation and verified against the code. The JSON is
# never edited (it is the record of what the assessors and refuters said); the erratum renders beside the entry.
# What a LATER round did about an entry — assigned by executing the fix against the entry's own claim, never
# by reading a diff (v2's rule). Verdicts above are as the refuters left them; this is the delta since.
STATUS = {
    "R1.2": "FIXED W449 (P1.1) — assure_delivery takes served_by; floor-served content returns qms_gate_passed=None "
            "with basis 'not assessable', nothing counted as a gate run, the record still sealed (now per delivery: "
            "content hash + server inside the seal); every chip renders slate '—' with the basis. Guard: "
            "test_w449_floor_served_gate_is_not_assessable_both_ways.",
    "R5.2": "FIXED W449 (P1.1) — ai_text() measures coverage against the PROMPT's declared sections (the floor's own "
            "extractor) and threads served_by, so a floor-served NEWS2/tafsir/CV is 'QMS —', never 'pass'.",
    "R1.4": "attestation half FIXED W449 (ledger 3.11) — Genesis withholds modelled/simulated/ranked/optimised on a tie "
            "or identical candidates with the reason (test_w449_bar_attestations_withheld_on_tie_both_ways); the "
            "§10 wording half is an OWNER RULING (P3.0).",
    "R2.5": "FIXED W449 — the tie / identical-candidates facts travel with the selected candidate and the shipped "
            "EVIDENCE.md prints them beside it; the QMS record no longer counts ranked/simulated as met on a tie.",
    "R3.6": "gate half FIXED W449 — the board pack's verdict is 'not assessable' on the floor, never 'pass' "
            "(its own generation provenance reaches the gate); the empty-concept refusal and the identical-hash "
            "disclosure remain P1.14.",
    "R3.7": "gate half FIXED W449 — the cascade's QMS chip is 'QMS gate —' on the floor and no learning-loop row "
            "records a not-assessable run as a model outcome; the green in-house chip remains P1.5.",
    "R2.0": "gate half FIXED W449 — the §10 gate no longer seals a floor-served body as verified: website and "
            "board pack by their own generation provenance; repo / webapp / mobile by the provenance the "
            "journey now STORES on the entity (the refuter caught that the entity never carried it, so those "
            "three had still fallen to the old gate). A standalone /establish declares no origin and still "
            "gets the measured gate. Body half FIXED W450 (P1.2) — a floor-served field is an honest pending "
            "state at establishment, never the floor's text; the founder's words always ship; the README and "
            "footers no longer claim 'quality-gated, compliance-screened'. The body's SUBSTANCE still needs the "
            "owned model to compose it.",
    "R2.1": "narrative half FIXED W450 (P1.2) — on the floor the board pack's narrative is 'narrative pending the "
            "owned model' (its live layers stand), never the engine's marker/role/headings frame; a model-served "
            "narrative is scrubbed of markers. The empty-concept refusal and identical-hash disclosure remain P1.14.",
    "R2.6": "FIXED W450 (P1.2) — /repo drops its web/webapp/mobile scaffold placeholders when a generated surface "
            "is on disk (measured: it had overwritten the shipped three-page site with 471 bytes while ship.json said "
            "stale=false) and labels integrated_surfaces by what is on disk; a rename marks a shipped body stale. The "
            "file/zip endpoint and clickable tree remain P3.7.",
    "R2.9": "FIXED W450 (P1.2) — the floor's fallback name `VSB — {problem[:40]}` is gone: a neutral whole-word slug "
            "from the founder's words, marked name_pending, ships NOTHING; the newborn card asks the founder and "
            "POST /vsb/{id}/name ships the deferred body (living register, swarm CEO label and plan opening follow). "
            "An optional name field precedes the journey.",
    "R3.0": "FIXED W451 (P1.3) — /api/v138/ceo/chat runs through gateway.stream_meta (in-house first, honours "
            "AI_DISABLE_LOCAL, breaker, learning loop, tenant memory, profile, guardrail), grounded in the Board's "
            "directives + living plan + business plan + the real meeting log; the terminal frame names served_by; "
            "persona, lambda tool registration, Redis mock and canned advisory deleted. The floor's answer is the "
            "floor's structured frame, labelled amber — substance needs the owned model.",
    "R4.0": "FIXED W451 (P1.3) — CEOChat renders a provenanceBadge on every answer and the pill reads from the "
            "last answer's provenance ('no answer yet' before one); no 'Planetary Strategy Active', no 'Guardian' "
            "greeting, no dead fallback detector; the SSE parser buffers split lines.",
    "R2.2": "gating half FIXED W452 (P1.4) — one shared guard; every lifecycle mover (ship, evolve, evolution "
            "apply, repo cascade, org cascade, fabric swarm run, plan orchestrate, the birth-ship, the heartbeat's "
            "autonomous evolve/re-ship) refuses with 409 {gate, status, blocks_progress} while any gated stage is "
            "pending or rejected; gates can be set at birth. The journey still runs every stage in one request "
            "before the entity exists — a per-stage pause mid-journey is not built.",
    "R3.1": "FIXED W452 (P1.4) — blocks_progress is consumed by every mover through vsb._refuse_gated; the panel "
            "says what a gate does; the Cockpit renders the refusal with the gate named.",
    "R5.1": "FIXED W453 (P1.5) — the Law hub's analysis badge (and every other .label-only site) renders the "
            "helper's cls/title: amber on the floor, never emerald; a source-grep guard fails on the old shape.",
    "R3.4": "FIXED W453 (P1.5) — BoardOfDirectors' inline 'served by native×N · in-house' chip is the map helper: "
            "amber floor label on the floor, the models named otherwise.",
    "R3.7": "chip half FIXED W453 (P1.5) — SwarmIntelligence's cascade 'in-house' chip and the run rows route "
            "through the helpers (the gate half closed W449).",
    "R5.0": "FIXED W454 (P1.6) — the hub opens on the CV tools; the job search synthesises ILLUSTRATIVE listings "
            "(no url / posting date, salary an estimate, sources_used empty, provenance on the response) and the page "
            "says 'not a live job board', links nothing and badges the search and every generated document.",
    "R1.1": "FIXED W455 (P1.7) — the constitutional row is 'not_checked — not applicable to content; gaas.v5 gates "
            "agent actions' (the output screen still runs and fails an unsafe pattern); an action kind meets the action "
            "gate; an engine raise is 'error', never a pass; the overall never counts not_checked as a pass.",
    "R1.3": "FIXED W455 (P1.7) — a §11 FAIL rides on page one of every export ('COMPLIANCE VERDICT: FAIL … NOT cleared "
            "for use' with the Change-Control id, whose id the gate now keeps), on the list row and on the download "
            "button. Watermarked, not blocked — stated as a choice.",
    "R1.6": "FIXED W455 (P1.7) — the Frameworks card labels each check by what it does (keyword screens, statute "
            "vocabulary, an action gate; 'not legal advice', 'not a certification'); the audit hash is SHA3-512 over "
            "the subject; a subject outside every vocabulary is 'review — no engine covers this area', never pass; "
            "coverage is recorded per row.",
    "R1.0": "FIXED W456 (P1.8) — §11 rule 4 applied to the tafsir route as it was to /translation: on the floor the "
            "Transliteration and Translation sections are withheld from the prompt and cut from the text, named, with "
            "a floor_note; a disclaimer key; the tab renders the sourced Arabic (rtl), its source, the reference, the "
            "range note and the floor note; the QMS chip is three-state since W449.",
    "R5.3": "FIXED W457 (P1.9) — agentic_core/care/scoring.py computes NEWS2 / MUST / Waterlow from the published "
            "tables (NICE CG161 falls as a labelled factor count), validates units/ranges/completeness, and the route "
            "returns the score block first with the AI told not to recompute; the hub renders the block first; the "
            "assessor's case scores 6 · medium (key threshold for urgent response); a lower-bound total gets no band.",
    "R4.7": "FIXED W458 (P1.10) — the status-honesty half: /native-ai/status no longer reads the newest per-model "
            "aggregate row regardless of success. agentic_core/api/operational_excellence.last_successful_server() "
            "returns the most recent row that actually SERVED, and mode / floor_active / the basis string follow it "
            "— naming the row read and the failed attempts recorded since. The native floor serve is recorded, so a "
            "stale row can be displaced; the basis reaches the screen (data-testid native-status-basis).",
    "R4.8": "FIXED W458 (P1.10) — a resource that was never ATTEMPTED is a skip, not a failure: _run_model raises "
            "ResourceSkipped under AI_DISABLE_LOCAL (also for an unknown resource, and from the hourly external "
            "spend guard), and complete() annotates resources_tried 'ollama (disabled by config, skipped)' while "
            "recording nothing — no learning-loop row, no immune ai_failure, no breaker failure. One model=local "
            "call now leaves immune health at 1.0. A REAL failure of an enabled resource still records all three.",
    "R3.2": "FIXED W459 (P1.11) — the Change Control Agency reads an identity: the routes stamp the authenticated "
            "principal (a claimed name is kept only as submitted_by_claimed), an override is admin-only under auth "
            "and a CRITICAL decision needs an explicit admin_decision_for_critical in both modes, every decision "
            "records by / by_verified / decided_by (never 'cca_ai' for a human), a review with no model marker says "
            "the organism-health threshold rule decided it and a CRITICAL one is HELD, and every mutation of a "
            "change record is a compare-and-set under its lock. Not in that round: P2.6's other routers, a Board "
            "ratification workflow (the unconsumed flag was deleted), a UEG write — the last two built W464 on the "
            "Owner's rulings of 2026-09-14 (a HIGH change a review approved waits for Board ratification; Change "
            "Control decisions are written to the UEG; economy_material CRITICAL, code_change HIGH).",
    "R6.2": "FIXED W459 (P1.11) — the §17.5 arms-length half: the pre-validation fallback no longer claims a "
            "digital-twin forward simulation (method / source_label: 'no twin model — health gate only'), a "
            "human override is attributed to the principal rather than 'cca_ai', and with auth ON an unauthenticated "
            "caller can no longer submit, override or implement at all. The user-isolation half for P2.6's routers "
            "remains open.",
    "R4.3": """FIXED W460 (P1.12) — the canvas is retired, not wired: VisualAgentComposer.tsx and its Agent Forge copy are deleted and /visual-composer and /ceo?tab=composer land on the real cascade designer (/native-ai?focus=cascade-designer), which renders even when the fabric status call fails and whose define and edit both refuse a cascade with no complete stage. The 'GaaS COMPLIANT' badge is gone, and so is every other unevaluated compliance claim found in src/ (a guard scans for them with comments stripped); the Governance Hub flags each UEG event from what it is. Not in this round (recorded as follow-ups): the org cascade gates a constant attestation; swarm store locking, per-stage model and run ids; /api/v1/swarm auth.""",
}
ERRATA = {
    "R1.0": "the refuter's 'the tafsir route is the only Religion tool without a disclaimer key' is wrong — "
            "interfaith (agentic_core/api/religion.py:302-347) returns none either; two of the five Religion POST "
            "tools lack one. The verdict is unaffected.",
}
VERDICTS = ["STUB", "MISSING", "DOC_OVERCLAIM", "API_ONLY", "PARTIAL", "DELIVERED"]
#  FU-925 - the classes assessment section 21 counted by hand (A, mixed, B, C, D), stated by each refuter from v18
DEFECT_CLASSES = ("availability", "mixed", "false_statement", "missing_control", "other")
#  FU-1002 - the residue section prints agents' notes into a PUBLIC ledger and the run record beside it is committed:
#  a note naming a path under a home directory is refused (the prompt asks for the kind of place, never the path)
HOME_PATH = re.compile(r"\b[A-Za-z]:[\\/]+[Uu]sers[\\/]+[^\\/\s'\"]+|(?<![\w.])/home/[^/\s'\"]+|(?<![\w.])/Users/[^/\s'\"]+")


def clip(s, n=None):
    """Flatten to one line. `n` is accepted for call-site compatibility and IGNORED — no truncation."""
    s = (s or "").replace("\r", " ").replace("\n", " ").strip()
    return s


def standing(f, v):
    if v is None:
        return f.get("verdict", "?").upper(), "unrefuted"
    cv = (v.get("corrected_verdict") or f.get("verdict") or "?").upper()
    if v.get("refuted"):
        # W612 — A REFUTER THAT RAISES THE TIER HAS REPRODUCED THE GAP. The refuter is told to refute
        # "when the verdict is the wrong one", so `refuted` also marks a finding it reproduced and judged
        # TOO KIND. v8's R3.6 was exactly that: reproduced, raised tier 2 -> 1, and struck from the tier
        # table as if nobody could reproduce it, so the count the milestone is scored on read 17 while its
        # own tier-1 headings numbered 18. A finding cannot be made harsher unless it exists, so an
        # escalation STANDS at the raised tier. A refutation that strikes or lowers still has no standing,
        # as W572 ruled. Tier 0 is DELIVERED, the MILDEST state, so a DELIVERED claim refuted into a gap
        # (v7's R3.9 and R5.9) is an escalation too — severity is not the tier's numeric order there.
        _ct, _at = v.get("corrected_tier"), f.get("tier")
        #  W638 — WHEN THE REFUTER SAYS WHETHER IT REPRODUCED THE GAP, THAT DECIDES. `refuted` was asked to mean
        #  delivered, unsupported, or merely mislabelled, and this function guessed which from the tier's
        #  direction three times (W572, W612, W636). v13 still struck two findings whose refuters wrote "facts
        #  reproduced" and "the shortfall is real" because they LOWERED the tier. From v14 the refuter states
        #  `reproduced`; a record without the field (every earlier edition) falls through to the rules below.
        if isinstance(v.get("reproduced"), bool):
            if not v["reproduced"] or cv in ("DELIVERED", "?"):
                return cv, "refuted"
            _harsher = (isinstance(_ct, int) and isinstance(_at, int) and _ct >= 1
                        and (4 if _ct == 0 else _ct) < (4 if _at == 0 else _at))
            return cv, ("escalated" if _harsher else "corrected")
        _sev = lambda t: 4 if t == 0 else t
        if (isinstance(_ct, int) and isinstance(_at, int) and _ct >= 1 and _sev(_ct) < _sev(_at)
                and cv != "DELIVERED"):
            return cv, "escalated"
        #  W636 — REPRODUCED AND RELABELLED AT THE SAME TIER. v13's R5.2 was marked refuted with the words
        #  "the defect is real and reproduced … Tier 1 stands": only the verdict WORD was wrong. Striking it
        #  made the table read 11 above twelve tier-1 headings. A changed gap verdict at an unchanged tier
        #  is a correction, and it stands; a refutation that keeps the verdict, lowers the tier or corrects
        #  to DELIVERED has no standing, as before.
        if (cv not in ("DELIVERED", "?") and cv != str(f.get("verdict") or "").upper()
                and (_ct is None or _ct == _at)):
            return cv, "corrected"
        return cv, "refuted"
    if cv != f.get("verdict", "").upper():
        return cv, "corrected"
    return cv, "survived"


def standing_tier(f, v):
    """W474 (v4) — the tier the refuter stands behind: corrected_tier when given, else the assessor's tier."""
    t = (v or {}).get("corrected_tier")
    if t is None:
        t = f.get("tier")
    try:
        return int(t)
    except (TypeError, ValueError):
        return None


def coverage(regions, census):
    """W664 - what a run exercised against a census, as ONE function: the ledger's coverage table and
    scripts/audit_unexercised.py (which points the next run) both call it, so the two cannot disagree about
    what "not exercised" means. A route is exercised when an assessor listed its METHOD and template; a page
    when an assessor listed the file of its top-level component."""
    routes = sorted(set(census.get("routes") or []))
    pages = [p for p in (census.get("pages") or []) if isinstance(p, dict) and p.get("component")]
    claimed_r, claimed_f = set(), set()
    for r in regions:
        se = r.get("surfaces_exercised") or {}
        claimed_r |= {str(x).strip() for x in (se.get("routes") or [])}
        claimed_f |= {str(x).strip().replace(chr(92), "/") for x in (se.get("files") or [])}
    stems = {f.rsplit("/", 1)[-1].rsplit(".", 1)[0] for f in claimed_f}
    return {"routes_total": len(routes), "pages_total": len(pages),
            "routes_exercised": [x for x in routes if x in claimed_r],
            "routes_not_exercised": [x for x in routes if x not in claimed_r],
            "routes_stray": sorted(claimed_r - set(routes)),
            "pages_exercised": [p for p in pages if p["component"] in stems],
            "pages_not_exercised": [p for p in pages if p["component"] not in stems]}


def main(src, dst, head, date, port="8024", version="3", round_name="W446", census=None):
    regions = json.load(open(src, encoding="utf-8"))
    #  W809 (FU-1154) - a ledger of no region is not a ledger with no finding
    if not regions:
        raise SystemExit(f"REFUSING TO WRITE: examined nothing - {src} holds no region, so there is no ledger to "
                         f"render.")
    by_key = {r["region"]: r for r in regions}
    ver = int(version)
    #  W639 (FU-602) — FROM v14 A RUN STATES ITS COVERAGE OR IS NOT WRITTEN. The Owner's stopping rule counts a
    #  run only if it says what it covered; nothing forced the instrument to say it, so the renderer does.
    _census = json.load(open(census, encoding="utf-8")) if census else None
    if ver >= 14:
        _lacking = [r["region"] for r in regions
                    if not isinstance(r.get("hit_the_cap"), bool)
                    or not isinstance(r.get("unlisted_findings"), (int, float))
                    or not isinstance(r.get("surfaces_exercised"), dict)
                    #  W638 — and every verdict says whether its refuter reproduced the gap
                    or any(not isinstance(v.get("reproduced"), bool) for v in (r.get("verdicts") or []))]
        if _lacking or _census is None:
            raise SystemExit(
                "REFUSING TO WRITE: a v14+ ledger must state its coverage. "
                + (f"Region(s) {', '.join(_lacking)} carry no hit_the_cap / unlisted_findings / "
                   f"surfaces_exercised. " if _lacking else "")
                + ("No surface census was supplied (8th argument). " if _census is None else "")
                + "A count from a run that does not say what it looked at cannot be scored.")
    #  FU-925, FU-1002 - FROM v18 A RUN STATES A VERDICT WITH A DEFECT CLASS FOR EVERY FINDING, AND EACH REGION WHAT
    #  ITS AGENTS LEFT BEHIND, OR IS NOT WRITTEN. The class count of v16 was made by one reader by hand; an agent's note
    #  that it had read a folder outside its scratch store sat in a region summary and nothing filed it; and a region
    #  whose refuter returned no verdicts rendered every finding as standing under a sentence saying each was refuted.
    if ver >= 18:
        _short = []
        for r in regions:
            _vs = [v for v in (r.get("verdicts") or []) if isinstance(v, dict)]
            _idx = {int(v["index"]) for v in _vs if "index" in v}
            _no_v = [i for i in range(len(r.get("findings") or [])) if i not in _idx]
            if _no_v:
                _short.append(f"{r.get('region')}: finding(s) {_no_v} have no verdict - re-run that refuter")
            if any(not str(v.get("defect_class") or "").strip() for v in _vs):
                _short.append(f"{r.get('region')}: a verdict states no defect_class")
            if not isinstance(r.get("residue"), list):
                _short.append(f"{r.get('region')}: no residue list")
            _home = [n for n in list(r.get("residue") or []) + list(r.get("refuter_residue") or [])
                     if HOME_PATH.search(str(n))]
            if _home:
                _short.append(f"{r.get('region')}: {len(_home)} residue line(s) name a path under a home directory - "
                              f"the ledger and the record are public: say what KIND of place it was")
        if _short:
            raise SystemExit("REFUSING TO WRITE: a v18+ ledger needs a verdict with a defect_class for every finding, "
                             "every region's residue list, and no home-directory path in a residue line. "
                             + "; ".join(_short) + ".")
    v4 = ver >= 4                     # a tiered edition (v4 at M1, W474; v5 at the M1 re-run, W476; …)
    rows = []  # (region, idx, finding, verdict, standing_verdict, how)
    for k in ORDER:
        r = by_key.get(k)
        if not r:
            continue
        vmap = {int(v["index"]): v for v in r.get("verdicts", []) if "index" in v}
        for i, f in enumerate(r["findings"]):
            sv, how = standing(f, vmap.get(i))
            rows.append((k, i, f, vmap.get(i), sv, how))
    # W572 — A REFUTED FINDING HAS NO STANDING TIER. This excluded DELIVERED but not struck
    # entries, so v6's three refuted findings (each carrying corrected_tier 3) inflated tier 3
    # from 12 to 15. A finding the refuter could not reproduce has no standing at all, and
    # counting its tier puts work into a phase bucket on the strength of a claim that failed.
    tiers = Counter(standing_tier(f, v) for _, _, f, v, sv, how in rows
                    if sv != "DELIVERED" and how != "refuted")
    #  FU-925 - the class each STANDING finding's refuter stated; a verdict with none is "not recorded", never a class
    classes = Counter(((v or {}).get("defect_class") or "not recorded") for _, _, f, v, sv, how in rows
                      if sv != "DELIVERED" and how != "refuted")

    total = len(rows)
    assessed = Counter(f.get("verdict", "?").upper() for _, _, f, _, _, _ in rows)
    stands = Counter(sv for *_, sv, _ in rows)
    hows = Counter(how for *_, how in rows)
    refuted_up = sum(1 for _, _, f, v, sv, how in rows if how in ("refuted", "corrected", "escalated")
                     and VERDICTS.index(sv) > VERDICTS.index(f.get("verdict", "PARTIAL").upper()))
    refuted_down = sum(1 for _, _, f, v, sv, how in rows if how in ("refuted", "corrected", "escalated")
                       and VERDICTS.index(sv) < VERDICTS.index(f.get("verdict", "PARTIAL").upper()))
    # W572 — DIRECTION ON THE TIER, WHICH IS THE AXIS M1 IS SCORED ON. The two counters above compare
    # VERDICT INDEX only, so they cannot see a refuter tightening a tier — and in v6 every one of the
    # five HARSHER corrections was exactly that: R3.4 and R3.7 kept MISSING while moving tier 3 -> 1,
    # R4.4 and R4.6 moved tier to 1 while their verdict index ROSE (counted as MILDER), R6.0 kept both.
    # The rendered sentence therefore said "0 moved to a HARSHER verdict" while FOUR FINDINGS WERE
    # ESCALATED INTO THE M1 MEASURE. A ledger about truth defects may not carry one.
    _tier_moves = [(standing_tier(f, v), f.get("tier")) for _, _, f, v, sv, how in rows
                   if how != "refuted" and sv != "DELIVERED"]
    tier_harsher = sum(1 for now, was in _tier_moves
                       if isinstance(now, int) and isinstance(was, int) and now < was)
    tier_milder = sum(1 for now, was in _tier_moves
                      if isinstance(now, int) and isinstance(was, int) and now > was)
    tier_into_1 = sum(1 for now, was in _tier_moves
                      if now == 1 and isinstance(was, int) and was != 1)
    #  AND HOW MANY OF THOSE THE VERDICT AXIS CALLED MILDER — computed, not written down. The first
    #  draft of the sentence below said "two belonged to findings whose tier went to 1" because that
    #  was true of v6; a figure typed into an instrument is true for exactly one edition and then
    #  lies, which is the FU-365 class (a guard pinned to today's state fails on success).
    tier_into_1_read_milder = sum(
        1 for _, _, f, v, sv, how in rows
        if how in ("corrected", "escalated") and sv != "DELIVERED"
        and standing_tier(f, v) == 1 and isinstance(f.get("tier"), int) and f["tier"] != 1
        and VERDICTS.index(sv) > VERDICTS.index(f.get("verdict", "PARTIAL").upper()))

    out = []
    w = out.append
    if ver >= 5:
        w(f"# Vision Fidelity Ledger — v{ver} ({date}) — MILESTONE M1 re-run")
        w("")
        w(f"**Supersedes v{ver - 1} as the current assessment.** v{ver - 1} is kept whole at "
          f"`VISION_FIDELITY_LEDGER_v{ver - 1}.md` (its")
        w("Tier-1 entries are the ones P1.17 closed and the register rows cite), as v3 is at `VISION_FIDELITY_LEDGER_v3.md`.")
        w("This edition re-measures the product after P1.17, the second truth pass, as the M1 line requires — the Tier-1")
        w(f"count is measured again, never declared: a fresh six-region assessment against HEAD `{head}` (port :{port},")
    if v4 and ver < 5:
        w(f"# Vision Fidelity Ledger — v4 ({date}) — MILESTONE M1")
        w("")
        w("**Supersedes v3 (2026-09-05, baseline `06c51109`) as the current assessment.** v3 is kept whole at")
        w("`VISION_FIDELITY_LEDGER_v3.md` because prompt v11's `<ledger>` and `<delivery_plan>` cite its entries by")
        w("region.index and its status lines record how Phase P1 closed each one. This edition is the phase-boundary")
        w("re-run the plan's verification rule V6 requires (MILESTONE M1: after P1.1–P1.16, 'fidelity workflow re-run →")
        w(f"Tier-1 count 0'): a fresh six-region assessment against a backend booted from HEAD `{head}` (port :{port},")
    if v4:
        w("single-user mode, `AI_DISABLE_LOCAL=1`). Under that flag the gateway routes every model call to the")
        w("deterministic native floor — the configuration CI runs and the one any machine without a local model gets")
        w("(it is NOT the shipped default: with the flag unset and Ollama discoverable, the gateway serves from the")
        w("local model). What IS assessable on the floor is whether every floor-served surface discloses it.")
        w("")
        w("**Tiers.** Each finding carries the tier the refuter stands behind — 1: a TRUTH DEFECT (a reached surface")
        w("tells the user something untrue, fabricates a figure, or certifies what it could not assess); 2: an")
        w("INVISIBLE SHORTFALL (partial, and the surface does not say so); 3: a CAPABILITY GAP that is disclosed or")
        w("not reached. DELIVERED entries carry no tier.")
        w("")
    else:
        w(f"# Vision Fidelity Ledger — v3 ({date})")
        w("")
        w(f"**Supersedes v2 (2026-09-02, baseline `d937dd37`) in full.** v2 predated W435–W445 — eleven")
        w("workstreams including the whole W437–W444 reach campaign — and prompt v11 said to weigh it")
        w(f"accordingly. This edition is regenerated from a fresh six-region assessment against a backend")
        w(f"booted from HEAD `{head}` (port :{port}, single-user mode, `AI_DISABLE_LOCAL=1`). Under that flag the")
        w("gateway routes every model call to the deterministic native floor — the configuration CI runs and")
        w("the one any machine without a local model gets (it is NOT the shipped default: with the flag unset")
        w("and Ollama discoverable, the gateway serves from the local model). What IS assessable on the floor")
        w("is whether every floor-served surface discloses it. One caveat the audit itself found (R3.0/R4.0):")
        w("a surface that bypasses the gateway — the v138 AI-CEO chat — reached the host's Ollama directly and")
        w("returned real local-model prose during this audit, so 'the floor served every call' is true of the")
        w("gateway path, not of every route.")
        w("")
    w("## How this document was generated — and what that means for reading it")
    w("")
    w("Six assessors ran one vision region each against the booted HEAD, explicitly barred from three")
    w("sources: the vision's own §16, the previous edition of this ledger, and `AUTONOMOUS_PROGRESS.md`")
    w("(a record of intent, not proof). They executed routes, read handlers and components, and counted")
    per_region = Counter(x[0] for x in rows)
    #  W652 - the cap is what the RUN was given, read from the record. A record that carries none is an earlier
    #  run, and every earlier run was capped at ten. Regions disagreeing is a broken record, not something to average.
    _caps = {int(r["cap"]) for r in (by_key or {}).values() if isinstance(r.get("cap"), (int, float))}
    if len(_caps) > 1:
        raise SystemExit(f"REFUSED: the regions of this record carry different caps ({sorted(_caps)})")
    _cap_n = _caps.pop() if _caps else 10
    if v4 and any(n < _cap_n for n in per_region.values()):
        w(f"stores. The ASSESSMENT was capped at {_cap_n} findings per region, most consequential first; the regions returned")
        w(f"{', '.join(f'{k} {per_region.get(k, 0)}' for k in ORDER)} — a region under the cap ran out of consequential gaps, one")
        w("at the cap may have more. **Every finding was then attacked by an independent")
    else:
        w(f"stores. The ASSESSMENT was capped at {_cap_n} findings per region, most consequential first — and every")
        w(f"region returned exactly {_cap_n}, so **{total} is the size of the cap, not the size of the gap**; what a region")
        w("found beyond its cap is not in this ledger. **Every finding was then attacked by an independent")
    w("refuter instructed to default to refuted** (v2 refuted six per region), who had to reproduce the gap (execute the")
    w("route, read the code, count the store) before letting it stand, and who was told to correct the")
    w("verdict UP or DOWN when the assessor had it wrong.")
    w("")
    w("Reading rules that follow from the method:")
    w("")
    w("1. **DELIVERED is understated by construction.** Assessors were told their job was the gap that")
    w("   remains, but to report DELIVERED where they verified it. Read the DELIVERED entries as the")
    w("   floor of what works, not the ceiling.")
    #  COMPUTED, NOT TYPED: a finding with no verdict is rendered "NOT individually refuted" below
    w((f"2. **Every one of the {total} findings was individually refuted.**" if not hows["unrefuted"] else
       f"2. **{total - hows['unrefuted']} of the {total} findings were individually refuted; {hows['unrefuted']} "
       f"carry no verdict** and are marked NOT individually refuted below.") + " The refuters reproduced")
    w(f"   {hows['survived']} as stated and overturned {hows['refuted'] + hows['corrected'] + hows['escalated']} — {refuted_down} moved to a")
    w(f"   HARSHER verdict (a DELIVERED claim that was not), {refuted_up} to a MILDER one (a STUB that was real")
    w("   machinery with an undisclosed shortfall). The verdict in each heading is the one the REFUTER")
    w("   stands behind; the assessor's original is shown where it differs.")
    # W572 — AND THE TIER, SEPARATELY, BECAUSE THAT IS THE AXIS M1 IS SCORED ON. Reporting only
    # the verdict said "0 moved to a HARSHER verdict" in an edition where FOUR findings were
    # escalated into tier 1: a refuter can tighten the tier while leaving the verdict alone, and in
    # that edition two of those four even had their verdict INDEX rise, so they counted as milder.
    # EVERY FIGURE IN THE SENTENCE IS COMPUTED, including that last one — see tier_into_1_read_milder.
    w(f"2a. **And on the TIER, which is the axis M1 is scored on:** {tier_harsher} finding(s)"
      f" were made HARSHER by the refuter and {tier_milder} milder, with"
      f" **{tier_into_1} escalated INTO tier 1** — the M1 measure itself. A refuter can tighten"
      f" a tier while leaving the verdict untouched, and reporting only the verdict hid that:"
      f" {tier_into_1_read_milder} of the escalations into tier 1 had the verdict axis call them"
      f" MILDER.")
    w("3. **The floor is the environment.** A finding that says 'floor scaffold reached the user' is")
    w("   not a complaint that no model ran — it is a finding that the surface did not SAY so, or")
    w("   certified what it could not assess. That is the §15 principle-6 line, and it binds.")
    w("4. **Refuters reproduced with their OWN inputs.** Several verdicts below carry evidence from a")
    w("   second journey, VSB, change-record or transfer the refuter created on the live backend —")
    w("   a finding that reproduces under a second, independently chosen input is stronger evidence")
    w("   than one observation.")
    w("")
    w("## Summary")
    w("")
    w("| standing verdict (after refutation) | count | as assessed |")
    w("|---|---|---|")
    for vname in VERDICTS:
        w(f"| {vname} | {stands.get(vname, 0)} | {assessed.get(vname, 0)} |")
    w(f"| **total** | **{total}** | **{total}** |")
    w("")
    if v4:
        w("Standing tiers (non-DELIVERED entries, the tier the refuter stands behind):")
        w("")
        w("| tier | count | meaning |")
        w("|---|---|---|")
        w(f"| **1** | **{tiers.get(1, 0)}** | truth defect on a reached surface — the M1 measure (target 0) |")
        w(f"| 2 | {tiers.get(2, 0)} | invisible shortfall (Phase P2's tier) |")
        w(f"| 3 | {tiers.get(3, 0)} | disclosed or unreached capability gap (Phase P3/P4) |")
        if tiers.get(None):
            w(f"| — | {tiers.get(None)} | no tier recorded |")
        w("")
    if ver >= 18:
        w("Standing findings by defect class (as each refuter stated it; the classes of assessment section 21):")
        w("")
        w("| class | count |")
        w("|---|---|")
        for _c in list(DEFECT_CLASSES) + sorted(c for c in classes if c not in DEFECT_CLASSES):
            w(f"| {_c} | {classes.get(_c, 0)} |")
        w("")
    w("Per region:")
    w("")
    #  W639 (FU-602) — THE CAP COLUMN IS THE ASSESSOR'S OWN FLAG. The instrument requires `hit_the_cap` of
    #  every region and this renderer never read it: "at the cap" was inferred from a count of ten. A region
    #  that says it stopped with more behind it has not been fully listed, so a zero there is a zero among
    #  its ten worst. An absent flag is "not recorded", never "no".
    def _cap(k):
        flag = (by_key.get(k) or {}).get("hit_the_cap")
        return "YES" if flag is True else "no" if flag is False else "not recorded"

    w("| region | sections | findings | cap reached | STUB | MISSING | DOC_OVERCLAIM | API_ONLY | PARTIAL | DELIVERED |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for k in ORDER:
        rr = [x for x in rows if x[0] == k]
        if not rr:
            continue
        c = Counter(x[4] for x in rr)
        w(f"| {k} | {REGION_TITLES[k].split(' — ')[0]} | {len(rr)} | {_cap(k)} | "
          + " | ".join(str(c.get(v, 0)) for v in VERDICTS) + " |")
    w("")
    _capped = [k for k in ORDER if (by_key.get(k) or {}).get("hit_the_cap") is True]
    _unrecorded = [k for k in ORDER if k in by_key and not isinstance(by_key[k].get("hit_the_cap"), bool)]
    if _capped:
        w(f"**Coverage: INCOMPLETE in {len(_capped)} of {len([k for k in ORDER if k in by_key])} regions** "
          f"({', '.join(_capped)}). Each of these assessors reported stopping at the cap with findings left "
          f"unlisted, so a tier count for those regions is a count of the {_cap_n} most consequential, not of all. "
          "A run with any region at the cap does not count toward a milestone's two consecutive zero runs.")
    elif _unrecorded:
        w(f"**Coverage: NOT STATED** — {', '.join(_unrecorded)} carried no cap flag, so whether those regions "
          "were fully listed is unknown.")
    else:
        w("**Coverage: no region reported reaching the cap** — every assessor listed all it found. This is "
          "the assessor's statement about its own list, not a census of surfaces.")
    w("")
    w("The distilled, actionable form of the surviving gaps is **prompt v11 rev 2's `<ledger>` and")
    w("`<delivery_plan>`** (`docs/FABLE_DELIVERY_PROMPT.md`). This document is the evidence base behind")
    w("them: every `<ledger>` item cites the entries here it rests on by region.index, and every plan")
    w("workstream carries the region.index entries it closes (or says it rests on another instrument —")
    w("the reach audit for the scatter, the Owner's hand for P4).")
    w("")
    w("---")
    for k in ORDER:
        r = by_key.get(k)
        if not r:
            continue
        w("")
        w(f"## {k} — {REGION_TITLES[k]}")
        w("")
        if r.get("summary"):
            w(f"**Assessor's region summary:** {clip(r['summary'], 2400)}")
            w("")
        for (kk, i, f, v, sv, how) in [x for x in rows if x[0] == k]:
            key = f"{k}.{i}"
            av = f.get("verdict", "?").upper()
            tag = f" *(assessed {av})*" if sv != av else ""
            if v4 and sv != "DELIVERED":
                st = standing_tier(f, v)
                at = f.get("tier")
                if how == "refuted":
                    #  W636 — no standing, so no bare tier tag: the table does not count this finding and
                    #  the heading must not look as if it does.
                    tag += f" · *(refuted — assessed tier {at if at is not None else '?'}, not counted)*"
                else:
                    tag += f" · tier {st if st is not None else '?'}" + (f" *(assessed tier {at})*" if v and v.get("corrected_tier") not in (None, at) else "")
            #  W572 — A NAMELESS FINDING IS NOT WRITEABLE. The first v6 draft rendered all 60 headings
            #  as "### R1.0 ·  — **DOC_OVERCLAIM**" because the caller's field was `title` and this
            #  reads `section`; `.get(..., '')` turned a lost field into blank prose instead of an
            #  error, and the summary counts were all correct, so nothing else looked wrong. The
            #  heading is the only handle a register row or a reader has on a finding.
            _section = (f.get("section") or "").strip()
            if not _section:
                raise SystemExit(
                    f"REFUSING TO WRITE: finding {k}.{i} has no `section`, so its heading would be "
                    f"blank and the finding unnameable. The renderer's contract is `section` (the "
                    f"finding's one-line title) — check the caller is not supplying it under "
                    f"another key, e.g. `title`. Keys present: {sorted(f)}")
            w(f"### {k}.{i} · {_section} — **{sv}**{tag}")
            w("")
            if f.get("severity"):
                w(f"- **severity (assessor):** {clip(f['severity'], 200)}")
            if f.get("why_this_tier"):
                #  W572 — THE ASSESSOR'S TIER ARGUMENT, which is the only place the ledger says WHY a
                #  finding sits in the bucket M1 is scored on. It had nowhere to go, so the M1 re-run
                #  carried 52 such arguments into a transform that dropped them.
                w(f"- **why it is this tier (assessor):** {clip(f['why_this_tier'], 900)}")
            w(f"- **claim:** {clip(f.get('vision_claim'), 600)}")
            w(f"- **observed:** {clip(f.get('observed'), 1400)}")
            w(f"- **evidence:** {clip(f.get('evidence'), 900)}")
            if f.get("disclosed_to_user"):
                w(f"- **disclosed to the user:** {clip(f['disclosed_to_user'], 400)}")
            if v is None:
                w("- **refutation:** NOT individually refuted — treat as a lead, not settled")
            elif how == "escalated":
                w(f"- **refutation: REFUTED AS TOO KIND — reproduced, and the tier RAISED {f.get('tier')} → "
                  f"{standing_tier(f, v)}; it stands at the raised tier.** {clip(v.get('reason'), 1400)}")
            elif how == "refuted":
                w(f"- **refutation: REFUTED — corrected to {sv}.** {clip(v.get('reason'), 1400)}")
            elif how == "corrected":
                w(f"- **refutation: STOOD, verdict CORRECTED {av} → {sv}.** {clip(v.get('reason'), 1400)}")
            else:
                w(f"- **refutation: SURVIVED** (reproduced by the refuter). {clip(v.get('reason'), 1200)}")
            if v is not None and v.get("evidence"):
                w(f"- **refuter's evidence:** {clip(v['evidence'], 900)}")
            if f.get("smallest_honest_fix"):
                label = ("residual lead (assessor's note on a DELIVERED entry — a lead, not a defect)" if sv == "DELIVERED"
                         else "smallest honest fix (assessor's proposal — a lead, not a decision)")
                w(f"- **{label}:** {clip(f['smallest_honest_fix'], 700)}")
            if not v4 and key in STATUS:          # the STATUS and ERRATA maps belong to v3's entries only
                w(f"- **status now:** {STATUS[key]}")
            if not v4 and key in ERRATA:
                w(f"- **erratum (W448, verified against the code):** {ERRATA[key]}")
            w("")
        w("---")
    w("")
    #  FU-1002 - WHAT THE AGENTS LEFT BEHIND, AND WHAT THEY SAW OUTSIDE THEIR FINDINGS: candidates, not findings. The
    #  round that lands this edition reads each one and files a register row or says why it is none.
    if ver >= 18:
        w("## Residue and side observations — candidates for the register, not findings")
        w("")
        _any = False
        for k in ORDER:
            r = by_key.get(k) or {}
            for who, notes in (("assessor", r.get("residue") or []), ("refuter", r.get("refuter_residue") or [])):
                for n in notes:
                    _any = True
                    w(f"- **{k} ({who}):** {clip(str(n))}")
        if not _any:
            w("No agent recorded any residue or side observation.")
        w("")
    if _census is not None:
        _routes = sorted(set(_census.get("routes") or []))
        _pages = [p for p in (_census.get("pages") or []) if isinstance(p, dict) and p.get("component")]
        _cov = coverage(regions, _census)          # W664 - one function, shared with audit_unexercised.py
        _hit_r, _miss_r, _stray_r = _cov["routes_exercised"], _cov["routes_not_exercised"], _cov["routes_stray"]
        _hit_p, _miss_p = _cov["pages_exercised"], _cov["pages_not_exercised"]
        _unlisted = sum(int(r.get("unlisted_findings") or 0) for r in regions)
        w("## Coverage — what this run exercised, against a census computed from the tree")
        w("")
        w("| surface | in the census | exercised by at least one assessor | not exercised |")
        w("|---|---|---|---|")
        w(f"| API routes | {len(_routes)} | {len(_hit_r)} | {len(_miss_r)} |")
        w(f"| pages | {len(_pages)} | {len(_hit_p)} | {len(_miss_p)} |")
        w("")
        w(f"Findings the assessors found and could NOT list under the cap: **{_unlisted}**.")
        w("")
        w("*Limits of this table: \"exercised\" is each assessor's own statement of what it called or opened; the "
          "refuters did not check it. A page counts as exercised only when an assessor named the file of its "
          "top-level component, so a page whose work is in child components can read as not exercised. A surface "
          "not exercised is NOT a clean surface.*")
        w("")
        #  W664 (Owner ruling 2026-10-10) - WAS THIS RUN POINTED, AND DID IT GO WHERE IT WAS POINTED? Computed
        #  from the record: a run that was handed a direction and ignored it says so here.
        _dir = next((r.get("directed") for r in regions if isinstance(r.get("directed"), dict)), None)
        if _dir:
            _dr = [str(x) for x in (_dir.get("routes") or [])]
            _dp = [str(x) for x in (_dir.get("pages") or [])]
            _got_r = [x for x in _dr if x in set(_hit_r)]
            _got_p = [c for c in _dp if c in {p["component"] for p in _hit_p}]
            _from = str(_dir.get("from") or "source not stated")
            w(f"**This run was POINTED at what an earlier run did not exercise** ({_from}): "
              f"{len(_dr)} API routes and {len(_dp)} pages. Of those it exercised "
              f"**{len(_got_r)} routes and {len(_got_p)} pages**; the rest are in the lists below with every other "
              f"surface this run did not reach. Being pointed is not being covered.")
        else:
            w("This run was NOT pointed at the surfaces an earlier run left unexercised: its assessors chose what "
              "to exercise from their region briefs alone.")
        w("")
        if _stray_r:
            w(f"**Claimed but not in the census ({len(_stray_r)})** — not counted above; an assessor's path that "
              "matches no registered route (a filled-in id, a typo, or a route that does not exist):")
            w("")
            for x in _stray_r[:60]:
                w(f"- `{x}`")
            if len(_stray_r) > 60:
                w(f"- … and {len(_stray_r) - 60} more")
            w("")
        w(f"**Pages not exercised ({len(_miss_p)}):** "
          + (", ".join(f"`{p['path']}` ({p['component']})" for p in _miss_p) or "none") + ".")
        w("")
        w(f"**API routes not exercised ({len(_miss_r)}):**")
        w("")
        for x in _miss_r:
            w(f"- `{x}`")
        w("")
        if _census.get("excluded"):
            w(f"Excluded from the census, with the reason: "
              + "; ".join(f"`{e.get('surface')}` ({e.get('reason')})" for e in _census["excluded"][:40]) + ".")
            w("")
    w(f"*Regenerated by {round_name} from the audit workflow's journal" + (" (status lines added from W449 onward)" if not v4 else "") + ". Every entry above is an observation against")
    w("the booted HEAD named in the header — routes executed, handlers and components read, stores counted —")
    w("not a claim read from another document. No browser was driven: statements about what a user SEES")
    w("(a chip's colour, a tab's default, a rendered badge) are reasoned from the component source, and the")
    w("assessors and refuters say so where it matters.*")
    import os
    eol = (chr(13) + chr(10)) if (os.path.exists(dst) and (chr(13) + chr(10)).encode() in open(dst, 'rb').read(4096)) else chr(10)
    open(dst, 'wb').write((eol.join(out) + eol).encode('utf-8'))
    print(f"wrote {dst} ({'CRLF' if len(eol) == 2 else 'LF'}): {total} findings; standing={dict(stands)}; hows={dict(hows)}; "
          f"up={refuted_up} down={refuted_down}; tiers={dict(tiers)}")


#  W1791 (M20; P5.22, FU-1086) - EDITION 18, THE FINAL AUDIT'S LEDGER, rendered from audit_completeness.py's joined
#  record: by slice, in each configuration (floor, local_model) or the reason one did not run; the census coverage by
#  slice; every finding with the verdict that stands; the agent counts beside the tier counts. Earlier editions are
#  never touched here (scripts/ledger_blobs.py holds them), and a region-shaped record (v7's) renders through main()
#  as before.
#    python scripts/render_fidelity_ledger.py edition18 RUN.json DST.md HEAD DATE [SLICES_WITH_SURFACES.json]
EDITION18_CONFIGURATIONS = ("floor", "local_model")


def calls_of(c):
    """G211 - how many calls the agents of a configuration were, from the auditors' scans: an assessor of a big slice is one agent in several."""
    n = sum((x.get("auditors") or {}).get("auditors") or 0 for x in c.get("parts") or [c])
    return f", in {n} call(s), a big slice being examined in parts" if n else ""


def launches_of(c):
    """G207 - the counted launches of a configuration: each part's, each void one with why (and DAMAGE, where that is why), and how many
    the ledger holds of other commits."""
    held = c.get("launches") if isinstance(c.get("launches"), dict) else {}
    others = [f"  - the launcher's ledger holds {held['other_commits']} counted launch(es) of other commits" + (
        f"; {held['torn_rows']} row(s) of it were torn, and the torn text is kept there" if held["torn_rows"] else "")] if held else []
    if "parts" not in c:
        return others
    rows = [(p["environment"], f"{len(p['slices'])} slice(s): {', '.join(p['slices'])}") for p in c["parts"]]
    rows += [(v["statement"], f"VOID, not counted: {clip('; '.join(map(str, v['reasons'])))}") for v in c["void"]]
    name = lambda p: f"part {p['part']} of {p['of']}" if p else "the whole run"                      # noqa: E731
    return [f"  - launch {s['launch_number']}, {name(s.get('part'))}: {said}" for s, said in sorted(rows, key=lambda x: x[0]["launch_number"])] + others


def launched_at(c, date):
    """G214 - up to when a calibration run was one this configuration's audit could rest on, and what that is: its launch (of several, the last
    that counts), or the edition's own day where the record does not say, or nothing."""
    held = [p.get("environment") for p in c["parts"]] if c.get("parts") else [c.get("environment")]
    times = [str(e["measured_at"]) for e in held if isinstance(e, dict) and e.get("measured_at")]
    if times and len(times) == len(held):
        return "last launch" if len(times) > 1 else "launch", max(times)
    return "day", date if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(date)) else None


def render_edition18(run, head, date, slices=None, checker=None, results=None):
    """The markdown of edition 18 (a list of lines). Refuses a record that is not the joined one, or holds no slice."""
    confs = run.get("configurations") if isinstance(run, dict) else None
    if not isinstance(confs, dict) or not any(isinstance(c, dict) and c.get("ran") and c.get("slices")
                                              for c in confs.values()):
        raise SystemExit("REFUSING TO WRITE: examined nothing - the joined record holds no configuration that ran a "
                         "slice, so there is no edition 18 to render.")
    if run.get("measured_commit") != head:
        raise SystemExit(f"REFUSING TO WRITE: the record measured {str(run.get('measured_commit'))[:12]}, not {head[:12]}")
    #  review 1 of M20: a configuration that ran is in edition 18 only as a counted run (the workflow's gate, then
    #  python scripts/audit_calibration.py check-run): an uncounted or uncalibrated run is never the final audit
    uncounted = sorted(n for n, c in confs.items()
                       if isinstance(c, dict) and c.get("ran") and c.get("counted") is not True)
    if uncounted:
        raise SystemExit("REFUSING TO WRITE: not a counted run - " + ", ".join(uncounted) + " ran without args.counted "
                         "true (calibrated first, then checked with scripts/audit_calibration.py check-run)")
    #  W2801 review 1: and only as a SEALED run (python scripts/audit_calibration.py seal): a configuration that ran
    #  with no configuration fingerprint, or one that is not its own digest, cannot have passed check-run, so it is
    #  never rendered as the final audit (the seal cannot be skipped on the way to the ledger)
    import pathlib
    _root = str(pathlib.Path(__file__).resolve().parents[1])
    if _root not in sys.path:
        sys.path.insert(0, _root)
    from scripts.audit_calibration import assessors_of, fingerprint_digest
    unsealed = sorted(n for n, c in confs.items() if isinstance(c, dict) and c.get("ran") and not (
        isinstance(c.get("fingerprint"), dict) and c["fingerprint"].get("digest")
        and fingerprint_digest(c["fingerprint"]) == c["fingerprint"].get("digest")))
    if unsealed:
        raise SystemExit("REFUSING TO WRITE: not a sealed run - " + ", ".join(unsealed) + " ran with no configuration "
                         "fingerprint that is its own digest (seal each record with scripts/audit_calibration.py seal, "
                         "then check it with check-run)")
    #  FU-2462 (merged round G02, W2805): and only a run check-run passes NOW: it is re-run here on each configuration
    #  that ran, against the calibration results file, and any reason it gives refuses (a sealed run whose fingerprint
    #  no calibration passed is never rendered as the final audit)
    import json as _json
    from scripts.audit_calibration import RESULTS, check_run, history
    _results = results if results is not None else _json.loads(RESULTS.read_text(encoding="utf-8"))
    if checker is None:
        checker = lambda c: check_run(c, _results)                      # noqa: E731
    refused = {n: checker(c) for n, c in confs.items() if isinstance(c, dict) and c.get("ran")}
    refused = {n: r for n, r in refused.items() if r}
    if refused:
        raise SystemExit("REFUSING TO WRITE: check-run refuses " + "; ".join(
            f"{n}: {', '.join(r[:3])}" for n, r in sorted(refused.items())))
    #  G207: one joined from parts is shown only when each part, and every launch left aside, is what it must be
    from scripts.audit_calibration import arabic_in
    from scripts.audit_completeness import not_reached
    if arabic_in(run):                                       # G210
        raise SystemExit("REFUSING TO WRITE: the run record holds Arabic script, and a run record never does")
    from scripts import audit_environments as ae
    in_parts = {n: c for n, c in confs.items() if isinstance(c, dict) and c.get("ran") and (
        any(k in c for k in ae.OF_PARTS) or "launch_number" in (c.get("environment") or {}))}
    bad = ae.run_problems({**run, "configurations": in_parts}) if in_parts else []
    if bad:
        raise SystemExit("REFUSING TO WRITE: " + "; ".join(bad[:5]))
    held ={s["id"]: s for s in ((slices or {}).get("slices") or [])}
    ids = list(held) or sorted({r.get("region") for c in confs.values() if isinstance(c, dict)
                                for r in c.get("slices") or []})
    out = [f"# Vision fidelity ledger, edition 18 — the final audit (P5.22), {date}", "",
           f"Measured at `{head}`, in two configurations: the native floor and the local model, each one run against a "
           "backend booted from that commit. Every slice of the census was given to the assessors and the refuter its own heading "
           "names, with no cap. Where several assessors read a slice, a fault more than one of them found is listed once for each.", ""]
    tiers, agents, ran_conf = Counter(), Counter(), []
    out += ["## The configurations", ""]
    for name in EDITION18_CONFIGURATIONS:
        c = confs.get(name)
        if not isinstance(c, dict):
            out.append(f"- **{name}**: NOT IN THE RECORD, and nothing says why")
        elif c.get("ran"):
            ran_conf.append(name)
            out.append(f"- **{name}**: ran, {len(c.get('slices') or [])} slice result(s)"
                       + (f"; counted at instrument `{str(c.get('instrument_digest'))[:12]}`" if c.get("counted") else ""))
            out += launches_of(c)
        else:
            out.append(f"- **{name}**: did not run — {clip(c.get('why_not')) or 'NO REASON GIVEN'}")
    out.append("")
    #  G213: what it took, so that a pass after several failures never reads like a first pass
    for name in ran_conf:
        what, until = launched_at(confs[name], date)
        out += [f"## What its calibration took, {name}", "",
                "Each kit is a code copy with faults put into it on purpose. A counted run is refused until the latest run of every kit has passed; "
                "a run that does not pass may be followed by a change of the instructions, of the kit or of the scorer's rules, and by another run. "
                "A run that gave no score left no entry, so it is not seen here, and dry runs are not counted. "
                + (f"Counted up to this audit's {what}, {until}: a run made after it is none that the audit rested on, and is told apart." if until else
                   "When this audit was launched is not recorded, so a run made after it may be among them."), ""]
        out += [f"- {clip(x)}" for x in history(_results, name, until=until, cut=what)] + [""]
    for sid in ids:
        h = held.get(sid) or {}
        out += [f"## Slice `{sid}`" + (f" — {clip(h.get('holds'))}" if h.get("holds") else ""), ""]
        for name in EDITION18_CONFIGURATIONS:
            c = confs.get(name) or {}
            if not c.get("ran"):
                out += [f"### {name}: did not run — {clip(c.get('why_not')) or 'NO REASON GIVEN'}", ""]
                continue
            got = [r for r in c.get("slices") or [] if r.get("region") == sid]
            if not got:
                out += [f"### {name}: NO RESULT for this slice (a slice the run did not return is a failed one)", ""]
                continue
            r = got[0]
            n_assess = assessors_of(r)
            n_refute = 1 if (r.get("verdicts") or r.get("findings")) and r.get("status") == "ok" else 0
            agents[name] += n_assess + n_refute
            se = r.get("surfaces_exercised") or {}
            ex_r, ex_f = set(se.get("routes") or []), {str(x).rsplit("/", 1)[-1] for x in se.get("files") or []}
            cov = ""
            if h:
                hr = h.get("routes") or []
                hp = h.get("pages") or []
                cov = (f"; coverage: {sum(1 for x in hr if x in ex_r)} of {len(hr)} route(s), "
                       f"{sum(1 for x in hp if any(str(x).split(' (')[-1].rstrip(')') in f for f in ex_f))} of "
                       f"{len(hp)} page(s) exercised")
            out += [f"### {name}: {r.get('status')}" + (f" — {clip(r.get('error'))}" if r.get("status") != "ok" else "")
                    + f"; {n_assess} assessor(s), {n_refute} refuter" + cov, ""]
            verdicts = {v.get("index"): v for v in r.get("verdicts") or []}
            for i, f in enumerate(r.get("findings") or []):
                v = verdicts.get(i)
                cv, how = standing(f, v)
                t = standing_tier(f, v)
                if how not in ("refuted",):
                    tiers[(name, t)] += 1
                out.append(f"- {clip(f.get('section'))} — **{cv}**, tier {t if t is not None else '?'} ({how})"
                           + (f" [assessor {f['assessor']}]" if f.get("assessor") else ""))
            if not (r.get("findings") or []):
                out.append("- no finding")
            for who, gone in sorted((r.get("checks_missing") or {}).items()):
                if gone:                                     # G210: said, and refusing nothing
                    out.append(f"- assessor {who} wrote no check of {len(gone)} surface(s): " + ", ".join(clip(x) for x in gone))
            for who, at in not_reached(r).items():
                out.append(f"- assessor {who} could not reach {len(at)} surface(s): " + ", ".join(clip(x) for x in at))
            out.append("")
    out += ["## The counts", ""]
    for name in ran_conf:
        by_t = {t: n for (c, t), n in tiers.items() if c == name}
        out.append(f"- {name}: " + ", ".join(f"tier {t}: {by_t[t]}" for t in sorted(by_t, key=lambda x: (x is None, x)))
                   + (", " if by_t else "") + f"standing findings {sum(by_t.values())}; agents {agents[name]} "
                   "(assessors and refuters)" + calls_of(confs[name]))
    out += ["", "*Rendered by scripts/render_fidelity_ledger.py edition18 from the joined run record "
            "(scripts/audit_completeness.py record). Every figure above is read from that record, and those of the calibration "
            "from docs/AUDIT_CALIBRATION_RESULTS.json.*"]
    return out


def edition18_main(src, dst, head, date, slices_path=None):
    run = json.load(open(src, encoding="utf-8"))
    sl = json.load(open(slices_path, encoding="utf-8")) if slices_path else None
    lines = render_edition18(run, head, date, sl)
    open(dst, "wb").write(("\n".join(lines) + "\n").encode("utf-8"))
    print(f"wrote {dst}: edition 18, {len(lines)} lines")


if __name__ == "__main__":
    if sys.argv[1:2] == ["edition18"]:
        edition18_main(*sys.argv[2:7])
        raise SystemExit(0)
    # argv: src.json dst.md head date [port] [version 3|4] [round]  — W474 renders v4 (tiers, no v3 status map)
    # W639 — an optional 8th argument: the surface census (scripts/audit_surface_census.py). Required from v14.
    main(*sys.argv[1:9])
