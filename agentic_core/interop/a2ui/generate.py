"""W3320 (AP-21, P17.20; merged round G22) - A2UI GENERATION: the local model proposes, the rules decide, one repair,
then the static fallback.

    await generate(ctx, user) -> {"ok", "surface", "verdict", "repaired", "served_by", "called"} | {"ok": False, ...}

Used by compose.py only when the request asks for it and no template fits.

WHERE IT NEVER RUNS (each checked before any model is asked; `called` stays False):
  - a trusted page, or a page under the children's, religion, Quran, care, law or education routes
    (rules.json generation.excluded_route_prefixes);
  - a child's account (auth.core.is_child_account), and no account at all when sign-in is on and no person is named;
  - an entity whose recorded domain the one rule keeps on the platform (data_class.kept_in over entity_domain; a record
    that cannot be read keeps it out too), so a religious, care or children's entity's workspace is excluded;
  - a context the one rule keeps (data_class.why_kept over the entity's domain and the words the prompt would carry).
WHAT REACHES THE MODEL: the catalogue's component names and props, the registry's action ids, the intent's title and
the realm's name in the platform's own words, and the direction. NO PERSON'S DATA: no name, no record, no message, no
entity id, nothing a person typed, nothing kept and nothing about a child (data_class NEEDS_NO_CLASS lists _ask with
SENDS_NO_PERSONS_MATERIAL, which keeps the call on the platform whatever the outer caller declared).
THE CALL: ai/gateway.governed("complete", AGENT, prompt, prefer="local") - the W2909 gate before and after, the local
owned model first and the deterministic floor after it, never an outside model (an answer served by one is refused
here whatever the switches say: AI_ALLOW_EXTERNAL is irrelevant, native only).
THE OUTPUT is never trusted: parsed as one JSON object, validated by validate.py with the trusted-surface guard; if
refused, ONE deterministic repair (repair(): unknown and forbidden props dropped, unknown components and buttons
naming no ordinary action dropped with their references, strings clamped, children and nodes and depth clamped, an
oversized data model emptied), validated again; else the static fallback. A surface the TRUSTED-SURFACE GUARD refused
(a trusted kind's action, the approval vocabulary) is never repaired: the fallback is drawn at once. Then P6.18's gate (quran_arabic_gate.gate) on
every string the surface would draw: an Arabic run that is not the verified source's bytes at the passage it cites
is blocked, and a surface with any blocked run is refused (the fallback is drawn), so no generated text is Qur'anic
Arabic. A surface that passes is marked generated: the page-drawn frame says "AI-generated" beside the fixed band."""
from __future__ import annotations

import copy
import json
from typing import Any, Dict, List, Optional

from agentic_core.ai import data_class as _dc
from agentic_core.interop.a2ui import trusted
from agentic_core.interop.a2ui.validate import (composed_texts, forbidden_name, is_binding, rules, utf8_len,
                                                validate)

AGENT = "a2ui-generator"
MOST_OUTPUT = 512 * 1024
NOT_HERE = "refused: an A2UI surface is never generated here"
NOT_LOCAL = "refused: generation runs on the platform's own model only; an answer from any other was not used"
NO_JSON = "the model's answer held no surface (one JSON object)"
ARABIC = "refused: a generated string carried Arabic that is not the verified source's text (P6.18's gate)"
#  the trusted-surface guard's refusals: a surface refused by one is never repaired (see generate())
NEVER_REPAIRED = ("action_trusted", "approval_vocabulary")


def excluded(ctx: Dict[str, Any], user: Optional[Dict[str, Any]]) -> Optional[str]:
    """Why no surface is generated for this context, or None (see the module)."""
    gen = rules()["generation"]
    page = str(ctx.get("page") or "/")
    if trusted.is_trusted_page(page):
        return NOT_HERE + ": a trusted page"
    #  review 1 (G22): the route read folded (trusted.route_path), so /Children, //care or /%63are is excluded too
    if trusted.under(page, gen["excluded_route_prefixes"]):
        return NOT_HERE + ": the children's, religion, care, law and education pages are never generated"
    from agentic_core.auth import core
    if core.is_child_account(user):
        return NOT_HERE + ": never for a child's account"
    #  review 1 (G22): an entity is read only when this person may read it (vsb.entity_for_caller); another person's,
    #  like one that is not there, is answered alike, so a named id tells nothing of another's entity or its domain
    ent = ctx.get("entity")
    if ent not in (None, "", "workstation"):
        from agentic_core.api import vsb as _vsb
        if _vsb.entity_for_caller(str(ent), user) is None:
            return NOT_HERE + ": the entity's record could not be read, so its domain is not known"
    dom = _dc.entity_domain(ent)
    if dom is None:
        return NOT_HERE + ": the entity's record could not be read, so its domain is not known"
    if dom and _dc.kept_in(dom) is not None:
        return NOT_HERE + f": the entity's domain is kept on the platform ({_dc.kept_in(dom)})"
    if _dc.why_kept(dom, *_words(ctx)) is not None:
        return NOT_HERE + ": the one rule keeps this context on the platform"
    return None


def _words(ctx: Dict[str, Any]) -> List[str]:
    from agentic_core.interop.a2ui.compose import INTENTS, REALMS
    return [INTENTS.get(ctx.get("intent"), INTENTS["overview"])["title"],
            REALMS.get(ctx.get("realm") or "", "Your workstation")]


def prompt_for(ctx: Dict[str, Any]) -> str:
    """The prompt: the platform's own words only (see the module)."""
    r = rules()
    title, realm = _words(ctx)
    cat = {name: sorted(spec["props"]) + (["children"] if spec["children"] else [])
           for name, spec in r["components"].items()}
    acts = sorted(a for a in r["actions"] if trusted.action_refusal(a) is None)
    return ("Propose one A2UI 1.0 surface as a single JSON object with the keys version (\"1.0\"), surfaceId, root, "
            "components (a flat list; each {id, component, props..., children: [ids]}) and dataModel. Use only these "
            f"components and props: {json.dumps(cat, sort_keys=True)}. A Button names one of these action ids and has "
            f"no label of its own: {', '.join(acts)}. No markup, no addresses, no style. The surface is for the page "
            f"section titled \"{title}\" in \"{realm}\"; the text direction is {ctx.get('direction', 'ltr')}. "
            "Answer with the JSON object only.")


@_dc.needs_no_class
async def _ask(prompt: str) -> Dict[str, Any]:
    from agentic_core.ai import gateway
    gen = rules()["generation"]
    return await gateway.governed("complete", AGENT, prompt, prefer=gen["prefer"])


def parse(output: Any) -> Optional[Dict[str, Any]]:
    """The one JSON object an answer holds (from its first "{" to its last "}"), or None."""
    if not isinstance(output, str) or utf8_len(output) > MOST_OUTPUT:
        return None
    a, b = output.find("{"), output.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        got = json.loads(output[a:b + 1])
    except ValueError:
        return None
    return got if isinstance(got, dict) else None


def _clamp(text: str, most: int) -> str:
    raw = text.encode("utf-8", "surrogatepass")[:most]     # a lone surrogate is taken away (review 1 of G22)
    return raw.decode("utf-8", "ignore")


def repair(payload: Any) -> Any:
    """ONE deterministic repair (see the module). Never adds words, never widens anything: it only takes away."""
    if not isinstance(payload, dict):
        return payload
    r = rules()
    lim = r["limits"]
    p = copy.deepcopy(payload)
    for k in list(p):
        if k not in r["top_keys"]:
            del p[k]
    p.setdefault("version", "1.0")
    dm = p.get("dataModel")
    if not isinstance(dm, dict) or utf8_len(json.dumps(dm, ensure_ascii=False, separators=(",", ":"))) > \
            lim["data_model_bytes"]:
        p["dataModel"] = {}
    nodes = [n for n in (p.get("components") or []) if isinstance(n, dict)] if isinstance(p.get("components"), list) \
        else []
    kept: Dict[str, Dict[str, Any]] = {}
    for n in nodes[:lim["nodes"]]:
        spec = r["components"].get(n.get("component")) if isinstance(n.get("component"), str) else None
        nid = n.get("id")
        if spec is None or not isinstance(nid, str) or nid in kept:
            continue
        for key in list(n):
            if key in r["node_keys"]:
                continue
            if forbidden_name(str(key)) or key not in spec["props"]:
                del n[key]
            elif spec["props"][key]["type"] == "text" and isinstance(n[key], str):
                n[key] = _clamp(n[key], lim["string_bytes"])
            elif is_binding(n[key]) and not spec["props"][key].get("bindable") and \
                    spec["props"][key]["type"] != "series_binding":
                del n[key]
        if n.get("component") == "Button" and trusted.action_refusal(n.get("action")) is not None:
            continue                                    # a button naming no ordinary action is dropped, never relabelled
        if any(ps.get("required") and k not in n for k, ps in spec["props"].items()):
            continue
        if not spec["children"]:
            n.pop("children", None)
        elif isinstance(n.get("children"), list):
            n["children"] = [c for c in n["children"] if isinstance(c, str)][:lim["children"]]
        else:
            n.pop("children", None)
        kept[nid] = n
    for n in kept.values():                             # references to what was dropped go with it
        if isinstance(n.get("children"), list):
            n["children"] = [c for c in n["children"] if c in kept]
    #  the tree from the root, depth clamped; anything it does not reach is dropped
    root = p.get("root") if p.get("root") in kept else next(iter(kept), None)
    order: List[str] = []
    if root is not None:
        p["root"] = root
        seen = {root: 1}
        stack = [root]
        while stack:
            nid = stack.pop(0)
            order.append(nid)
            if "children" not in kept[nid]:
                continue
            if seen[nid] >= lim["depth"]:
                kept[nid]["children"] = []
                continue
            fresh = [c for c in kept[nid]["children"] if c not in seen]
            kept[nid]["children"] = fresh
            for c in fresh:
                seen[c] = seen[nid] + 1
                stack.append(c)
    p["components"] = [kept[i] for i in order]
    return p


def arabic_refusal(surface: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """P6.18's gate over every string the surface would draw (literals and bound values): the gate's record when any
    Arabic run was blocked, else None. Always applied here, whatever the hold says for the account."""
    from agentic_core.ai import quran_arabic_gate as Q
    texts = [t for _at, t in composed_texts(surface)]
    for n in surface.get("components") or []:
        if isinstance(n, dict):
            texts += [v for k, v in n.items() if isinstance(v, str) and k not in ("id", "component")]
    for t in texts:
        _out, rec = Q.gate(t, agent=AGENT)
        if rec.get("blocked"):
            return rec
    return None


async def generate(ctx: Dict[str, Any], user: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Generation (see the module). Every refusal says why; `called` says whether a model was asked."""
    why = excluded(ctx, user)
    if why:
        return {"ok": False, "refused": why, "called": False}
    res = await _ask(prompt_for(ctx))
    if not isinstance(res, dict) or res.get("refused"):
        return {"ok": False, "refused": "refused: the policy gate did not let the call run", "called": True}
    served = str(res.get("served_by") or "")
    if res.get("is_external") or not (served == "native" or served == "ollama" or served.startswith("ollama:")):
        return {"ok": False, "refused": NOT_LOCAL, "called": True}
    if res.get("trusted") is False:
        return {"ok": False, "refused": "refused: the gate did not check the answer", "called": True}
    rec = res.get("arabic") if isinstance(res.get("arabic"), dict) else {}
    if rec.get("arabic_passages_withheld") or (rec.get("quran_gate") or {}).get("blocked"):
        #  the orchestrator's own Arabic rule (W738, P6.18's gate before it) already withheld Arabic the model wrote:
        #  a surface that carried it is not drawn at all, not drawn with the withholding note in its place
        return {"ok": False, "refused": ARABIC, "called": True}
    payload = parse(res.get("output"))
    if payload is None:
        return {"ok": False, "why": NO_JSON, "called": True, "served_by": served}
    verdict = validate(payload)
    repaired = False
    #  review 1 (G22): the guard is read over the answer as it came, whatever else is wrong with it (validate() runs
    #  it only on a surface the catalogue passed), so a trusted kind's button beside an unknown prop is not repaired
    #  away into a surface that passes
    raw_guard = trusted.guard(payload) if isinstance(payload, dict) else []
    forged = sorted({r["code"] for r in verdict["refusals"] + raw_guard} & set(NEVER_REPAIRED))
    if forged:
        #  a surface that drew, or read as, a trusted control is never repaired into one that passes: the static
        #  fallback is drawn, so a forged approval cannot be laundered by taking its button away
        return {"ok": False, "refused": "refused by the trusted-surface guard (" + ", ".join(forged) + "); a "
                "surface like this is never repaired", "called": True, "served_by": served}
    if not verdict["ok"]:
        payload, repaired = repair(payload), True
        verdict = validate(payload)
        if not verdict["ok"]:
            return {"ok": False, "why": "the surface failed the rules after its one repair", "called": True,
                    "refusals": verdict["refusals"][:5], "served_by": served}
    blocked = arabic_refusal(payload)
    if blocked is not None:
        return {"ok": False, "refused": ARABIC, "called": True, "quran_gate": {k: blocked[k] for k in
                                                                              ("blocked", "blocked_why")}}
    return {"ok": True, "surface": payload, "verdict": verdict, "repaired": repaired, "served_by": served,
            "called": True, "generated": True}
