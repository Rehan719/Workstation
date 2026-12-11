"""G04 (W3001, OS-01a; P15.2 and P15.4) - A MODEL IS NAMED IN A TRACKED FILE ONLY BY ITS SLOT, ITS KEYED TAG AND A DIGEST.

One helper, shared by every writer of a tracked record that refers to a model (the capability register's lead rows,
the Owner's search, and V02's calibration fingerprint, which imports it here in one line when it lands):

  model_tag(model_id, key)    HMAC-SHA256(K_local, the model's repository id), hex. Refused without a key of 32 bytes:
                              an unsalted hash of a public id names the id to anyone who hashes the same list.
  tag_key(data_dir, make)     K_local: 32 random bytes in TAG_KEY under the data directory (DATA_DIR, else the
                              repository's data/, which git ignores), made on first use, mode 600, never printed.
                              Refused in a place git would track.
  write_sidecar(lead_id, ...) the plain repository id, revision and runtime tag go only to
                              data/capability_sidecar/<lead_id>.json (untracked), never to a tracked file.
  model_ids_in(obj)           every string in an object (its keys included) with a model id's shape.

MODEL_ID is the census's shapes (integration_tests/test_mvp_spine.py _W2002_MODEL_ID, which the guard holds equal to
this one): the two providers' ids, and the open-weight families, each needing a digit, a hyphen or a fixed suffix
after the family word, so that a runtime (the C++ runtime's own name, the local runtime's), a Greek letter and a
stone do not match.

K_LOCAL LOST: every tag recorded stops matching the tags new runs get, so the leads are searched again and every
calibration fingerprint is re-run. Nothing else breaks: the key protects no data and opens nothing."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import pathlib
import re
import subprocess
from typing import Any, Dict, List, Optional

REPO = pathlib.Path(__file__).resolve().parents[1]
TAG_KEY = "audit_model_tag.key"          # the same file name V02 (W2801) uses: one key per machine
SIDECAR_DIR = "capability_sidecar"
KEY_BYTES = 32

#  THE SHAPES. The first ten are W2002's (P7.2) as they stand; the open-weight shapes are W3002's (P15.4, P12.7(1)'s
#  planned guard), case-insensitive, each needing a digit, a hyphen-and-digit or a fixed suffix after the family word;
#  a family word no runtime, letter or stone shares matches alone. A bracketed letter ([a]) keeps this source from
#  naming the family it finds.
_PROVIDER_SHAPES = (
    r"\bclaude-(?:opus|sonnet|haiku|instant|v?\d)[a-z0-9.\-]*",
    r"\bgpt-(?:\d|4o)[a-z0-9.\-]*",
    r"\bchatgpt-[a-z0-9][a-z0-9.\-]*",
    r"\bo[1-9]-(?:mini|preview|pro)[a-z0-9.\-]*",
    r"\btext-(?:davinci|curie|babbage|ada|embedding)-[a-z0-9][a-z0-9\-]*",
    r"\b(?:davinci|curie|babbage)-0\d\d\b",
    r"\b(?:whisper|tts)-\d[a-z0-9.\-]*",
    r"\bdall-e-\d\b",
    r"\bgpt-image-[a-z0-9][a-z0-9.\-]*",
    r"\b(?:omni|text)-moderation-[a-z0-9][a-z0-9.\-]*",
)
OPEN_WEIGHT_SHAPES = (
    r"(?i:\bqwen-?\d[a-z0-9.\-:]*)",
    r"(?i:\bqwen-(?:vl|coder|max|plus|turbo)\b[a-z0-9.\-:]*)",
    r"(?i:\bgemma-?\d[a-z0-9.\-:]*)",
    r"(?i:\bphi-?\d[a-z0-9.\-:]*)",
    r"(?i:\bllama-?\d[a-z0-9.\-:]*)",
    r"(?i:\bmistral-(?:\d|small|large|nemo|medium|tiny)[a-z0-9.\-:]*)",
    r"(?i:\bmixtra[l]-?\d?[a-z0-9.\-:]*)",
    r"(?i:\bdeepseek-(?:r\d|v\d|coder|llm|math)[a-z0-9.\-:]*)",
    r"(?i:\bgpt-os[s]\b[a-z0-9.\-:]*)",
    r"(?i:\bsmoll[m]\d?\b[a-z0-9.\-:]*)",
    r"(?i:\bgranite-?\d[a-z0-9.\-:]*)",
    r"(?i:\bolmo-?\d[a-z0-9.\-:]*)",
    r"(?i:\bglm-?\d[a-z0-9.\-:]*)",
    r"(?i:\bbitne[t]\b[a-z0-9.\-:]*)",
    r"(?i:\brwk[v]\b[a-z0-9.\-:]*)",
    r"(?i:\bcodellam[a]\b[a-z0-9.\-:]*)",
    r"(?i:\bstarcode[r]\d?\b[a-z0-9.\-:]*)",
    r"(?i:\bllav[a]\b[a-z0-9.\-:]*)",
    r"(?i:\bmoondrea[m]\d?\b[a-z0-9.\-:]*)",
)
MODEL_ID = re.compile("|".join(_PROVIDER_SHAPES + OPEN_WEIGHT_SHAPES))
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


class Refused(ValueError):
    """A key, tag or sidecar that is not made, and why."""


def _data_dir() -> pathlib.Path:
    named = os.environ.get("DATA_DIR")
    return pathlib.Path(named).resolve() if named else (REPO / "data").resolve()


def untracked_place(path: pathlib.Path) -> None:
    """Refuses a place for the key or a sidecar that git would track: inside the repository it must be ignored."""
    path = pathlib.Path(path).resolve()
    if path == REPO or REPO not in path.parents:
        return
    try:
        r = subprocess.run(["git", "check-ignore", "-q", str(path)], cwd=str(REPO), capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:      # no git here: whether git would track it is not known
        raise Refused("the model tag's key and the model id sidecar are kept only in an untracked place, and git "
                      f"could not be asked about {path.name} ({exc.__class__.__name__}), so none is made") from None
    if r.returncode != 0:
        raise Refused("the model tag's key and the model id sidecar are kept only in an untracked place, and "
                      f"{path.relative_to(REPO).as_posix()} is not ignored by git")


def tag_key(data_dir: Optional[pathlib.Path] = None, make: bool = True) -> bytes:
    """K_local: 32 random bytes in TAG_KEY under the data directory (mode 600), made on first use. Never printed."""
    p = pathlib.Path(data_dir or _data_dir()) / TAG_KEY
    untracked_place(p)
    if not p.is_file():
        if not make:
            raise Refused("there is no model tag key (K_local) in the data directory")
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(str(p), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="ascii") as fh:
                fh.write(os.urandom(KEY_BYTES).hex())
        except FileExistsError:
            pass
    try:
        key = bytes.fromhex(p.read_text(encoding="ascii").strip())
    except ValueError:
        raise Refused("the model tag key (K_local) is not hex") from None
    if len(key) < KEY_BYTES:
        raise Refused("the model tag key (K_local) is shorter than 32 bytes")
    return key


def model_tag(model_id: str, key: bytes) -> str:
    """HMAC-SHA256(K_local, model id), hex. Refused without a key: an unsalted hash of an id names the id."""
    if not key or len(key) < KEY_BYTES:
        raise Refused("a model tag needs K_local: an unsalted hash of a model id is refused")
    if not str(model_id or "").strip():
        raise Refused("a model tag is of a model id, and none was given")
    return hmac.new(key, str(model_id).encode("utf-8"), hashlib.sha256).hexdigest()


def is_unsalted(tag: str, model_id: str) -> bool:
    """Whether a tag is the id itself or its unsalted sha256 (both name the id)."""
    t = str(tag or "").lower()
    return t == str(model_id).lower() or t == hashlib.sha256(str(model_id).encode("utf-8")).hexdigest()


def model_ids_in(obj: Any) -> List[str]:
    """Every model-id-shaped string in an object, its keys included."""
    return MODEL_ID.findall(json.dumps(obj, ensure_ascii=False))


def sidecar_path(lead_id: str, data_dir: Optional[pathlib.Path] = None) -> pathlib.Path:
    if not re.fullmatch(r"[a-z0-9_\-]{1,80}", str(lead_id or "")):
        raise Refused("a sidecar is named by a lead id of lower-case letters, digits, '-' and '_'")
    return pathlib.Path(data_dir or _data_dir()) / SIDECAR_DIR / f"{lead_id}.json"


def write_sidecar(lead_id: str, facts: Dict[str, Any], data_dir: Optional[pathlib.Path] = None) -> pathlib.Path:
    """The plain repository id, tag and runtime tag of a model lead, in the untracked sidecar only."""
    p = sidecar_path(lead_id, data_dir)
    untracked_place(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_bytes((json.dumps(facts, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    os.replace(tmp, p)
    return p


def well_formed_tag(tag: Any) -> bool:
    return isinstance(tag, str) and bool(_HEX64.match(tag))
