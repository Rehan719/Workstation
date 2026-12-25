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
  - G79 (FU-2976): a status fill (ok, warn, danger, info) or the second brand colour's (accent-2) is mapped only as a
    tint, an opacity of 20% or less (roles.tint_only); a status, accent or second-brand border keeps its opacity;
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
  - a literal on a line holding Arabic script, or inside a JSX tag that is an Arabic node or its label (a tag holding
    font-arabic, lang="ar", aria-hidden="true", ArabicLabel or arabic-label): no node holding Arabic script, its
    aria-hidden state or its label is edited (P11.18 clause 2; W3315's census over the diff finds no changed line
    holding Arabic script);
  - a file outside WAVE_1, WAVE_2 and WAVE_4 unless named on the command line; the files SKIPPED names are never
    edited by --write.

WAVE_1 is the page wave's file list, re-checked at the round's base (origin/int-base 69d89d39, 12 Dec 2026; the same
list at 16871eca, after G07 and G10, whose one page change, Pricing.tsx, was re-run): every .tsx
the appearance census counts a colour name in, less each file an unlanded round's brief names (rounds_v2_merged.md's
G07, G09, G10, G13-G45 and the old rounds they absorb, D07's and D08's own lists), the shell (D04's, this round's own),
and the files kept whole for the reasons in SKIPPED.

WAVE_2 (D07, W2409; P11.17, "page waves 2-3": enterprise, Genesis, Native AI, governance, support, settings) and WAVE_4
(D08, W2410; P11.18: the religion, Qur'an and children's pages, their text untouched) were added by merged round G31
(2026-12-21, base origin/int-base 9ca37a13), every round that edits them landed (G14, G15, G17, G18, G28 and the
Phase 6 rounds G46-G56; the 13 Dec ruling (b): G57 re-runs the token and contrast census after G54 and G57, and G62
after G31). The pages G21 and G31 moved to the AG-UI client are themed in the same pass (I18: one pass over each
page). WAVE_3 names the pages later rounds wrote after G12 outside D07's and D08's lists (science, organisation,
operations), each of whose rounds has landed. Still kept whole (SKIPPED): the shell (G62's), packages/ui (D03),
App.tsx, the two pages a brief keeps whole, and lib/api.ts (no page: its class maps are read by many pages' tests).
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
    "App.tsx": "the route table and the first-visit tour (no page of its own)",
    "components/PreviewBanner.tsx": "kept whole (named in the round brief)",
    "components/ReviewBand.tsx": "kept whole (named in the round brief)",
    "components/TechnicalDetails.tsx": "kept whole (named in the round brief)",
    "components/layout/CommandPalette.tsx": "G12 D04 (the shell)",
    "components/layout/Dock.tsx": "the shell (G62 opens it after G31)",
    "components/layout/FourthColumn.tsx": "G12 D04 (the shell)",
    "components/layout/Header.tsx": "the shell (G62 opens it after G31: the shell rows, FU-2238 to FU-2240)",
    "components/layout/Shell.tsx": "G12 D04 (the shell)",
    "components/layout/Sidebar.tsx": "G12 D04 (the shell)",
    "packages/ui/src/index.tsx": "packages/ui, built on tokens in D03 (its variant names are adapters)",
    "packages/ui/src/states.tsx": "packages/ui, built on tokens in D03",
    "packages/ui/src/toaster.tsx": "packages/ui, built on tokens in D03",
}

#  D07 (W2409; P11.17 waves 2-3) - merged round G31
WAVE_2 = (
    "pages/synthesis/ResourceFabric.tsx",
    "components/AskPerson.tsx",
    "components/enterprise/SeatsPanel.tsx",
    "components/governance/LoopPanel.tsx",
    "components/org/OrganisationView.tsx",
    "components/organism/AgentHubPanel.tsx",
    "pages/CEOChat.tsx",
    "pages/Messages.tsx",
    "pages/OperationalExcellence.tsx",
    "pages/Settings.tsx",
    "pages/developers/NativeAI.tsx",
    "pages/domains/ScienceHub.tsx",
    "pages/enterprise/VSBCockpit.tsx",
    "pages/evolution/SovereignEvolution.tsx",
    "pages/governance/GovernanceHub.tsx",
    "pages/marketplace/LivingMarketplace.tsx",
    "pages/ops/OpsToday.tsx",
    "pages/projects/ProjectsHub.tsx",
    "pages/support/Support.tsx",
    "pages/synthesis/GenesisJourney.tsx",
    "pages/synthesis/SynthesisStudio.tsx",
)

#  D07's remainder (P11.17): pages later rounds wrote after G12, their rounds landed - merged round G31
WAVE_3 = (
    "components/science/ScienceDiscover.tsx",
    "components/science/ScienceReview.tsx",
    "components/science/ScienceVerify.tsx",
    "components/science/ScienceRuns.tsx",
    "components/science/ScienceExplore.tsx",
    "components/science/scienceRead.tsx",
    "components/enterprise/OpsEntitySupport.tsx",
    "components/enterprise/ObligationsPanel.tsx",
    "components/enterprise/FundingPanel.tsx",
    "components/enterprise/BooksFiguresPanel.tsx",
    "components/org/Assignments.tsx",
    "components/org/Knowledge.tsx",
    "components/org/AiDrafter.tsx",
    "components/org/LiveMeeting.tsx",
    "components/org/Observations.tsx",
    "components/org/Mentoring.tsx",
    "components/org/Community.tsx",
    "components/org/Headquarters.tsx",
    "components/live/Whiteboard.tsx",
    "components/live/ScreenShare.tsx",
    "components/governance/CommissionTrace.tsx",
    "components/StatedSettings.tsx",
    "components/ChartFrame.tsx",
    "components/immersive/ModelViewer.tsx",
    "pages/ops/OpsIncidents.tsx",
    "pages/developers/PoolPanel.tsx",
)

#  D08 (W2410; P11.18) - the religion, Qur'an and children's pages, their text untouched - merged round G31
WAVE_4 = (
    "components/AdultLearnersConfirm.tsx",
    "components/ChildModeGate.tsx",
    "components/DictateButton.tsx",
    "components/GuardianPanel.tsx",
    "components/HearYourself.tsx",
    "components/HifzPractice.tsx",
    "components/LearnTeachModule.tsx",
    "components/QEPFlagshipFeatures.tsx",
    "components/QEPStudio.tsx",
    "components/QepDonorStatement.tsx",
    "components/QepGovernance.tsx",
    "components/QuranCompanion.tsx",
    "components/immersive/Articulation.tsx",
    "components/immersive/MemoryPalace.tsx",
    "components/immersive/Scene.tsx",
    "components/immersive/SceneTextEquivalent.tsx",
    "components/qep/ChildrenApprovalPack.tsx",
    "components/qep/CirclePanel.tsx",
    "components/qep/CircleTeaching.tsx",
    "components/qep/Competitions.tsx",
    "components/qep/ExplainRequest.tsx",
    "components/qep/LearnerDeviceSettings.tsx",
    "components/qep/LearningGoalSetting.tsx",
    "components/qep/LessonAuthoring.tsx",
    "components/qep/LessonPlayer.tsx",
    "components/qep/MemorisationExtras.tsx",
    "components/qep/OfflinePackOffer.tsx",
    "components/qep/PlanFile.tsx",
    "components/qep/QEPIntelligence.tsx",
    "components/qep/QuotedText.tsx",
    "components/qep/RecitationScoring.tsx",
    "components/qep/ReferencePlayer.tsx",
    "components/qep/Reflection.tsx",
    "components/qep/ReviewMap.tsx",
    "components/qep/ScholarReviewPanel.tsx",
    "components/qep/StudyCompanion.tsx",
    "components/qep/TeachingSession.tsx",
    "components/qep/TrackPage.tsx",
    "components/qep/Worship.tsx",
    "pages/children/ChildMode.tsx",
    "pages/children/ChildrenToolScreen.tsx",
    "pages/children/CircleTotal.tsx",
    "pages/children/MemorisationPractice.tsx",
    "pages/children/OwnPastChallenge.tsx",
    "pages/children/PrivateReflection.tsx",
    "pages/children/SelfCheckIn.tsx",
    "pages/children/TajwidCompanion.tsx",
    "pages/children/TeachingAids.tsx",
    "pages/domains/QEPReligionHub.tsx",
    "pages/domains/ReligionHub.tsx",
    "pages/qep/AdminConsole.tsx",
)

#  G79 (FU-2975; P11.17) - lib/api.ts's provenance, compliance and gate class maps (no page: read by many pages, whose
#  rendered tests compare a chip's class with the map's own answer). Its guards now read the semantic names (W460's
#  verdict colours, the gate chip's neutral pass), so it is run with the waves and left out of SKIPPED.
MAPS = ("lib/api.ts",)

WAVES = {"1": WAVE_1, "2": WAVE_2, "3": WAVE_3, "4": WAVE_4}

LITERAL = re.compile(r"'[^'\n]*'|\"[^\"\n]*\"|`[^`]*`")
ARABIC = re.compile("[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]")
_START = r"(?<![^\s'\"`{(,])"
SMALL = re.compile(_START + r"(?P<pre>(?:[^\s'\"`:]+:)*!?)text-\[(?:8|9|10|11)px\](?![\w-])")
TESTID = re.compile(r"data-testid=")
#  W2410 (P11.18 clause 2) - an Arabic node, its aria-hidden state or its label: the opening tag holding any of these
_TAG = re.compile(r"<[A-Za-z][\w.]*\b(?:[^<>{}]|\{(?:[^{}]|\{[^{}]*\})*\})*>")
_ARABIC_TAG = re.compile(r"font-arabic|lang=\"ar\"|aria-hidden=\"true\"|aria-hidden=\{true\}|ArabicLabel|arabic-label")


#  merged round G31: a guard that builds its string with an f-string (test_w2702_review2_... reads each religious page's
#  delivered line as f'data-testid="{testid}" className="text-[10px] text-amber-300">{{{field}}}</p>') is beyond
#  guard_strings' reading, so the tag holding that data-testid is named here, by file, and kept as written
BUILT_BY_A_GUARD = {
    "components/qep/StudyCompanion.tsx": ("study-companion-delivered",),
    "components/qep/TrackPage.tsx": ("track-page-delivered",),
    "components/qep/LessonAuthoring.tsx": ("authored-lessons-delivered",),
    "components/qep/Competitions.tsx": ("qep-compete-delivered",),
}


def guard_built_spans(rel: str, text: str) -> list[tuple[int, int]]:
    ids = BUILT_BY_A_GUARD.get(rel, ())
    return [(m.start(), m.end()) for m in _TAG.finditer(text)
            if any(f'data-testid="{i}"' in m.group(0) for i in ids)]


def arabic_spans(text: str) -> list[tuple[int, int]]:
    """The spans no literal is edited in: each line holding Arabic script, and each opening tag of an Arabic node or
    its label (W2410: no node holding Arabic script, its aria-hidden state or its label is edited)."""
    spans = [(m.start(), m.end()) for m in _TAG.finditer(text) if _ARABIC_TAG.search(m.group(0))]
    pos = 0
    for ln in text.split("\n"):
        if ARABIC.search(ln):
            spans.append((pos, pos + len(ln)))
        pos += len(ln) + 1
    return spans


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
            #  G79 (FU-2976) - a status or second-brand fill is mapped only as a tint (roles.tint_only): a fuller fill
            #  has text drawn on it whose pair the semantic value was not measured for, so it is left as written
            tint = roles.get("tint_only") or {}
            if to in (tint.get("names") or ()) and not (alpha and alpha.isdigit()
                                                         and int(alpha) <= int(tint.get("max_alpha", 30))):
                return m.group(0)
            return f"{m.group('pre')}bg-{to}" + (f"/{alpha}" if alpha else "")
        if to not in ("subtle", "strong"):
            #  G79 (FU-2976) - a status, accent or second-brand edge keeps the opacity the page writes
            return f"{m.group('pre')}border-{to}" + (f"/{alpha}" if alpha else "")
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


#  merged round G31: a class read through getAttribute('class') (Scene.test.tsx's selected item) is read by name too
_SELECTOR = re.compile(r"""querySelector(?:All)?\(\s*(['"`])([^'"`]+)\1|toHaveClass\(([^)]*)\)|(?:className|getAttribute\(\s*['"]class['"]\s*\))"""
                       r"""(?:\.split\(' '\))?\)?\.(?:not\.)?(?:toContain|includes)\(\s*(['"`])([^'"`]+)\4""")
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
    held = arabic_spans(text)
    built = guard_built_spans(rel, text)
    for m in LITERAL.finditer(text):
        lit = m.group(0)
        new = rewrite(lit, roles, rx)
        if new == lit:
            continue
        line = text.count("\n", 0, m.start()) + 1
        why = None
        if ARABIC.search(lit):
            why = "Arabic script"
        elif any(a < m.end() and m.start() < b for a, b in held):
            why = "an Arabic node, its aria-hidden state or its label (a line or tag holding it)"
        elif any(a < m.end() and m.start() < b for a, b in built):
            why = "a guard builds its string from this tag's data-testid (BUILT_BY_A_GUARD)"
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
    # the dry run names literals and arrows; a Windows console's code page cannot print them (PR 493's Windows job)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--wave", action="append", default=[], choices=sorted(WAVES), help="only this wave's files")
    a = ap.parse_args(argv)
    roles = table()
    rx = _colour_rx(roles)
    guards, pins, read = guard_strings(), pinned_lines(), tested_classes()
    files = a.files or [f for w in a.wave for f in WAVES[w]] or [f for w in WAVES.values() for f in w] + list(MAPS)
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
