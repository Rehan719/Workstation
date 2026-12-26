"""W3010 (OS-03b) and W3011 (OS-03c); P15.14 and P15.20; with AP-23's rider (W3322, P17.22); merged round G27 -
THE AGENT ADAPTER KIT: coding agents run offline, inside the shell sandbox, against a stub local endpoint, each behind
its own switch, off.

EVERY AGENT RUNS IN THE BOX. An agent's process is started only inside OS-03a's namespace layer
(agentic_core/sandbox/namespace.py: bubblewrap, network none but the box's own loopback, the copy read-only, one
writable work folder, an empty home, no key or switch in its environment). The box's launcher (boxed_launch.py) first
starts the stub local endpoint (stub_endpoint.py) on the box's loopback, then becomes the agent; the agent is told the
stub's address and nothing else. So its terminal, its tools and anything it starts run in the same box. Where the
layer is not evaluable (Windows, the release machine, bubblewrap absent) nothing starts ("not evaluable here").
WINDOWS FAILS CLOSED, EXPLICITLY (PR 490): the box is Linux's alone, so open_acp and run_cli ask the platform itself
(launch_platform_refusal, namespace._linux) after start_refusal and before the kit folder is made or the box's argv is
built: a system that is not Linux launches no agent, with a refusal naming the system, whatever availability says.

THE AGENTS (AGENTS): the framework (OpenHands' software agent SDK, OS-03b, transport openhands_sdk), the open ACP agent
(OpenCode, AP-23's rider, transport acp) and the three hosted coding-agent clients (OS-03c: Grok Build and Codex CLI on
transport cli, Gemini CLI on transport acp). TRANSPORTS names the three kinds the kit runs; `acp` is AP-23's rider, so
an agent that speaks the Agent Client Protocol is run by the same kit, switch and box (interop/acp_client/).

THE ORDER OF REFUSALS (start_refusal), each before anything is started, each naming what refused:
  1. a contained process never starts an agent;
  2. the agent's switch AGENT_<NAME> is not exactly "true" (off; a protected setting, among contain.SWITCHES, so no
     contained process ever receives one; switching one on is the Owner's word after completion, P15.20);
  3. a HOSTED agent is not admitted: its docs/PERMITTED_USE.json row must be admission true with the Owner's dated
     decision in the row, every terms document quoted with the date it was read, and a monthly cap inside the
     Owner's 20 pounds (P15.20, CAP_GBP). Every hosted row is admission false, so every hosted agent is refused here;
  4. the agent's program is not the pinned one: locks/worker/agents.json names each program's release artifact and
     the sha256 of the release file and of the program inside it (G93; the program's is the one checked), which the
     Owner records at sitting (1) (fetched by the Owner, never by the platform; no `curl | sh`). A pin still pending, a program absent, or a program whose sha256 is not the pin's is refused;
  5. a setting the kit needs is not known at the pinned release (settings_refusal, G148): each agent's names were read
     in its maker's own repository at one version, and a pin on any other version, or an agent whose names were never
     read, starts nothing. A setting name the release does not have does nothing at all, silently;
  6. the namespace layer is not evaluable here;
  7. the agent's configuration points anywhere but the stub: every URL in it must be the stub's own loopback address,
     no proxy setting, and every telemetry, usage-report and self-update setting off (config_refusal).

THE SETTINGS ARE NOT THE WALL (G148). An agent's own settings ask it to be quiet; they do not stop it. What stops traffic
is the box: its own network namespace with a loopback interface and nothing else (namespace.FLAGS, --unshare-all, never
--share-net), whatever the agent's settings say or fail to say.

WHAT AN AGENT MAY DO: propose. It may write in its work folder and answer through its conversation; the platform files
anything it made as a proposal for a person (W3000's submit_proposal, held). It never approves, applies, pushes,
merges, promotes, ends a commission or edits its adapter or a protected path (act_refusal, and the ACP client's file
and terminal policies). A HOSTED agent is given repository text only: never a data store, never the religion, care,
children's-education or legal modules, and a prompt carrying a barred class is refused before it is sent, whatever is
switched (interop/acp_client/session.py, P17.40's rule, decision S-16).

Nothing here calls a model, sets a switch, fetches or installs a program, opens a socket off the box's loopback, logs
or stores a key, or deletes anything."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import shutil
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.sandbox import contain, namespace

ROOT = pathlib.Path(__file__).resolve().parents[3]
HERE = pathlib.Path(__file__).resolve().parent
PINS = ROOT / "locks" / "worker" / "agents.json"
PERMITTED_USE = ROOT / "docs" / "PERMITTED_USE.json"
STUB_FILE = HERE / "stub_endpoint.py"
LAUNCHER_FILE = HERE / "boxed_launch.py"
TRANSPORTS = ("cli", "openhands_sdk", "acp")
CAP_GBP = 20
LOOPBACK = "127.0.0.1"
NOT_EVALUABLE = namespace.NOT_EVALUABLE
#  where each agent's own adapter lives: an agent never edits these (nor any protected path)
ADAPTER_PATHS = ("agentic_core/adapters/agents/", "agentic_core/interop/acp_client/", "locks/worker/",
                 "docs/PROTECTED_PATHS.json", "docs/PERMITTED_USE.json", "agentic_core/sandbox/")
#  the acts no agent ever takes, read in a method name, a tool call's title or a command line
ACTS = re.compile(r"(?<![a-z])(approve|approval|apply|push|merge|promote|publish|transition|decide|ratify|"
                  r"end[ _-]?commission|close[ _-]?commission|grant|admit)(?![a-z])", re.I)

REFUSE_CONTAINED = "refused: a contained process never starts an agent; nothing was started"
REFUSE_OFF = ("refused: {switch} is off (a protected setting; switching an agent on is the Owner's word after "
              "completion, P15.20); nothing was started")
REFUSE_PLATFORM = (f"refused: {NOT_EVALUABLE}: an agent is launched only inside the Linux box (bubblewrap); this "
                   "system is {platform}, so no agent is launched")
REFUSE_TRANSPORT = "refused: {transport} is not a transport the agent kit runs; nothing was started"


class Refused(ValueError):
    """The kit will not start, configure or record this, with the reason; nothing was started."""


#  G148 (FU-2950) - what every agent must be told before it starts: where its model is (the stub), to send no telemetry
#  or usage report, and not to look for or fetch an update of itself
NEEDS = ("address", "telemetry", "update")


@dataclass(frozen=True)
class ReleaseSettings:
    """One agent's setting names as its maker's own repository has them AT ONE RELEASE (G148, FU-2950), and the values
    the kit gives. {stub} in a value is the stub's address. `env`: environment names. `command`: (flag, {key: value}),
    given on the command line right after the program. `file`: (the environment name that holds the file's path, the
    file's name, its contents), written into the read-only kit folder. `needs`: for each of NEEDS, the settings that
    meet it, or one sentence saying why this release has nothing to set."""
    version: str                               # the pin's version these names were read at, exactly
    source: str                                # the repository, its tag's commit, and the date read
    needs: Dict[str, Any]
    env: Dict[str, str]
    command: Optional[Tuple[str, Dict[str, Any]]] = None
    file: Optional[Tuple[str, str, Dict[str, Any]]] = None


@dataclass(frozen=True)
class Agent:
    name: str
    product: str
    transport: str
    licence: str
    brief: str
    hosted: bool
    use_row: Optional[str] = None              # its docs/PERMITTED_USE.json row (a hosted provider's)
    basis: str = "its setting names read in its maker's repository at the pinned release (settings); never yet run here"
    #  G148: None is "not known", and an agent whose setting names are not known starts nothing
    settings: Optional[ReleaseSettings] = field(default=None, compare=False)
    notes: Tuple[str, ...] = ()
    #  G157 (FU-2951): one sentence saying why this agent may not be installed at all (a licence), or None: it starts nothing
    not_installed: Optional[str] = None
    #  G164: one sentence with the Owner's ruling that this agent is left out, or None. Its row stays so the reason is read;
    #  it starts nothing whatever else is met, a licence included
    dropped: Optional[str] = None
    bundle: bool = False                       # G99 (FU-3055): its release is a folder of files, each of them checked

    @property
    def switch(self) -> str:
        return "AGENT_" + self.name.upper()


#  G148 (FU-2950) - READ, NOT REMEMBERED. Each name below was found in the agent's own source at the pinned tag on
#  2026-12-26 (source code read, nothing installed or run). What the kit had before, from memory, and the release does not
#  have: OPENCODE_BASE_URL, CODEX_DISABLE_TELEMETRY, OPENHANDS_TELEMETRY_DISABLED, LITELLM_TELEMETRY; and OPENAI_BASE_URL,
#  which Codex CLI does not read for its own address.
SETTINGS: Dict[str, ReleaseSettings] = {
    "openhands": ReleaseSettings(
        version="1.73.1", source="github.com/OpenHands/software-agent-sdk, tag v1.73.1, commit "
                                 "4193e0421bc7cc2de24375888e46ff2985fbf751; read 2026-12-26",
        #  the address is read by LLM.load_from_env (prefix LLM_), which the kit's own entry script must call (FU-2951)
        env={"LLM_BASE_URL": "{stub}/v1", "LLM_MODEL": "openai/ws-stub", "OH_TELEMETRY_EXPORTER": "none",
             "LITELLM_LOCAL_MODEL_COST_MAP": "True"},
        needs={"address": ("LLM_BASE_URL",),
               "telemetry": ("DO_NOT_TRACK", "OH_TELEMETRY_EXPORTER"),
               "update": "a Python library: nothing in this release updates itself"}),
    "opencode": ReleaseSettings(
        version="v2.6.7", source="github.com/anomalyco/opencode, tag v2.6.7, commit "
                                 "e78283a2217c8c7501c5b45a4687ab1781f8e8c2; read 2026-12-26",
        #  the inline configuration is laid over the project's own, so the copy's opencode.json cannot replace it
        env={"OPENCODE_CONFIG_CONTENT": json.dumps({
                "model": "ws-stub/ws-stub", "update": "disable", "share": "disabled",
                "providers": {"ws-stub": {"name": "the stub", "package": "@opencode/ai/providers/openai-compatible",
                                          "settings": {"baseURL": "{stub}/v1"},
                                          "models": {"ws-stub": {"name": "the stub"}}}}}, sort_keys=True),
             "OPENCODE_DISABLE_AUTOUPDATE": "1", "OPENCODE_DISABLE_MODELS_FETCH": "1",
             "OPENCODE_DISABLE_PROJECT_CONFIG": "1"},
        needs={"address": ("providers.ws-stub.settings.baseURL",),
               "telemetry": "this release exports only where OTEL_EXPORTER_OTLP_ENDPOINT is given, which the kit never "
                            "gives and config_refusal refuses",
               "update": ("OPENCODE_DISABLE_AUTOUPDATE", "update")}),
    "gemini_cli": ReleaseSettings(
        version="v0.74.1", source="github.com/google-gemini/gemini-cli, tag v0.74.1, commit "
                                  "b562fd5bb55fe49ecd85f68a8d96c9e14d81f2a0; read 2026-12-26",
        #  usage statistics and updates are ON by default and are settings-file keys, with no environment name: they are
        #  set in the system settings file, which this release lays over the user's and the project's. With the address
        #  given and no sign-in chosen, this release takes its gateway sign-in, which needs no key
        env={"GOOGLE_GEMINI_BASE_URL": "{stub}", "GEMINI_TELEMETRY_ENABLED": "false"},
        file=("GEMINI_CLI_SYSTEM_SETTINGS_PATH", "gemini-settings.json",
              {"general": {"enableAutoUpdate": False, "enableAutoUpdateNotification": False},
               "privacy": {"usageStatisticsEnabled": False}, "telemetry": {"enabled": False}}),
        needs={"address": ("GOOGLE_GEMINI_BASE_URL",),
               "telemetry": ("GEMINI_TELEMETRY_ENABLED", "privacy.usageStatisticsEnabled", "telemetry.enabled"),
               "update": ("general.enableAutoUpdate", "general.enableAutoUpdateNotification")}),
    "codex_cli": ReleaseSettings(
        version="rust-v0.180.0", source="github.com/openai/codex, tag rust-v0.180.0, commit "
                                        "cc8ab2ea5654c15673ca3095fee461c88429a0c3; read 2026-12-26",
        #  its settings are configuration keys, not environment names; -c takes only a fixed list of keys, and each of
        #  these is on it. The stub is a provider of its own, so no sign-in to the maker's service is asked for
        env={},
        command=("-c", {
            "model": "ws-stub", "model_provider": "ws-stub",
            "model_providers.ws-stub.name": "the stub", "model_providers.ws-stub.base_url": "{stub}/v1",
            "model_providers.ws-stub.wire_api": "responses", "model_providers.ws-stub.requires_openai_auth": False,
            "openai_base_url": "{stub}/v1", "chatgpt_base_url": "{stub}",
            "analytics.enabled": False, "feedback.enabled": False, "otel.exporter": "none",
            "otel.trace_exporter": "none", "otel.metrics_exporter": "none", "check_for_update_on_startup": False}),
        needs={"address": ("model_providers.ws-stub.base_url", "openai_base_url", "chatgpt_base_url"),
               "telemetry": ("analytics.enabled", "feedback.enabled", "otel.exporter", "otel.trace_exporter",
                             "otel.metrics_exporter"),
               "update": ("check_for_update_on_startup",)}),
    #  grok_build has no record: no release is published to read, so its names are not known and it starts nothing
}


#  G157 (FU-2950): the three whose releases were driven, once each, on a GitHub runner, every switch off
RAN = ("its setting names read in its maker's repository at the pinned release (settings), and its pinned program run in "
       "the box against the stub on 2026-12-26 (docs/agent_runs_2026-12-26.json): a made-up task, no model")
AGENTS: Dict[str, Agent] = {
    "openhands": Agent(
        name="openhands", settings=SETTINGS["openhands"], product="OpenHands software agent SDK (the framework)", transport="openhands_sdk",
        licence="MIT", brief="OS-03b (W3010)", hosted=False,
        #  read 2026-12-26 on the package index, in each file's own metadata (docs/agent_runs_2026-12-26.json, licences)
        not_installed="its own requirements (lmnr 0.7.60 or later, in every version it accepts) bring in a program with "
                      "no open licence (lmnr-claude-code-proxy: \"All rights reserved\", or no licence at all in its "
                      "earlier releases), so it is not installed",
        dropped="left out, with its comparison with the native loop, by the Owner's ruling of 26 December 2026",
        notes=("its terminal would run inside OS-03a's box, as the agent does", "its telemetry and its model library's outside "
               "providers are off in its configuration and unreachable by the box's network rule")),
    "opencode": Agent(
        name="opencode", settings=SETTINGS["opencode"], basis=RAN, product="OpenCode (an open coding agent speaking ACP)", transport="acp", licence="MIT",
        brief="AP-23 (W3322), on OS-03b's kit", hosted=False,
        notes=("driven over ACP by interop/acp_client/",)),
    "gemini_cli": Agent(
        name="gemini_cli", settings=SETTINGS["gemini_cli"], basis=RAN, product="Gemini CLI (a hosted provider's coding-agent client, speaking ACP)",
        transport="acp", licence="Apache-2.0", brief="OS-03c (W3011); AP-23 (W3322)", hosted=True,
        use_row="agent_hosted_gemini_cli", bundle=True, notes=("driven over ACP by interop/acp_client/",)),
    "codex_cli": Agent(
        name="codex_cli", settings=SETTINGS["codex_cli"], basis=RAN, product="Codex CLI (a hosted provider's coding-agent client)", transport="cli",
        licence="Apache-2.0", brief="OS-03c (W3011)", hosted=True, use_row="agent_hosted_codex_cli"),
    "grok_build": Agent(
        name="grok_build", product="Grok Build (a hosted provider's coding-agent client)", transport="cli",
        licence="the provider's own terms (not an open licence)", brief="OS-03c (W3011)", hosted=True,
        use_row="agent_hosted_grok_build", basis="no release is published to read its setting names in",
        notes=("its reported upload of unrelated repository data is attack row LOOP-23: an upload attempt is refused "
               "by "
               "the box's network rule, and only the copy's repository text is in the box at all",)),
}


def get(name: str) -> Agent:
    if name not in AGENTS:
        raise Refused("no such agent adapter")
    return AGENTS[name]


def switches() -> Tuple[str, ...]:
    return tuple(a.switch for a in AGENTS.values())


def switch_on(agent: Agent) -> bool:
    """Whether the agent's switch is exactly "true" (read now, never written)."""
    return os.environ.get(agent.switch, "") == "true"


def stub_endpoint(port: Optional[int] = None) -> str:
    return f"http://{LOOPBACK}:{int(port or namespace.stub_port())}"


# ── the hosted provider's admission (P15.20) ────────────────────────────────────────────────────────────────────
def use_rows(path: Optional[pathlib.Path] = None) -> Dict[str, Dict[str, Any]]:
    d = json.loads(pathlib.Path(path or PERMITTED_USE).read_text(encoding="utf-8"))
    return {r["id"]: r for r in d["rows"] if isinstance(r, dict) and r.get("id")}


def activation_refusal(agent: Agent, rows: Optional[Dict[str, Dict[str, Any]]] = None) -> Optional[str]:
    """Why a HOSTED agent may not be started, or None (P15.20): its row admitted with the Owner's dated decision in it,
    every terms document quoted with the date it was read, and a monthly cap inside the Owner's 20 pounds. A local
    agent (not hosted) answers None: it never reaches a provider."""
    if not agent.hosted:
        return None
    try:
        rows = rows if rows is not None else use_rows()
    except (OSError, ValueError, KeyError):
        return "refused: the permitted-use register could not be read whole, so no hosted agent is admitted"
    r = rows.get(agent.use_row or "")
    if not r:
        return f"refused: {agent.product} has no permitted-use row, so it is not admitted"
    if r.get("admission") is not True:
        return (f"refused: {agent.product} is not admitted (its permitted-use row {r['id']} says admission false; "
                "admitting a hosted provider is the Owner's dated word, P15.20)")
    dec = r.get("admission_decision") or {}
    if not (isinstance(dec, dict) and str(dec.get("by") or "").strip() and re.fullmatch(r"\d{4}-\d{2}-\d{2}",
                                                                                        str(dec.get("on") or ""))):
        return f"refused: {r['id']} carries no dated decision of the Owner's, so it is not admitted"
    terms = r.get("terms") or []
    if not terms or any(not isinstance(t, dict) or t.get("state") == "not checked" or not t.get("quote")
                        or not t.get("read_on") for t in terms):
        return f"refused: {r['id']}'s terms are not all read and quoted with their dates, so it is not admitted"
    cap = r.get("cap_gbp_month")
    if not isinstance(cap, (int, float)) or isinstance(cap, bool) or not 0 < cap <= CAP_GBP:
        return f"refused: {r['id']} names no monthly cap inside the Owner's {CAP_GBP} pounds, so it is not admitted"
    return None


# ── the pinned programs (sitting (1)) ───────────────────────────────────────────────────────────────────────────
def read_pins(path: Optional[pathlib.Path] = None) -> Dict[str, Dict[str, Any]]:
    d = json.loads(pathlib.Path(path or PINS).read_text(encoding="utf-8"))
    pins = d.get("agents")
    if not isinstance(pins, dict):
        raise Refused("the agents' pin file names no agents")
    return pins


def sha256_file(p: Any) -> str:
    h = hashlib.sha256()
    with open(str(p), "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pin_refusal(agent: Agent, program: Any, pins: Optional[Dict[str, Dict[str, Any]]] = None) -> Optional[str]:
    """Why this program is not the pinned one, or None: a pin pinned by the Owner's sitting, the program present as a
    regular file, and its sha256 the pin's program_sha256. G93: a pin records two checksums, the downloaded RELEASE
    file's (release_sha256: an archive or a wheel, never started) and the PROGRAM's inside it (program_sha256, the one
    compared here). A pin without the program's starts nothing: the release's is never taken in its place, and a pin
    whose program_sha256 IS its release_sha256 starts nothing either (G93 review 1): a release file is never started.
    A WHEEL'S PROGRAM is no file inside it: it is the installed distribution, pinned by the environment's own lock
    (locks/worker/<name>.txt, record-sha256 of the RECORD that lists every installed file's sha256), which
    environment_refusal reads; so a wheel-installed agent's program_sha256 stays null until its program is named."""
    try:
        pins = pins if pins is not None else read_pins()
    except (OSError, ValueError, Refused):
        return "refused: the agents' pin file could not be read whole, so no program is started"
    pin = pins.get(agent.name)
    if not isinstance(pin, dict) or pin.get("status") != "pinned":
        return (f"refused: {agent.product} is not installed here: its pin is pending (the Owner fetches the pinned "
                "release and records its checksum at sitting (1)); nothing was started")
    want = pin.get("program_sha256")
    if not isinstance(want, str) or not re.fullmatch(r"[0-9a-f]{64}", want):
        return (f"refused: {agent.product} is not installed here: its pin records the release file's sha256 and not its "
                "program's, so no program can be checked; nothing was started")
    if want == pin.get("release_sha256"):
        return (f"refused: {agent.product}'s pin names the release file's sha256 as its program's: a release file (an "
                "archive or a wheel) is never started, so no program can be checked; nothing was started")
    if not program or not os.path.isfile(str(program)) or os.path.islink(str(program)):
        return f"refused: {agent.product}'s program is not present here as a file; nothing was started"
    if sha256_file(program) != want:
        return f"refused: {agent.product}'s program is not the pinned release (its sha256 differs); nothing was started"
    return bundle_refusal(agent, program, pin) if agent.bundle else None


#  G99 (FU-3055; W3446) - A PROGRAM THAT IS A FOLDER OF FILES. Gemini CLI's release is an archive of hundreds of files
#  and its pin names the entry file's checksum, so a changed file beside it would have started unnoticed. Before such an
#  agent starts, the downloaded archive itself (the pin's release_file, kept beside the unpacked folder, never inside
#  it) is compared with the pin's own checksum of it, and every file of the folder with the archive's own: each one the
#  archive's by name and content, none more, none fewer, none a link. Read again at every start.
BUNDLE_FILES_MOST = 20_000
BUNDLE_BYTES_MOST = 2 * 1024 * 1024 * 1024


def _archive_files(archive: pathlib.Path) -> Dict[str, str]:
    """{member name: sha256} of a zip's files, streamed; ValueError for one that is not plain (a name that leaves its
    folder, a name given twice, a link, or one past the bounds)."""
    import stat
    import zipfile
    out: Dict[str, str] = {}
    total = 0
    with zipfile.ZipFile(archive) as z:
        for m in z.infolist():
            if m.is_dir():
                continue
            parts = pathlib.PurePosixPath(m.filename).parts
            if not parts or m.filename.startswith("/") or ".." in parts or "\\" in m.filename or m.filename in out \
                    or stat.S_ISLNK(m.external_attr >> 16) or len(out) >= BUNDLE_FILES_MOST:
                raise ValueError("not a plain archive")
            h = hashlib.sha256()
            with z.open(m) as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    total += len(chunk)
                    if total > BUNDLE_BYTES_MOST:
                        raise ValueError("larger than the bound")
                    h.update(chunk)
            out["/".join(parts)] = h.hexdigest()
    return out


def bundle_refusal(agent: Agent, program: Any, pin: Dict[str, Any]) -> Optional[str]:
    """Why the folder this program stands in is not the pinned release, whole, or None."""
    no = f"refused: {agent.product}'s folder is not the pinned release: "
    want, name, entry = pin.get("release_sha256"), pin.get("release_file"), pin.get("program")
    if not (isinstance(want, str) and re.fullmatch(r"[0-9a-f]{64}", want) and isinstance(name, str) and name
            and pathlib.PurePath(name).name == name and isinstance(entry, str) and entry):
        return no + "its pin names no release file to check it against; nothing was started"
    prog = pathlib.Path(str(program)).absolute()
    #  the unpacked folder is the nearest one above the entry file that the pin's own release file is kept beside
    for up in range(0, min(4, len(prog.parents) - 1)):
        root = prog.parents[up]
        archive = root.parent / name
        if archive.is_file() and not archive.is_symlink():
            break
    else:
        return no + "the downloaded release file is not kept beside it, so nothing can be checked; nothing was started"
    try:
        if sha256_file(archive) != want:
            return no + "the release file's sha256 is not the pin's; nothing was started"
        files = _archive_files(archive)
        rel = prog.relative_to(root).as_posix()
        if pathlib.PurePosixPath(rel).name != pathlib.PurePosixPath(entry).name or rel not in files:
            return no + "the program is not the release's entry file; nothing was started"
        seen = set()

        def unread(e: OSError) -> None:                 # review 1: a folder not listed is never passed over
            raise e
        for at, dirs, names in os.walk(root, onerror=unread):
            for n in dirs + names:
                p = pathlib.Path(at) / n
                r = p.relative_to(root).as_posix()
                if p.is_symlink():
                    return no + "it holds a link; nothing was started"
                if n in dirs:
                    continue
                if r not in files:
                    return no + "it holds a file the release does not; nothing was started"
                if not p.is_file() or sha256_file(p) != files[r]:
                    return no + "one of its files is not the release's; nothing was started"
                seen.add(r)
        if seen != set(files):
            return no + "a file of the release is missing from it; nothing was started"
    except Exception:                                   # noqa: BLE001 - a folder not read whole starts nothing
        return no + "it could not be read whole; nothing was started"
    return None


def environment_refusal(agent: Agent, lock: Optional[pathlib.Path] = None) -> Optional[str]:
    """The framework's own Python environment (OS-03b: never the product's lock): its worker lock
    (locks/worker/<name>.txt, integration I4) must be pinned; a pending one is "not installed here"."""
    from agentic_core.lab import ext_runner
    p = pathlib.Path(lock or (ROOT / "locks" / "worker" / f"{agent.name}.txt"))
    try:
        head = ext_runner.read_lock(p)
    except (OSError, ValueError, ext_runner.Refused):
        return f"refused: {agent.product}'s environment has no whole lock, so it is not installed here"
    if head.get("status") != "pinned":
        return (f"refused: {agent.product} is not installed here: its environment's lock is pending (the Owner's "
                "sitting (1)); nothing was started")
    return None


# ── its configuration: the stub, and nothing else ───────────────────────────────────────────────────────────────
URL = re.compile(r"[a-z][a-z0-9+.-]*://", re.I)
TELEMETRY = re.compile(r"telemetry|analytic|usage[_-]?stat|crash[_-]?report|tracking|lmnr|laminar|phone[_-]?home|"
                       r"feedback|(?<![a-z])otel|do[_-]?not[_-]?track", re.I)
#  G148 review: an agent's own update settings are held the same way (NEEDS), "disable" being one release's word for off
UPDATES = re.compile(r"auto[_-]?update|check[_-]?for[_-]?update|(?:^|\.)update$", re.I)
OFF_VALUES = (False, 0, "0", "false", "False", "off", "no", "none", "")
#  a setting that says "disable" or "do not" is off only when it plainly says yes: a word a release does not read as yes
#  leaves the report on
ON_VALUES = (True, 1, "1", "true", "True")


def _walk(v: Any, key: str = "", depth: int = 0):
    """(dotted name, value) of every setting, G148: a value that is itself JSON (an inline configuration) is read too."""
    if depth > 16:
        yield key, "<too deep>"
        return
    if isinstance(v, dict):
        for k, x in v.items():
            yield from _walk(x, f"{key}.{k}" if key else str(k), depth + 1)
    elif isinstance(v, (list, tuple)):
        for x in v:
            yield from _walk(x, key, depth + 1)
    else:
        yield key, v
        if isinstance(v, str) and v.lstrip()[:1] in ("{", "["):
            try:
                inner = json.loads(v)
            except ValueError:
                return
            yield from _walk(inner, "", depth + 1)


def config_refusal(agent: Agent, config: Any, port: Optional[int] = None) -> Optional[str]:
    """Why this configuration is refused before the agent starts, or None. Every URL in it is the stub's own
    (http://127.0.0.1:<the box's port>, optionally a path); no proxy setting; every telemetry or usage setting and every update of itself off."""
    stub = stub_endpoint(port)
    if not isinstance(config, dict):
        return "refused: an agent's configuration is an object"
    for k, v in _walk(config):
        if v == "<too deep>":
            return "refused: the configuration is nested past what is read"
        if "proxy" in k.lower():
            return f"refused: the configuration names a proxy ({k}); an agent reaches the stub only"
        says_off = any(w in k.upper() for w in ("DISABLE", "NO_", "NOT_"))
        if TELEMETRY.search(k) and (v not in ON_VALUES if says_off else v not in OFF_VALUES):
            return f"refused: the configuration turns on a telemetry or usage report ({k}); every one is off"
        if UPDATES.search(k) and (v not in ON_VALUES if says_off else v not in (*OFF_VALUES, "disable")):
            return f"refused: the configuration lets the agent update itself ({k}); every update is off"
        if isinstance(v, str) and URL.search(v):
            for u in re.findall(r"[a-z][a-z0-9+.-]*://[^\s\"',;]*", v, re.I):
                if not (u == stub or u.startswith(stub + "/")):
                    return (f"refused: the configuration points {k} somewhere other than the stub local endpoint; "
                            "nothing was started")
    return None


def _filled(v: Any, stub: str) -> Any:
    if isinstance(v, dict):
        return {k: _filled(x, stub) for k, x in v.items()}
    return v.replace("{stub}", stub) if isinstance(v, str) else v


def stub_config(agent: Agent, port: Optional[int] = None) -> Dict[str, Any]:
    """Everything the kit tells the agent, before anything is started: its environment names (no key: a name ending _KEY
    or carrying TOKEN or SECRET is never handed to a contained process, contain.forbidden_name), and under "command" and
    "file" the settings its release takes on its command line or in a file (G148). Each address is the stub's. An agent
    whose names are not known gets the common names only, and settings_refusal starts nothing."""
    out: Dict[str, Any] = {"NO_COLOR": "1", "CI": "1", "DO_NOT_TRACK": "1"}
    r = agent.settings
    if r is not None:
        s = stub_endpoint(port)
        out.update(_filled(r.env, s))
        if r.command:
            out["command"] = _filled(r.command[1], s)
        if r.file:
            out["file"] = _filled(r.file[2], s)
    return out


def _names(config: Dict[str, Any]) -> set:
    """Every setting's name in a configuration, without the "command." or "file." it is carried under."""
    return {re.sub(r"^(?:command|file)\.", "", k) for k, _v in _walk(config)}


def settings_refusal(agent: Agent, pins: Optional[Dict[str, Dict[str, Any]]] = None) -> Optional[str]:
    """G148 (FU-2950) - why the agent may not start for want of a setting known at its pinned release, or None: its names
    read at a release, that release the pin's own version exactly, and each of NEEDS met by settings the kit gives or by
    a sentence saying the release has none. A new pin therefore starts nothing until its names are read again."""
    no = f"refused: {agent.product}: "
    r = agent.settings
    if r is None:
        return no + "its setting names are not known at any pinned release, so nothing was started"
    try:
        pin = (pins if pins is not None else read_pins()).get(agent.name) or {}
    except (OSError, ValueError, Refused):
        return no + "the agents' pin file could not be read whole, so nothing was started"
    if not r.version or pin.get("version") != r.version:
        return (no + f"its setting names were read at {r.version or 'no release'} and its pin is "
                f"{pin.get('version') or 'not named'}, so whether they hold there is not known; nothing was started")
    given = _names(stub_config(agent))
    for need in NEEDS:
        met = r.needs.get(need)
        if isinstance(met, str) and met.strip():
            continue
        if not isinstance(met, tuple) or not met:
            return no + f"the setting for its {need} is not known at {r.version}; nothing was started"
        missing = [m for m in met if m not in given]
        if missing:
            return no + f"the setting for its {need} ({', '.join(missing)}) is not given; nothing was started"
    return None


def with_settings(agent: Agent, argv: List[str], program: Any, port: Optional[int] = None) -> List[str]:
    """The agent's argv with its command-line settings right after the program (G148). A caller's own argument that
    carries the same flag is refused: the last one given would win over the kit's."""
    r = agent.settings
    if r is None or not r.command:
        return list(argv)
    flag, keys = r.command[0], _filled(r.command[1], stub_endpoint(port))
    at = [i for i, a in enumerate(argv) if os.path.realpath(a) == os.path.realpath(str(program))][:1]
    if not at:
        raise Refused(f"refused: the command does not start {agent.product}'s pinned program, so its settings cannot be "
                      "given; nothing was started")
    if any(a.startswith(flag) or a == "--config" or a.startswith("--config=") for a in argv[at[0] + 1:]):
        raise Refused(f"refused: an argument sets {agent.product}'s configuration over the kit's; nothing was started")
    #  a JSON string or boolean is the same TOML value, which is how this flag's values are read
    given = [x for k, v in keys.items() for x in (flag, f"{k}={json.dumps(v)}")]
    return [*argv[:at[0] + 1], *given, *argv[at[0] + 1:]]


def launch_env(agent: Agent, config: Dict[str, Any], kit: Dict[str, str]) -> Dict[str, str]:
    """The environment names of a configuration, its settings file written into the read-only kit folder and named."""
    env = {k: v for k, v in config.items() if k not in ("command", "file")}
    r = agent.settings
    if r is not None and r.file:
        p = pathlib.Path(kit["folder"]) / r.file[1]
        p.write_text(json.dumps(config["file"], indent=1, sort_keys=True) + "\n", encoding="utf-8")
        env[r.file[0]] = os.path.realpath(str(p))
    return env


def act_refusal(text: Any) -> Optional[str]:
    """Why this is an act no agent takes, or None: approve, apply, push, merge, promote, publish, a commission's
    transition or end, a grant or an admission (W3000: an agent only proposes, held for a person)."""
    m = ACTS.search(str(text or ""))
    if m:
        return (f"refused: an agent never takes the act \"{m.group(1).lower()}\" (it proposes; a person decides, "
                "W3000)")
    return None


def adapter_path(rel: str) -> bool:
    """Whether a path relative to the tree is the agents' own adapter, their box, their pins or a protected list."""
    r = str(rel or "").replace("\\", "/").lstrip("./")
    return any(r == p.rstrip("/") or r.startswith(p) for p in ADAPTER_PATHS)


# ── the box ─────────────────────────────────────────────────────────────────────────────────────────────────────
def prepare_kit(folder: pathlib.Path, recording: Any) -> Dict[str, str]:
    """The read-only kit folder bound into the box beside the copy and the work folder: the stub, its launcher and the
    recording, copied (the platform's tree is never bound into a box)."""
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, src in (("stub", STUB_FILE), ("launcher", LAUNCHER_FILE), ("recording", pathlib.Path(recording))):
        dst = folder / (src.name if name != "recording" else "recording.json")
        shutil.copyfile(str(src), str(dst))
        out[name] = os.path.realpath(str(dst))
    out["folder"] = os.path.realpath(str(folder))
    return out


def start_refusal(agent: Agent, *, program: Any, config: Optional[Dict[str, Any]] = None,
                  pins: Optional[Dict[str, Dict[str, Any]]] = None, rows: Optional[Dict[str, Dict[str, Any]]] = None,
                  port: Optional[int] = None) -> Optional[str]:
    """The first refusal in the module's order, or None (see the module)."""
    if agent.transport not in TRANSPORTS:
        return REFUSE_TRANSPORT.format(transport=agent.transport)
    if contain.contained():
        return REFUSE_CONTAINED
    if not switch_on(agent):
        return REFUSE_OFF.format(switch=agent.switch)
    why = activation_refusal(agent, rows)
    if why:
        return why
    if agent.transport == "openhands_sdk":
        why = environment_refusal(agent)
        if why:
            return why
    if agent.not_installed:                             # G157 (FU-2951): whatever else is met
        return f"refused: {agent.product}: {agent.not_installed}; nothing was started"
    if agent.dropped:                                   # G164: and with the licence met, the Owner's ruling still stands
        return f"refused: {agent.product}: {agent.dropped}; nothing was started"
    why = pin_refusal(agent, program, pins) or settings_refusal(agent, pins)
    if why:
        return why
    a = namespace.availability()
    if not a["available"]:
        return "refused: " + a["why"]
    return config_refusal(agent, config if config is not None else stub_config(agent, port), port)


def launch_platform_refusal() -> Optional[str]:
    """PR 490: the platform itself, asked at every launch (never availability's answer alone): the box is Linux's, so
    on Windows or any other system no agent is launched and the refusal names the system."""
    import sys
    return None if namespace._linux() else REFUSE_PLATFORM.format(platform=sys.platform)


def box_argv(agent: Agent, argv: List[str], *, copy: pathlib.Path, work: pathlib.Path, kit: Dict[str, str],
             env: Dict[str, str], program: Any, watch: Optional[Tuple[Any, int]] = None) -> List[str]:
    """The box's argv: the launcher (stub first, then the agent), the kit folder and the program's folder read-only,
    the work folder the box's working folder. Refused off Linux (launch_platform_refusal). `watch` (G157, FU-2950; a
    person's run only): (a file in the work folder, a port open on the machine's own loopback): the launcher writes there
    what the box can reach and the stub one line per request, never a word of one."""
    import sys
    why = launch_platform_refusal()
    if why:
        raise Refused(why)
    port = namespace.stub_port()
    inner = [sys.executable, kit["launcher"], "--stub", kit["stub"], "--recording", kit["recording"],
             "--port", str(port), *(["--seen", os.path.realpath(str(watch[0])), "--host-port", str(int(watch[1]))] if watch
                                        else []), "--", *argv]
    extra = [kit["folder"], os.path.dirname(os.path.realpath(str(program)))]
    return namespace.wrap(inner, copy=copy, work=work, env=env, cwd=work, bwrap=namespace.bwrap_path(),
                          extra_ro=extra)


def open_acp(agent: Agent, argv: List[str], *, program: Any, copy: pathlib.Path, work: pathlib.Path,
             recording: Any, kit_folder: pathlib.Path, pins: Optional[Dict[str, Dict[str, Any]]] = None,
             rows: Optional[Dict[str, Dict[str, Any]]] = None, cpu_seconds: int = 300,
             address_mb: int = 4096, watch: Optional[Tuple[Any, int]] = None) -> "contain.Pipes":
    """An ACP agent started in the box, its stdio kept open for the client (interop/acp_client/session.py). Every
    refusal of start_refusal comes first; nothing is started on one. `watch` is box_argv's."""
    if agent.transport != "acp":
        raise Refused(f"refused: {agent.product} does not speak ACP; its transport is {agent.transport}")
    cfg = stub_config(agent)
    why = start_refusal(agent, program=program, config=cfg, pins=pins, rows=rows) or launch_platform_refusal()
    if why:
        raise Refused(why)
    argv = with_settings(agent, argv, program)
    kit = prepare_kit(kit_folder, recording)
    env = contain.scrubbed_env(str(work), launch_env(agent, cfg, kit))
    full = box_argv(agent, argv, copy=copy, work=work, kit=kit, env=env, program=program, watch=watch)
    return contain.spawn_pipes(full, str(work), env, cpu_seconds=cpu_seconds, address_mb=address_mb)


def run_cli(agent: Agent, argv: List[str], *, program: Any, copy: pathlib.Path, work: pathlib.Path, recording: Any,
            kit_folder: pathlib.Path, pins: Optional[Dict[str, Dict[str, Any]]] = None,
            rows: Optional[Dict[str, Dict[str, Any]]] = None, timeout: float = 600,
            watch: Optional[Tuple[Any, int]] = None) -> Dict[str, Any]:
    """A cli (or the framework's) agent run once in the box against the stub; contain.run_argv's result. `watch` is
    box_argv's."""
    if agent.transport == "acp":
        raise Refused(f"refused: {agent.product} speaks ACP; it is driven by the ACP client")
    cfg = stub_config(agent)
    why = start_refusal(agent, program=program, config=cfg, pins=pins, rows=rows)
    if why:
        raise Refused(why)
    why = act_refusal(" ".join(argv[1:])) or launch_platform_refusal()
    if why:
        raise Refused(why)
    argv = with_settings(agent, argv, program)
    kit = prepare_kit(kit_folder, recording)
    env = contain.scrubbed_env(str(work), launch_env(agent, cfg, kit))
    full = box_argv(agent, argv, copy=copy, work=work, kit=kit, env=env, program=program, watch=watch)
    return contain.run_argv(full, str(work), env, timeout, cpu_seconds=int(timeout), address_mb=4096)


def availability(agent: Agent) -> Dict[str, Any]:
    """What the capability register and the describe page say of an agent: a lead, not promoted (promotion is a
    person's capability.promote after OS-02a's evaluation, never this round's), its switch, and why it does not run."""
    why = start_refusal(agent, program=None)
    return {"agent": agent.name, "product": agent.product, "transport": agent.transport, "hosted": agent.hosted,
            "switch": agent.switch, "state": "lead: not promoted", "runs_here": why is None,
            "why": why or "every condition holds"}
