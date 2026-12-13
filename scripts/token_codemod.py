r"""W2408 (merged round G12, D06; P11.15) - THE TOKEN CODEMOD: page wave 1 moves to the semantic tokens and the type scale.

    python scripts/token_codemod.py                 # dry run: what would change, file by file, and every literal skipped
    python scripts/token_codemod.py --write         # apply it to WAVE_1
    python scripts/token_codemod.py --check         # exit 1 if a dry run would change anything (idempotent once written)
    python scripts/token_codemod.py FILE ...        # the same, on the files named (paths from the repository root)

Standard library only. It reads source as text and boots nothing.

WHAT IT CHANGES, inside a string literal only ('...', "..." or `...`, a class list as written), by the table kept in
docs/DESIGN_TOKENS.json under "roles":
  - a colour class ROLE-NAME[/ALPHA], ROLE text, bg or border, with any variant prefixes (hover:, md: ...), where the
    role's table maps NAME: to ROLE-<semantic name>. Text drops its opacity modifier (a semantic text token is drawn
    whole, never under the legibility floor); a background keeps it; a border is mapped only without one or with the
    hairline's own /10 (border-subtle carries its own alpha);
  - an arbitrary size under 12px, text-[8px] to text-[11px], to the type scale's text-xs (12px);
  - a label written `font-black uppercase tracking-widest` (the three in one class list, with no variant) to
    `font-semibold`: the weight calmer, the letters as written.

WHAT IT NEVER CHANGES (each skip is listed, with its reason, by the dry run):
  - a literal holding Arabic script (no node holding Arabic script is edited: test_w1826, P11.18 clause 2);
  - a literal on a line a guard pins (P11.1's pin rule, scripts/appearance_census.py, over docs/APPEARANCE_CENSUS.json's
    files, run on the tests as they are now: the tracked file's line numbers move whenever a test is added above them);
  - a literal whose change would take away a string an integration test that names the file reads (every string
    constant of each test function in integration_tests/*.py, read by the ast, for the files whose name the function
    holds: a test that asserts `"... text-amber-400 ..." in page` keeps its page), as written or with its white space
    collapsed (a guard that reads " ".join(page.split())), or collapsed with its comments taken out (_code_only);
  - a class a rendered test of the file reads by name (a selector `span.text-white`, toHaveClass, className
    .toContain / .includes): that class keeps its name in that file;
  - a data-testid (no rule here writes one; the dry run fails if a change would alter one);
  - a file outside WAVE_1 unless named on the command line; the files SKIPPED names are never edited by --write.

WAVE_1 is the page wave's file list, re-checked at the round's base (origin/int-base 69d89d39, 12 Dec 2026; the same
list at 16871eca, after G07 and G10, whose one page change, Pricing.tsx, was re-run): every .tsx
the appearance census counts a colour name in, less each file an unlanded round's brief names (rounds_v2_merged.md's
G07, G09, G10, G13-G45 and the old rounds they absorb, D07's and D08's own lists), the shell (D04's, this round's own),
and the files kept whole for the reasons in SKIPPED.
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = "apps/workstation-superapp/src/"
TOKENS = "docs/DESIGN_TOKENS.json"
CENSUS = "docs/APPEARANCE_CENSUS.json"

WAVE_1 = (
    "components/AgreementsPanel.tsx",
    "components/AppearanceToggle.tsx",
    "components/ArchiveSearchPanel.tsx",
    "components/AssetsPanel.tsx",
    "components/AttachDocument.tsx",
    "components/AvatarClearancePanel.tsx",
    "components/BiometricStatus.tsx",
    "components/CadencePanel.tsx",
    "components/ChecklistsPanel.tsx",
    "components/CockpitDomains.tsx",
    "components/DomainTool.tsx",
    "components/EducationRoutesOut.tsx",
    "components/EntitySpecialists.tsx",
    "components/EntityWorkReview.tsx",
    "components/ErrorBoundary.tsx",
    "components/FabricLink.tsx",
    "components/FeedbackBox.tsx",
    "components/GenerationPrice.tsx",
    "components/GenesisIdeas.tsx",
    "components/InstrumentCellPanel.tsx",
    "components/InvitePanel.tsx",
    "components/JourneySummary.tsx",
    "components/KeptQuestions.tsx",
    "components/MatterAssemblyPanel.tsx",
    "components/MyFeedback.tsx",
    "components/NativeAgentPanel.tsx",
    "components/NoModelNotice.tsx",
    "components/NotificationPreferences.tsx",
    "components/PageSignInShell.tsx",
    "components/PendingSections.tsx",
    "components/PlanOpening.tsx",
    "components/ProtectedEntitiesPanel.tsx",
    "components/RatifiedPlanEntry.tsx",
    "components/ReadFailures.tsx",
    "components/RegulatedBoundary.tsx",
    "components/ReviewOptions.tsx",
    "components/RichText.tsx",
    "components/SearchMeshModal.tsx",
    "components/SecurityPanel.tsx",
    "components/ServingNow.tsx",
    "components/SignInChanged.tsx",
    "components/StageOutcome.tsx",
    "components/StartProjectCTA.tsx",
    "components/StatutePanel.tsx",
    "components/SupportClaims.tsx",
    "components/TimeLimitPanel.tsx",
    "components/UrgentRoutes.tsx",
    "components/VBSSystemsPanel.tsx",
    "components/ValueView.tsx",
    "components/WaitingPanel.tsx",
    "components/WhereHelpIs.tsx",
    "components/avatar/AvatarWidget.tsx",
    "components/avatar/ConversationPanel.tsx",
    "components/avatar/VoiceVisualizer.tsx",
    "components/conversation/ConversationView.tsx",
    "components/employment/ApplicationStudio.tsx",
    "components/enterprise/EntityProfilePanel.tsx",
    "components/enterprise/InvoicesPanel.tsx",
    "components/enterprise/PayRunsPanel.tsx",
    "components/enterprise/PostingReversal.tsx",
    "components/law/EquipmentPanel.tsx",
    "components/law/GuidancePanel.tsx",
    "components/law/JudgmentPanel.tsx",
    "components/law/PremisesPanel.tsx",
    "components/org/Meetings.tsx",
    "components/organism/NeuralLink.tsx",
    "components/organism/OrganismVitals.tsx",
    "components/organism/SpatioTemporal.tsx",
    "components/organism/SwarmIntelligence.tsx",
    "components/ui/Dialog.tsx",
    "pages/AIToolsCatalogue.tsx",
    "pages/Accounts.tsx",
    "pages/BTOCatalog.tsx",
    "pages/CognitionIntegration.tsx",
    "pages/Contribute.tsx",
    "pages/DashboardNew.tsx",
    "pages/Deliverables.tsx",
    "pages/FeedbackInbox.tsx",
    "pages/IntelligenceLab.tsx",
    "pages/LivingOrganisationHub.tsx",
    "pages/Login.tsx",
    "pages/MyWeek.tsx",
    "pages/MyWork.tsx",
    "pages/Notifications.tsx",
    "pages/Pricing.tsx",
    "pages/SetPassword.tsx",
    "pages/SoleTrader.tsx",
    "pages/SoleTraderDue.tsx",
    "pages/SolutionsPlatform.tsx",
    "pages/TransformationDashboard.tsx",
    "pages/coe/KnowledgeHub.tsx",
    "pages/cognitive/Introspection.tsx",
    "pages/create/CreatorStudio.tsx",
    "pages/developers/DesignDevEngine.tsx",
    "pages/developers/DigitalReactor.tsx",
    "pages/developers/DigitalTwins.tsx",
    "pages/developers/Factory.tsx",
    "pages/developers/ForgePipeline.tsx",
    "pages/developers/Generator.tsx",
    "pages/developers/Incubator.tsx",
    "pages/domains/CareHub.tsx",
    "pages/domains/DomainsHub.tsx",
    "pages/domains/EducationHub.tsx",
    "pages/domains/EmploymentHub.tsx",
    "pages/domains/LawHub.tsx",
    "pages/enterprise/BoardForAccount.tsx",
    "pages/enterprise/BoardOfDirectors.tsx",
    "pages/enterprise/BusinessPlan.tsx",
    "pages/enterprise/CapitalDashboard.tsx",
    "pages/enterprise/ChangeControlAgency.tsx",
    "pages/enterprise/CharityDirectives.tsx",
    "pages/enterprise/EconomyCenter.tsx",
    "pages/enterprise/EconomyForAccount.tsx",
    "pages/enterprise/EconomyOperations.tsx",
    "pages/enterprise/ManagementSystemsHub.tsx",
    "pages/enterprise/ServiceContracts.tsx",
    "pages/enterprise/VSBEconomy.tsx",
    "pages/enterprise/VSBSpawnStudio.tsx",
    "pages/governance/ComplianceChecker.tsx",
    "pages/governance/ConstitutionalUI.tsx",
    "pages/governance/DeliveryMethod.tsx",
    "pages/governance/GovernanceCenter.tsx",
    "pages/governance/HorizonCompanion.tsx",
    "pages/governance/HorizonGuardrails.tsx",
    "pages/governance/MethodAppraisal.tsx",
    "pages/governance/ReleaseLists.tsx",
    "pages/governance/ReviewRecords.tsx",
    "pages/organism/HeartbeatMonitor.tsx",
    "pages/organism/OrganismAnatomy.tsx",
    "pages/organism/OrganismDashboard.tsx",
    "pages/organism/OrganismHub.tsx",
    "pages/profile/Wallet.tsx",
    "pages/synthesis/AuthorshipEngine.tsx",
    "pages/synthesis/BusinessModelDashboard.tsx",
    "pages/synthesis/PresentationPlayer.tsx",
    "pages/synthesis/ReactorStudio.tsx",
    "pages/synthesis/SynthesisNexus.tsx",
    "packages/ui/src/AvatarPlaceholder.tsx",
    "packages/ui/src/CommandCenter.tsx",
    "packages/ui/src/RealmSelector.tsx",
)

SKIPPED = {
    "pages/synthesis/ResourceFabric.tsx": "D07 (FABLE P11.17 names it: ResourceFabric.tsx 292 uses)",
    "App.tsx": "the route table and the first-visit tour (no page of its own)",
    "components/AdultLearnersConfirm.tsx": "D08 (the Quran platform's learners)",
    "components/AskPerson.tsx": "D07/M46",
    "components/ChildModeGate.tsx": "D08 (the children's pages)",
    "components/DictateButton.tsx": "G31/D08",
    "components/GuardianPanel.tsx": "G31",
    "components/HearYourself.tsx": "D08 (recitation: its held state stays as drawn)",
    "components/HifzPractice.tsx": "D08 (the Quran memorisation pages)",
    "components/LearnTeachModule.tsx": "G31",
    "components/QEPFlagshipFeatures.tsx": "G31/D08",
    "components/QEPStudio.tsx": "G14/M43",
    "components/QepDonorStatement.tsx": "G31/D08",
    "components/QuranCompanion.tsx": "D08 (religion, Quran and children)",
    "components/ReviewBand.tsx": "kept whole (named in the round brief)",
    "components/TechnicalDetails.tsx": "kept whole (named in the round brief)",
    "components/enterprise/SeatsPanel.tsx": "D07/R02",
    "components/governance/LoopPanel.tsx": "D07/N04",
    "components/immersive/Articulation.tsx": "D08 (the Quran studio's immersive scenes)",
    "components/immersive/MemoryPalace.tsx": "D08 (the Quran studio's immersive scenes)",
    "components/immersive/Scene.tsx": "G28",
    "components/immersive/SceneTextEquivalent.tsx": "D08 (the Quran studio's immersive scenes)",
    "components/layout/CommandPalette.tsx": "G12 D04 (the shell)",
    "components/layout/FourthColumn.tsx": "G12 D04 (the shell)",
    "components/layout/Header.tsx": "G14/D09",
    "components/layout/Shell.tsx": "G12 D04 (the shell)",
    "components/layout/Sidebar.tsx": "G12 D04 (the shell)",
    "components/org/OrganisationView.tsx": "D07/R02",
    "components/organism/AgentHubPanel.tsx": "G31 (AP-16: a streaming page, one pass with its AG-UI client)",
    "components/qep/ChildrenApprovalPack.tsx": "D08 (religion, Quran and children)",
    "components/qep/CirclePanel.tsx": "D08 (religion, Quran and children)",
    "components/qep/CircleTeaching.tsx": "D08 (religion, Quran and children)",
    "components/qep/Competitions.tsx": "G31",
    "components/qep/ExplainRequest.tsx": "D08 (religion, Quran and children)",
    "components/qep/LearnerDeviceSettings.tsx": "D08 (religion, Quran and children)",
    "components/qep/LearningGoalSetting.tsx": "D08 (religion, Quran and children)",
    "components/qep/LessonAuthoring.tsx": "D08 (religion, Quran and children)",
    "components/qep/LessonPlayer.tsx": "D08 (religion, Quran and children)",
    "components/qep/MemorisationExtras.tsx": "D08 (religion, Quran and children)",
    "components/qep/OfflinePackOffer.tsx": "D08 (religion, Quran and children)",
    "components/qep/PlanFile.tsx": "D08 (religion, Quran and children)",
    "components/qep/QEPIntelligence.tsx": "D08 (religion, Quran and children)",
    "components/qep/QuotedText.tsx": "D08 (religion, Quran and children)",
    "components/qep/RecitationScoring.tsx": "D08 (religion, Quran and children)",
    "components/qep/ReferencePlayer.tsx": "D08 (religion, Quran and children)",
    "components/qep/ReviewMap.tsx": "D08 (religion, Quran and children)",
    "components/qep/ScholarReviewPanel.tsx": "D08 (religion, Quran and children)",
    "components/qep/StudyCompanion.tsx": "D08 (religion, Quran and children)",
    "components/qep/TrackPage.tsx": "D08 (religion, Quran and children)",
    "pages/CEOChat.tsx": "G31 (AP-16: a streaming page, one pass with its AG-UI client)",
    "pages/Messages.tsx": "G17/R09",
    "pages/OperationalExcellence.tsx": "D07/A03",
    "pages/Settings.tsx": "D07/W1900",
    "pages/children/ChildMode.tsx": "G31",
    "pages/children/ChildrenToolScreen.tsx": "D08 (religion, Quran and children)",
    "pages/children/CircleTotal.tsx": "D08 (religion, Quran and children)",
    "pages/children/MemorisationPractice.tsx": "D08 (religion, Quran and children)",
    "pages/children/OwnPastChallenge.tsx": "D08 (religion, Quran and children)",
    "pages/children/PrivateReflection.tsx": "D08 (religion, Quran and children)",
    "pages/children/SelfCheckIn.tsx": "D08 (religion, Quran and children)",
    "pages/children/TajwidCompanion.tsx": "D08 (religion, Quran and children)",
    "pages/children/TeachingAids.tsx": "D08 (religion, Quran and children)",
    "pages/developers/NativeAI.tsx": "G14",
    "pages/domains/QEPReligionHub.tsx": "D08 (religion, Quran and children)",
    "pages/domains/ReligionHub.tsx": "D08 (religion, Quran and children)",
    "pages/domains/ScienceHub.tsx": "G15",
    "pages/enterprise/VSBCockpit.tsx": "D07/A09",
    "pages/evolution/SovereignEvolution.tsx": "D07/N07",
    "pages/governance/GovernanceHub.tsx": "D07/N04",
    "pages/marketplace/LivingMarketplace.tsx": "D07/M38",
    "pages/ops/OpsToday.tsx": "D07/A03",
    "pages/projects/ProjectsHub.tsx": "G31 (AP-16: a streaming page, one pass with its AG-UI client)",
    "pages/qep/AdminConsole.tsx": "D08 (religion, Quran and children)",
    "pages/support/Support.tsx": "D07/A01",
    "pages/synthesis/GenesisJourney.tsx": "D07/M47",
    "pages/synthesis/SynthesisStudio.tsx": "G31 (AP-16: a streaming page, one pass with its AG-UI client)",
    "packages/ui/src/index.tsx": "packages/ui, built on tokens in D03 (its variant names are adapters)",
    "packages/ui/src/states.tsx": "packages/ui, built on tokens in D03",
    "packages/ui/src/toaster.tsx": "packages/ui, built on tokens in D03",
}

LITERAL = re.compile(r"'[^'\n]*'|\"[^\"\n]*\"|`[^`]*`")
ARABIC = re.compile("[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]")
_START = r"(?<![^\s'\"`{(,])"
SMALL = re.compile(_START + r"(?P<pre>(?:[^\s'\"`:]+:)*!?)text-\[(?:8|9|10|11)px\](?![\w-])")
TESTID = re.compile(r"data-testid=")


def _path(rel: str) -> pathlib.Path:
    return ROOT / (rel if rel.startswith(("apps/", "packages/")) else
                   ("packages/ui/src/" + rel if rel in ("AvatarPlaceholder.tsx", "CommandCenter.tsx", "RealmSelector.tsx")
                    else APP + rel))


_SLASH_STAR = re.compile(r"""(['"`])[^\s'"`\\]*?/\*(?:(?!\*/)[^\s'"`\\])*\1""")


def _code_only(text: str) -> str:
    """The spine's _code_only (integration_tests/test_mvp_spine.py): // and /* */ comments out, a quoted /* kept."""
    masked = _SLASH_STAR.sub(lambda m: m.group(0).replace("/*", "\x00ss\x00"), text)
    t = re.sub(r"\{/\*.*?\*/\}|/\*.*?\*/", "", masked, flags=re.S).replace("\x00ss\x00", "/*")
    return "\n".join(ln for ln in t.splitlines() if not ln.lstrip().startswith(("//", "#")))


def table() -> dict:
    return json.loads((ROOT / TOKENS).read_text(encoding="utf-8"))["roles"]


def _colour_rx(roles: dict) -> re.Pattern:
    names = sorted({n for r in ("text", "bg", "border") for n in roles[r]}, key=len, reverse=True)
    return re.compile(_START + r"(?P<pre>(?:[^\s'\"`:]+:)*!?)(?P<role>text|bg|border)-(?P<name>"
                      + "|".join(re.escape(n) for n in names) + r")(?:/(?P<alpha>\d+|\[[^\]\s]+\]))?(?![\w/-])")


def rewrite(lit: str, roles: dict, rx: re.Pattern) -> str:
    """One string literal, rewritten by the table (the same literal back when nothing applies)."""
    def colour(m: re.Match) -> str:
        role, name, alpha = m.group("role"), m.group("name"), m.group("alpha")
        to = roles[role].get(name)
        if not to:
            return m.group(0)
        if role == "text":
            return f"{m.group('pre')}text-{to}"
        if role == "bg":
            return f"{m.group('pre')}bg-{to}" + (f"/{alpha}" if alpha else "")
        if alpha not in (None, "10") or (name == "white" and alpha is None):
            return m.group(0)                  # a border with its own opacity, or a full white line: left as written
        return f"{m.group('pre')}border-{to}"
    out = rx.sub(colour, lit)
    out = SMALL.sub(lambda m: f"{m.group('pre')}text-xs", out)
    words = out.split(" ")
    trio = roles["labels"]["from"]
    if all(w in words for w in trio):
        out = " ".join([roles["labels"]["to"][0] if w == trio[0] else w for w in words if w not in trio[1:]])
    return out


def guard_strings() -> dict[str, dict[str, set]]:
    """{a file's name: {a class-like word: the string constants holding it, of each integration test function that
    names the file}} (read by the ast, joined as Python joins adjacent literals; a constant of fewer than 6 characters
    pins nothing here). A test names a file by a string constant ending in its name (Shell.tsx, "pages/Login.tsx")."""
    index: dict[str, dict[str, set]] = {}
    for f in sorted((ROOT / "integration_tests").glob("*.py")):
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for fn in tree.body:
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            consts = [n.value for n in ast.walk(fn) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
            named = {re.split(r"[/\\]", s)[-1] for s in consts if re.search(r"\.tsx?$", s)}
            if not named:
                continue
            for s in consts:
                if len(s) < 6:
                    continue
                for w in set(re.findall(r"[\w:\[\]./!-]*[\w\]]", s)):
                    if "-" in w:
                        for name in named:
                            index.setdefault(name, {}).setdefault(w, set()).add(s)
    return index


_SELECTOR = re.compile(r"""querySelector(?:All)?\(\s*(['"`])([^'"`]+)\1|toHaveClass\(([^)]*)\)|className(?:\.split\(' '\))?\)?"""
                       r"""\.(?:not\.)?(?:toContain|includes)\(\s*(['"`])([^'"`]+)\4""")
_IMPORT = re.compile(r"""from\s+['"](\.{1,2}/[^'"]+)['"]""")


def tested_classes() -> dict[str, set]:
    """{a page file: the class names a rendered test that imports it reads by name}."""
    out: dict[str, set] = {}
    for f in sorted((ROOT / APP).rglob("*.test.tsx")):
        body = f.read_text(encoding="utf-8")
        names = set()
        for m in _SELECTOR.finditer(body):
            for part in (m.group(2), m.group(3), m.group(5)):
                if part:
                    names |= set(re.findall(r"(?<![\w-])(?:text|bg|border)-[\w\[\]/.-]*[\w\]]", part))
        if not names:
            continue
        for spec in _IMPORT.findall(body):
            base = (f.parent / spec).resolve()
            for cand in (base, base.with_suffix(".tsx"), base / "index.tsx"):
                if cand.is_file() and cand.suffix == ".tsx":
                    out.setdefault(cand.relative_to(ROOT).as_posix(), set()).update(names)
                    break
    return out


def _live_pins(files: list[str]) -> dict[str, list]:
    """{census file: [{test, line, in}]}: P11.1's pin rule (scripts/appearance_census.pinned_lines) run on the tests as
    they are now. The tracked census's line numbers are where the pins stood when it was written: any test added above
    them in integration_tests/test_mvp_spine.py moves every pin below, so a line read from the tracked file is some
    other line, and a pinned literal would no longer be skipped."""
    spec = importlib.util.spec_from_file_location("_w2408_appearance_census", ROOT / "scripts/appearance_census.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    texts = {rel: (ROOT / rel).read_text(encoding="utf-8") for rel in files if (ROOT / rel).is_file()}
    pins, _loose = mod.pinned_lines(ROOT, texts)
    return pins


def pinned_lines() -> dict[str, set]:
    """{file: the guard lines' literal strings P11.1's census pins in it} - here, the line numbers of the file a guard's
    literal is found on (the census's rule, run on the tests as they are now: _live_pins; the literal is read from
    that line)."""
    census = json.loads((ROOT / CENSUS).read_text(encoding="utf-8"))
    files = [f["path"] for f in census["files"]]
    live = _live_pins(files)
    spine: dict[str, list[str]] = {}
    out: dict[str, set] = {}
    for f in [{"path": rel, "pinned": live.get(rel, [])} for rel in files]:
        for pin in f.get("pinned") or []:
            lines = spine.setdefault(pin["in"], (ROOT / pin["in"]).read_text(encoding="utf-8").splitlines())
            text = lines[pin["line"] - 1] if 0 < pin["line"] <= len(lines) else ""
            for s in re.findall(r"\"([^\"\n]{6,})\"|'([^'\n]{6,})'", text):
                out.setdefault(f["path"], set()).add((s[0] or s[1]).replace('\\"', '"'))
    return out


def plan(rel: str, roles: dict, rx: re.Pattern, guards: dict, pins: dict, read: dict | None = None
         ) -> tuple[str, str, list, list]:
    """(the text, the text rewritten, the changes [(line, old, new)], the skips [(line, literal, why)])."""
    p = _path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    key = p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else p.name
    pinned = pins.get(key, set())
    changes, skips, parts, last = [], [], [], 0
    flat = " ".join(text.split())
    flat_code = " ".join(_code_only(text).split())
    for m in LITERAL.finditer(text):
        lit = m.group(0)
        new = rewrite(lit, roles, rx)
        if new == lit:
            continue
        line = text.count("\n", 0, m.start()) + 1
        why = None
        if ARABIC.search(lit):
            why = "Arabic script"
        elif TESTID.search(lit) or TESTID.search(new):
            why = "a data-testid"
        elif any(s in lit or lit[1:-1] in s for s in pinned):
            why = "a guard pins it (the appearance census)"
        elif (read or {}).get(key) and any(re.search(r"(?<![\w-])" + re.escape(c) + r"(?![\w/-])", lit)
                                           and not re.search(r"(?<![\w-])" + re.escape(c) + r"(?![\w/-])", new)
                                           for c in read[key]):
            why = "a rendered test reads a class of it by name"
        else:
            words = set(re.findall(r"[\w:\[\]./!-]*[\w\]]", lit))
            after = text[:m.start()] + new + text[m.end():]
            flat_after = " ".join(after.split())
            mine = guards.get(p.name, {})
            for w in words:
                for s in mine.get(w, ()):
                    #  as written, as a guard reads it with its white space collapsed (" ".join(page.split())), or
                    #  with its comments taken out first (the spine's _code_only, then collapsed)
                    if (s in text and s not in after) or (s in flat and s not in flat_after) or (
                            s in flat_code and s not in " ".join(_code_only(after).split())):
                        why = f"an integration test reads it: {s[:70]!r}"
                        break
                if why:
                    break
        if why:
            skips.append((line, lit[:120], why))
            continue
        parts.append(text[last:m.start()] + new)
        last = m.end()
        changes.append((line, lit, new))
    out = "".join(parts) + text[last:]
    if crlf:
        text, out = text.replace("\n", "\r\n"), out.replace("\n", "\r\n")
    return (raw, out, changes, skips)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    roles = table()
    rx = _colour_rx(roles)
    guards, pins, read = guard_strings(), pinned_lines(), tested_classes()
    files = a.files or list(WAVE_1)
    total = 0
    for rel in files:
        if a.write and rel in SKIPPED:
            print(f"not written: {rel}: {SKIPPED[rel]}")
            continue
        raw, out, changes, skips = plan(rel, roles, rx, guards, pins, read)
        total += len(changes)
        if not a.quiet:
            print(f"{rel}: {len(changes)} literals, {len(skips)} skipped")
            for line, lit, why in skips:
                print(f"  skipped line {line}: {why}: {lit}")
        if a.write and out != raw:
            _path(rel).write_bytes(out.encode("utf-8"))
    print(f"{'written' if a.write else 'would change'}: {total} literals in {len(files)} files")
    return 1 if (a.check and total) else 0


if __name__ == "__main__":
    sys.exit(main())
