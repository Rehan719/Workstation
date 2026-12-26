"""G121 (P18.14 clauses 1-2; chartered as wave 4b's touch census) - WHAT EACH REGULATORY ROW TOUCHES, AS DATA.

    python scripts/touch_census.py --check   # exit 1 with every problem; 2 when either register holds no row
    python scripts/touch_census.py write     # each row's holds and touches, its release item's words, the census
                                             # record and the release matrix, all from the holds' census facts

Before this round each row of docs/REGULATORY_APPLICABILITY.json said which holds it touches in prose (`touches`), and
the prose was stale: the Online Safety row named six user-to-user holds and missed H55, H58, H59, H64, H65 and H67.
Now each hold of docs/HOLDS_REGISTER.json carries its census facts (`census`: shares_between_people, data_classes and
activities, each true fact with its reason, read from what the hold does: its what, its routes and its release
condition), and each row's `holds` is DERIVED from them by the row's rule (RULES), with `every` for a row that touches
every hold (an outside person's data, a jurisdiction, or any part a child is likely to use) and `surfaces` for what no
hold holds. The row's `touches` and its release item's `holds` words are rendered from those fields.

THE RULES:
  (1) every hold has its census facts; a word in its own text that says it shares between people, is a child's,
      health, law, money or religious (DETECT) is either a fact of its census or declined with a reason (`not`);
  (2) each row's `holds` is exactly what its rule derives (a disagreeing hand edit is red), and never less than the
      prose of 24 Dec named (FLOOR): the census only ever ADDS touches;
  (3) each row's touches and its release item's words are the rendering. G123 (P18.14 clause 3, on the Owner's word,
      decision 1 of the wave 4 replan): a regulatory item whose row does not touch every hold names, as its hold_ids,
      the row's holds and every hold one of them gates (each hold's own items' hold_ids, to a fixed point: a hold that
      releases only with another is held with it), and no hold escapes a row that touches it (escapes(), asked of
      agentic_core/holds.py's own item_gates); an every-hold row's item, and every supply-chain and activation item,
      keeps hold_ids empty, so it still gates EVERY hold (B1, FU-2310);
  (4) an item of docs/BEFORE_PUBLIC_RELEASE.json that carries a hold's `what` says built as that hold does (H15);
  (5) a supply-chain item that names an npm package of docs/DEPENDENCY_AUDIT.json carries the audit's words
      (AUDIT_WORDS, G136a: one source); one whose words are not the audit's is a finding, with its row of
      docs/FOLLOWUPS.json (FINDINGS) when it has one; nothing is signed off or closed here: the sign-off is the Owner's;
  (6) docs/TOUCH_CENSUS.json and docs/RELEASE_MATRIX.md are this script's rendering, never edited by hand.
No rule here decides a legal question: a touch says a professional's answer is asked for that hold, never that an
obligation applies or does not. Nothing sets a switch, releases a hold or sends anything anywhere.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
HOLDS = DOCS / "HOLDS_REGISTER.json"
REGISTER = DOCS / "REGULATORY_APPLICABILITY.json"
RELEASE_LIST = DOCS / "BEFORE_PUBLIC_RELEASE.json"
SCHOLAR = DOCS / "SCHOLAR_REVIEW_LIST.json"
AUDIT = DOCS / "DEPENDENCY_AUDIT.json"
FOLLOWUPS = DOCS / "FOLLOWUPS.json"
CENSUS = DOCS / "TOUCH_CENSUS.json"
MATRIX = DOCS / "RELEASE_MATRIX.md"

SHARES = "shares_between_people"
DATA_CLASSES = ("religious", "health", "children", "recording", "location", "posted_words", "money")
ACTIVITIES = ("care", "law", "money:virtual-wst", "money:charging", "money:sale", "money:held-for-another",
              "money:investment", "money:real")
WHY_NEEDED = (SHARES, "religious", "health", "children") + ACTIVITIES    # a fact that drives a row says why
CENSUS_KEYS = (SHARES, "data_classes", "activities", "why", "not")
ROW_FIELDS = ("holds", "every", "surfaces", "basis")

#  Each row: the facts that put a hold in it. A row not here is a problem (a new row is placed by a round).
RULES: Dict[str, tuple] = {
    "uk-osa-user-to-user": (SHARES,),
    "uk-childrens-code": ("children",),
    "uk-dp-fee": (),
    "uk-dp-dpia": ("religious", "health", "children"),
    "uk-dp-complaints": (),
    "uk-care-intended-purpose": ("care", "health"),
    "uk-law-reserved": ("law",),
    "uk-money-simulated-wst": ("money:virtual-wst",),
    "uk-money-subscription": ("money:charging", "money:real"),
    "uk-money-marketplace": ("money:sale", "money:real"),
    "uk-money-custody": ("money:held-for-another", "money:real"),
    "uk-money-investment": ("money:investment", "money:real"),
    "uk-money-tokenisation": ("money:real",),
    "uk-money-swf": ("money:real",),
    "uk-incorporation-trigger-1": ("money:real", "money:charging", "money:sale"),
    "eu-ai-act": (),
    "eu-cyber-resilience": (),
    "uk-consumer-terms": (),        # G123 - the consumer row the core's gate names: any account under the terms
}
#  The rows that touch every hold: an outside person's data, a jurisdiction, any part a child is likely to use
EVERY = ("uk-childrens-code", "uk-dp-fee", "uk-dp-complaints", "eu-ai-act", "eu-cyber-resilience", "uk-consumer-terms")
#  What the prose of 24 Dec named (REGULATORY_APPLICABILITY.json before G121): the census never names less
FLOOR: Dict[str, tuple] = {
    "uk-osa-user-to-user": ("H11", "H12", "H14", "H28", "H32", "H44"),
    "uk-childrens-code": ("H01", "H02", "H03", "H17", "H24"),
    "uk-dp-dpia": ("H07",),
    "uk-care-intended-purpose": ("H07",),
    "uk-money-simulated-wst": ("H18", "H26", "H31", "H36", "H38"),
    "uk-money-subscription": ("H25",),
    "uk-money-marketplace": ("H25", "H38"),
    "uk-money-custody": ("H25",),
    "uk-money-investment": ("H20", "H25"),
    "uk-money-tokenisation": ("H25",),
    "uk-money-swf": ("H25",),
    "uk-incorporation-trigger-1": ("H25",),
}
#  A word in a hold's own text (what, routes, release condition) and the fact it asks about
DETECT: Dict[str, re.Pattern] = {
    "shares": re.compile(r"(?i)\b(circles?|channels?|boards?|(?-i:posts?)|messages?|moderat\w*|rsvp|events?|"
                         r"shar(?:e|ed|es|ing)|members?|institutions?|educators?|live|meetings?|translators?|"
                         r"listings?|screeners?|by people|guardian)\b"),
    "children": re.compile(r"(?i)\b(child\w*|guardian|under 13|parental)\b"),
    "health": re.compile(r"(?i)\b(wellbeing|health|clinical|medical|care)\b"),
    "law": re.compile(r"(?i)\b(law|legal|rights)\b"),
    "money": re.compile(r"(?i)\b(wst|pric\w*|pay|payments?|sale|donations?|donor|money|charg\w*|revenue|capital|"
                        r"funds?|marketplace|purchase|interest)\b"),
    "religious": re.compile(r"(?i)(qur|qep|scholar|\bduas?\b|ayat|tajwid|prayer|deeds|fitrah|religious|recitation|"
                            r"memoris|islam)"),
}
#  G137b (FU-3107; the Owner's ruling of 2026-12-25, "follow recommendations") - FOUR FIELDS OF EACH ROW, DRAFTED.
#  Each row carries its intended purpose, customer group, data classes and decision owner, each DRAFTED here from the
#  census and the platform's own records, with its status (DRAFTED) and the source it was drawn from; the Owner
#  confirms or corrects each in one pass (docs/OWNER_CONFIRM_REGULATORY_FIELDS.md, rendered here). Nothing here marks
#  a field confirmed: CONFIRMED stands only with the Owner's dated record (owner_record: kind, digest, on), made by a
#  person at their own session (agentic_core/holds.py confirm_field, owner_ids.person_refusal). The gate reads a field
#  only once confirmed (holds.confirmed_fields), and today it reads none: a drafted field changes no hold's answer.
PURPOSE_FIELDS = ("intended_purpose", "customer_group", "data_classes", "decision_owner")
DRAFTED = "drafted, awaiting the Owner's confirmation"
CONFIRMED = "confirmed by the Owner"
FIELD_KEYS = ("value", "status", "source")
CONFIRMED_KEYS = FIELD_KEYS + ("owner_record",)
CONFIRM_PAGE = DOCS / "OWNER_CONFIRM_REGULATORY_FIELDS.md"
#  What each row's activity is for, drawn from its activity and obligation class (the row's own words)
PURPOSE: Dict[str, str] = {
    "uk-osa-user-to-user": "to let adults share content with each other in circles, organisation channels, "
                           "Ask a Scholar by people and forums",
    "uk-childrens-code": "to offer the children's tools, and any part of the service a child is likely to use",
    "uk-dp-fee": "to keep and use the personal data of people other than the Owner, so they can hold an account",
    "uk-dp-dpia": "to keep a person's religious practice, health and children's records so the person's own tools work",
    "uk-dp-complaints": "to answer a person's data protection complaint",
    "uk-care-intended-purpose": "to give general wellbeing and care information and tools, and any clinical score",
    "uk-law-reserved": "to give legal information, guided steps and documents a person prepares for themselves",
    "uk-money-simulated-wst": "to let people use virtual WST, a simulated currency with no real value, inside the "
                              "platform",
    "uk-money-subscription": "to take a subscription through an established payment provider",
    "uk-money-marketplace": "to let one person buy another person's listing in the marketplace",
    "uk-money-custody": "to hold money for another person or entity",
    "uk-money-investment": "to describe an entity's capital, funds and returns as investment",
    "uk-money-tokenisation": "to record units or shares of an entity as tokens",
    "uk-money-swf": "to pool the platform's entities' funds in a sovereign wealth fund (proposed; not built)",
    "uk-incorporation-trigger-1": "to trade as a sole trader until the first trigger, then as a company",
    "eu-ai-act": "to offer the platform's AI features to an EU audience",
    "eu-cyber-resilience": "to offer the platform, a product with digital elements, to an EU audience",
    "uk-consumer-terms": "to let a person hold an account and use the platform's core under its terms, as a consumer",
}
PURPOSE_SOURCE = "the row's activity and obligation class (docs/REGULATORY_APPLICABILITY.json)"
CUSTOMER_SOURCE = ("the row's jurisdiction, and the adults-only launch with the children's tools held (decisions E1 "
                   "and E2, the basis of the row uk-childrens-code)")
DATA_SOURCE = ("the census's data classes (docs/HOLDS_REGISTER.json, each hold's census) of the holds the row touches"
               ", every hold for an every-hold row")
OWNER_ROLE = "the Owner, as the platform's operator, with the professional the row names advising"
OWNER_SOURCE = ("docs/REGULATORY_APPLICABILITY.json changed_by (a row's status moves only on the Owner's dated "
                "record) and the row's professional")


def customer_group(row: Dict[str, Any], classes: List[str]) -> str:
    j = row.get("jurisdiction")
    if j == "EU":
        base = "adults in the EU, only once the Owner's release manifest names an EU audience"
    else:
        base = f"adults (18 or over) in {'the UK' if j == 'UK' else j}"
    if "children" in classes or "children:online-safety" in (row.get("covers") or []):
        base += "; a child is not a customer while the children's tools are held (decision E1)"
    return base


def drafted_fields(row: Dict[str, Any], holds: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """The four fields as drafted for one row, from the census and the platform's own records."""
    rid = row.get("id")
    touched = holds if rid in EVERY else [h for h in holds if h.get("id") in set(row.get("holds") or [])]
    classes = sorted({c for h in touched for c in (h.get("census") or {}).get("data_classes") or []},
                     key=DATA_CLASSES.index)
    return {
        "intended_purpose": {"value": PURPOSE.get(rid, ""), "status": DRAFTED, "source": PURPOSE_SOURCE},
        "customer_group": {"value": customer_group(row, classes), "status": DRAFTED, "source": CUSTOMER_SOURCE},
        "data_classes": {"value": classes, "status": DRAFTED, "source": DATA_SOURCE},
        "decision_owner": {"value": OWNER_ROLE, "status": DRAFTED, "source": OWNER_SOURCE},
    }


def field_problems(row: Dict[str, Any], holds: List[Dict[str, Any]]) -> List[str]:
    """A row lacking a field, a field not drafted or confirmed, a confirmed one without the Owner's dated record, and
    a drafted one that is not the census's draft (a stale or hand-made draft) are each red."""
    rid, out = row.get("id"), []
    want = drafted_fields(row, holds)
    for k in PURPOSE_FIELDS:
        f = row.get(k)
        if not isinstance(f, dict):
            out.append(f"{rid}: lacks {k} (drafted for the Owner's confirmation)")
            continue
        if f.get("status") == DRAFTED:
            if set(f) != set(FIELD_KEYS) or f != want[k]:
                out.append(f"{rid}: its drafted {k} is not the census's draft: run scripts/touch_census.py write")
        elif f.get("status") == CONFIRMED:
            rec = f.get("owner_record")
            if set(f) != set(CONFIRMED_KEYS) or not (isinstance(rec, dict) and set(rec) == {"kind", "digest", "on"}
                                                      and re.fullmatch(r"[0-9a-f]{64}", str(rec.get("digest")))
                                                      and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(rec.get("on")))):
                out.append(f"{rid}: {k} is marked confirmed without the Owner's dated record (owner_record: kind, "
                           "digest, on): only the Owner confirms, at their own session")
            if not f.get("value"):
                out.append(f"{rid}: {k} is confirmed with no value")
        else:
            out.append(f"{rid}: {k} is neither {DRAFTED!r} nor {CONFIRMED!r}")
        if not f.get("value") and f.get("status") == DRAFTED and k != "data_classes":
            out.append(f"{rid}: {k} has no drafted value")
        if CLAIM.search(json.dumps(f.get("value"), ensure_ascii=False)):
            out.append(f"{rid}: {k} claims compliance or that an obligation does not apply")
    return out


def confirm_md(reg: Dict[str, Any]) -> str:
    """The Owner's one-sitting list: one line per row with its four values, and the place to confirm or correct."""
    L = ["# For the Owner: confirm or correct four fields of each regulatory row", "",
         "Rendered by `scripts/touch_census.py write` from `docs/REGULATORY_APPLICABILITY.json`; not edited by hand. "
         "On the Owner's ruling of 2026-12-25 (FU-3107, \"follow recommendations\"), each row's intended purpose, "
         "customer group, data classes and decision owner were DRAFTED by AI from the touch census and the "
         "platform's own records. None is confirmed: confirming is the Owner's own act. Information for the Owner, "
         "not advice.", "",
         "## How to confirm", "",
         "- Read each line below. For each row, say \"confirmed\" or give the corrected words for any field.",
         "- Confirmation is made by the Owner, signed in at their own session (`agentic_core/holds.py` "
         "`confirm_field`, which refuses a model, a loop principal, a machine name, an MCP client and an issued key: "
         "`owner_ids.person_refusal`), and kept as the Owner's dated record (kind, digest, day) on the field. The place is "
         "the Change Control page, \"A regulatory row's drafted fields\": each field is confirmed as shown or corrected "
         "there with sign-in on (`agentic_core/ops/regulatory_fields.py`); a records round carries it into the register.",
         "- Until a field is confirmed the release gate does not read it: a drafted field changes no hold's answer.",
         "", "## The rows (intended purpose; customer group; data classes; decision owner)", ""]
    for r in reg.get("rows") or []:
        vals = []
        for k in PURPOSE_FIELDS:
            f = r.get(k) or {}
            v = f.get("value")
            v = ", ".join(v) if isinstance(v, list) else str(v or "")
            mark = "" if f.get("status") == DRAFTED else f" [{f.get('status')}]"
            vals.append((v or "none named by the census") + mark)
        L.append(f"- [ ] **{r['id']}** ({r['jurisdiction']}): " + "; ".join(vals) + ".")
    L += ["", "## Sources of each draft", "",
          f"- intended purpose: {PURPOSE_SOURCE}.", f"- customer group: {CUSTOMER_SOURCE}.",
          f"- data classes: {DATA_SOURCE}.", f"- decision owner (a role, never a name): {OWNER_SOURCE}."]
    return "\n".join(L) + "\n"


#  The findings: a release item whose register disagrees with it, and the open row that carries it
FINDINGS: Dict[str, str] = {
    "a critical advisory open on the npm package tinypool": "FU-3110",
    "a critical advisory open on the npm package vitest": "FU-3111",
}
UNSCOPED_KINDS = ("regulatory", "supply_chain", "activation")
CLAIM = re.compile(r"(?i)\b(?:complian(?:t|ce)|complies|certified|lawful|exempt(?:ion)?|not (?:required|applicable)|"
                   r"does not apply)\b")


def _read(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def _num(h: str) -> int:
    return int(h[1:])


def hold_text(r: Dict[str, Any]) -> str:
    site = r.get("site")
    asked = site.get("asked_by", "") if isinstance(site, dict) else ""
    return " ".join((str(r.get("what") or ""), str(r.get("opens_to_the_public_when") or ""), str(asked)))


def facts(r: Dict[str, Any]) -> set:
    c = r.get("census") or {}
    return ({SHARES} if c.get(SHARES) is True else set()) | set(c.get("data_classes") or []) | set(
        c.get("activities") or [])


def _has(detector: str, f: set) -> bool:
    if detector == "shares":
        return SHARES in f
    if detector == "money":
        return bool({a for a in f if a.startswith("money")})
    if detector == "health":
        return bool({"health", "care"} & f)
    return detector in f


def detected(r: Dict[str, Any]) -> List[str]:
    t = hold_text(r)
    return [k for k, rx in DETECT.items() if rx.search(t)]


def hold_problems(holds: List[Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    for r in holds:
        hid, c = r.get("id"), r.get("census")
        if not isinstance(c, dict) or set(c) != set(CENSUS_KEYS):
            out.append(f"{hid}: has no census facts ({', '.join(CENSUS_KEYS)}): a hold says what it does")
            continue
        if not isinstance(c[SHARES], bool):
            out.append(f"{hid}: {SHARES} is not true or false")
        bad = [x for x in c["data_classes"] if x not in DATA_CLASSES] + [
            x for x in c["activities"] if x not in ACTIVITIES]
        if bad:
            out.append(f"{hid}: {', '.join(map(str, bad))} is not a census class or activity")
        f = facts(r)
        why, no = c["why"], c["not"]
        for k in sorted(f & set(WHY_NEEDED)):
            if not str(why.get(k) or "").strip():
                out.append(f"{hid}: {k} without its reason")
        for k in sorted(set(why) - f):
            out.append(f"{hid}: a reason for {k}, which is not a fact of its census")
        hits = detected(r)
        for d in hits:
            if not _has(d, f) and not str(no.get(d) or "").strip():
                out.append(f"{hid}: its own words read as {d} ({DETECT[d].search(hold_text(r)).group(0)!r}) and its "
                           f"census neither has it nor says why not")
        for d in sorted(set(no) - set(hits)):
            out.append(f"{hid}: declines {d}, which nothing in its own words reads as (a stale reason)")
        for d in sorted(set(no) & set(hits)):
            if _has(d, f):
                out.append(f"{hid}: both has {d} and declines it")
        if CLAIM.search(json.dumps(c, ensure_ascii=False)):
            out.append(f"{hid}: its census claims compliance or an exemption: a census claims nothing")
    return out


def derive(holds: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, str]]]:
    """Each row's touched holds, with the fact and reason that put each there."""
    out: Dict[str, List[Dict[str, str]]] = {}
    for rid, want in RULES.items():
        got = []
        for r in sorted(holds, key=lambda x: _num(x["id"])):
            f = facts(r)
            hit = [k for k in want if k in f]
            if hit:
                why = (r.get("census") or {}).get("why") or {}
                got.append({"hold": r["id"], "fact": hit[0], "reason": str(why.get(hit[0]) or "")})
        out[rid] = got
    return out


def render_touches(row: Dict[str, Any]) -> str:
    parts = []
    if row.get("every"):
        parts.append("every hold")
    if row.get("holds"):
        parts.append(("and in particular " if row.get("every") else "") + ", ".join(row["holds"]))
    parts += list(row.get("surfaces") or [])
    text = "; ".join(parts) if parts else "no hold"
    return f"{text}: {row['basis']}" if row.get("basis") else text


def apply(reg: Dict[str, Any], holds: List[Dict[str, Any]]) -> Dict[str, Any]:
    d = derive(holds)
    for row in reg.get("rows") or []:
        if row.get("id") in RULES:
            row["holds"] = [x["hold"] for x in d[row["id"]]]
            row["every"] = row["id"] in EVERY
            row["touches"] = render_touches(row)
    for row in reg.get("rows") or []:                      # G137b (FU-3107) - drafted, never over a confirmed field
        for k, f in drafted_fields(row, holds).items():
            if (row.get(k) or {}).get("status") != CONFIRMED:
                row[k] = f
    return reg


def census_record(reg: Dict[str, Any], holds: List[Dict[str, Any]], bpr: Dict[str, Any]) -> Dict[str, Any]:
    d = derive(holds)
    rows = [{"id": r["id"], "jurisdiction": r["jurisdiction"], "status": r["status"], "every": r["id"] in EVERY,
             "touches": [{"hold": x["hold"], "because": x["fact"], "reason": x["reason"]} for x in d[r["id"]]],
             "surfaces": list(r.get("surfaces") or [])}
            for r in reg.get("rows") or [] if r.get("id") in RULES]
    per_hold = []
    for h in sorted(holds, key=lambda x: _num(x["id"])):
        c = h.get("census") or {}
        per_hold.append({"hold": h["id"], SHARES: c.get(SHARES), "data_classes": c.get("data_classes"),
                         "activities": c.get("activities"),
                         "rows": [r["id"] for r in rows if r["every"] or h["id"] in {x["hold"] for x in r["touches"]}],
                         "declined": c.get("not")})
    by_row = {r["release_item"]: r["id"] for r in reg.get("rows") or []}
    unscoped = []
    for i in bpr.get("items") or []:
        if i.get("kind") in UNSCOPED_KINDS:
            rid = by_row.get(i["what"])
            unscoped.append({"what": i["what"], "kind": i["kind"], "hold_ids": list(i.get("hold_ids") or []),
                             "gates_today": ("its hold_ids (G123: the row's holds and the holds they gate)"
                                             if i.get("hold_ids") else "every hold (hold_ids empty: B1, FU-2310)"),
                             "census_would_name": ("every hold" if rid is None or rid in EVERY else
                                                   [x["hold"] for x in d[rid]])})
    return {"about": ("G121 (P18.14 clauses 1-2): the touch census, rendered by scripts/touch_census.py from each "
                      "hold's census facts in docs/HOLDS_REGISTER.json and the rules of the script; not edited by "
                      "hand. A touch says a professional's answer is asked for that hold; it decides no legal "
                      "question. G123: each regulatory item of a row that does not touch every hold is scoped to "
                      "the row's holds and the holds they gate; every other unscoped item still gates every hold."),
            "rows": rows, "holds": per_hold, "unscoped_items": unscoped, "findings": findings(bpr)}


#  G136a (FU-3110, FU-3111) - ONE SOURCE: a supply-chain item that names an npm package of docs/DEPENDENCY_AUDIT.json
#  carries the audit's words, rendered here (AUDIT_WORDS: its advisories, its scope, its fix and the audit's status), so
#  the list can no longer say "open through vitest 5" while the audit says fixed. A finding is now an item whose words
#  are not the audit's rendering (write brings them; --check is red until then). The item's own status is untouched:
#  it moves to signed off only by the Owner's dated record.
AUDIT_WORDS = ("advisories", "scope", "fix", "audit_status")
NPM_ITEM = re.compile(r"a critical advisory open on the npm package (\S+)$")


def audit_words(e: Dict[str, Any]) -> Dict[str, Any]:
    """The words an item carries for its audit entry `e`, the audit's own, rendered by the audit's own writer
    (scripts/dependency_audit.py release_item: the scope and the fix it names); a package the audit records fixed says
    so, with the audit's date and its own evidence (`done`). Nothing is added that the audit lacks."""
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    import dependency_audit as da                       # the audit's writer: one rendering of an item's words
    ids = [str(a.get("id")) for a in e.get("advisories") or [] if isinstance(a, dict)]
    base = da.release_item("npm", str(e.get("package")), ids, e)
    fixed = e.get("status") == "fixed"
    return {"advisories": ids, "scope": base["scope"],
            "fix": (f"fixed in the lock ({e.get('fixed_on')}): " + str(e.get("done") or "").strip() if fixed
                    else base["fix"]),
            "audit_status": str(e.get("status") or "")}


def _audit_entries() -> Optional[Dict[str, Dict[str, Any]]]:
    try:
        audit = _read(AUDIT)
    except (OSError, ValueError):
        return None
    return {e.get("package"): e for e in audit.get("entries") or [] if isinstance(e, dict)}


SCAN_ITEM = "the Python advisories a local scan leaves open in the release image"


def _scan_words() -> Optional[Dict[str, Any]]:
    """The words the Python item carries: scripts/dependency_audit.py local_scan_item over the record's local scan."""
    try:
        scan = _read(AUDIT).get("python_local_scan")
    except (OSError, ValueError):
        return None
    if not scan:
        return None
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    import dependency_audit as da
    it = da.local_scan_item(scan)
    return {k: it[k] for k in da.SCAN_WORDS + ("where",)}


def findings(bpr: Dict[str, Any]) -> List[Dict[str, str]]:
    entries = _audit_entries()
    if entries is None:
        return [{"what": "docs/DEPENDENCY_AUDIT.json could not be read whole", "row": ""}]
    out = []
    for i in bpr.get("items") or []:
        if i.get("kind") != "supply_chain" or i.get("status") == "signed off":
            continue
        m = NPM_ITEM.match(str(i.get("what")))
        e = entries.get(m.group(1)) if m else None
        if e is None:
            #  G137a (FU-3102): the Python item carries the audit's local scan's words, rendered by the audit's writer
            scan_words = _scan_words() if i.get("what") == SCAN_ITEM else None
            if scan_words and any(i.get(k) != scan_words[k] for k in scan_words):
                out.append({"what": i["what"], "list_says": str(i.get("audit_status") or "open"),
                            "audit_says": "its python_local_scan", "done": "", "row": "FU-3102",
                            "left_to": "scripts/dependency_audit.py --local-scan brings the item's words to the "
                                       "audit's; the Owner's sign-off of the item; nothing is closed here"})
            continue
        want = audit_words(e)
        if any(i.get(k) != want[k] for k in AUDIT_WORDS):
            out.append({"what": i["what"], "list_says": str(i.get("audit_status") or "open"),
                        "audit_says": f"{e.get('status')} ({e.get('fixed_on')})",
                        "done": str(e.get("done") or "")[:120], "row": FINDINGS.get(i["what"], ""),
                        "left_to": "scripts/touch_census.py write brings the item's words to the audit's; the "
                                   "Owner's sign-off of the item; nothing is closed here"})
    return out


def matrix_md(rec: Dict[str, Any]) -> str:
    L = ["# The release matrix: what each regulatory row touches", "",
         "Rendered by `scripts/touch_census.py` from `docs/HOLDS_REGISTER.json` (each hold's census facts) and "
         "`docs/REGULATORY_APPLICABILITY.json`; not edited by hand. Information for the Owner, not advice: a touch "
         "says a professional's answer is asked for that hold, never that an obligation applies or does not. G123: "
         "each regulatory item of `docs/BEFORE_PUBLIC_RELEASE.json` whose row does not touch every hold names the "
         "row's holds and the holds they gate; an every-hold row's item names none and gates every hold, and the "
         "gate (`agentic_core/holds.py`) reads the row again before it trusts an item's hold ids.", "",
         "## By row", "", "| Row | Jurisdiction | Status | Every hold | Holds | Also |", "| --- | --- | --- | --- | --- | --- |"]
    for r in rec["rows"]:
        L.append(f"| {r['id']} | {r['jurisdiction']} | {r['status']} | {'yes' if r['every'] else 'no'} | "
                 f"{', '.join(x['hold'] for x in r['touches']) or '-'} | {'; '.join(r['surfaces']) or '-'} |")
    L += ["", "## By hold", "", "| Hold | Shares between people | Data classes | Activities | Rows (beside every-hold rows) |",
          "| --- | --- | --- | --- | --- |"]
    every = {r["id"] for r in rec["rows"] if r["every"]}
    for h in rec["holds"]:
        own = [x for x in h["rows"] if x not in every]
        L.append(f"| {h['hold']} | {'yes' if h[SHARES] else 'no'} | {', '.join(h['data_classes']) or '-'} | "
                 f"{', '.join(h['activities']) or '-'} | {', '.join(own) or '-'} |")
    L += ["", "## Findings", ""]
    for f in rec["findings"]:
        L.append(f"- {f['what']}: the list says {f['list_says']}, the dependency audit says {f['audit_says']} "
                 f"({f['row']}); {f['left_to']}.")
    if not rec["findings"]:
        L.append("- none")
    return "\n".join(L) + "\n"


def own_gates(bpr_items: List[Dict[str, Any]], holds: List[Dict[str, Any]],
              scholar_items: Optional[List[Dict[str, Any]]] = None) -> Dict[str, set]:
    """Each hold's own items' hold_ids (the holds that release only with it)."""
    by_what = {h.get("what"): h.get("id") for h in holds}
    out: Dict[str, set] = {}
    for i in list(bpr_items) + list(scholar_items or []):
        hid = by_what.get(i.get("what"))
        if hid is not None:
            out.setdefault(hid, set()).update(i.get("hold_ids") or [])
    return out


def scoped(row: Dict[str, Any], own: Dict[str, set]) -> List[str]:
    """G123 - a regulatory item's hold_ids: [] for an every-hold row, else its holds closed under the holds they gate."""
    if row.get("every") is not False:
        return []
    got = set(row.get("holds") or [])
    while True:
        more = set(got)
        for h in got:
            more |= own.get(h, set())
        if more == got:
            return sorted(got, key=_num)
        got = more


def escapes(reg: Dict[str, Any], hold_ids: List[str], items: List[Dict[str, Any]],
            derived: Dict[str, List[Dict[str, str]]]) -> List[str]:
    """G123 - each (row, hold) the census DERIVES (from the holds' facts, not the row's own list), whose row's release
    item, open, would NOT refuse the hold by the gate's own rule (agentic_core/holds.py item_gates over this matrix):
    none may escape. A row the census places among the every-hold rows touches every hold."""
    sys.path.insert(0, str(ROOT))
    from agentic_core import holds as H
    table = {h: {"id": h} for h in hold_ids}
    matrix = {r["id"]: r for r in reg.get("rows") or [] if isinstance(r, dict) and "id" in r}
    by_item = {i.get("what"): i for i in items}
    out = []
    for r in matrix.values():
        it = by_item.get(r.get("release_item"))
        if it is None:
            if r.get("status") not in H.MATRIX_RESOLVED:
                out.append(f"{r['id']}: unresolved and its release item is not on the list")
            continue
        g = H.item_gates({**it, "status": H.AWAITING}, table, matrix)
        touched = set(hold_ids) if (r.get("every") is not False or r["id"] in EVERY) else (
            {x["hold"] for x in derived.get(r["id"], [])} | set(r.get("holds") or []))
        lost = sorted(touched - (set(hold_ids) if g is None else g), key=_num)
        if lost:
            out.append(f"{r['id']}: {', '.join(lost)} escape the row's release item")
    return out


def _dump(d: Any) -> str:
    return json.dumps(d, indent=1, ensure_ascii=False) + "\n"


def problems(reg: Dict[str, Any], hreg: Dict[str, Any], bpr: Dict[str, Any],
             fus: Optional[Dict[str, Any]] = None, rendered: Optional[Dict[str, str]] = None,
             scholar: Optional[List[Dict[str, Any]]] = None) -> List[str]:
    holds = hreg.get("holds") or []
    if scholar is None:
        scholar = (_read(SCHOLAR) or {}).get("items") or []
    out = hold_problems(holds)
    ids = {h.get("id") for h in holds}
    d = derive([h for h in holds if isinstance(h.get("census"), dict)])
    rows = {r.get("id"): r for r in reg.get("rows") or []}
    for rid in sorted(set(rows) - set(RULES)):
        out.append(f"{rid}: a row with no rule of the census (place it in RULES)")
    for rid in RULES:
        r = rows.get(rid)
        if r is None:
            out.append(f"{rid}: a rule of the census names no row")
            continue
        miss = [k for k in ROW_FIELDS if k not in r]
        if miss:
            out.append(f"{rid}: lacks {', '.join(miss)}")
            continue
        want = [x["hold"] for x in d[rid]]
        if r["holds"] != want:
            lost, extra = sorted(set(want) - set(r["holds"]), key=_num), sorted(set(r["holds"]) - set(want))
            out.append(f"{rid}: its holds are not the census's" + (f" (missing {', '.join(lost)})" if lost else "")
                       + (f" (not derived: {', '.join(extra)})" if extra else ""))
        if [h for h in r["holds"] if h not in ids]:
            out.append(f"{rid}: names a hold the register does not hold")
        for h in FLOOR.get(rid, ()):
            if h not in want:
                out.append(f"{rid}: the census no longer touches {h}, which the row named before: it only ever adds")
        if r["every"] is not (rid in EVERY):
            out.append(f"{rid}: every is {r['every']}, and the census says {rid in EVERY}")
        if not isinstance(r["surfaces"], list) or not isinstance(r["basis"], str):
            out.append(f"{rid}: surfaces is not a list or basis not a sentence")
        elif r["touches"] != render_touches(r):
            out.append(f"{rid}: its touches are not rendered from its fields")
        out += field_problems(r, [h for h in holds if isinstance(h.get("census"), dict)])     # G137b (FU-3107)
    items = {i.get("what"): i for i in bpr.get("items") or [] if isinstance(i, dict)}
    for r in rows.values():
        it = items.get(r.get("release_item"))
        if it is not None and it.get("holds") != r.get("touches"):
            out.append(f"{r.get('id')}: its release item's holds are not the row's touches")
    own = own_gates(list(items.values()), holds, scholar)
    by_item = {r.get("release_item"): r for r in rows.values()}
    for i in items.values():
        r = by_item.get(i.get("what")) if i.get("kind") == "regulatory" else None
        want = scoped(r, own) if r is not None else []
        if i.get("kind") in UNSCOPED_KINDS and i.get("hold_ids") != want:
            out.append(f"{i['what']}: its hold_ids are not "
                       + (f"its row's holds and the holds they gate ({', '.join(want)})" if want else
                          "empty (it gates every hold)"))
    for p in escapes(reg, sorted(ids, key=lambda x: _num(str(x))), list(items.values()), d):
        out.append(f"a hold escapes a row that touches it: {p}")
    by_what = {h.get("what"): h for h in holds}
    for i in items.values():
        h = by_what.get(i.get("what"))
        if h is not None and i.get("built") is not h.get("built"):
            out.append(f"{h['id']}: its release item says built {i.get('built')}, its hold says {h.get('built')}")
    rows_fu = {x.get("id"): x for x in (fus or {}).get("items") or []} if fus is not None else None
    for f in findings(bpr):
        if not f["row"]:
            out.append(f"{f['what']}: {f['audit_says']} in the dependency audit, open on the list, and no row of "
                       "FOLLOWUPS carries it (add it to FINDINGS)")
        elif rows_fu is not None and (rows_fu.get(f["row"]) or {}).get("status") != "open":
            out.append(f"{f['what']}: its finding row {f['row']} is not an open row of docs/FOLLOWUPS.json")
    if rendered is not None:
        rec = census_record(reg, [h for h in holds if isinstance(h.get("census"), dict)], bpr)
        if rendered.get("census") != _dump(rec):
            out.append("docs/TOUCH_CENSUS.json is not the rendering: run scripts/touch_census.py write")
        if rendered.get("matrix") != matrix_md(rec):
            out.append("docs/RELEASE_MATRIX.md is not the rendering: run scripts/touch_census.py write")
        if "confirm" in rendered and rendered.get("confirm") != confirm_md(reg):                # G137b (FU-3107)
            out.append("docs/OWNER_CONFIRM_REGULATORY_FIELDS.md is not the rendering: run scripts/touch_census.py write")
    return out


def write() -> int:
    hreg, reg, bpr = _read(HOLDS), _read(REGISTER), _read(RELEASE_LIST)
    bad = hold_problems(hreg["holds"])
    if bad:
        for p in bad:
            print(f"PROBLEM - {p}")
        return 1
    reg = apply(reg, hreg["holds"])
    touches = {r["release_item"]: r["touches"] for r in reg["rows"]}
    by_item = {r["release_item"]: r for r in reg["rows"]}
    own = own_gates(bpr["items"], hreg["holds"], _read(SCHOLAR).get("items") or [])
    for i in bpr["items"]:
        if i.get("kind") == "regulatory" and i["what"] in touches:
            i["holds"] = touches[i["what"]]
            i["hold_ids"] = scoped(by_item[i["what"]], own)        # G123 - the item gates its row's holds
    entries = _audit_entries() or {}
    for i in bpr["items"]:                                      # G136a - the audit's words, one source
        m = NPM_ITEM.match(str(i.get("what"))) if i.get("kind") == "supply_chain" else None
        if m and m.group(1) in entries:
            i.update(audit_words(entries[m.group(1)]))
    rec = census_record(reg, hreg["holds"], bpr)
    for p, text in ((REGISTER, _dump(reg)), (RELEASE_LIST, _dump(bpr)), (CENSUS, _dump(rec)), (MATRIX, matrix_md(rec)),
                    (CONFIRM_PAGE, confirm_md(reg))):
        p.write_bytes(text.encode("utf-8"))
    print("written: the rows' holds and touches, the release items' words, the census and the matrix")
    return 0


def _maybe(p: Path) -> Optional[str]:
    return p.read_text(encoding="utf-8") if p.is_file() else None


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="the touch census (G121)")
    ap.add_argument("cmd", nargs="?", default="check", choices=["check", "write"])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if not (_read(HOLDS).get("holds") and _read(REGISTER).get("rows")):
        print("examined nothing: the holds register or the regulatory register holds no row")
        return 2
    if a.cmd == "write" and not a.check:
        return write()
    got = problems(_read(REGISTER), _read(HOLDS), _read(RELEASE_LIST), _read(FOLLOWUPS),
                   {"census": _maybe(CENSUS), "matrix": _maybe(MATRIX), "confirm": _maybe(CONFIRM_PAGE)})
    for p in got:
        print(f"PROBLEM - {p}")
    print("ok" if not got else f"{len(got)} problem(s)")
    return 1 if got else 0


if __name__ == "__main__":
    sys.exit(main())
