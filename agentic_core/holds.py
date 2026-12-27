"""THE HOLDS REGISTER, read by every hold (W1950, P6.20; the Owner's ruling of 28 Nov 2026 ~22:20 UK).

Every feature built and held from the public is a row of docs/HOLDS_REGISTER.json (H01-H25): what it holds, the round
that built it, the site that holds it, what releases it to the public, and whether it opens for the Owner's review
accounts. is_open(hold_id, user) is the one check a held site asks beside its own public conditions: True only for a
signed-in account the Owner's command made (agentic_core/auth/review_accounts.py; its kind "owner-review" or
"reviewer", read from the users store, never from the request), for a row that says it opens for review accounts, and
only once the use is counted (once per account, hold and day). For every other account, and with sign-in off, it is
False, so each hold answers exactly as before. A row whose opens_for_review_accounts is false (H10, sign-in with an
outside identity provider, comes before any account is known; H25, real money, is a tree switch) never opens here.
Review 2 - H10 and H25 never open whatever the register file says (NEVER_OPENS: it can be edited by hand on the
machine), and a register that cannot be read whole opens nothing (the gate answers 423, as for everyone else).

is_open opens a HOLD only. It is never asked by an approval step: a scholar's approval, a teacher's review of a score,
a qualified person's review of a clinical score, a person's approval of a payment record and the Owner's dated
releases are each decided where they are, by whom they are, as before; a review account sees what is held behind
them, marked as such, and its records are marked and left out of totals (core.review_mark, core.is_review_record).
"""
from __future__ import annotations

import json
import os
import re
import pathlib
import time

REGISTER = pathlib.Path(__file__).resolve().parents[1] / "docs" / "HOLDS_REGISTER.json"
BAND = "Review access: not released to the public"
#  review 2 - never opened here, whatever the register file says (it can be edited by hand on the machine): sign-in with
#  an outside identity provider comes before any account is known, and real money is a tree switch
NEVER_OPENS = ("H10", "H25")
HELD_TEXT = "built, held from the public, ON for review-access accounts"
#  W2702 (the Owner's rulings of 5 Dec 2026: "no religious features should be held back until they're reviewed, instead
#  they should be delivered and added to a list of items for scholar to review before product is released to public";
#  "I want a finished complete product which can reviewed and demonstrated before its released to public") - DELIVERED
#  FOR REVIEW. A built row (NEVER_OPENS apart) now also opens for the administrator signed in (the Owner), and with
#  sign-in off on a machine that is not a production deployment (ENVIRONMENT production or prod: there it opens nothing,
#  fail closed). A row marked "delivery": "religious" (DELIVERY_RELIGIOUS; set by its `what`) opens for every signed-in
#  account on this install while self-serve sign-up is off (the Owner and the review accounts), never for a child's
#  account, and never for a row whose `what` or site names children, a recording, live sessions, real money or an outside
#  identity (STAYS_HELD_WORDS: such a row stays held whatever the register says). Nothing opens to the public: a hold is
#  released only with the Owner's dated release AND every item of the two lists signed off (release_gate): the scholar
#  review list (docs/SCHOLAR_REVIEW_LIST.json, each religious delivery) and the list before public release
#  (docs/BEFORE_PUBLIC_RELEASE.json, every other hold's public condition). A review account's use is counted as before.
#  B1 (the Owner's ruling of 11 Dec 2026 ~21:40, OD-V11, FU-2310) - RELEASE PER HOLD: a hold's release asks only ITS OWN
#  items (hold_release_refusals): an item names the holds it gates by its ITEM_HOLDS ids and, as before, the row whose
#  `what` it carries; an item that names no hold (or a hold the register does not hold) gates every hold; a list or the
#  register not read whole refuses every hold; a hold with no item of its own (a religious delivery: none on the
#  scholar list) is refused. release_gate() still answers the lists whole (the route, the preview).
DELIVERY_RELIGIOUS = "religious"
DELIVERED_TEXT = ("built, delivered for review: ON for every signed-in account on this install while sign-up is closed, "
                  "and with sign-in off on a machine that is not production; a scholar reviews it before public release")
DELIVERED_RELIGIOUS = "Delivered for review: a scholar reviews this before it is released to the public."
DELIVERED = "Delivered for review: not yet released to the public."
SCHOLAR_LIST = REGISTER.parent / "SCHOLAR_REVIEW_LIST.json"
RELEASE_LIST = REGISTER.parent / "BEFORE_PUBLIC_RELEASE.json"
AWAITING_SCHOLAR = "awaiting scholar"
AWAITING = "open"
SIGNED_OFF = "signed off"
STAYS_HELD_WORDS = ("child", "recording", "live session", "real money", "outside identity", "guardian")
PRODUCTION = ("production", "prod")
#  review 1 (W2702) - the only ENVIRONMENT words that name a machine that is NOT a production deployment. Any other value
#  (staging, live, prd, a typo, or set but blank) is read as production with sign-in off: it opens nothing (fail closed).
#  Unset is development, as agentic_core/config.py reads it (the Owner's own machine, the tests).
NOT_PRODUCTION = ("development", "dev", "local", "test", "testing")
#  B1 review 2 (the Owner's ruling of 11 Dec 2026, OD-V11): the list-wide answer says what is open, and that it refuses
#  hold by hold (hold_release_refusals, the rule released() and gate E ask), never every hold for one item
GATE_REFUSED = ("{n} item(s) of the lists before public release are not signed off, and {m} hold(s) have no item on "
                "either list. Public release is refused hold by hold (B1): each hold an open item gates, every hold while "
                "an open item names no hold, and each hold with no item of its own.")
GATE_UNREAD = "Public release is refused: the holds register or a list before public release could not be read whole."
GATE_CLEAR = "Every item of the lists before public release is signed off; each hold still waits for the Owner's dated release."
GATE_BASIS = ("agentic_core/holds.py release_gate over docs/SCHOLAR_REVIEW_LIST.json, docs/BEFORE_PUBLIC_RELEASE.json and "
              "docs/HOLDS_REGISTER.json, read whole; a hold is released only with its released_on and nothing open here "
              "on its own items or on an item that names no hold (B1, the Owner's ruling of 11 Dec 2026)")
#  B1 - the field of a list item naming the hold ids it gates (a list of register ids). Absent or empty, the item names
#  no hold unless its `what` is a row's; then, or when it names an id the register does not hold, it gates every hold.
ITEM_HOLDS = "hold_ids"


def on_production() -> bool:
    """W2702 - a production deployment (read at each call): sign-in off opens nothing. Review 1: ENVIRONMENT production
    or prod in any case or spacing, and any value but the development words (NOT_PRODUCTION), is production; unset is not."""
    raw = os.getenv("ENVIRONMENT")
    if raw is None:
        return False
    env = raw.strip().lower()
    return env in PRODUCTION or env not in NOT_PRODUCTION


def stays_held(r) -> bool:
    """Review 1 (W2702) - a row for or about children, a recording, live sessions, real money, an outside identity or a
    guardian (its `what`), or asked at a children's site: it opens for the Owner's review accounts only, as before W2702
    (never for the administrator by role, never with sign-in off, never as a religious delivery). A row not read as a
    dict stays held."""
    if not isinstance(r, dict):
        return True
    what = str(r.get("what") or "").lower()
    site = r.get("site") if isinstance(r.get("site"), dict) else {}
    where = f"{site.get('file') or ''} {site.get('asked_by') or ''}".lower()
    return any(w in what for w in STAYS_HELD_WORDS) or "children" in where


def religious_delivery(r) -> bool:
    """W2702 - whether a row is delivered for review as religious content: marked so, and naming no child, recording,
    live session, real money or outside identity in its `what` and no children's site (those stay held)."""
    if not isinstance(r, dict) or r.get("delivery") != DELIVERY_RELIGIOUS:
        return False
    return not stays_held(r)


#  W2702 review 1 (the coordinator's note) - a religious delivery whose site decides only for a signed-in account (the
#  AI's Qur'an quoting gate, found by its site's file): with sign-in off no account is signed in, so its floor applies
SIGNED_IN_ONLY_SITES = ("agentic_core/ai/quran_arabic_gate.py",)
DELIVERED_TEXT_SIGNED_IN = ("built, delivered for review: ON for every signed-in account on this install while sign-up is "
                            "closed; with sign-in off no account is signed in, so the Arabic floor applies (no Qur'an "
                            "Arabic is quoted by reference); a scholar reviews it before public release")


def held_text_for(r) -> str:
    """W2702 - the register's held_text a row carries: DELIVERED_TEXT for a religious delivery (DELIVERED_TEXT_SIGNED_IN
    where its site decides for a signed-in account only), else HELD_TEXT."""
    if not religious_delivery(r):
        return HELD_TEXT
    site = r.get("site") if isinstance(r.get("site"), dict) else {}
    return DELIVERED_TEXT_SIGNED_IN if site.get("file") in SIGNED_IN_ONLY_SITES else DELIVERED_TEXT


def delivered_line(hold_id: str) -> str:
    """W2702 - the one plain line a delivered feature's page says (the scholar's wording for a religious delivery)."""
    try:
        return DELIVERED_RELIGIOUS if religious_delivery(row(hold_id)) else DELIVERED
    except Exception:                       # noqa: BLE001 - the plain line, never a claim the register did not make
        return DELIVERED


#  W2702 (FU-2267 folded in) - THE INSTALL'S SIGN-IN-OFF IDENTITY. A delivered site that keeps a record (tracks and
#  completion, lessons and explanation requests, the memory palace, memorisation extras, device features, recitation
#  scoring, the personal challenge, the appearance switch) asks for a person. With sign-in off on a machine that is not
#  a production deployment, that person is the install's own owner - the owner a record carries while sign-in is off
#  (agentic_core.config.single_user_owner: WORKSTATION_OWNER_ID, else the role word) - marked SIGN_IN_OFF, never a
#  made-up person. With sign-in on it is the signed-in account (or nobody); on production with sign-in off, nobody.
SIGN_IN_OFF = "sign_in_off"


def install_person(user):
    """W2702 - the person a delivered site keeps its record under (see SIGN_IN_OFF's words)."""
    if isinstance(user, dict):
        #  W3400 (P6.21) - the Owner's local preview's made-up person is the install's owner with sign-in off, in the
        #  preview's own store (this process only; preview off, no person is ever one)
        from agentic_core import preview as _pv3400
        if _pv3400.is_preview_person(user):
            return {**user, SIGN_IN_OFF: True}
        return user
    from agentic_core.auth import core
    if core.auth_enabled() or on_production():
        return None
    from agentic_core.config import single_user_owner
    oid = str(single_user_owner()["owner_id"])
    return {"username": oid, "user_id": oid, "role": "user", SIGN_IN_OFF: True}


def _signed_in_account(user):
    """W2702 - the users store's account for a signed-in caller (name and id matching, not revoked, not suspended, its
    guardian's access not ended, not a child's, not an AI tester's), or None. Sign-in off: None."""
    from agentic_core.auth import core
    if not isinstance(user, dict) or not core.auth_enabled():
        return None
    name, uid = user.get("username"), user.get("user_id")
    if not isinstance(name, str) or not name or not isinstance(uid, str) or not uid:
        return None
    acct = core._get_user(name)
    if not isinstance(acct, dict) or acct.get("user_id") != uid or core.access_revoked(acct) or core.is_suspended(acct):
        return None
    if core.guardian_refusal(acct, core._get_user) or core.is_child_account(user) or core.is_child_account(acct):
        return None
    from agentic_core.auth import testers
    if testers.is_synthetic(acct):          # an AI tester's made-up account sees nothing held
        return None
    return acct


def _items(path) -> list:
    d = json.loads(path.read_text(encoding="utf-8"))
    items = d["items"]
    if not isinstance(items, list) or not all(isinstance(i, dict) and isinstance(i.get("what"), str)
                                              and isinstance(i.get("status"), str) for i in items):
        raise ValueError(f"{path.name} is not a list of items")
    #  B1 - an item's hold ids, where given, are a list of ids written as text: anything else is a list not read whole
    if not all(ITEM_HOLDS not in i or (isinstance(i[ITEM_HOLDS], list)
                                       and all(isinstance(h, str) and h for h in i[ITEM_HOLDS])) for i in items):
        raise ValueError(f"{path.name} has an item whose {ITEM_HOLDS} is not a list of hold ids")
    return items


#  G123 (P18.14 clauses 3-4; the Owner's decisions 1 and 13 of the wave 4 replan) - THE GATE READS THE MATRIX. A
#  regulatory item's hold ids are rendered by scripts/touch_census.py from its row of docs/REGULATORY_APPLICABILITY.json
#  (the row's `holds`, with the holds each of them gates, G121's census). The gate reads that row again: a scoped item
#  whose row is missing, touches every hold, or names a hold the item does not, gates EVERY hold (fail closed); and
#  each row of MATRIX_ROWS whose release item is not on the list while it is unresolved refuses every hold. It can only
#  refuse: an item that names no hold still gates every hold, as before.
MATRIX = REGISTER.parent / "REGULATORY_APPLICABILITY.json"
MATRIX_RESOLVED = ("resolved-by-professional", "not-identified")       # scripts/regulatory_register.py RESOLVED
MATRIX_KIND = "regulatory"
MATRIX_ROWS = ("uk-osa-user-to-user", "uk-childrens-code", "uk-dp-fee", "uk-dp-dpia", "uk-dp-complaints",
               "uk-care-intended-purpose", "uk-law-reserved", "uk-money-simulated-wst", "uk-money-subscription",
               "uk-money-marketplace", "uk-money-custody", "uk-money-investment", "uk-money-tokenisation",
               "uk-money-swf", "uk-incorporation-trigger-1", "eu-ai-act", "eu-cyber-resilience", "uk-consumer-terms",
               #  G178 (W3522, FU-3485) - the six rules no row named
               "uk-device-storage-and-marketing", "uk-dp-transfers-abroad", "uk-equality-accessibility",
               "eu-dp-and-online-platforms", "uk-platform-seller-reporting", "uk-gifts-and-fundraising")
MATRIX_UNREAD = "the regulatory applicability register (the release matrix) could not be read whole"


def matrix_rows() -> dict:
    """G123 - the regulatory register's rows by id, read whole; anything else raises (the caller refuses)."""
    d = json.loads(MATRIX.read_text(encoding="utf-8"))
    rs = d["rows"]
    if not isinstance(rs, list) or not rs or not all(
            isinstance(r, dict) and isinstance(r.get("id"), str) and isinstance(r.get("release_item"), str)
            and isinstance(r.get("status"), str) and isinstance(r.get("every", False), bool)
            and isinstance(r.get("holds", []), list) for r in rs):
        raise ValueError("the regulatory register is not a list of rows")
    return {r["id"]: r for r in rs}


#  G137b (FU-3107; the Owner's ruling of 2026-12-25) - FOUR FIELDS OF A ROW, DRAFTED BY AI, CONFIRMED ONLY BY THE OWNER.
#  Each row's intended purpose, customer group, data classes and decision owner are drafted from the census
#  (scripts/touch_census.py) with status FIELD_DRAFTED. A field is read by the gate only once confirmed
#  (confirmed_fields), and the gate reads none today: a drafted field changes no hold's answer. confirm_field is the one
#  way a field becomes confirmed: the Owner, a person signed in at their own session (owner_ids.person_refusal), never
#  a model, a loop principal, a machine name, an MCP client or an issued key, with the Owner's dated record.
PURPOSE_FIELDS = ("intended_purpose", "customer_group", "data_classes", "decision_owner")  # touch_census.PURPOSE_FIELDS
FIELD_DRAFTED = "drafted, awaiting the Owner's confirmation"
FIELD_CONFIRMED = "confirmed by the Owner"
FIELD_NOT_PERSON = ("refused: confirming a regulatory row's field is the Owner's own act, made by the Owner signed in at "
                    "their own session (never a model, a loop principal, a machine, an MCP client or an issued key); "
                    "nothing was confirmed")
FIELD_NOT_OWNER = "refused: only the Owner confirms a regulatory row's field; nothing was confirmed"
_FIELD_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_FIELD_HEX = re.compile(r"^[0-9a-f]{64}$")


def confirmed_fields(row) -> dict:
    """The four fields of one row the gate may read: only those the Owner confirmed (with the dated record)."""
    out = {}
    for k in PURPOSE_FIELDS:
        f = row.get(k) if isinstance(row, dict) else None
        rec = f.get("owner_record") if isinstance(f, dict) else None
        if (isinstance(f, dict) and f.get("status") == FIELD_CONFIRMED and isinstance(rec, dict)
                and _FIELD_HEX.match(str(rec.get("digest"))) and _FIELD_DAY.match(str(rec.get("on")))):
            out[k] = f.get("value")
    return out


def field_confirmation_refusal(user) -> "str | None":
    """None only for the Owner as a person at their own session; else the fixed sentence. Machine names, service and
    agent identities, a loop principal (or a request acting as one) and an issued key are refused, sign-in on or off."""
    from agentic_core.auth import loop_principals, owner_ids
    if not isinstance(user, dict):
        return FIELD_NOT_PERSON
    if (owner_ids.person_refusal(user) or str(user.get("username") or "").lower() in owner_ids.MACHINE_NAMES
            or user.get("account_kind") in owner_ids.NOT_PERSON_KINDS or owner_ids.request_via_key()
            #  G137b review: a loop principal (its role, or a request acting as one) is refused with sign-in off too
            or user.get("role") == loop_principals.LOOP_ROLE or loop_principals.acting() is not None):
        return FIELD_NOT_PERSON
    if not owner_ids._signed_in():                      # sign-in off: the one person is the Owner
        return None
    from agentic_core.ops.immune_approvals import owner_refusal
    return FIELD_NOT_OWNER if owner_refusal(user) else None


def confirm_field(user, row: dict, field: str, record: dict, value=None) -> dict:
    """The Owner confirms (or corrects, with value) one drafted field of one row; returns the confirmed field. Raises
    PermissionError with the fixed sentence for anyone but the Owner at their own session; ValueError otherwise."""
    why = field_confirmation_refusal(user)
    if why:
        raise PermissionError(why)
    if field not in PURPOSE_FIELDS or not isinstance(row, dict) or not isinstance(row.get(field), dict):
        raise ValueError(f"no drafted field {field!r} on the row")
    if not (isinstance(record, dict) and set(record) == {"kind", "digest", "on"} and isinstance(record["kind"], str)
            and _FIELD_HEX.match(str(record["digest"])) and _FIELD_DAY.match(str(record["on"]))):
        raise ValueError("the Owner's dated record is kind, digest (sha256) and on (a day)")
    old = row[field]
    return {"value": old.get("value") if value is None else value, "status": FIELD_CONFIRMED,
            "source": old.get("source") if value is None else "the Owner's correction", "owner_record": dict(record)}


def matrix_refusals(items: list, matrix: dict, exits=frozenset()) -> list:
    """G123 - refusals of EVERY hold the matrix itself makes: a row the gate knows (MATRIX_ROWS) that the register no
    longer holds, and an unresolved row whose release item is not on the list. G136a - a row the Owner's current
    manifest answers by its jurisdiction (jurisdiction_exits) is not asked."""
    out, listed = [], {i.get("what") for i in items}
    for rid in MATRIX_ROWS:
        r = matrix.get(rid)
        if rid in exits and r is not None:
            continue
        if r is None:
            out.append(f"the row {rid} of the release matrix is not in the regulatory register: every hold is refused")
        elif r.get("status") not in MATRIX_RESOLVED and r.get("release_item") not in listed:
            out.append(f"the row {rid} is unresolved and its release item is not on the list: every hold is refused")
    return out


def item_gates(item: dict, table: dict, matrix: dict = None):
    """B1 - the hold ids an item gates: its ITEM_HOLDS ids and the row whose `what` it carries. None when it names no
    hold, or names one the register does not hold: such an item gates EVERY hold (fail closed). G123 - given the
    matrix, a regulatory item that names holds gates every hold unless its row is in the matrix, is not an every-hold
    row and names no hold the item does not."""
    named = list(item.get(ITEM_HOLDS) or [])
    if [h for h in named if h not in table]:
        return None
    #  review 1 - a row's release item is read against its row whatever its kind says: an item whose kind was edited
    #  away from "regulatory" does not escape the matrix
    if named and (item.get("kind") == MATRIX_KIND or (isinstance(matrix, dict) and any(
            isinstance(x, dict) and x.get("release_item") == item.get("what") for x in matrix.values()))):
        if not isinstance(matrix, dict):
            return None
        r = next((x for x in matrix.values() if x.get("release_item") == item.get("what")), None)
        if r is None or r.get("every") is not False or set(r.get("holds") or []) - set(named):
            return None
    out = set(named) | {k for k, r in table.items() if isinstance(r, dict) and r.get("what") == item.get("what")}
    return out or None


#  G136a (FU-3132, FU-3133; wave 4b's draft rows 4352 and 4353, decision D-W4b-1) - TWO EXITS, EACH ON EXACT EVIDENCE
#  OF THE OWNER'S CURRENT SIGNED MANIFEST FOR THIS BUILD (manifest_state: read whole, every release signed by the pinned
#  key, not withdrawn, its commit and a configuration the running build's, audience the public). Nothing else opens
#  either, and each lets only ITEMS THAT GATE EVERY HOLD stop refusing; every other item, row and refusal is asked as
#  before, so the gate is the same for every hold otherwise.
#    (1) jurisdiction: a row of the matrix whose id is not a UK row's (not "uk-") and whose jurisdiction is not a UK
#        one is answered while every jurisdiction the manifest names is a UK one (UK_JURISDICTIONS, exact words, case
#        folded): a manifest naming anything else - the EU, a member state, "worldwide", a word not on the list - opens
#        nothing. Never a UK row; never the children's code (NEVER_EXIT_ROWS), whatever its words say.
#        Nor a row whose jurisdiction names the UK beside another place ("UK and EU"): it fails closed (_names_uk).
#    (2) configuration: the two activation items (ACTIVATION_ITEMS, exactly) are answered while the running image's
#        own configuration has external AI off (its value read from this process's environment, one of EXTERNAL_OFF)
#        and the manifest names exactly one configuration, the running one's fingerprint: never the manifest's words.
UK_JURISDICTIONS = ("uk", "united kingdom", "great britain", "gb", "england", "wales", "scotland", "northern ireland",
                    "england and wales")
NEVER_EXIT_ROWS = ("uk-childrens-code",)
ACTIVATION_KIND = "activation"
ACTIVATION_ITEMS = ("activation: the outside model's first live run on the development worker, reconciled",
                    "activation: the outside model's runtime role on the release machine")
EXTERNAL_AI = "AI_ALLOW_" + "EXTERNAL"
EXTERNAL_OFF = ("", "false", "0", "no", "off")


def _uk(word) -> bool:
    return isinstance(word, str) and word.strip().lower() in UK_JURISDICTIONS


#  Batch H landing (security review): a row's jurisdiction that NAMES THE UK ANYWHERE - alone or beside another place
#  ("UK and EU", "EU, UK", ["EU", "UK"], "EU; England and Wales") - is never answered by the exit: the exit is for
#  rows wholly outside the UK, so a mixed row fails closed (a word of the UK list, or britain/u.k., read as a word).
_UK_WORD = re.compile(r"(?<![a-z])(?:" + "|".join(sorted((re.escape(w) for w in UK_JURISDICTIONS + ("britain", "u.k.")),
                                                         key=len, reverse=True)) + r")(?![a-z])")


def _names_uk(jurisdiction) -> bool:
    """True when the row's jurisdiction (a string, a list, anything) names the UK or a part of it anywhere."""
    return bool(_UK_WORD.search(str(jurisdiction).lower())) if jurisdiction is not None else False


def exit_manifest():
    """G136a - the Owner's current signed manifest for this build (its fields), or None: anything unknown is None."""
    try:
        st = manifest_state()
        cur = st.get("current")
        if (st.get("readable") is True and st.get("this_build") is True and isinstance(cur, dict)
                and st.get("data_refusals") == [] and cur.get("audience") == AUDIENCE_PUBLIC):
            return cur
    except Exception:                       # noqa: BLE001 - fail closed: no exit
        pass
    return None


def jurisdiction_exits(matrix: dict, cur) -> set:
    """G136a (FU-3132) - the non-UK rows the manifest `cur` answers: none unless it names at least one jurisdiction
    and every one it names is a UK one."""
    if not isinstance(cur, dict):
        return set()
    js = cur.get("jurisdictions")
    if not (isinstance(js, list) and js and all(_uk(j) for j in js)):
        return set()
    return {rid for rid, r in matrix.items() if isinstance(rid, str) and not rid.startswith("uk-")
            and rid not in NEVER_EXIT_ROWS and isinstance(r, dict) and str(r.get("jurisdiction") or "").strip()
            and not _uk(r.get("jurisdiction")) and not _names_uk(r.get("jurisdiction"))}


def external_ai_off() -> bool:
    """G136a (FU-3133) - the running image's own configuration says external AI is off (read here, never set)."""
    return (os.environ.get(EXTERNAL_AI) or "").strip().lower() in EXTERNAL_OFF


def activation_exit(cur) -> bool:
    """G136a (FU-3133) - True only when the running configuration has external AI off and the manifest `cur` names
    exactly one configuration, the running one's fingerprint (so it covers no configuration with external AI on)."""
    try:
        return bool(isinstance(cur, dict) and external_ai_off()
                    and list(cur.get("configurations") or []) == [configuration_fingerprint()])
    except Exception:                       # noqa: BLE001 - fail closed
        return False


def exited_items(matrix: dict, cur) -> set:
    """G136a - the `what` of each item the two exits answer (each an item that gates every hold)."""
    out = {matrix[rid].get("release_item") for rid in jurisdiction_exits(matrix, cur)}
    if activation_exit(cur):
        out |= set(ACTIVATION_ITEMS)
    return out


def _exited(item: dict, answered: set, matrix: dict) -> bool:
    """An item the exits answer: named exactly, of its own kind, and gating every hold (no hold ids)."""
    if item.get("what") not in answered or item.get(ITEM_HOLDS):
        return False
    if item.get("kind") == ACTIVATION_KIND:
        return item.get("what") in ACTIVATION_ITEMS
    return item.get("kind") == MATRIX_KIND and any(
        isinstance(r, dict) and r.get("release_item") == item.get("what") and r.get("every") is True
        for r in matrix.values())


def gate_exits() -> dict:
    """G136a - what the two exits answer now (the rows and the items, and why), read-only, for the Owner's checks."""
    try:
        matrix = matrix_rows()
        cur = exit_manifest()
        return {"rows": sorted(jurisdiction_exits(matrix, cur)), "activation": activation_exit(cur),
                "items": sorted(x for x in exited_items(matrix, cur) if x),
                "said": ("Answered by the Owner's current signed manifest for this build: a non-UK row while the "
                         "manifest names only UK jurisdictions, and the two activation items while the running "
                         "configuration has external AI off and is the manifest's one configuration.")}
    except Exception:                       # noqa: BLE001
        return {"rows": [], "activation": False, "items": [], "said": "not read: no exit"}


CENSUS_MISSING = ("a hold of the register has no census facts ({ids}), so no row's scoped item can be shown to reach "
                  "it: every hold is refused")


def census_refusals(unsigned: list, table: dict, matrix: dict) -> list:
    """G123 review 1 - a scoped regulatory item gates only the holds its row's census names, so a hold the census has
    no facts for (a hold added without them) would escape every scoped row: while any scoped item is open, such a hold
    refuses every hold (fail closed; scripts/touch_census.py --check is red for it too)."""
    row_items = {x.get("release_item") for x in matrix.values() if isinstance(x, dict)}
    if not any(i.get(ITEM_HOLDS) and (i.get("kind") == MATRIX_KIND or i.get("what") in row_items) for i in unsigned):
        return []
    bare = census_bare(table)
    return [CENSUS_MISSING.format(ids=", ".join(bare))] if bare else []


def census_bare(table: dict) -> list:
    """The holds of the register with no census facts (shares_between_people, data_classes, activities), sorted."""
    return sorted(k for k, r in table.items() if not (
        isinstance(r, dict) and isinstance(r.get("census"), dict)
        and isinstance(r["census"].get("shares_between_people"), bool)
        and isinstance(r["census"].get("data_classes"), list) and isinstance(r["census"].get("activities"), list)))


#  Wave 4 batch E landing (G122 review 1's finding) - a hold with no census facts is refused ITSELF, whatever the lists
#  say: with every item signed off, census_refusals adds nothing, and such a hold (no row's scope can be shown to reach
#  it) was released by the lists alone. The draft could name it; the gate now refuses it.
HOLD_CENSUS_MISSING = ("{hid} has no census facts (who it shares with, its data classes, its activities), so no row of "
                       "the release matrix can be shown to reach it: it is refused until it has them")


def hold_release_refusals(hold_ids) -> list:
    """B1 (the Owner's ruling of 11 Dec 2026, OD-V11, FU-2310): why the lists refuse each of these holds, hold by hold
    (gate E's rule, scripts/audit_gates.py, asks this). A hold is refused while it has no item of its own on either
    list (a religious delivery: none on the scholar review list), while an item gating it is not signed off, or while
    an item that names no hold (or a hold the register does not hold) is not signed off: it gates every hold. A
    register or list not read whole refuses every hold. An item open on ANOTHER hold does not refuse this one."""
    try:
        table, scholar, other = rows(), _items(SCHOLAR_LIST), _items(RELEASE_LIST)
    except Exception:                       # noqa: BLE001 - not read whole: fail closed
        return ["the holds register or a release list could not be read whole"]
    try:                                    # G123 - the gate reads the matrix; not read whole: every hold refused
        matrix = matrix_rows()
    except Exception:                       # noqa: BLE001
        return [MATRIX_UNREAD]
    whats = {str(r.get("what")) for r in table.values() if isinstance(r, dict)}
    cur = exit_manifest()                   # G136a - the two exits, on the Owner's current signed manifest only
    answered = exited_items(matrix, cur)
    unsigned = [i for i in scholar + other if i.get("status") != SIGNED_OFF and not _exited(i, answered, matrix)]
    out, seen, gated = matrix_refusals(scholar + other, matrix, jurisdiction_exits(matrix, cur)), set(), {}
    out += census_refusals(unsigned, table, matrix)
    for i in unsigned:
        g = item_gates(i, table, matrix)
        if g is None:
            named = list(i.get(ITEM_HOLDS) or [])
            why = ("an item that names no hold is not signed off: " if not named and i["what"] not in whats
                   else "an item that names a hold the register does not hold is not signed off: "
                   if [h for h in named if h not in table]
                   else "a regulatory item whose hold ids the release matrix does not bear out is not signed off "
                        "(it gates every hold): ") + i["what"]
            if why not in seen:
                seen.add(why)
                out.append(why)
        else:
            for h in g:
                gated.setdefault(h, []).append(i)
    out.sort()
    for hid in hold_ids:
        r = table.get(hid)
        if not isinstance(r, dict):
            out.append(f"{hid} is not a hold of the register")
            continue
        if hid in census_bare({hid: r}):
            out.append(HOLD_CENSUS_MISSING.format(hid=hid))
        what = r.get("what")
        if what not in {i["what"] for i in (scholar if religious_delivery(r) else scholar + other)}:
            out.append(f"{hid} is not on " + ("the scholar review list" if religious_delivery(r) else "either list"))
        elif hid in gated:
            out.append(f"{hid}'s item is not signed off")
    return out


def release_gate() -> dict:
    """W2702 - the lists before public release and whether they refuse any hold: refused while any item is not signed
    off, while a hold has no item on either list, and whenever a list or the register cannot be read whole. B1 (the
    Owner's ruling of 11 Dec 2026, OD-V11): which holds that refuses is hold_release_refusals' answer, hold by hold
    (the one rule released() and gate E ask); `refused` here is True while the lists refuse at least one hold."""
    out = {"scholar_review": [], "before_public_release": [], "open": None, "not_listed": [], "refused": True,
           "said": GATE_UNREAD, "basis": GATE_BASIS, "core": core_gate()}      # G123 - the un-held core's own gate
    try:
        table, scholar, other = rows(), _items(SCHOLAR_LIST), _items(RELEASE_LIST)
    except Exception:                       # noqa: BLE001 - a list not read whole refuses public release
        return out
    listed = {i["what"] for i in scholar + other}
    #  review 2 - a religious delivery is listed only on the scholar review list (moved by hand to the other list, it
    #  is not listed: the scholar's review cannot be skipped by editing a file)
    on_scholar = {i["what"] for i in scholar}
    missing = sorted(str(r.get("what")) for r in table.values() if isinstance(r, dict) and (
        r.get("what") not in listed or (religious_delivery(r) and r.get("what") not in on_scholar)))
    still = [i for i in scholar + other if i["status"] != SIGNED_OFF]
    bare = census_bare(table)                   # batch E landing - a hold with no census facts refuses, signed or not
    refused = bool(still or missing or bare)
    said = GATE_REFUSED.format(n=len(still), m=len(missing)) if refused else GATE_CLEAR
    if bare:
        said += " " + CENSUS_MISSING.format(ids=", ".join(bare)).replace("every hold is refused", "each is refused")
    out.update(scholar_review=scholar, before_public_release=other, open=len(still), not_listed=missing,
               no_census=bare, refused=refused, said=said)
    return out



#  G123 (P18.14 clause 4; critique 2 of 24 Dec, finding 1; the Owner's decision 13 of the wave 4 replan) - THE UN-HELD
#  CORE UNDER THE GATE. The gate above is per hold, and the core is no hold: entities, Genesis, Business Development,
#  the generated application and the Law pages' tools open to whoever has an account. So making an account is the
#  core's public opening, and it reads this gate: an account made by the administrator for someone other than the
#  Owner (neither a review account nor the Owner's own), an invitation that is not a reviewer's, and self-serve sign-up
#  are each refused while a row of the matrix that touches the core is unresolved, while its release item is not
#  signed off, or while no current release manifest of the Owner's names the core (CORE_SCOPE). The rows: every row
#  that touches every hold (data protection's fee and complaints, the children's code, the EU rows, consumer terms),
#  the DPIA, the reserved legal activities (the Law pages) and Online Safety (any user-to-user part of the core). It
#  can ONLY refuse: it opens, releases and switches nothing; the Owner's own account, the review accounts (their own
#  command and the reviewer role) and the local preview are not asked. A register, list or manifest store not read
#  whole refuses. CORE_GATE_ENFORCED is True in the product; only the older guards' fixture (integration_tests/
#  conftest.py) turns it off, for the length of one test, as W1900's fixture does.
CORE_SCOPE = "core"
CORE_ROWS = ("uk-dp-fee", "uk-dp-dpia", "uk-dp-complaints", "uk-law-reserved", "uk-consumer-terms",
             "uk-osa-user-to-user", "uk-childrens-code", "eu-ai-act", "eu-cyber-resilience",
             "uk-device-storage-and-marketing", "uk-dp-transfers-abroad", "uk-equality-accessibility",
             "eu-dp-and-online-platforms")                                  # the last four: G178 (W3522, FU-3485)
CORE_GATE_ENFORCED = True
CORE_REFUSED = ("Not yet: this would open the platform's core (entities, Genesis, Business Development, the generated "
                "application and the Law pages' tools) to someone other than the Owner, and the release gate refuses "
                "it ({why}). Nothing was created. Review accounts and the local preview are unaffected.")
CORE_CLEAR = ("Every row of the matrix that touches the core is resolved and signed off, and the Owner's current "
              "release manifest names the core: making an account is no longer refused by this gate.")
CORE_BASIS = ("agentic_core/holds.py core_gate over docs/REGULATORY_APPLICABILITY.json (CORE_ROWS and every row that "
              "touches every hold), docs/BEFORE_PUBLIC_RELEASE.json and the Owner's release manifests, read whole: a "
              "refusal only (G123)")


def core_rows(matrix: dict) -> list:
    """G123 - the rows that touch the core: CORE_ROWS and every row of the matrix that touches every hold."""
    return list(CORE_ROWS) + sorted(k for k, r in matrix.items() if r.get("every") is True and k not in CORE_ROWS)


def core_release_refusals() -> list:
    """G123 - why opening the core is refused, row by row; [] only when every core row is resolved by a professional's
    answer, its release item (if still listed) is signed off, and the current manifest names the core."""
    try:
        matrix, other = matrix_rows(), _items(RELEASE_LIST)
    except Exception:                       # noqa: BLE001 - not read whole: fail closed
        return [MATRIX_UNREAD + " (or the list before public release)"]
    items = {i["what"]: i for i in other}
    out = []
    exits = jurisdiction_exits(matrix, exit_manifest())     # G136a (FU-3132) - a non-UK row, by the manifest only
    for rid in core_rows(matrix):
        r = matrix.get(rid)
        if rid in exits and r is not None:
            continue
        if r is None:
            out.append(f"{rid}: a row of the core is not in the regulatory register")
            continue
        if r.get("status") not in MATRIX_RESOLVED:
            out.append(f"{rid}: not yet resolved by a professional's answer")
        it = items.get(r.get("release_item"))
        if it is not None and it.get("status") != SIGNED_OFF:
            out.append(f"{rid}: its release item is not signed off")
    #  G178 review (W3522) - a row that is not the core's own refuses the core too once it is gone: the register read is
    #  then not the one the gate knows, so what the rest of it says cannot be relied on
    out += [f"{rid}: a row the gate knows is not in the regulatory register" for rid in MATRIX_ROWS
            if rid not in matrix and rid not in CORE_ROWS]
    if not manifest_allows(CORE_SCOPE):
        out.append(f"no current release manifest of the Owner's names the core ('{CORE_SCOPE}')")
    return out


def core_gate() -> dict:
    """G123 - the core's gate as release_gate() answers it: refused unless core_release_refusals() is empty."""
    try:
        why = core_release_refusals()
    except Exception:                       # noqa: BLE001 - fail closed
        why = [MATRIX_UNREAD]
    return {"refused": bool(why), "refusals": why, "rows": _core_named(why),
            "said": core_said(why) if why else CORE_CLEAR, "basis": CORE_BASIS}


def _core_named(why: list) -> list:
    return sorted({w.split(":", 1)[0] for w in why if w[:3] in ("uk-", "eu-")})


def core_said(why: list) -> str:
    return CORE_REFUSED.format(why="; ".join(why))


def core_refusal(*, review: bool = False, owner_own: bool = False) -> str:
    """G123 - the refusal an account-making path raises (403), or "" when it is not refused. A review account and the
    Owner's own are never asked; nor is anything while the older guards' fixture has the gate off. Reads release_gate()."""
    if review or owner_own or CORE_GATE_ENFORCED is not True:
        return ""
    try:
        gate = release_gate().get("core") or {}
    except Exception:                       # noqa: BLE001 - fail closed
        gate = {}
    if gate.get("refused") is False:
        return ""
    return str(gate.get("said") or core_said([MATRIX_UNREAD]))

#  W2808 (V06, P13.8; the IVVA 2.0 design of 6 Dec 2026, critique B4) - THE RELEASE MANIFEST, AN ADDITIONAL REFUSAL ONLY.
#  Two kinds of the Owner's records, written only by the Owner's command on the machine (agentic_core/owner_records.py,
#  which imports these definitions so the writer writes what this reader reads; nothing under agentic_core imports the
#  writer, and no route, page, tester, reviewer or AI account writes either kind):
#    "external-document" - an outside professional's report, certificate or registration the Owner holds: its kind, its
#        issuer as stated, the sha256 digest of the file kept on the Owner's machine (never the file), issued, expiry;
#    "release-manifest" - the commit, the configuration fingerprints, the hold ids opened, the audience (the public),
#        the jurisdictions, the integrations, the data classes, and the outside documents by digest, each with the holds
#        that rely on it; fingerprinted by manifest_hash over those fields.
#  Each is appended, never edited; a withdrawal is a later record naming the fingerprint; the latest record for a
#  fingerprint decides. released() asks manifest_allows() AFTER its two unchanged conditions, so a manifest can only
#  hold a feature back, never release one: the hold must be named in the newest manifest, not withdrawn (review 1: a
#  withdrawn newest manifest revives no older one: nothing is released until a manifest is recorded again), and every
#  document it relies on must be current (recorded, not withdrawn, issued on or before today, expiring on or after
#  today). An expired document suspends exactly the holds that rely on it. A store that cannot be read whole, or any
#  record in it that is not exactly what the writer writes, names nothing (fail closed: the held sites answer 423 as
#  today). B1 (the Owner's ruling of 11 Dec 2026, OD-V11): the lists are asked per hold (hold_release_refusals), not
#  as one global gate. A religious delivery still needs the scholar list: the manifest never bypasses it.
#  G58 (FU-2710, FU-2452) - and two more refusals, each additional only: every release of either kind carries the
#  Owner's signature over its canonical fields by the one key pinned in docs/OWNER_SIGNING_KEY.json (owner_signing; a
#  store holding one that does not verify names nothing, and while the pin is pending none verifies), and a manifest
#  names nothing unless its commit and one of its configurations are the running build's (running_build).
MANIFEST_KIND = "release-manifest"
DOCUMENT_KIND = "external-document"
#  G58 (FU-2710) - the kinds read here that carry the Owner's signature (the other kinds this reader serves - a held
#  scholarly copy, an instrument's clearance - are unchanged; owner_records.SIGNED_KINDS names the same two)
SIGNED_RECORD_KINDS = (MANIFEST_KIND, DOCUMENT_KIND)
MANIFEST_STORE = "owner_release_manifests.json"
DOCUMENT_STORE = "owner_external_documents.json"
OWNER_BY = "the Owner's command on the machine (owner_records)"       # owner_records.BY, which reads it from here
AUDIENCE_PUBLIC = "public"
MANIFEST_LISTS = ("configurations", "jurisdictions", "integrations", "data_classes")
MANIFEST_FIELDS = ("commit", "configurations", "holds", "audience", "jurisdictions", "integrations", "data_classes",
                   "documents")
DOCUMENT_FIELDS = ("doc_kind", "issuer", "digest", "issued", "expiry")
MANIFEST_ATTESTATIONS = {
    "manifest_read_whole": "the Owner has read this manifest whole: its commit, configurations, holds, audience, "
                           "jurisdictions, integrations, data classes and the documents each hold relies on",
}
DOCUMENT_ATTESTATIONS = {
    "document_read_whole": "the Owner has read the document whole, and the file the digest names is that document",
}
MANIFEST_NONE = ("No current release manifest of the Owner's is recorded (none, or the newest withdrawn, which "
                 "revives no older one): no hold is released to the public.")
MANIFEST_UNREAD = "The Owner's release manifests or outside documents could not be read whole: no hold is released."
MANIFEST_CURRENT = ("The Owner's newest release manifest names {n} hold(s); {s} of them are suspended by an "
                    "outside document that is not current. A named hold still waits for its dated release and for "
                    "every item of the lists before public release.")
MANIFEST_DATA_SHORT = ("The Owner's newest release manifest does not say all the kinds of personal data this release "
                       "keeps, so it names nothing: {why}. No hold is released until a whole one is recorded.")
MANIFEST_BASIS = ("agentic_core/holds.py manifest_state over the Owner's records release-manifest and external-document "
                  "(owner_records), read whole: an additional refusal only, asked after released_on and release_gate")
_HEX = "0123456789abcdef"
_TEXT_MAX = 200


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _is_day(value) -> bool:
    import datetime as _dt
    if not (isinstance(value, str) and len(value) == 10):
        return False
    try:
        return _dt.date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _is_hex(value, lo: int, hi: int) -> bool:
    return isinstance(value, str) and lo <= len(value) <= hi and all(c in _HEX for c in value)


def _text(value, what: str) -> str:
    if not (isinstance(value, str) and value.strip() == value and 0 < len(value) <= _TEXT_MAX
            and value.isprintable()):
        raise ValueError(f"{what} is a line of plain text, at most {_TEXT_MAX} characters")
    return value


def _texts(value, what: str, nonempty: bool = False) -> list:
    if not isinstance(value, list) or (nonempty and not value):
        raise ValueError(f"{what} is a list" + (" naming at least one" if nonempty else ""))
    out = [_text(v, f"each of {what}") for v in value]
    if len(set(out)) != len(out):
        raise ValueError(f"{what} names one twice")
    return out


def manifest_fields(raw) -> dict:
    """W2808 - a release manifest's fields, checked whole (the writer and this reader both ask it): anything else, or
    anything missing, is refused with ValueError."""
    if not isinstance(raw, dict) or set(raw) != set(MANIFEST_FIELDS):
        raise ValueError("a release manifest carries exactly: " + ", ".join(MANIFEST_FIELDS))
    if not _is_hex(raw["commit"], 40, 40):
        raise ValueError("commit is the full 40-character commit id, in lower case")
    if raw["audience"] != AUDIENCE_PUBLIC:
        raise ValueError(f"audience is {AUDIENCE_PUBLIC!r}: the review accounts' access needs no manifest (W2702)")
    out = {"commit": raw["commit"], "audience": AUDIENCE_PUBLIC,
           "holds": _texts(raw["holds"], "holds", nonempty=True)}
    for key in MANIFEST_LISTS:
        out[key] = _texts(raw[key], key, nonempty=key in ("configurations", "jurisdictions"))
    docs = raw["documents"]
    if not isinstance(docs, list):
        raise ValueError("documents is a list of {digest, for}")
    out["documents"] = []
    for d in docs:
        if not isinstance(d, dict) or set(d) != {"digest", "for"} or not _is_hex(d["digest"], 64, 64):
            raise ValueError("each document is {digest: its sha256 in lower case, for: the holds relying on it}")
        dep = _texts(d["for"], "a document's holds", nonempty=True)
        if set(dep) - set(out["holds"]):
            raise ValueError("a document's holds are holds the manifest names")
        out["documents"].append({"digest": d["digest"], "for": dep})
    if len({d["digest"] for d in out["documents"]}) != len(out["documents"]):
        raise ValueError("documents names one digest twice")
    return out


#  G182 (FU-3487) - WHAT A RELEASE KEEPS, IN ONE PLACE. The class words with their meanings, and what the pages and
#  accounts keep beyond any hold, each class with its reason read from the code. scripts/touch_census.py (not in the
#  release image) takes both from here; so does IVVA's draft. EVERY_RELEASE names the places no hold holds: an account is
#  made, and these pages answer it, whichever holds a release names, so their classes are kept by every release.
DATA_CLASS_SAID = {
    "identity_contact": "who a person is and how to reach them: a name, an email or postal address, an account and its "
                        "sign-in records",
    "religious": "a person's religious practice or belief",
    "health": "a person's health or care",
    "children": "a child's own account, learning or safety",
    "recording": "a recording of a person's voice",
    "location": "where a person is, or where an event is",
    "posted_words": "words a person writes for others to read, or in private",
    "money": "money: prices, balances, pay, debts, gifts and what a person or business owes or earns",
    "family": "family life: a partner, a relative, a child, a home shared or a relationship ended",
    "criminal_matters": "an offence alleged, charged or proved, against anyone the words name",
}
DATA_CLASSES = tuple(DATA_CLASS_SAID)
PLACES = {
    "an account": {
        "identity_contact": "an account is kept under its name and, when invited, its email address, with its sign-in "
                            "records (agentic_core/auth/invite.py, agentic_core/auth/core.py)"},
    "the Law pages": {
        "identity_contact": "a document's parties are typed by name and address (agentic_core/api/law.py, parties)",
        #  G170 review - said of what is KEPT: the urgent routes and the refused own-case question keep nothing
        "health": "a document pasted in, or a question, may turn on illness, injury or disability; what the three Law "
                  "forms are sent is kept with its owner while sign-in is on (agentic_core/api/kept.py)",
        "money": "a contract, a wage claim and a debt are about money",
        "family": "a document pasted in, or a question, may be about a relationship, a home or a child; kept the same way",
        "criminal_matters": "a document pasted in, or a question, may name an offence; kept the same way"},
    "Care's tools": {
        "identity_contact": "a care plan and a handover may name the person cared for (agentic_core/api/care.py)",
        "health": "a care plan, a handover and a published score are about a person's health",
        "children": "a care plan or a handover may be for a child; a safeguarding concern said to be about a child is "
                    "answered with the children's route and is not kept",
        "family": "a care plan and a safeguarding concern speak of relatives and carers",
        "criminal_matters": "a safeguarding concern may say that someone was abused"},
    "the Religion page": {
        "religious": "what its five forms are sent is kept with its owner while sign-in is on (agentic_core/api/kept.py)"},
    "sharing and reporting": {
        "family": "the guardian link keeps which adult is a child's parent or guardian "
                  "(agentic_core/auth/child_accounts.py)",
        "criminal_matters": "a report to a moderator may allege harassment, hate or another wrong against a person "
                            "(agentic_core/religious_domain/moderation.py)"},
    #  G178 review (W3522) - what the pages write in the person's own browser (docs/PRIVACY_FACTS.json has the list)
    "a person's own device": {
        "identity_contact": "the sign-in keys, and the name typed in Genesis "
                            "(apps/workstation-superapp/src/lib/auth.ts, genesisIdea.ts)",
        "religious": "a kept result or an unsent text may speak of a person's faith "
                     "(apps/workstation-superapp/src/lib/outputHistory.ts, drafts.ts)",
        "health": "a kept result or an unsent text may speak of a person's health (the same two files)",
        "posted_words": "unsent text, the idea typed in Genesis and part of what was asked (the same files)"},
    "a marketplace listing": {
        "posted_words": "a seller writes a listing's name and description for others to read "
                        "(agentic_core/api/marketplace.py)"},
    "the Owner's own business": {
        "identity_contact": "a sole trader's own name and address are stated on business papers "
                            "(companies-act-2006-business-names)"},
}
EVERY_RELEASE = ("an account", "the Law pages", "Care's tools", "the Religion page", "a person's own device",
                 "a marketplace listing")
#  Which places each row of the regulatory register covers, and the rows that touch every hold (they take every place)
ROW_PLACES = {
    "uk-osa-user-to-user": ("an account", "sharing and reporting", "a marketplace listing"),
    "uk-dp-dpia": ("an account", "the Law pages", "Care's tools", "the Religion page", "sharing and reporting"),
    "uk-care-intended-purpose": ("an account", "Care's tools"),
    "uk-law-reserved": ("an account", "the Law pages"),
    "uk-money-simulated-wst": ("an account",),
    "uk-money-subscription": ("an account",),
    "uk-money-marketplace": ("an account", "a marketplace listing"),
    "uk-money-custody": (), "uk-money-investment": (), "uk-money-tokenisation": (), "uk-money-swf": (),
    "uk-incorporation-trigger-1": ("the Owner's own business",),
    "uk-platform-seller-reporting": ("an account", "a marketplace listing"),
    "uk-gifts-and-fundraising": ("an account",),
}
EVERY_HOLD_ROWS = ("uk-childrens-code", "uk-dp-fee", "uk-dp-complaints", "eu-ai-act", "eu-cyber-resilience", "uk-consumer-terms",
                   "uk-device-storage-and-marketing", "uk-dp-transfers-abroad", "uk-equality-accessibility",
                   "eu-dp-and-online-platforms")
RELEASE_KEEPS = tuple(c for c in DATA_CLASSES if any(c in PLACES[p] for p in EVERY_RELEASE))
DATA_LEFT_OUT = "the manifest's data list leaves out {cls}, which {who} keeps"
DATA_UNKNOWN = "the manifest's data list names {cls}, which is not a class of this platform's list"
DATA_NO_CENSUS = "{hid} has no census of its data classes, or one naming a class not on the list, so what it keeps is not known"
DATA_UNREAD = "the holds register could not be read whole, so what the manifest's holds keep is not known"


def manifest_data_refusals(fields) -> list:
    """G182 (FU-3487) - why a manifest's data list is not complete, class by class; [] when it names every class each hold
    it names keeps (the register's census) and every class every release keeps (RELEASE_KEEPS), and no word outside
    DATA_CLASSES. Naming more than is kept refuses nothing. It is asked beside manifest_fields and never within it: the
    store's older records are read by their form alone, so a census that grows never makes the store unreadable; the
    newest manifest then names nothing until the Owner records a whole one."""
    given = fields.get("data_classes") if isinstance(fields, dict) else None
    named = fields.get("holds") if isinstance(fields, dict) else None
    if not (isinstance(given, list) and isinstance(named, list)):
        return ["the manifest has no data list, or names no holds"]
    try:
        table = rows()
    except Exception:                       # noqa: BLE001 - not read whole: fail closed
        return [DATA_UNREAD]
    out = [DATA_UNKNOWN.format(cls=c) for c in sorted({str(c) for c in given} - set(DATA_CLASSES))]
    keeps = {c: ["every release"] for c in RELEASE_KEEPS}
    for hid in named:
        if hid == CORE_SCOPE:               # the un-held core keeps what every release keeps
            continue
        row = table.get(hid)
        census = row.get("census") if isinstance(row, dict) else None
        classes = census.get("data_classes") if isinstance(census, dict) else None
        if not isinstance(classes, list) or any(c not in DATA_CLASSES for c in classes):
            out.append(DATA_NO_CENSUS.format(hid=hid))
            continue
        for c in classes:
            keeps.setdefault(c, []).append(hid)
    return out + [DATA_LEFT_OUT.format(cls=c, who=", ".join(keeps[c])) for c in DATA_CLASSES
                  if c in keeps and c not in given]


def manifest_hash(fields: dict) -> str:
    """W2808 - the manifest's fingerprint: sha256 of its checked fields as canonical JSON."""
    import hashlib
    canon = json.dumps(manifest_fields(fields), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def document_fields(raw) -> dict:
    """W2808 - an outside document's fields, checked whole (the writer and this reader both ask it)."""
    if not isinstance(raw, dict) or set(raw) != set(DOCUMENT_FIELDS):
        raise ValueError("an outside document carries exactly: " + ", ".join(DOCUMENT_FIELDS))
    if not _is_hex(raw["digest"], 64, 64):
        raise ValueError("digest is the file's sha256, in lower case")
    if not (_is_day(raw["issued"]) and _is_day(raw["expiry"]) and raw["issued"] <= raw["expiry"]):
        raise ValueError("issued and expiry are days (YYYY-MM-DD), issued on or before expiry")
    return {"doc_kind": _text(raw["doc_kind"], "doc_kind"), "issuer": _text(raw["issuer"], "issuer"),
            "digest": raw["digest"], "issued": raw["issued"], "expiry": raw["expiry"]}


def _attested(spec: dict, given, at: str) -> bool:
    if not isinstance(given, dict) or set(given) != set(spec):
        return False
    return all(isinstance(a, dict) and set(a) == {"answer", "on"} and a["answer"] == "yes" and _is_day(a["on"])
               and a["on"] <= at[:10] for a in given.values())


def store_kept_by_the_owners_user(path) -> None:
    """W2808 review 2 - the provenance the machine can check without an outside service, as the Owner's commands on the
    users store check it (set_password, remove_account, review_accounts: the store owned by the command's uid) and as
    the Owner's word is taken at a terminal (rendering_fetch.typed_at_a_terminal, owner_records): on POSIX a store of the
    Owner's release records is read only when it is a regular file, not a link, owned by this process's uid (the
    platform's user, as docker exec runs the command), and writable by no group and no other user (the writer leaves it
    0600). Anything else raises ValueError, and the caller names nothing (fail closed). The regular file, not a link, is
    asked on every platform. G58 (FU-2474) - ON WINDOWS the store and its folder are asked who owns them and who may
    write them (windows_store_refusal: the owner SID and the DACL, through ctypes, no new dependency): a store or folder
    owned by another SID, or granting write to any SID but the owner's, SYSTEM's and the Administrators', is refused.
    Not a signature on its own: the Owner's signature over each record (FU-2710, owner_signing) is asked beside it."""
    import stat as _stat
    st = os.lstat(path)
    if not _stat.S_ISREG(st.st_mode):
        raise ValueError("a store of the Owner's records that is not a regular file")
    if os.name != "posix":
        for q in (os.path.dirname(os.path.abspath(str(path))), str(path)):
            why = windows_store_refusal(q)
            if why:
                raise ValueError(why)
        return
    if st.st_uid != os.geteuid():
        raise ValueError(f"a store of the Owner's records owned by uid {st.st_uid}, not this process's uid")
    if st.st_mode & (_stat.S_IWGRP | _stat.S_IWOTH):
        raise ValueError("a store of the Owner's records that another user may write")


#  G58 (FU-2474) - THE WINDOWS CHECK. Well-known SIDs that may write a store besides its owner: SYSTEM and the
#  Administrators group. Any write right granted to another SID (Everyone, Users, Authenticated Users, another person)
#  refuses the store. The rights read as a write: generic write/all, write data, append data, write attributes and
#  extended attributes, delete, write the DACL, take ownership.
WINDOWS_TRUSTED_SIDS = ("S-1-5-18", "S-1-5-32-544")
WINDOWS_WRITE_MASK = (0x40000000 | 0x10000000 | 0x00000002 | 0x00000004 | 0x00000010 | 0x00000040 | 0x00000100
                      | 0x00010000
                      | 0x00040000 | 0x00080000)
ACCESS_ALLOWED_ACE = 0
INHERIT_ONLY_ACE = 0x08
#  PR 488 review 1 - the access list's entry kinds: an allow entry (0) and an allow callback entry (9, a conditional
#  allow NTFS honours; the same layout) are asked; a deny entry (1, 6, 10, 12) only takes access away and is passed;
#  any other kind (an object or compound allow, 4, 5, 11) is refused, as one that may grant write. OWNER RIGHTS
#  (S-1-3-4) names the file's owner, already asked: Python 3.12.4+ gives a folder made with mode 0o700 such an entry.
WINDOWS_ALLOW_KINDS = (0, 9)
WINDOWS_DENY_KINDS = (1, 6, 10, 12)
WINDOWS_OWNER_RIGHTS = "S-1-3-4"


def windows_security(path):
    """(owner SID, this process's user SID, [(ace type, access mask, SID)]) of a file or folder on Windows, read with
    GetNamedSecurityInfoW through ctypes. Raises OSError when it cannot be read (the caller refuses). PR 488 (Windows
    leg): every call is declared (argtypes and restype), so a handle or pointer is never cut to 32 bits on 64-bit
    Windows (GetCurrentProcess's pseudo-handle among them); an inherit-only entry (INHERIT_ONLY_ACE) grants nothing on
    the file or folder itself and is left out."""
    import ctypes
    from ctypes import wintypes
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    P, PP = ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
    adv.GetNamedSecurityInfoW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD, PP, PP, PP, PP, PP]
    adv.GetNamedSecurityInfoW.restype = wintypes.DWORD
    adv.ConvertSidToStringSidW.argtypes = [P, ctypes.POINTER(wintypes.LPWSTR)]
    adv.ConvertSidToStringSidW.restype = wintypes.BOOL
    adv.GetAce.argtypes = [P, wintypes.DWORD, PP]
    adv.GetAce.restype = wintypes.BOOL
    adv.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    adv.OpenProcessToken.restype = wintypes.BOOL
    adv.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, P, wintypes.DWORD,
                                        ctypes.POINTER(wintypes.DWORD)]
    adv.GetTokenInformation.restype = wintypes.BOOL
    k32.GetCurrentProcess.argtypes = []
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.LocalFree.argtypes = [P]
    k32.LocalFree.restype = P
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.CloseHandle.restype = wintypes.BOOL

    def sid_text(psid) -> str:
        out = wintypes.LPWSTR()
        if not adv.ConvertSidToStringSidW(psid, ctypes.byref(out)):
            raise OSError(f"a SID could not be read ({ctypes.get_last_error()})")
        try:
            return out.value
        finally:
            k32.LocalFree(ctypes.cast(out, P))
    owner, dacl, sd = P(), P(), P()
    rc = adv.GetNamedSecurityInfoW(str(path), 1, 0x1 | 0x4, ctypes.byref(owner), None, ctypes.byref(dacl), None,
                                   ctypes.byref(sd))           # SE_FILE_OBJECT; OWNER and DACL
    if rc != 0:
        raise OSError(f"the store's security could not be read ({rc})")
    try:
        owner_sid = sid_text(owner)
        aces = []
        if not dacl.value:
            raise OSError("the store has no access list (a NULL access list lets everyone write it)")
        if True:
            class ACL(ctypes.Structure):
                _fields_ = [("rev", ctypes.c_ubyte), ("sbz1", ctypes.c_ubyte), ("size", ctypes.c_ushort),
                            ("count", ctypes.c_ushort), ("sbz2", ctypes.c_ushort)]

            class ACE(ctypes.Structure):
                _fields_ = [("type", ctypes.c_ubyte), ("flags", ctypes.c_ubyte), ("size", ctypes.c_ushort),
                            ("mask", wintypes.DWORD), ("sid_start", wintypes.DWORD)]
            acl = ctypes.cast(dacl, ctypes.POINTER(ACL)).contents
            for i in range(acl.count):
                pace = P()
                if not adv.GetAce(dacl, i, ctypes.byref(pace)):
                    raise OSError(f"an entry of the store's access list could not be read ({ctypes.get_last_error()})")
                ace = ctypes.cast(pace, ctypes.POINTER(ACE)).contents
                if ace.flags & INHERIT_ONLY_ACE:
                    continue                                    # applies to what is created inside, not to this
                same_layout = ace.type in (0, 1, 9, 10)
                aces.append((ace.type, ace.mask, sid_text(P(pace.value + ACE.sid_start.offset)) if same_layout else ""))
        token = wintypes.HANDLE()
        if not adv.OpenProcessToken(k32.GetCurrentProcess(), 0x0008, ctypes.byref(token)):     # TOKEN_QUERY
            raise OSError(f"this process's user could not be read ({ctypes.get_last_error()})")
        try:
            size = wintypes.DWORD()
            adv.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))                      # TokenUser
            buf = ctypes.create_string_buffer(size.value)
            if not adv.GetTokenInformation(token, 1, ctypes.cast(buf, P), size, ctypes.byref(size)):
                raise OSError(f"this process's user could not be read ({ctypes.get_last_error()})")
            me = sid_text(ctypes.cast(buf, PP).contents)         # TOKEN_USER: SID_AND_ATTRIBUTES, its Sid first
        finally:
            k32.CloseHandle(token)
        return owner_sid, me, aces
    finally:
        k32.LocalFree(sd)


def windows_store_refusal(path, read=None):
    """G58 (FU-2474) - why a store (or its folder) of the Owner's records is not read on Windows, or None: owned by
    another SID than this process's user, SYSTEM or the Administrators (a file an elevated administrator's process
    creates is owned by the Administrators group, PR 488's Windows leg; those SIDs are trusted to write it already), or
    granting a write right to any SID but its owner's, this process's user's, SYSTEM's and the Administrators'. `read`
    stands in for windows_security in the guard (it runs where Windows is not). The refusal names why a read failed."""
    try:
        owner, me, aces = (read or windows_security)(path)
    except (OSError, AttributeError, ValueError) as why:
        return f"a store of the Owner's records whose owner and access list could not be read ({why})"
    if owner != me and owner not in WINDOWS_TRUSTED_SIDS:
        return f"a store of the Owner's records owned by another Windows account ({owner})"
    for kind, mask, sid in aces:
        if kind in WINDOWS_DENY_KINDS:
            continue
        if kind not in WINDOWS_ALLOW_KINDS or (mask & WINDOWS_WRITE_MASK
                                               and sid not in (owner, me, WINDOWS_OWNER_RIGHTS, *WINDOWS_TRUSTED_SIDS)):
            return f"a store of the Owner's records that another Windows account may write ({sid or kind})"
    return None


def _owner_records(path, kind: str, fp: str, fields, spec: dict) -> list:
    """W2808 - one store of the Owner's records, read whole and checked record by record: a record that is not exactly
    what owner_records writes (its kind, action, fingerprint, fields, attestations, time and writer), or a withdrawal
    naming no earlier release, raises - the caller names nothing (fail closed)."""
    from agentic_core.config import read_json_strict
    if path.exists():
        store_kept_by_the_owners_user(path)
    rows_ = read_json_strict(path, list, expect=list) if path.exists() else []
    seen = set()
    for r in rows_:
        if not isinstance(r, dict) or r.get("kind") != kind or r.get("by") != OWNER_BY:
            raise ValueError(f"a record that is not the Owner's {kind}")
        at = r.get("at")
        if not (isinstance(at, str) and len(at) == 20 and _is_day(at[:10]) and at[10] == "T" and at[-1] == "Z"):
            raise ValueError("a record's time is missing")
        if r.get("action") == "withdraw":
            if set(r) - {"signature"} != {"kind", "action", fp, "at", "by"} or r[fp] not in seen:
                raise ValueError("a withdrawal names no earlier release")
            #  G58 (FU-2710) - a withdrawal only holds back, so it is read unsigned; one that carries a signature that
            #  does not verify is not the Owner's, and the store names nothing
            if kind in SIGNED_RECORD_KINDS and "signature" in r and not _signed(r):
                raise ValueError("a withdrawal whose signature is not the Owner's key's")
        elif r.get("action") == "release":
            #  G58 (FU-2710) - every release carries the Owner's signature over its canonical fields, by the pinned
            #  key: unsigned, wrongly signed, signed by another key, or no key pinned yet - the store names nothing
            if kind in SIGNED_RECORD_KINDS and not _signed(r):
                raise ValueError("a release that does not carry the Owner's signature by the pinned key")
            body = {k: v for k, v in r.items() if k not in ("kind", "action", "at", "by", "attestations",
                                                            "signature")}
            if not _attested(spec, r.get("attestations"), at):
                raise ValueError("a release whose attestations are not the Owner's yes to each condition")
            given = body.pop(fp, None) if fp != "digest" else body.get(fp)
            if fields(body) != body:
                raise ValueError(f"a {kind} that is not whole")
            if fp == "manifest_hash" and manifest_hash(body) != given:
                raise ValueError("a manifest whose fingerprint is not its fields'")
            seen.add(r[fp])
        else:
            raise ValueError("a record whose action is neither release nor withdraw")
    return rows_


def _signed(record) -> bool:
    """G58 (FU-2710) - whether a record carries the Owner's signature by the pinned key (agentic_core/owner_signing)."""
    from agentic_core import owner_signing
    return owner_signing.verify_record(record)


#  G58 (FU-2452; P13.14, change-triggered requalification G12) - A MANIFEST NAMES NOTHING FOR ANOTHER BUILD. The
#  manifest records the commit and the configuration fingerprints it was written for; the reader compares them with the
#  running build: its commit (BUILD_COMMIT_SETTING, set when the image is built; else unknown)
#  and its configuration's fingerprint (configuration_fingerprint: the protected switches and the environment, as this
#  process reads them). A manifest whose commit is not the running one, or which names no fingerprint the running
#  configuration has, names nothing: an additional refusal only, as every other condition of the manifest is.
BUILD_COMMIT_SETTING = "WORKSTATION_BUILD_COMMIT"
MANIFEST_OTHER_BUILD = ("The Owner's newest release manifest was written for another build (its commit or its "
                        "configuration is not the running one's), so it names nothing: no hold is released until a "
                        "manifest is recorded for this build.")


def running_commit():
    """The running build's commit (40 hex) as the image was built with it (BUILD_COMMIT_SETTING), or None when it is
    not known: no manifest then names anything (fail closed)."""
    v = (os.environ.get(BUILD_COMMIT_SETTING) or "").strip().lower()
    return v if _is_hex(v, 40, 40) else None


def configuration_fingerprint(env=None) -> str:
    """The running configuration's fingerprint: sha256 of the protected switches (sandbox/contain.SWITCHES) and the
    environment's name, each as this process reads it (stripped, lower case; unset is empty), as canonical JSON. G122 -
    given `env` (a mapping), the same fingerprint of that configuration instead (IVVA's manifest draft names the one
    with every protected switch off); the running one is unchanged."""
    import hashlib
    from agentic_core.sandbox.contain import SWITCHES
    src = os.environ if env is None else env
    state = {k: (src.get(k) or "").strip().lower() for k in sorted(set(SWITCHES) | {"ENVIRONMENT"})}
    canon = json.dumps(state, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return "cfg-" + hashlib.sha256(canon.encode("utf-8")).hexdigest()


def running_build() -> dict:
    """What a manifest must name to name anything: the running commit and the running configuration's fingerprint."""
    return {"commit": running_commit(), "configuration": configuration_fingerprint()}


def built_for_this(cur) -> bool:
    """FU-2452 - whether a manifest was written for the running build: its commit the running one, and the running
    configuration's fingerprint among its configurations. Unknown is False."""
    try:
        run = running_build()
        return bool(isinstance(cur, dict) and run["commit"] and cur.get("commit") == run["commit"]
                    and run["configuration"] in (cur.get("configurations") or []))
    except Exception:                       # noqa: BLE001 - fail closed
        return False


def manifest_path():
    from agentic_core.config import data_path
    return data_path(MANIFEST_STORE)


def document_path():
    from agentic_core.config import data_path
    return data_path(DOCUMENT_STORE)


def manifest_records() -> list:
    """W2808 - the Owner's release-manifest records, in the order written (raises when not read whole)."""
    return _owner_records(manifest_path(), MANIFEST_KIND, "manifest_hash", manifest_fields, MANIFEST_ATTESTATIONS)


def document_records() -> list:
    """W2808 - the Owner's external-document records, in the order written (raises when not read whole)."""
    return _owner_records(document_path(), DOCUMENT_KIND, "digest", document_fields, DOCUMENT_ATTESTATIONS)


def _latest(records: list, fp: str) -> dict:
    """The latest record for each fingerprint (it decides: a withdrawal undoes the release before it)."""
    out = {}
    for r in records:
        out[r[fp]] = r
    return out


def current_manifest(records=None):
    """W2808 - the newest release-manifest record, or None once it is withdrawn. Review 1 (the Owner's standing rule,
    11 Dec 2026): withdrawing the newest manifest never revives an older one, though that older one was never withdrawn
    (fail closed): every hold waits until the Owner records a manifest again, by a release record later than the
    withdrawal. Withdrawing an older manifest leaves the newest one standing."""
    records = manifest_records() if records is None else records
    cur = None
    for r in records:
        if r["action"] == "release":
            cur = r
        elif cur is not None and r["manifest_hash"] == cur["manifest_hash"]:
            cur = None
    return cur


def document_current(rec, today: str) -> bool:
    """W2808 - an outside document is current while its latest record is a release, issued on or before today and
    expiring on or after it."""
    return (isinstance(rec, dict) and rec.get("action") == "release" and rec["issued"] <= today <= rec["expiry"])


def manifest_state() -> dict:
    """W2808 - what the Owner's release manifest allows, read-only (the release lists' route answers it beside the two
    lists): the current manifest (its fields and fingerprint), each document it relies on and whether it is current,
    the holds it names, those an outside document suspends, and those it allows. The issuer as stated is not answered.
    Not read whole: names nothing."""
    out = {"readable": False, "current": None, "documents": [], "named": [], "suspended": {}, "allows": [],
           "said": MANIFEST_UNREAD, "basis": MANIFEST_BASIS}
    try:
        today = _today()
        cur = current_manifest(manifest_records())
        docs = _latest(document_records(), "digest")
    except Exception:                       # noqa: BLE001 - a store not read whole names nothing
        return out
    out["readable"] = True
    out["running"] = running_build()            # G58 (FU-2452) - what a manifest must name to name anything
    if cur is None:
        out["said"] = MANIFEST_NONE
        return out
    suspended = {}
    for d in cur["documents"]:
        rec = docs.get(d["digest"])
        ok = document_current(rec, today)
        out["documents"].append({"digest": d["digest"], "for": list(d["for"]), "current": ok,
                                 "doc_kind": rec.get("doc_kind") if isinstance(rec, dict) else None,
                                 "issued": rec.get("issued") if isinstance(rec, dict) else None,
                                 "expiry": rec.get("expiry") if isinstance(rec, dict) else None,
                                 "withdrawn": bool(isinstance(rec, dict) and rec.get("action") == "withdraw"),
                                 "recorded": rec is not None})
        if not ok:
            for h in d["for"]:
                suspended.setdefault(h, []).append(d["digest"])
    named = list(cur["holds"])
    this_build = built_for_this(cur)            # G58 (FU-2452) - another build's manifest names nothing
    short = manifest_data_refusals(cur)         # G182 (FU-3487) - an incomplete data list names nothing
    out.update(current={k: cur[k] for k in ("manifest_hash", "at", *MANIFEST_FIELDS)}, named=named,
               suspended=suspended, allows=[h for h in named if h not in suspended] if this_build and not short else [],
               this_build=this_build, data_refusals=short,
               said=(MANIFEST_OTHER_BUILD if not this_build else MANIFEST_DATA_SHORT.format(why="; ".join(short)) if short
                     else MANIFEST_CURRENT.format(n=len(named), s=len(suspended))))
    return out


def manifest_allows(hold_id: str) -> bool:
    """W2808 - True only for a hold the current manifest names (audience the public) whose every relied-on document is
    current; anything unknown, withdrawn, expired or unreadable is False."""
    try:
        st = manifest_state()
        return bool(st["readable"] and st["current"] and st["current"]["audience"] == AUDIENCE_PUBLIC
                    and st.get("this_build") is True and hold_id in st["allows"])
    except Exception:                       # noqa: BLE001 - fail closed
        return False


def rows() -> dict:
    """The register's rows by id. A register that cannot be read whole raises: no hold is ever opened from it."""
    d = json.loads(REGISTER.read_text(encoding="utf-8"))
    return {r["id"]: r for r in d["holds"]}


def row(hold_id: str) -> dict:
    """One row; a hold id the register does not hold raises KeyError (a site naming no row is a defect)."""
    return rows()[hold_id]


def released(hold_id: str) -> bool:
    """Whether the Owner's dated release of this hold to the public is in its row (none is, in this tree)."""
    on = row(hold_id).get("released_on")
    if not (isinstance(on, str) and len(on) == 10 and on <= time.strftime("%Y-%m-%d", time.gmtime())):
        return False
    #  W2702 - and nothing open on the lists before public release (the scholar's review of every religious item, every
    #  other hold's public condition); a list not read whole releases nothing. B1 (the Owner's ruling of 11 Dec 2026,
    #  OD-V11, FU-2310): asked for THIS hold - its own items and every item that names no hold; an item open on another
    #  hold no longer refuses it
    try:
        if hold_release_refusals([hold_id]):
            return False
    except Exception:                       # noqa: BLE001 - fail closed
        return False
    #  W2808 (V06, P13.8) - AND the hold named in the Owner's newest release manifest, not withdrawn, every outside
    #  document it relies on current: an additional refusal only (a manifest never releases what the above holds)
    return manifest_allows(hold_id)


#  W3400 (P6.21) - THE PREVIEW'S INDEX, a read path beside released(): what the Owner's local preview shows of each hold
#  and what the public still waits for. It reads the register and the two lists and writes nothing; released(),
#  release_gate() and is_open() for everyone else are unchanged by it.
PREVIEW_SAID = ("The Owner's local preview: every built hold but H10 and H25 is shown to the Owner on this laptop, "
                "and nothing is released; each row says what the public is still waiting for.")


def preview_view() -> dict:
    """Each hold as the Owner's preview shows it: shown or not (and why not), whether it is released (none is), what
    the public waits for, and its items on the lists before public release with their status. A register not read
    whole raises (the caller says so)."""
    table = rows()
    gate = release_gate()
    ready = readiness_rows()                    # G136a (FU-3224) - display only
    items = {}
    for i in (gate.get("scholar_review") or []) + (gate.get("before_public_release") or []):
        items.setdefault(i.get("what"), []).append(i.get("status"))
    out = []
    for k, r in sorted(table.items(), key=lambda kv: (len(kv[0]), kv[0])):
        if not isinstance(r, dict):
            continue
        built = r.get("built") is True
        shown = built and k not in NEVER_OPENS and r.get("opens_for_review_accounts") is True
        why = ("" if shown else "never opens: it waits for an outside identity or real money" if k in NEVER_OPENS
               else "not built yet: it appears here when its round lands" if not built
               else "its register row does not open for review")
        out.append({"id": k, "what": r.get("what"), "built": built, "shown_in_preview": shown, "why_not": why,
                    "held_from_public": stays_held(r) or not released(k), "released": released(k),
                    "today_with_sign_in_off": built and r.get("opens_for_review_accounts") is True
                    and k not in NEVER_OPENS and not stays_held(r),
                    "public_waits_for": r.get("opens_to_the_public_when"),
                    "list_status": items.get(r.get("what"), []),
                    "site": (r.get("site") or {}).get("file") if isinstance(r.get("site"), dict) else None,
                    **readiness_line(ready, k)})
    return {"rows": out, "release_refused": gate["refused"], "release_said": gate["said"], "said": PREVIEW_SAID,
            "readiness_said": READINESS_SAID if ready is not None else READINESS_UNREAD}


#  G136a (FU-3224; G122's draft row 4343) - THE PREVIEW SHOWS EACH HOLD'S READINESS, read-only: IVVA's rendered pack
#  (docs/HOLD_READINESS.json, scripts/hold_readiness.py) gives each row its ready_for_owner and the roles that act on
#  its blocking gaps. Read for display only: released(), release_gate() and is_open() never read it, so it changes no
#  answer of theirs; a render that cannot be read whole shows "not read" on every row, and nothing else changes.
READINESS = REGISTER.parent / "HOLD_READINESS.json"
READINESS_SAID = ("Each row's readiness is IVVA's preparation (docs/HOLD_READINESS.json): ready for the Owner, and who "
                  "acts on its blocking gaps. It is information only: only the Owner releases a hold.")
READINESS_UNREAD = "IVVA's hold readiness (docs/HOLD_READINESS.json) could not be read whole: no row shows its readiness."


def readiness_rows():
    """G136a (FU-3224) - IVVA's readiness packs by hold id, or None when the render cannot be read whole."""
    try:
        d = json.loads(READINESS.read_text(encoding="utf-8"))
        packs = d["holds"]
        if not isinstance(packs, list) or not all(isinstance(p, dict) and isinstance(p.get("id"), str)
                                                  and isinstance(p.get("ready_for_owner"), bool)
                                                  and isinstance(p.get("gaps"), list) for p in packs):
            return None
        return {p["id"]: p for p in packs}
    except Exception:                       # noqa: BLE001 - not read whole: no row shows readiness
        return None


def readiness_line(ready, hold_id: str) -> dict:
    """G136a (FU-3224) - one preview row's readiness: ready_for_owner and who acts on its blocking gaps (roles only)."""
    p = (ready or {}).get(hold_id)
    if p is None:
        return {"ready_for_owner": None, "who_acts": [], "readiness": "not read"}
    who = []
    for g in p["gaps"]:
        if isinstance(g, dict) and g.get("blocks") is True:
            who += [w for w in (g.get("who") or []) if isinstance(w, str) and w not in who]
    return {"ready_for_owner": p["ready_for_owner"], "who_acts": who,
            "readiness": "ready for the Owner" if p["ready_for_owner"] else "not ready for the Owner"}


def review_opened() -> list:
    """The built rows a review account sees opened, for the log."""
    try:
        return sorted(k for k, r in rows().items() if r.get("built") and r.get("opens_for_review_accounts"))
    except Exception:                       # noqa: BLE001 - the log line says the register was not read
        return ["the holds register could not be read"]


def is_open(hold_id: str, user) -> bool:
    """Whether this hold opens for this account: a review account (counted), and from W2702 the administrator signed
    in, sign-in off on a machine that is not production, and a religious delivery for the install's signed-in accounts
    (see the module's words and DELIVERY_RELIGIOUS's)."""
    try:
        table = rows()
    except Exception:                       # noqa: BLE001 - review 2: a register not read whole opens nothing (423)
        return False
    r = table[hold_id]                      # a hold id the register does not hold raises KeyError: a site's defect
    if hold_id in NEVER_OPENS or not isinstance(r, dict) or r.get("opens_for_review_accounts") is not True:
        return False
    #  W3400 (P6.21) - THE OWNER'S LOCAL PREVIEW, this process only (agentic_core/preview): a built row opens, the rows
    #  stays_held keeps back included, for every view but the public's (every hold closed). Asked before anything is
    #  counted: preview is never a review account's use. With preview off (always, outside its launcher) this is None
    #  and the gate answers exactly as before.
    from agentic_core import preview as _pv3400
    _opens3400 = _pv3400.opens_holds()
    if _opens3400 is not None:
        return _opens3400 and r.get("built") is True
    from agentic_core.auth import core
    if not core.auth_enabled():
        #  W2702 - sign-in off (the Owner's own machine): a built hold opens, never on a production deployment
        #  review 1: a row about children, a recording or live sessions (stays_held) opens for review accounts only
        return (r.get("built") is True and not stays_held(r) and not on_production()
                and not core.is_child_account(user))
    kind = core.review_account_kind(user)
    if kind is None:
        #  W2702 - the administrator (the Owner) sees every built hold; any other signed-in account of this install a
        #  religious delivery only, and only while self-serve sign-up is off (never the public)
        acct = _signed_in_account(user)
        if acct is None or r.get("built") is not True:
            return False
        if acct.get("role") == "admin":
            return not stays_held(r)        # review 1: children, recordings, live sessions: review accounts only
        #  review 1: an account made by self-serve sign-up (marked so at signup) is the public's, whenever it was made
        return (religious_delivery(r) and not core.self_serve_signup_enabled()
                and acct.get(core.SELF_SERVE_MARK) is not True)
    if core.reviewer_access_refusal(_signed_in_account(user) or user):
        return False                        # G58 (FU-2666) - a reviewer's access past its expiry opens nothing
    try:
        from agentic_core.auth import review_accounts
        review_accounts.record_use(user, hold_id, kind)
    except Exception:                       # noqa: BLE001 - a use that cannot be counted opens nothing
        return False
    return True
