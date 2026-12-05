"""Blinds for round SC01 (W2300 then W2301): each reverts one fix; its guard must go RED.

    python scripts/round_tools/blinds.py .lane/blinds_w2300.py -k "test_w2300_ or test_w2301_"

The tool runs every blind against the one -k. To drive one brief's blinds against its own guard only (faster), set
SC01_BLINDS to w2300 or w2301:

    SC01_BLINDS=w2300 python scripts/round_tools/blinds.py .lane/blinds_w2300.py -k test_w2300_
    SC01_BLINDS=w2301 python scripts/round_tools/blinds.py .lane/blinds_w2300.py -k test_w2301_

Entries: (name, relative path, old, new). Every anchor below is in an LF file (the CRLF files this round touched,
api/tools.py and ScienceHub.tsx, carry no blind here; the page's blinds are in blinds_w2300_vitest.py).
"""
import os

SCI = "agentic_core/api/science.py"
GMP = "agentic_core/science/gmp_signoff.py"

W2300 = [
    #  L2 - the comprehensive depth asks the model for a GRADE assessment again
    ("w2300 L2 restore the GRADE instruction", SCI,
     '"Produce a fuller synthesis of 2000+ words with detailed recommendations. " + NO_RETRIEVED_STUDIES',
     '"Produce a comprehensive 2000+ word evidence synthesis with full GRADE assessment, "\n'
     '            "subgroup considerations, heterogeneity discussion, and detailed recommendations."'),
    #  L1 - one route's answer no longer says what it is
    ("w2300 L1 drop what_this_is from the hypothesis answer", SCI,
     '"what_this_is": _what_this_is(provenance, "Candidate hypotheses"),',
     '"what_this_was": None,'),
    #  L4 - the licensed index is listed again
    ("w2300 L4 re-add the licensed index's name", "agentic_core/tools/discovery_engine.py",
     '            {"name": "Quran.com API", "capabilities": ["text", "audio", "reciters"], "status": _LISTED},\n',
     '            {"name": "Quran.com API", "capabilities": ["text", "audio", "reciters"], "status": _LISTED},\n'
     '            {"name": "JSTOR Scholarly API", "capabilities": ["academic_papers", "history"], "status": _LISTED},\n'),
    #  L5 - the factory imports the canned class again (from its old place)
    ("w2300 L5 restore the canned class's import in factory.py", "agentic_core/reactor/ecosystem/factory.py",
     "            #  W2300 (SC01, P10.1 cl 4) - no anchor for science:cognitive_computing: its class (moved to _archive/) "
     "returned\n",
     '            elif domain == "science" and sub_domain == "cognitive_computing":\n'
     "                from agentic_core.reactor.science.cognitive_computing import CognitiveComputingReactor\n"
     "                self._cache[key] = CognitiveComputingReactor()\n"
     "            #  returned\n"),
    #  L6 - Genesis's stage 3 no longer says what it is
    ("w2300 L6 drop research_basis", "agentic_core/api/genesis.py",
     '        "research_basis": research_basis((provenance.get("served_by_agent") or {}).get("genesis_research")),\n',
     ""),
]

W2301 = [
    #  L1 - an administrator signs as any signatory id
    ("w2301 L1 let the administrator sign as anyone", GMP,
     "            if bound != caller:",
     "            if bound != caller and not admin:"),
    #  L2 - True is written in place of "bound"
    ("w2301 L2 write True", GMP,
     'signer_identity_verified="bound", sign_requested_by=caller',
     "signer_identity_verified=True, sign_requested_by=caller"),
    #  L3 - with sign-in off the route signs as the id's bound account
    ("w2301 L3 allow sign-in-off signing", SCI,
     "if (auth_enabled() and isinstance(user, dict)) else None",
     'if (auth_enabled() and isinstance(user, dict)) else '
     '(gmp_signoff._load("roster").get(req.signatory_id) or {}).get("account")'),
    #  L4 - an old record's words are rewritten as "bound"
    ("w2301 L4 overwrite the old words", SCI,
     'if rec.get("signer_identity_verified") == "bound" and rec.get("signed_by_account"):',
     'if rec.get("signatory_id"):'),
    #  L5 - a module a model path runs in imports sign()
    ("w2301 L5 plant an import under agentic_core/ai/", "agentic_core/ai/data_class.py",
     "    return _KEPT_SAID1753.get()\n",
     "    return _KEPT_SAID1753.get()\n\n\ndef _w2301_planted():\n"
     "    from agentic_core.science.gmp_signoff import sign\n    return sign\n"),
    #  L6 - a rebind drops the history it replaced
    ("w2301 L6 drop history on rebind", GMP,
     '**({"history": history} if history else {})}',
     "}"),
]

_which = os.environ.get("SC01_BLINDS", "").strip().lower()
BLINDS = W2300 if _which == "w2300" else W2301 if _which == "w2301" else W2300 + W2301
