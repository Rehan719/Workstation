"""G174 (FU-3016) - NORTHERN IRELAND'S URGENT STEPS, TAKEN OUT OF THE OWNER'S READING BY A SCRIPT, NEVER TYPED.

    python scripts/nidirect_steps.py write      # docs/OWNER_SITTING_I_2026-12-26.md part b -> the copy Care shows
    python scripts/nidirect_steps.py check      # exit 1 when the copy differs from the reading by one character

The reading (docs/OWNER_SITTING_I_2026-12-26.md, part b) holds the four nidirect pages' steps between its "copied text"
marks. This reads each part's address, title, modified date and copied text, and the one attribution line, and writes
them to agentic_core/legal/nidirect_steps.json with each text's own digest. Nothing is reworded, joined, left out or
reordered, and nothing is fetched. agentic_core/legal/urgent.py shows a text only while its digest is right.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
READING = ROOT / "docs" / "OWNER_SITTING_I_2026-12-26.md"
COPY = ROOT / "agentic_core" / "legal" / "nidirect_steps.json"
BEGIN, END = "<!-- copied text begins -->\n\n", "\n\n<!-- copied text ends -->"
#  the reading's part -> the situation it is for, as this platform names it
PARTS = {"b1": "seriously_ill_or_injured", "b2": "mental_health_crisis", "b3": "child at risk", "b4": "adult at risk"}
ABOUT = ("nidirect's urgent steps for four situations, copied word for word (FU-3016). Written by "
         "scripts/nidirect_steps.py from docs/OWNER_SITTING_I_2026-12-26.md part b; never typed or edited here. For "
         "Northern Ireland only.")


def _one(pattern: str, text: str, what: str) -> str:
    got = re.findall(pattern, text, re.M | re.S)
    if len(got) != 1:
        raise SystemExit(f"the reading holds {len(got)} of {what}, not one: nothing was written")
    return got[0]


def extract(doc: str) -> dict:
    part_b = _one(r"^## b\. .*?(?=^## c\. )", doc, "part b")
    licence = " ".join(_one(r"^- \*\*Licence line:\*\* (.*?)(?=^- )", part_b, "the licence line").split())
    out = {}
    for part, situation in PARTS.items():
        body = _one(rf"^### {part}\. .*?(?=^### b\d\. |\Z)", part_b, part)
        if body.count(BEGIN) != 1 or body.count(END) != 1:
            raise SystemExit(f"{part} does not hold one copied text: nothing was written")
        text = body.split(BEGIN, 1)[1].split(END, 1)[0]
        out[situation] = {
            "page": _one(r"^- Address: <(\S+)>$", body, part + "'s address"),
            "title": _one(r"^- Title: ([^\n]+)$", body, part + "'s title"),
            "modified": _one(r"^- Modified: (\d+ \w+ \d{4}) ", body, part + "'s modified date"),
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "text": text}
    return {"about": ABOUT, "nation": "Northern Ireland", "source_row": "nidirect-urgent-care-pages",
            "licence": licence, "situations": out}


def rendered() -> bytes:
    doc = extract(READING.read_bytes().decode("utf-8").replace("\r\n", "\n"))
    return (json.dumps(doc, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv == ["write"]:
        COPY.write_bytes(rendered())
        print(f"written: {len(PARTS)} texts")
        return 0
    if argv == ["check"]:
        same = COPY.is_file() and COPY.read_bytes().replace(b"\r\n", b"\n") == rendered()
        print(f"{len(PARTS)} texts: " + ("the same as the reading" if same else "NOT THE SAME AS THE READING"))
        return 0 if same else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
