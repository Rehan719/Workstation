"""G106 (2026-12-24) - THE CHARTER OF WAVES 4 AND 4B: PHASE 18, "THE LIVING ORGANISATION WORKS, AND IVVA RUNS IN-HOUSE".

Plan and register only; no product code. Held here:
- every item P18.1-P18.21 is parsed from the delivery plan, in order, after Phase 17, each with its STATEMENT, its
  numbered ACCEPT clauses, DEPENDS, WHEN (before the final audit) and ROUNDS;
- every item has its open row in the register, and the Owner's row for the archive move waits on the Owner;
- the final audit's code gate refuses while any P18 item is open (AUDIT_GATE_ITEMS' key P18), and no P18 item refuses
  it once all are marked; the renderer lists P5.22 after them;
- the Owner's two rulings of 2026-12-24 are quoted in the Owner's words, and the seventeen decisions are each stated;
- the charter states no valuation or pound figure, no web address, no email and no person's name;
- the organisation-and-generated-enterprise slice is recorded and holds surfaces, and the economic model's dated notes
  cite the ruling and the catalogue version they name.
"""
import json
import re
from pathlib import Path

from agentic_core import plan_followups as pf

ROOT = Path(__file__).resolve().parents[1]
P18 = [f"P18.{n}" for n in range(1, 22)]
RULING_2235 = '"start the wave 4 a and b i want these done before the audit"'
RULING_2105 = '"Follow recommendations"'


def _fable() -> str:
    return (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")


def _register() -> dict:
    return json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))


def _phase_18(fable: str) -> str:
    """The phase's own text: its heading to its COMPLETE line, inclusive."""
    body = pf.delivery_plan_body(fable) or ""
    start = body.index("\nPHASE P18 ")
    end = body.index("\n COMPLETE when P18.1-P18.21 hold", start)
    return body[start + 1:body.index("\n\n", end)]


def _p522_line(fable: str) -> str:
    blk = pf._item_blocks(pf.delivery_plan_body(fable) or "")["P5.22"]
    i = blk.index("PHASE 18 CHARTERED 2026-12-24 (G106)")
    return blk[i:blk.index("Nothing is loosened.", i)]


def _blocks(fable: str) -> dict:
    return pf._item_blocks(pf.delivery_plan_body(fable) or "")


def test_g106_every_p18_item_is_parsed_with_its_accept_after_phase_17():
    fable = _fable()
    items = pf.plan_items(fable)
    p18 = [it for it in items if it["phase"] == "P18"]
    assert [it["slot"] for it in p18] == P18, [it["slot"] for it in p18]
    #  CHANGED ON PURPOSE (wave 4 batch B landing, 25 Dec 2026): P18.1 is marked done by G107 (W3452), with its
    #  COMPLETION RECORD; every other item is still a charter that claims nothing built
    #  CHANGED ON PURPOSE (wave 4 batch C landing, 25 Dec 2026): P18.3 is marked done by G109 (W3458), with its record
    #  CHANGED ON PURPOSE (wave 4 batch D landing, 25 Dec 2026): P18.9 is marked done by G115b (W3464), with its record
    #  CHANGED ON PURPOSE (wave 4 batch E landing, 25 Dec 2026): P18.12 is marked done by G119a+G119b (W3469)
    #  CHANGED ON PURPOSE (wave 4 batch E landing, 25 Dec 2026): P18.2 is marked done by G108a-c (W3470)
    #  CHANGED ON PURPOSE (G131's records pass, 25 Dec 2026): P18.5, P18.10 and P18.15 marked done (W3481, a
    #  placeholder round id the landing renumbers), each with its record
    DONE = {"P18.1": "W3452", "P18.2": "W3470", "P18.3": "W3458", "P18.9": "W3464", "P18.12": "W3469",
            "P18.5": "W3481", "P18.10": "W3481", "P18.15": "W3481",
            #  CHANGED ON PURPOSE (G146, 26 Dec 2026): and these four, each with its record
            "P18.14": "W3492", "P18.16": "W3492", "P18.20": "W3492", "P18.21": "W3492",
            #  CHANGED ON PURPOSE (batch K and L landings, 26 Dec 2026): and G147's two (W3490), each with its record
            "P18.11": "W3490", "P18.18": "W3490", "P18.17": "W3494",     # and G153's (W3494)
            #  CHANGED ON PURPOSE (G145, 26 Dec 2026): P18.6, P18.7 and P18.8, each with its record (P18.4 not: review 2)
            #  CHANGED ON PURPOSE (G164, 26 Dec 2026): and P18.4, its clause 1 as the Owner reworded it
            "P18.4": "W3521",
            "P18.6": "W3521", "P18.7": "W3521", "P18.8": "W3521",
            "P18.13": "W3503",                                            # G120's (batch P)
            "P18.19": "W3549"}                                           # the Owner's word, 28 Dec 2026
    assert all(it["delivered_by"] == "build" and bool(it["done"]) == (it["slot"] in DONE) and not it["malformed_done"]
               and it["held_until"] is None and it["title"] for it in p18), p18
    assert {it["slot"]: it["done_by"] for it in p18 if it["done"]} == DONE
    slots = [it["slot"] for it in items]
    assert slots.index("P18.1") > max(i for i, s in enumerate(slots) if s.startswith("P17.")), "Phase 18 not after 17"
    blocks = _blocks(fable)
    for slot in P18:
        flat = " ".join(blocks[slot].split())
        for part in ("[chartered G106 ·", "STATEMENT: ", "ACCEPT: (1) ", "DEPENDS: ",
                     "WHEN: before the final audit: a build item, wholly delivered before it; P5.22's gate waits for it",
                     "ROUNDS: G1"):
            assert part in flat, (slot, part)
        accept = flat.split("ACCEPT: ", 1)[1].split(" DEPENDS: ", 1)[0]
        nums = [int(n) for n in re.findall(r"\((\d+)\) ", accept)]
        assert nums and nums == list(range(1, len(nums) + 1)), (slot, nums)
        assert "Each clause is driven red by its round's guard, with a blind driven red." in accept, slot
        if slot in DONE:
            assert f"COMPLETION RECORD" in flat and f"Marked done {DONE[slot]}." in flat, slot
            continue
        assert not re.search(r"\b(BUILT|COMPLETION RECORD|PROGRESS)\b", flat), (slot, "a charter claims nothing built")
    #  the phase's own items named in its heading's round list, each once
    head = " ".join(_phase_18(fable).split(" P18.1 ", 1)[0].split())
    for n in range(1, 22):
        assert f"(P18.{n})" in head or f"(P18.{n});" in head, n
    assert "G120 (P18.13)" in head and "returns as P18.13" in head, "G120 is not restored as an item"
    assert "closing re-assessment" in head and "is not needed" in head, "the closing re-assessment is not dropped"


def test_g106_every_p18_item_has_its_open_row_and_the_archive_move_waits_on_the_owner():
    reg = _register()["items"]
    for slot in P18:
        #  CHANGED ON PURPOSE (wave 4 batch A landing, 25 Dec 2026): the rounds' own rows now ride their P18 items
        #  (G126's on P18.17, G128's on P18.16, G121's on P18.14, G133's on P18.21), so each item has exactly one
        #  CHARTER row - G106's, by its source - beside any number of its rounds' rows
        rows = [r for r in reg if r.get("slot") == slot and str(r.get("source", "")).startswith("G106 (the Phase 18 charter")]
        assert len(rows) == 1, (slot, [r["id"] for r in rows])
        r = rows[0]
        #  CHANGED ON PURPOSE (wave 4 batch B landing): a done item's charter row is closed by the round that did it
        #  CHANGED ON PURPOSE (wave 4 batch C landing): and P18.3's by G109 (W3458)
        #  CHANGED ON PURPOSE (wave 4 batch D landing): and P18.9's by G115b (W3464)
        #  CHANGED ON PURPOSE (wave 4 batch E landing): and P18.12's by G119a+G119b (W3469)
        #  CHANGED ON PURPOSE (wave 4 batch E landing): and P18.2's by G108a-c (W3470)
        want = {"P18.1": ("done", "W3452"), "P18.2": ("done", "W3470"), "P18.3": ("done", "W3458"),
                "P18.9": ("done", "W3464"), "P18.12": ("done", "W3469"),
                #  CHANGED ON PURPOSE (G131's records pass): and P18.5, P18.10 and P18.15's by G131 (W3481)
                "P18.5": ("done", "W3481"), "P18.10": ("done", "W3481"),
                "P18.15": ("done", "W3481"),
                #  CHANGED ON PURPOSE (G146): and P18.14, P18.16, P18.20 and P18.21's (W3492)
                "P18.14": ("done", "W3492"), "P18.16": ("done", "W3492"),
                "P18.20": ("done", "W3492"), "P18.21": ("done", "W3492"),
                #  CHANGED ON PURPOSE (batch K and L landings): and P18.11's and P18.18's by G147 (W3490)
                "P18.11": ("done", "W3490"), "P18.18": ("done", "W3490"),
                "P18.17": ("done", "W3494"),
                #  CHANGED ON PURPOSE (G145): and P18.6, P18.7 and P18.8's by G145 (W3521); G164: P18.4's (W3521)
                "P18.4": ("done", "W3521"),
                "P18.6": ("done", "W3521"), "P18.7": ("done", "W3521"),
                "P18.8": ("done", "W3521"), "P18.13": ("done", "W3503"),
                #  CHANGED ON PURPOSE (W3549): and P18.19's, on the Owner's word of 28 Dec 2026
                "P18.19": ("done", "W3549")}.get(slot, ("open", None))
        assert (r["status"], r["closed_by"]) == want and r["title"].startswith(f"{slot}: ") and "not yet delivered" in r["title"], r
        assert r["source"].startswith("G106 (the Phase 18 charter, 2026-12-24)") and not r["owner_gated"], r["id"]
        assert "ACCEPT: (1) " in r["why"] and "AUDIT_GATE_ITEMS' key P18" in r["why"], r["id"]
        assert r.get("slot_source", "").startswith(f"G106 charters {slot}"), r["id"]
    owner = [r for r in reg if r["title"].startswith("OWNER: decide, after G133's list")]
    #  CHANGED ON PURPOSE (G146): the Owner decided and made the move at sitting H, so the row is closed by its landing
    assert len(owner) == 1 and (owner[0]["status"], owner[0]["closed_by"]) == ("done", "W3485"), owner
    assert owner[0]["owner_gated"] and owner[0]["slot"] == "OWNER"
    assert "never holds the final audit" in owner[0]["why"]
    notes = (ROOT / "docs/RESUME_ON_MY_MACHINE.md").read_text(encoding="utf-8")
    assert re.search(re.escape(owner[0]["id"]) + r"(?!\d)", notes), "the local notes do not name the Owner's row"


def test_g106_the_audit_gate_refuses_while_any_p18_item_is_open_and_not_once_all_are_marked():
    assert pf.AUDIT_GATE_ITEMS["P18"] == tuple(P18), pf.AUDIT_GATE_ITEMS.get("P18")
    assert set(P18) <= set(pf.ORDERED_AFTER_ITEMS["P5.22"]) and not set(P18) & set(pf.ORDERED_AFTER_AUDIT["P5.22"])
    fable, reg = _fable(), {"items": []}
    named = lambda plan: {r.split(" ", 1)[0] for r in pf.audit_gate_refusals(plan, reg)  # noqa: E731
                          if r.startswith("P18.")}
    #  CHANGED ON PURPOSE (wave 4 batch B landing): P18.1 is done (W3452), so the gate names the other twenty
    #  CHANGED ON PURPOSE (wave 4 batch C landing): and P18.3 (W3458), so it names the other nineteen
    #  CHANGED ON PURPOSE (wave 4 batch D landing): and P18.9 (W3464), so it names the other eighteen
    #  CHANGED ON PURPOSE (wave 4 batch E landing): and P18.12 (W3469) and P18.2 (W3470), so it names the other sixteen
    #  CHANGED ON PURPOSE (G131's records pass): and P18.5, P18.10 and P18.15 (W3481), so it names the other thirteen
    #  CHANGED ON PURPOSE (G146): and P18.14, P18.16, P18.20 and P18.21 (W3492)
    _done = {"P18.1", "P18.2", "P18.3", "P18.5", "P18.9", "P18.10", "P18.12", "P18.15", "P18.14", "P18.16", "P18.20",
             "P18.21", "P18.11", "P18.18", "P18.17",       # G153 (W3494); P18.11 and P18.18: G147 (W3490), batch K
             #  CHANGED ON PURPOSE (G145): and P18.6, P18.7 and P18.8 (W3521)
             "P18.6", "P18.7", "P18.8",
             "P18.13",                     #  G120 (W3503), batch P
             "P18.4",                      #  CHANGED ON PURPOSE (G164): the Owner's ruling of 26 Dec 2026 (W3521)
             "P18.19"}                     #  CHANGED ON PURPOSE (W3549): the Owner's word of 28 Dec 2026
    assert named(fable) == set(P18) - _done, named(fable)
    marked = re.sub(r"\n (P18\.\d+) (?!✅)", r"\n \1 ✅ DONE W9999 ", fable)
    assert pf.plan_items(marked) and all(it["done"] for it in pf.plan_items(marked) if it["phase"] == "P18")
    assert named(marked) == set(), named(marked)
    #  every item is marked now (W3549): each one's mark taken off by itself is named by itself
    for s in P18:
        one, n = re.subn(rf"\n {re.escape(s)} ✅ DONE W\d+ ", f"\n {s} ", marked)
        assert n == 1 and named(one) == {s}, (s, n, named(one))
    #  the renderer lists P5.22 after every open P18 item
    order = [it["slot"] for it in pf._open_items(pf.plan_items(fable))]
    if "P5.22" in order:
        assert all(order.index(s) < order.index("P5.22") for s in P18 if s not in _done), order[-30:]
    assert "AUDIT_GATE_ITEMS (in\n      agentic_core/plan_followups.py) gains the key P18" in _p522_line(fable)


def test_g106_the_owners_two_rulings_are_quoted_and_the_seventeen_decisions_stated():
    fable = _fable()
    head = " ".join(_phase_18(fable).split(" P18.1 ", 1)[0].split())
    p522 = " ".join(_p522_line(fable).split())
    assert f"OWNER RULING 2026-12-24 (about 22:35 UTC), in the Owner's words: {RULING_2235}" in head
    assert f"OWNER RULING 2026-12-24 (about 21:05 UTC), in the Owner's words: {RULING_2105}" in head
    assert RULING_2235 in p522 and "P18.1-P18.21 are closed" in p522
    at = [head.index(f"({n}) ") for n in range(1, 18)]
    assert at == sorted(at), "the seventeen decisions are not each stated, in order"
    d5 = head[at[4]:at[5]]
    assert "switch off until the Owner turns it on" in d5 and "on-change and on-fix triggers" in d5 and "C18" in d5
    d8 = head[at[7]:at[8]]
    assert "one word for the kind of engagement, from a fixed list, and nothing else about the person" in d8
    assert "decisions 5 and 8 of the re-plan follow their recommendations by the Owner's own word" in head
    assert "EXCLUDED by the Owner's ruling of 22 Nov" in head
    living = (ROOT / "docs/WORKSTATION_IDBO_LIVING_PLAN.md").read_text(encoding="utf-8")
    log = living.split("## 8. Changelog (dated, append-only)", 1)[1]
    #  CHANGED ON PURPOSE (G114, 2026-12-25): the changelog is newest first, so a later Phase 18 round's line stands
    #  above G106's; G106's is the first line dated before the 25th (G145, 2026-12-26: and a wave 5 round's above those)
    entries = [e for e in log.split("\n- **")[1:]]
    #  CHANGED ON PURPOSE (batch O landing, 2026-12-26): and G44a's line of the 26th above them
    #  2026-12-27, ON PURPOSE: and the lines of the 27th
    first_24 = next(e for e in entries if not e.startswith(("2026-12-25", "2026-12-26", "2026-12-27")))
    assert first_24.startswith("2026-12-24 (G106; Phase 18 chartered)**"), first_24[:80]
    assert all(e.startswith(("2026-12-25 (G1", "2026-12-26 (G", "2026-12-27 (")) for e in entries[:entries.index(first_24)])


def _written(fable: str) -> list:
    reg = _register()["items"]
    rows = [r for r in reg if r.get("slot") in P18 or r["title"].startswith("OWNER: decide, after G133's list")]
    model = (ROOT / "docs/VSB_ECONOMIC_LEGAL_MODEL.md").read_text(encoding="utf-8")
    notes = [ln for ln in model.splitlines() if "Recorded 2026-12-24 (G106)" in ln]
    return [_phase_18(fable), _p522_line(fable)] + [r[k] for r in rows for k in ("title", "why", "source")] + notes


def test_g106_no_valuation_pound_figure_web_address_email_or_persons_name():
    fable = _fable()
    texts = _written(fable)
    assert len(texts) >= 2 + 22 * 3 + 2, len(texts)
    for t in texts:
        assert "£" not in t and not re.search(r"\bGBP\b|\b\d[\d,.]*\s*(pounds|bn|billion|million)\b", t, re.I), t[:120]
        assert not re.search(r"https?://|\bwww\.|\b[\w.-]+\.(com|org|net|io|uk|ai)\b", t, re.I), t[:120]
        assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", t), t[:120]
        assert not re.search(r"\b(Mr|Mrs|Ms|Dr|Sheikh|Prof)\.?\s+[A-Z]", t), t[:120]
        for m in re.finditer(r"valuation", t, re.I):          # only where it is excluded
            assert "EXCLUDED by the Owner's ruling of 22 Nov" in t[max(0, m.start() - 80):m.start()], t[m.start() - 80:][:160]
    #  a capitalised word new to the plan (a name) is refused: every one must be used elsewhere in the plan already
    phase = texts[0]
    rest = fable.replace(phase, "")
    allowed = {"G106", "IVVA", "CBDO", "CRO", "CCO", "CISO", "CDAO", "CAIO", "CRAO", "BDP", "UTC", "SHA-256", "DPIA",
               "SBOM", "ENVIRONMENTS", "HOLD_READINESS", "RELEASE_MATRIX", "ORGANISATION_COVERAGE", "DEPENDENCIES",
               "DEPLOY", "DRAFT", "EXCL", "Phase", "Organisation",
               "Director", "Preparer"}             # role names: the sponsor seat and the Outside Review Preparer
    new = sorted({w for w in re.findall(r"\b[A-Z][a-z]+(?:-[A-Z][a-z]+)?\b", phase)
                  if w not in allowed and not re.search(r"\b" + re.escape(w) + r"\b", rest, re.I)
                  and not re.fullmatch(r"[A-Z]+", w)})
    assert new == [], ("capitalised words the plan has never used (a person's name?)", new)


def test_g106_the_organisation_slice_is_recorded_and_the_economic_notes_cite_their_sources():
    from scripts import assurance_graph as ag
    from scripts import audit_census_partition as acp
    from scripts import tester_slices as ts
    sl = json.loads((ROOT / "docs/AUDIT_SLICES.json").read_text(encoding="utf-8"))
    s = next(x for x in sl["slices"] if x["id"] == "organisation-and-generated-enterprise")
    assert {"owner-administrator", "commercial", "developer", "prospective-customer"} == set(s["tester_roles"])
    assert s["modules"] == ["agentic_core.api.org", "agentic_core.api.people", "agentic_core.catalog.bto"], s["modules"]
    #  each module in exactly one slice: moved here, never shared (no stated overlap)
    assert all(m not in x["modules"] for x in sl["slices"] if x is not s for m in s["modules"]) and not sl["overlap"]
    part = acp.partition(ag.census(ROOT), sl)
    assert part["problems"] == [], part["problems"][:5]
    assert part["slices"]["organisation-and-generated-enterprise"]["routes"], "the slice holds no surface"
    assert len(sl["slices"]) == 30 and ts.problems(sl["slices"]) == []
    model = (ROOT / "docs/VSB_ECONOMIC_LEGAL_MODEL.md").read_text(encoding="utf-8")
    notes = [ln for ln in model.splitlines() if "Recorded 2026-12-24 (G106), the words above kept:" in ln]
    assert len(notes) == 2, notes
    assert all("docs/business/COST_MODEL.md" in n and "v2-free-build-flat-operate" in n and "2026-11-27" in n
               for n in notes), notes
    from agentic_core.economy import price_catalogue as pc
    assert "v2-free-build-flat-operate" in pc.PINS and "v1-ruled-2026" in pc.PINS
    cost = (ROOT / "docs/business/COST_MODEL.md").read_text(encoding="utf-8")
    assert "OWNER RULING 2026-11-27" in cost and "model C" in cost
    assert "superseded options" in notes[0] and "kept and not deleted" in notes[0]
    assert "`agentic_core/economy/price_catalogue.py`, its PINS, W1786" in notes[0] and all(
        "2026-12-04" in n for n in notes), notes
    #  the 22 Nov notes stay as written, above the new ones
    assert model.count("Recorded 2026-11-22 (W1192), the words above kept:") == 2
