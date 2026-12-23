r"""W3315 (AP-16, P17.16; merged round G31) - THE AG-UI CENSUS: which file of the app reads a streamed answer, and how.

    python scripts/agui_census.py            # measure and compare with the tracked file (exit 1 when they differ)
    python scripts/agui_census.py --write    # write docs/AGUI_CENSUS.json (never edit it by hand)

Standard library only. It reads source as text and boots nothing.

THE COLUMN `agui`, one per file (every .ts and .tsx under apps/workstation-superapp/src and packages/ui/src, tests
and the client itself left out):
  - "yes": the file reads a streamed run or feed through lib/agui.ts (it imports aguiPost or aguiFeed from it and
    calls it);
  - "no": the file reads a stream itself (a body's getReader(), an EventSource, or the text/event-stream type named
    in its code), outside the one client;
  - "not_streaming": neither.
THE READERS: the thirteen streaming readers P17.16's ACCEPT names (AP-15's seven and AP-16's six), each with its
column; the guard (integration_tests/test_g31_design_agui.py) holds every reader at "yes" and no file at "no".
Comments are taken out before a file is read, so a comment naming a reader is no reader.

THE RELIGION AND CHILDREN'S PAGES (P17.16 ACCEPT (2); W3315's legs; two reviews). None of them streams today and
recitation scoring is unbuilt (FU-2163), so each rule "applies when built" and is checked on every file of the set
(RELIGION_CHILDREN below) whatever its column, so the first reader added to one of them meets it:
  - LABEL: a file that reads AG-UI draws P6.16's label (components/qep/AiLabel.tsx: `<AiLabel `), and draws a result
    only with its block (`aiLabelOf(`): no recitation result surface fed by a stream is shown unlabelled;
  - ARABIC: a file that reads AG-UI draws no Arabic node of its own (`font-arabic` or `lang="ar"`): P6.18's Arabic is
    inserted by the renderer from the dataset by reference (components/qep/QuotedText.tsx), never from a streamed field;
  - INTERRUPT: no file of the set names an interrupt or resolves one (`ws.interrupt`, a run's `/resume` or `recheck`):
    an interrupt on a child's or a religion page is never resolvable there; it routes to the guardian or a reviewer,
    whose decision is a person's through W2111 (agentic_core/interop/agui/adapter.py's recheck).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = "docs/AGUI_CENSUS.json"
APP = "apps/workstation-superapp/src"
UI = "packages/ui/src"
CLIENT = "apps/workstation-superapp/src/lib/agui.ts"

#  P17.16 ACCEPT (1): the thirteen streaming readers. AP-15 (W3314, merged round G21) moved the first seven; AP-16
#  (W3315, merged round G31) the last six.
READERS = {
    "apps/workstation-superapp/src/pages/IntelligenceLab.tsx": "AP-15",
    "apps/workstation-superapp/src/pages/developers/DesignDevEngine.tsx": "AP-15",
    "apps/workstation-superapp/src/pages/synthesis/AuthorshipEngine.tsx": "AP-15",
    "apps/workstation-superapp/src/pages/synthesis/SynthesisNexus.tsx": "AP-15",
    "apps/workstation-superapp/src/pages/enterprise/VSBSpawnStudio.tsx": "AP-15",
    "apps/workstation-superapp/src/pages/developers/Factory.tsx": "AP-15",
    "apps/workstation-superapp/src/pages/developers/DigitalReactor.tsx": "AP-15",
    "apps/workstation-superapp/src/pages/CEOChat.tsx": "AP-16",
    "apps/workstation-superapp/src/pages/Messages.tsx": "AP-16",
    "apps/workstation-superapp/src/pages/projects/ProjectsHub.tsx": "AP-16",
    "apps/workstation-superapp/src/pages/synthesis/GenesisJourney.tsx": "AP-16",
    "apps/workstation-superapp/src/pages/synthesis/SynthesisStudio.tsx": "AP-16",
    "apps/workstation-superapp/src/components/organism/AgentHubPanel.tsx": "AP-16",
}

#  the religion, Qur'an and children's pages (D08's wave, P11.18; the religion hubs and the children's pages)
RELIGION_CHILDREN_DIRS = ("apps/workstation-superapp/src/components/qep/", "apps/workstation-superapp/src/pages/children/",
                          "apps/workstation-superapp/src/pages/qep/")
RELIGION_CHILDREN_FILES = tuple("apps/workstation-superapp/src/" + f for f in (
    "components/QEPStudio.tsx", "components/QEPFlagshipFeatures.tsx", "components/LearnTeachModule.tsx",
    "components/QepDonorStatement.tsx", "components/ChildModeGate.tsx", "components/GuardianPanel.tsx",
    "components/DictateButton.tsx", "components/HifzPractice.tsx", "components/QuranCompanion.tsx",
    "components/HearYourself.tsx", "components/AdultLearnersConfirm.tsx", "components/QepGovernance.tsx",
    "components/immersive/Articulation.tsx", "components/immersive/MemoryPalace.tsx",
    "components/immersive/SceneTextEquivalent.tsx", "pages/domains/ReligionHub.tsx",
    "pages/domains/QEPReligionHub.tsx"))
#  review 1 (merged round G31): lang in any quoting (lang='ar', lang={"ar-SA"}) and a right-to-left node are Arabic nodes too
_ARABIC_NODE = re.compile(r"font-arabic|\blang\s*=\s*\{?\s*[\"'`]ar(?:-[A-Za-z]+)?[\"'`]|\bdir\s*=\s*\{?\s*[\"'`]rtl[\"'`]")
_INTERRUPT = re.compile(r"ws\.interrupt|/resume\b|\brecheck\b")


def religion_or_children(rel: str) -> bool:
    return rel.startswith(RELIGION_CHILDREN_DIRS) or rel in RELIGION_CHILDREN_FILES


def rule_refusals(rel: str, text: str) -> list[str]:
    """Why this file breaks a rule of the religion and children's pages (empty when it keeps them, or is not one)."""
    if not religion_or_children(rel):
        return []
    code = code_only(text)
    out = []
    if column(text) == "yes":
        if "<AiLabel " not in code or "aiLabelOf(" not in code:
            out.append("label: a religion or children's page that reads AG-UI draws P6.16's label (<AiLabel and aiLabelOf)")
        if _ARABIC_NODE.search(code):
            out.append("arabic: a page that reads AG-UI draws no Arabic node of its own; the dataset's renderer "
                       "(QuotedText) inserts it by reference")
    if _INTERRUPT.search(code):
        out.append("interrupt: an interrupt is never named or resolved on a religion or children's page")
    return out


#  review 1 (merged round G31): the client imported in either quote, with or without an extension, by a renamed name
#  (`aguiPost as post`) or as a namespace (`* as A`, then `A.aguiPost(`): each is a reader, so the rules reach it
_IMPORT = re.compile(r"import\s*(\{[^}]*\}|\*\s*as\s+[A-Za-z_$][\w$]*)\s*from\s*[\"'](?:\.\.?/)+(?:lib/)?agui(?:\.tsx?|\.js)?[\"']")
_NAMED = re.compile(r"\b(aguiPost|aguiFeed)\b(?:\s+as\s+([A-Za-z_$][\w$]*))?")
_OWN = re.compile(r"\.getReader\(\)|new EventSource\(|text/event-stream")


def code_only(text: str) -> str:
    """The text without its // and /* */ comments (a string holding // or /* is kept: a URL, a glob)."""
    out, i, n = [], 0, len(text)
    quote = None
    while i < n:
        c = text[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if c in "'\"`":
            quote = c
            out.append(c)
            i += 1
            continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def column(text: str) -> str:
    code = code_only(text)
    for m in _IMPORT.finditer(code):
        what, rest = m.group(1), code[m.end():]
        if what.startswith("*"):
            called = [re.escape(what.split()[-1]) + r"\s*\.\s*(?:aguiPost|aguiFeed)"]
        else:
            called = [re.escape(n.group(2) or n.group(1)) for n in _NAMED.finditer(what)]
        if any(re.search(r"(?<![\w$.])" + c + r"\s*(?:<[^>()]*>)?\s*\(", rest) for c in called):
            return "yes"
    if _OWN.search(code):
        return "no"
    return "not_streaming"


def files(root: pathlib.Path = ROOT) -> list[str]:
    out = []
    for base in (APP, UI):
        for p in sorted((root / base).rglob("*"), key=lambda q: q.as_posix()):   # Windows paths sort without case
            if p.suffix not in (".ts", ".tsx") or ".test." in p.name or p.name.endswith(".d.ts"):
                continue
            rel = p.relative_to(root).as_posix()
            if rel != CLIENT:
                out.append(rel)
    return out


def measure(root: pathlib.Path = ROOT) -> dict:
    texts = {rel: (root / rel).read_text(encoding="utf-8") for rel in files(root)}
    rows = [{"path": rel, "agui": column(text)} for rel, text in texts.items()]
    by = {r["path"]: r["agui"] for r in rows}
    held = sorted(rel for rel in texts if religion_or_children(rel))
    totals = {k: sum(1 for r in rows if r["agui"] == k) for k in ("yes", "no", "not_streaming")}
    return {
        "about": ("W3315 (AP-16, P17.16): every file of the app and its components, and whether it reads a streamed "
                  "answer through lib/agui.ts (yes), by itself (no) or not at all (not_streaming). Written by "
                  "scripts/agui_census.py --write; never edited by hand."),
        "client": CLIENT,
        "readers": [{"path": p, "moved_by": by_round, "agui": by.get(p, "missing")} for p, by_round in READERS.items()],
        "totals": totals,
        "religion_children": {
            "about": ("P17.16 ACCEPT (2): the religion, Qur'an and children's pages, each held to the label, Arabic and "
                      "interrupt rules (see the script); 'applies when built': no page of the set streams today"),
            "files": len(held),
            "readers": [rel for rel in held if by[rel] == "yes"],
            "refusals": {rel: why for rel in held for why in [rule_refusals(rel, texts[rel])] if why},
        },
        "files": rows,
    }


def dump(doc: dict) -> str:
    head = {k: v for k, v in doc.items() if k != "files"}
    lines = json.dumps(head, indent=1, ensure_ascii=False)[:-2]
    body = ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in doc["files"])
    return lines + ',\n "files": [\n' + body + "\n ]\n}\n"


def refusal(doc: dict) -> str:
    """Why a census must not be written or compared (G31 review 2, W749's census): a walk that read no file, or one
    that did not find every named reader, examined nothing it can speak for; empty when the census may stand."""
    if not doc["files"]:
        return "REFUSING: examined nothing - no .ts or .tsx file was read under the app or packages/ui"
    missing = [r["path"] for r in doc["readers"] if r["agui"] == "missing"]
    if missing:
        return f"REFUSING: examined nothing of {len(missing)} named reader(s), which were not read: {missing}"
    return ""


def main(argv=None, root: pathlib.Path = ROOT) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    doc = measure(root)
    why = refusal(doc)
    if why:
        print(why + " (exit 2, nothing written)", file=sys.stderr)
        return 2
    text = dump(doc)
    print(json.dumps(doc["totals"]), [(r["path"].rsplit("/", 1)[-1], r["agui"]) for r in doc["readers"]])
    if a.write:
        (root / OUT).write_text(text, encoding="utf-8", newline="\n")
        return 0
    tracked = (root / OUT).read_text(encoding="utf-8") if (root / OUT).is_file() else ""
    if tracked != text:
        print("docs/AGUI_CENSUS.json is not the tree's: run scripts/agui_census.py --write", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
