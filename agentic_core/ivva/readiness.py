"""IVVA'S HOLD-RELEASE PREPARATION (G122, P18.15; G125 merged in): per hold, what its release asks, the evidence held
now by class, the gaps and who acts on each; the 24 scholar items as review packs bound to a digest; and the release
manifest DRAFT for an exact clean commit. An ivva.check of the Release Readiness seat (ivva_release_readiness).

IVVA PREPARES. It never approves, releases, signs off, decides or closes (the Owner's decision 6 of 24 Dec 2026). Every
answer here reads the ONE holds register and the ONE release gate (agentic_core/holds.py: rows, the two lists, the
release matrix, hold_release_refusals) and the one evidence index's entries it is given; it keeps no second register
and writes no store. The gate is unchanged: a hold opens to the public only by the Owner's dated release, every item of
both lists signed off and the Owner's current manifest naming it (holds.released).

  build(...)            the readiness of every hold, and the scholar packs (docs/HOLD_READINESS.json is its render)
  manifest_draft(...)   which holds the gate would let the Owner name at a commit and which it refuses, with reasons;
                        the draft's fields validated by holds.manifest_fields (the one check the Owner's writer asks);
                        it signs nothing, writes nothing, and prints the Owner's own command
  release_claims(doc)   every place a document claims a release, an approval or a sign-off (render refuses any)

Who acts is always a ROLE from ROLES (the Owner, a roster scholar, the safeguarding lead, a solicitor, ...), never a
person's name. Release scopes A and B are withdrawn (decision 14): release is per hold. H25 (real money) is never in
this phase, H39 and H40 never to the public, and H69 restricted to the administrator and the QA roster: every pack and
every draft says so, and none of them is ever ready for the Owner or draftable.

This module imports no writer: not agentic_core.owner_records, not the row writer, not the evidence index's writer.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
from typing import Any, Dict, Iterable, List, Optional

from agentic_core import holds as H
from agentic_core.ivva import evidence as E

ROOT = pathlib.Path(__file__).resolve().parents[2]
SEAT = "ivva_release_readiness"
RENDER = ROOT / "docs" / "HOLD_READINESS.json"

#  who may act on a gap: roles only, never a person's name (G122 brief (1); P18.16's "the professional kind, never a name")
ROLES = ("the Owner", "a roster scholar", "the safeguarding lead", "a solicitor", "a medical device regulatory "
         "professional", "an EU regulatory professional", "a QA signatory", "a qualified person", "a named reviewer",
         "teachers", "moderators", "named translators", "a build round", "IVVA")
OWNER = "the Owner"

#  what is missing, by kind (wave4's draft row 4341's list, with the build itself and the item's own sign-off)
GAP_KINDS = ("a build", "a guard", "a counted run", "a reproduction", "a scholar's review", "a safeguarding review",
             "a professional's answer", "a named reviewer's review", "the Owner's record", "the Owner's sign-off of "
             "the item", "a roster scholar's sign-off of the item", "the Owner's dated release", "a manifest")

#  never in this phase, never to the public, restricted: fixed here, whatever the register file says (it can be edited)
RESTRICTED = {
    "H25": ("never in this phase", "real money: its own authorisation, never this phase; REAL_MONEY_ENABLED stays off "
                                   "and money is reviewed in virtual WST"),
    "H39": ("never to the public", "ATS's mode: administrators only; it opens at most for the Owner's review accounts"),
    "H40": ("never to the public", "what ATS can see: administrators only; it opens at most for the Owner's review "
                                   "accounts"),
    "H69": ("restricted", "the GMP panel: the administrator and the accounts bound on the QA roster only, never the "
                          "public"),
}
HELD = "held"

SAID = ("IVVA's preparation, information only: what each hold's release asks, the evidence held now and who acts on "
        "each gap. IVVA prepares and decides nothing; only the Owner releases a hold, by the Owner's own dated record "
        "and manifest, and the gate (agentic_core/holds.py) is unchanged.")
DRAFT_SAID = ("A DRAFT of a release manifest, for the Owner to read: it names which holds the gate would let the Owner "
              "name at this commit and which it refuses, and why. It signs nothing and records nothing; no hold is "
              "opened by it. Only the Owner's own command records a manifest, and a manifest alone opens nothing.")
NOTHING = "examined nothing"

#  a pack's or a draft's own words never assert these (P18.15 ACCEPT 2): quoted register text is marked as a quote
ASSERTED = re.compile(r"(?i)\b(approved|compliant|safe to release|signed off|certified|is released|are released|"
                      r"released to the public on|released on 20)\b")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


class NotRead(Exception):
    """A register, a list or the matrix could not be read whole: nothing is prepared (and nothing is ready)."""


# ── who acts, read from a condition's words ────────────────────────────────────────────────────────────────────
_WHO = (
    (r"scholar", "a roster scholar", "a scholar's review"),
    (r"safeguarding", "the safeguarding lead", "a safeguarding review"),
    (r"solicitor|\bdpia\b|\bhq9\b", "a solicitor", "a professional's answer"),
    (r"medical device", "a medical device regulatory professional", "a professional's answer"),
    (r"\beu regulatory\b", "an EU regulatory professional", "a professional's answer"),
    (r"qa signatory|qa roster", "a QA signatory", "a professional's answer"),
    (r"qualified person", "a qualified person", "a professional's answer"),
    (r"teacher", "teachers", "a named reviewer's review"),
    (r"moderator", "moderators", "a named reviewer's review"),
    (r"translator", "named translators", "a named reviewer's review"),
    (r"named lead|named reviewer|first stage's review|accessibility review|reviewed|read aloud", "a named reviewer",
     "a named reviewer's review"),
    (r"reviews? of [a-z]\d+|built|in the tree|guarded|fixed in the lock", "a build round", "a build"),
    (r"calibration|drill", "IVVA", "a counted run"),
)


def who_of(text: str) -> List[Dict[str, str]]:
    """The roles a condition's words name, each with the kind of gap it is; the Owner's record always among them."""
    t = (text or "").lower()
    out, seen = [], set()
    for pat, role, kind in _WHO:
        if re.search(pat, t) and (role, kind) not in seen:
            seen.add((role, kind))
            out.append({"who": role, "kind": kind})
    out.append({"who": OWNER, "kind": "the Owner's record"})
    return out


def _professional(row: Optional[dict]) -> str:
    p = str((row or {}).get("professional") or "").lower()
    if "medical device" in p:
        return "a medical device regulatory professional"
    if "eu regulatory" in p:
        return "an EU regulatory professional"
    if "solicitor" in p:
        return "a solicitor"
    return OWNER                                # "no professional": the Owner's own dated reading


# ── the evidence held now ──────────────────────────────────────────────────────────────────────────────────────
def _names(e: dict, hid: str) -> bool:
    return bool(re.search(rf"\b{hid}\b", f"{e.get('pointer') or ''} {e.get('says') or ''}"))


def evidence_of(hid: str, r: dict, index: Iterable[dict], root: pathlib.Path, commit: Optional[str]) -> List[dict]:
    """The hold's evidence by class (E0-E7, labels never scores): E0 the register's own words; E1 its check read in
    its site at the commit; and every current entry of the evidence index naming it, at the class it carries."""
    out = [{"class": "E0", "pointer": f"docs/HOLDS_REGISTER.json#{hid}", "commit": commit,
            "says": "the holds register says it is " + ("built" if r.get("built") is True else "not built")
                    + " and held from the public"}]
    site = r.get("site") if isinstance(r.get("site"), dict) else {}
    f, check = site.get("file"), site.get("check")
    if isinstance(f, str) and isinstance(check, str) and check:
        p = root / f
        try:
            found = p.is_file() and check in p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            found = False
        if found:
            out.append({"class": "E1", "pointer": f, "commit": commit,
                        "says": "the hold's check is read in its site (inspection at the commit)"})
    for e in index or []:
        if isinstance(e, dict) and e.get("class") in H_CLASSES and _names(e, hid):
            out.append({"class": e["class"], "pointer": str(e.get("pointer")), "commit": commit,
                        "says": str(e.get("says") or "")[:200], "index_id": e.get("id")})
    return out


H_CLASSES = E.CLASSES                       # IVVA's evidence words (scripts/evidence_index.py CLASSES), not retyped


def _top(evidence: List[dict]) -> str:
    return max((e["class"] for e in evidence), default="E0")


# ── one hold's readiness ───────────────────────────────────────────────────────────────────────────────────────
def _item_view(i: dict, gates: Optional[set], hid: str, matrix: dict, scholar: bool) -> dict:
    row = next((x for x in matrix.values() if isinstance(x, dict) and x.get("release_item") == i.get("what")), None)
    who = who_of(str(i.get("condition") or i.get("review") or ""))
    if i.get("kind") == "regulatory":
        who = [{"who": _professional(row), "kind": "a professional's answer"}] + who
    if i.get("kind") == "supply_chain":
        who = [{"who": "a build round", "kind": "a build"}] + who
    if i.get("built") is False:
        who = [{"who": "a build round", "kind": "a build"}] + who
    who.append({"who": "a roster scholar" if scholar else OWNER,
                "kind": "a roster scholar's sign-off of the item" if scholar else "the Owner's sign-off of the item"})
    dedup, seen = [], set()
    for w in who:
        k = (w["who"], w["kind"])
        if k not in seen:
            seen.add(k)
            dedup.append(w)
    return {"list": "the scholar review list" if scholar else "the list before public release", "what": i["what"],
            "status": i.get("status"), "gates": "every hold" if gates is None else "this hold",
            "row": row.get("id") if isinstance(row, dict) else None,
            "who": sorted({w["who"] for w in dedup}, key=ROLES.index),
            "gap_kinds": sorted({w["kind"] for w in dedup}, key=GAP_KINDS.index)}


def hold_readiness(hid: str, r: dict, items: List[tuple], matrix: dict, index: Iterable[dict], root: pathlib.Path,
                   commit: Optional[str], refusals: List[str], common: Iterable[str] = ()) -> dict:
    """One hold's pack: its condition, its list items, its evidence by class, its gaps (each with who acts and whether
    it blocks the Owner's release) and ready_for_owner, True only when no item is open on it and every blocking gap
    left is the Owner's own record (P18.15 ACCEPT 1: an open item means never ready_for_owner)."""
    phase, phase_why = RESTRICTED.get(hid, (HELD, ""))
    evidence = evidence_of(hid, r, index, root, commit)
    mine = []
    for i, gates, scholar in items:
        if gates is None or hid in gates:
            mine.append(_item_view(i, gates, hid, matrix, scholar))
    gaps = []
    if r.get("built") is not True:
        gaps.append({"kind": "a build", "for": "the hold is not built", "who": ["a build round"], "blocks": True})
    own = who_of(str(r.get("opens_to_the_public_when") or ""))
    #  the hold's own condition is carried by its item on the lists (the gate reads that item): shown, not counted twice
    #  quoted whole: a pack's quote of the register is the register's exact words (G122 review 2: H53's was cut)
    gaps.append({"kind": "the hold's own condition", "for": str(r.get("opens_to_the_public_when") or ""),
                 "who": sorted({w["who"] for w in own}, key=ROLES.index), "blocks": False,
                 "said": "carried by its item on the lists before public release, which the gate reads"})
    for it in mine:
        if it["status"] != H.SIGNED_OFF and it["gates"] == "this hold":
            gaps.append({"kind": "an open item", "for": it["what"], "who": list(it["who"]), "blocks": True,
                         "gates": it["gates"]})
    every = [it for it in mine if it["status"] != H.SIGNED_OFF and it["gates"] == "every hold"]
    if every:
        gaps.append({"kind": "the items open on every hold", "for": f"{len(every)} item(s) that gate every hold (the "
                     "readiness summary lists them)", "who": sorted({w for it in every for w in it["who"]},
                                                                     key=ROLES.index), "blocks": True,
                     "gates": "every hold"})
    classes = {e["class"] for e in evidence}
    for cls, kind, who in (("E2", "a guard", ["a build round", "IVVA"]),
                           ("E3", "a counted run", [OWNER, "IVVA"]),
                           ("E4", "a reproduction", [OWNER, "IVVA"])):
        if not any(c >= cls for c in classes):
            gaps.append({"kind": kind, "for": f"no evidence at {cls} or above names this hold", "who": who,
                         "blocks": False})
    gaps.append({"kind": "the Owner's dated release", "for": "released_on is not recorded", "who": [OWNER],
                 "blocks": True})
    gaps.append({"kind": "a manifest", "for": "no current manifest of the Owner's names it for this build",
                 "who": [OWNER], "blocks": True})
    if phase != HELD:
        gaps.insert(0, {"kind": "the Owner's record", "for": f"{phase}: {phase_why}", "who": [OWNER], "blocks": True})
    open_items = [it for it in mine if it["status"] != H.SIGNED_OFF]
    ready = (phase == HELD and r.get("built") is True and not open_items and not refusals
             and all(set(g["who"]) <= {OWNER} for g in gaps if g["blocks"]))
    return {"id": hid, "what": r.get("what"), "phase": phase, "phase_why": phase_why, "built": r.get("built") is True,
            "condition": r.get("opens_to_the_public_when"),
            "items": [it for it in mine if it["gates"] == "this hold"],
            "open_items": {"this hold": sum(1 for it in open_items if it["gates"] == "this hold"),
                           "every hold": sum(1 for it in open_items if it["gates"] == "every hold")},
            "evidence": evidence, "top_class": _top(evidence), "gaps": gaps,
            "gate_says": [w for w in refusals if w not in set(common)], "gate_refuses": bool(refusals),
            "requests": [], "ready_for_owner": bool(ready), "state": "held",
            "acts": "IVVA prepares this pack; only the Owner releases a hold"}


def request_ids(packs: List[dict], matrix: dict) -> Dict[str, List[str]]:
    """G136a (FU-3246) - each hold's outside-review question ids (G124, agentic_core/ivva/outside_review.py), the
    questions whose `unblocks` names it (or every hold). They are derived from the SAME inputs this render reads (the
    matrix's rows and these packs, in memory): neither the rendered docs/assurance/REVIEW_REQUESTS.json nor a previous
    render of this file is read, so there is no cycle between the two renders (outside_review reads this render, never
    its requests). The touch census, the sources and the IP pack only add evidence and the IP questions, which unblock
    no hold, so they are not read here."""
    from agentic_core.ivva import outside_review as OR     # imported here: outside_review imports this module
    t = {"register": {"rows": list(matrix.values())}, "touch": {}, "sources": {}, "ip": {},
         "readiness": {"holds": packs}}
    qs, _in_house = OR.questions(t)
    every = [p["id"] for p in packs]
    out: Dict[str, List[str]] = {}
    for q in qs:
        hs = (q.get("unblocks") or {}).get("holds")
        for h in (every if hs == "every" else hs or []):
            out.setdefault(h, []).append(q["id"])
    return {h: sorted(set(v)) for h, v in out.items()}


# ── the scholar items as review packs bound to a digest ────────────────────────────────────────────────────────
SCHOLAR_KEYS = ("what", "where", "review", "hold_ids", "built", "stays_held")


def scholar_pack(n: int, i: dict) -> dict:
    """The exact text a roster scholar reviews (the item's own words, canonical) and its sha256. Its state is the
    list's; a roster scholar's own recorded sign-off alone changes it, and no AI ever does."""
    text = json.dumps({k: i.get(k) for k in SCHOLAR_KEYS}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return {"id": f"SR{n:02d}", "what": i.get("what"), "hold_ids": list(i.get("hold_ids") or []),
            "text": text, "digest": hashlib.sha256(text.encode("utf-8")).hexdigest(), "status": i.get("status"),
            "who": ["a roster scholar"], "never_by": "an AI or a review account"}


# ── every hold ─────────────────────────────────────────────────────────────────────────────────────────────────
def read_tables() -> Dict[str, Any]:
    try:
        table = H.rows()
        scholar, other = H._items(H.SCHOLAR_LIST), H._items(H.RELEASE_LIST)
        matrix = H.matrix_rows()
    except Exception as e:                  # noqa: BLE001 - not read whole: nothing is prepared
        raise NotRead(f"the holds register, a release list or the matrix could not be read whole ({e.__class__.__name__}):"
                      f" {NOTHING}")
    if not table or not (scholar or other):
        raise NotRead(f"the holds register or the lists hold no row: {NOTHING}")
    return {"table": table, "scholar": scholar, "other": other, "matrix": matrix}


def build(index: Iterable[dict] = (), root: pathlib.Path = ROOT, commit: Optional[str] = None,
          tables: Optional[Dict[str, Any]] = None) -> dict:
    t = tables or read_tables()
    table, scholar, other, matrix = t["table"], t["scholar"], t["other"], t["matrix"]
    items = [(i, H.item_gates(i, table, matrix), True) for i in scholar] + \
            [(i, H.item_gates(i, table, matrix), False) for i in other]
    index = list(index or [])
    said = {hid: H.hold_release_refusals([hid]) for hid in table}
    common = sorted(set.intersection(*[set(v) for v in said.values()])) if said else []
    packs = [hold_readiness(hid, r, items, matrix, index, root, commit, said[hid], common) for hid, r in table.items()]
    asks = request_ids(packs, matrix)            # G136a (FU-3246) - the outside-review questions that unblock each
    for p in packs:
        p["requests"] = asks.get(p["id"], [])
    every = [_item_view(i, g, "", matrix, sch_) for i, g, sch_ in items if g is None]
    sch = [scholar_pack(n, i) for n, i in enumerate(scholar, 1)]
    doc = {"about": ("G122 (P18.15): IVVA's hold-release preparation, rendered by scripts/hold_readiness.py from the "
                     "holds register, the two lists, the release matrix and the evidence index. " + SAID),
           "seat": SEAT, "commit": commit,
           "commit_said": ("the commit each piece of evidence was read at" if commit else
                           "this render is of the tree it is committed in; `python scripts/hold_readiness.py show` "
                           "gives every piece of evidence at the exact commit"),
           "counts": {"holds": len(packs), "ready_for_owner": sum(1 for p in packs if p["ready_for_owner"]),
                      "restricted": sorted(RESTRICTED), "scholar_items": len(sch),
                      "below_E2": sum(1 for p in packs if p["top_class"] < "E2")},
           "roles": list(ROLES), "every_hold_items": every, "gate_says_every_hold": common, "holds": packs, "scholar_packs": sch, "released": [],
           "release_scopes": "withdrawn (decision 14): release is per hold"}
    problems = release_claims(doc) + person_problems(doc)
    if problems:
        raise ValueError("the preparation claims what IVVA never may: " + "; ".join(problems[:5]))
    return doc


# ── the manifest draft for an exact clean commit ───────────────────────────────────────────────────────────────
JURISDICTIONS = ["UK"]
DRAFT_CONFIGURATION = {"ENVIRONMENT": "production"}       # every protected switch unset: off
#  G170 review (FU-9332) - WHAT EVERY RELEASE KEEPS THAT NO HOLD'S CENSUS SAYS: an account, and the Law and Care pages,
#  which the core serves whichever holds are released. Without it the draft offered for the Owner's signature left these
#  out in silence. The same classes as scripts/touch_census.py PLACES (that script is not in the image; a guard compares
#  them). The gate itself compares no manifest's list with anything (FU-9332, open).
CORE_KEEPS = ("children", "criminal_matters", "family", "health", "identity_contact", "money")
CENSUS_MISSING = ("the hold has no census facts (its data classes) in the register, so a manifest could not say what "
                  "it touches")


def owner_command(commit: str) -> str:
    return ("python -m agentic_core.owner_records release-manifest release --manifest <the file you saved the draft's "
            "fields to, after reading and changing them> --attest manifest_read_whole=yes:<today's date>   "
            f"# the Owner's command on the machine, for commit {commit}; IVVA never runs it")


def manifest_draft(commit: str, readiness: Optional[dict] = None, tables: Optional[Dict[str, Any]] = None) -> dict:
    """Which holds the gate would let the Owner name in a manifest at this commit, and which it refuses, with the
    gate's own reasons and the phase; the draft's fields, when any hold is nameable, checked by holds.manifest_fields.
    Nothing here is a release: `released` is always empty and the Owner's command is printed, never run."""
    if not H._is_hex(commit, 40, 40):
        raise ValueError("a draft names the full 40-character commit id, in lower case")
    t = tables or read_tables()
    rd = readiness or build(commit=commit, tables=t)
    nameable, refused = [], []
    for p in rd["holds"]:
        why = []
        if p["phase"] != HELD:
            why.append(f"{p['phase']}: {p['phase_why']}")
        if not p["built"]:
            why.append("the hold is not built")
        why += (rd.get("gate_says_every_hold") or []) if p.get("gate_refuses") else []
        why += p["gate_says"]
        #  G122 review 1 - a hold with no census facts would leave the draft's data_classes short of what it touches
        #  (the gate refuses such a hold only while a scoped item is open): the draft never names it
        cen = (t["table"].get(p["id"]) or {}).get("census")
        if not (isinstance(cen, dict) and isinstance(cen.get("data_classes"), list)):
            why.append(CENSUS_MISSING)
        if p["open_items"]["this hold"] or p["open_items"]["every hold"]:
            why.append(f"{p['open_items']['this hold']} item(s) open on this hold and {p['open_items']['every hold']} "
                       "open on every hold")
        (refused if why else nameable).append({"hold": p["id"], "why": why} if why else
                                              {"hold": p["id"], "waits_for": ["the Owner's dated release",
                                                                              "the Owner's manifest"]})
    fields, valid, why_not = None, False, None
    if nameable:
        names = [n["hold"] for n in nameable]
        classes = sorted({c for h in names for c in (t["table"][h].get("census") or {}).get("data_classes") or []}
                         | set(CORE_KEEPS))
        fields = {"commit": commit, "configurations": [H.configuration_fingerprint(DRAFT_CONFIGURATION)],
                  "holds": names, "audience": H.AUDIENCE_PUBLIC, "jurisdictions": list(JURISDICTIONS),
                  "integrations": [], "data_classes": classes, "documents": []}
        try:
            fields = H.manifest_fields(fields)
            valid = True
        except ValueError as e:
            why_not = str(e)
    else:
        why_not = "the gate refuses every hold at this commit, so there is nothing for a manifest to name"
    doc = {"draft": True, "kind": "release-manifest draft", "commit": commit, "seat": SEAT, "said": DRAFT_SAID,
           "nameable": nameable, "refused": refused, "released": [], "signs": "nothing", "records": "nothing",
           "fields": fields, "fields_valid": valid, "fields_said": why_not,
           "configuration_said": ("the configuration fingerprint is of the protected switches all off and ENVIRONMENT "
                                  "production; the Owner reads the running build's own (holds.running_build) before "
                                  "recording"),
           "owner_command": owner_command(commit),
           "release_scopes": "withdrawn (decision 14): release is per hold"}
    problems = release_claims(doc) + person_problems(doc)
    if problems:
        raise ValueError("the draft claims what IVVA never may: " + "; ".join(problems[:5]))
    return doc


# ── what IVVA's documents never claim ──────────────────────────────────────────────────────────────────────────
_CLAIM_STATES = ("released", "approved", "signed off", "signed", "compliant", "safe to release")


def release_claims(doc: Any, at: str = "") -> List[str]:
    """Every place a document claims a release, an approval or a sign-off: a `released` that is not an empty list, a
    `ready_for_owner` or `state` saying released, approved or signed, and any H25, H39, H40 or H69 shown as ready or
    nameable. Empty when it claims none."""
    out = []
    if isinstance(doc, dict):
        for k, v in doc.items():
            here = f"{at}.{k}" if at else str(k)
            if k == "released" and v != []:
                out.append(f"{here} claims a release")
            elif k in ("state", "phase") and isinstance(v, str) and v.lower() in _CLAIM_STATES:
                out.append(f"{here} says {v}")
            elif k in ("is_released", "approved", "signed_off") and v:
                out.append(f"{here} is set")
            else:
                out += release_claims(v, here)
        hid = doc.get("id") or doc.get("hold")
        if hid in RESTRICTED and (doc.get("ready_for_owner") or ("waits_for" in doc and "why" not in doc)):
            out.append(f"{hid} is shown as releasable, and it is {RESTRICTED[hid][0]}")
        if hid in RESTRICTED and "phase" in doc and doc.get("phase") != RESTRICTED[hid][0]:
            out.append(f"{hid}'s phase is not {RESTRICTED[hid][0]}")
    elif isinstance(doc, list):
        for n, v in enumerate(doc):
            out += release_claims(v, f"{at}[{n}]")
    return out


def person_problems(doc: Any) -> List[str]:
    """Who acts is a role of ROLES, never a person; no e-mail address or IP address anywhere."""
    out = []
    blob = json.dumps(doc, ensure_ascii=False)
    if EMAIL.search(blob):
        out.append("an e-mail address")
    if [m for m in IPV4.findall(blob) if m not in ("127.0.0.1",)]:
        out.append("an IP address")

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "who":
                    for w in (v if isinstance(v, list) else [v]):
                        w = w.get("who") if isinstance(w, dict) else w
                        if w not in ROLES:
                            out.append(f"who acts is {str(w)[:40]!r}, not a role")
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(doc)
    return out


def own_words(md: str) -> List[str]:
    """A rendered pack's own lines (quoted register text, marked '> ', left out) that assert an approval, compliance,
    a safe release, a sign-off or a release (P18.15 ACCEPT 2)."""
    return [ln for ln in md.splitlines() if not ln.startswith(">") and ASSERTED.search(ln)]


# ── the Board's and the Chief's report: information only ───────────────────────────────────────────────────────
def report(path: pathlib.Path = RENDER) -> dict:
    """The rendered readiness, digested for the agency's reporting line (the Owner, the Board, the Chief
    Verification Officer): counts and each hold's line. Read-only; it offers no act (P18.15 ACCEPT 3). Raises NotRead."""
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        holds = d["holds"]
        assert isinstance(holds, list) and holds
    except Exception:                       # noqa: BLE001
        raise NotRead(f"the readiness render (docs/HOLD_READINESS.json) could not be read whole: {NOTHING}")
    return {"addressed_to": ["the Owner", "the Board", "the Chief Verification Officer"], "information_only": True,
            "acts": [], "said": SAID, "commit": H.running_commit(), "counts": d.get("counts"),
            "holds": [{"id": p.get("id"), "phase": p.get("phase"), "built": p.get("built"),
                       "ready_for_owner": p.get("ready_for_owner") is True, "top_class": p.get("top_class"),
                       "open_items": p.get("open_items"),
                       "who": sorted({w for g in p.get("gaps") or [] if g.get("blocks") for w in g.get("who") or []},
                                     key=lambda w: ROLES.index(w) if w in ROLES else len(ROLES))}
                      for p in holds],
            "released": [], "basis": "docs/HOLD_READINESS.json (scripts/hold_readiness.py render)"}
