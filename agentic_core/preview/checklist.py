"""G57 (FU-2482; Q01: W1960, P6.14 clause 4; P6.21) - THE PREVIEW'S INDEX: the checklist page.

While the Owner's local preview runs (agentic_core/preview), preview/web.py serves:
  * INDEX_PAGE (/preview): every hold of holds.preview_view() - shown in preview or not, why not, what the public waits
    for - each with a link to see it in preview, the view to look as and what to try (docs/PREVIEW_CHECKLIST.json);
    and a link to the review checklist page of each P6.16-P6.20 feature;
  * FEATURE_PAGE (/preview/feature/<item>): that feature's steps: the view, the page, what to try, with which made-up
    data, and what to expect;
  * SEE (/preview/see/<hold>): for a hold shown in preview whose row names a page, the view is set (the same cookie the
    banner's switcher sets, by this answer) and the browser is sent to the page (303); otherwise a short page says why
    it is not shown, or that no page draws it, and what to try instead;
  * JSON (/api/v1/preview/checklist): the same rows and features, for the demo autopilot's preview walk.

READ ONLY. It reads the holds register through holds.preview_view() (never released() or a write), and the checklist
file whole; it writes nothing, counts nothing, and is served only by the preview's own door (web.py), so outside
preview none of these addresses is answered by it. Every person it names is one of the preview's made-up people.
"""
from __future__ import annotations

import html
import json
import pathlib
import re
from typing import Any, Dict, Optional

from agentic_core import preview as _pv

ROOT = pathlib.Path(__file__).resolve().parents[2]
SOURCE = ROOT / "docs" / "PREVIEW_CHECKLIST.json"
INDEX_PAGE = "/preview"
FEATURE_PAGE = "/preview/feature/"
SEE = "/preview/see/"
JSON = "/api/v1/preview/checklist"
FEATURES = ("P6.16", "P6.17", "P6.18", "P6.19", "P6.20")
HOLD_ID = re.compile(r"^H\d{2,3}$")
TITLE = "The preview's checklist"
NOT_READ = "The checklist could not be read whole, so no hold is listed. Nothing was changed."


def source() -> Dict[str, Any]:
    """docs/PREVIEW_CHECKLIST.json read whole (raises when it cannot be)."""
    raw = json.loads(SOURCE.read_text(encoding="utf-8"))
    if not isinstance(raw.get("holds"), dict) or not isinstance(raw.get("features"), dict):
        raise ValueError("the checklist file is not whole")
    return raw


def rows() -> Dict[str, Any]:
    """Every hold of holds.preview_view() with its checklist entry; the features; and what was not read."""
    from agentic_core import holds
    idx = holds.preview_view()
    src = source()
    out = []
    for r in idx.get("rows") or []:
        c = src["holds"].get(r["id"]) or {}
        page = c.get("page") if r.get("shown_in_preview") else None
        out.append({"id": r["id"], "what": r.get("what"), "shown_in_preview": bool(r.get("shown_in_preview")),
                    "why_not": r.get("why_not") or "", "public_waits_for": r.get("public_waits_for"),
                    "released": bool(r.get("released")), "page": page, "view": c.get("view") or _pv.DEFAULT_VIEW,
                    "try": c.get("try") or "no checklist entry yet: the round that built it adds one",
                    "link": SEE + r["id"], "has_entry": bool(c)})
    feats = [{"id": k, "title": src["features"][k]["title"], "holds": src["features"][k]["holds"],
              "steps": src["features"][k]["steps"], "link": FEATURE_PAGE + k}
             for k in FEATURES if k in src["features"]]
    return {"rows": out, "features": feats, "release_refused": idx.get("release_refused"),
            "said": ("The preview's index: every hold of the register, shown here or not, with a link to see it and "
                     "what the public waits for. Nothing is released; the people are made up.")}


_STYLE = """
:root{--bg:#f8fafc;--fg:#0f172a;--muted:#475569;--card:#ffffff;--line:#cbd5e1;--link:#1d4ed8;--band:#fef3c7;
--bandfg:#78350f;--ok:#166534;--no:#9a3412}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#0f172a;--fg:#f1f5f9;--muted:#cbd5e1;
--card:#1e293b;--line:#475569;--link:#93c5fd;--band:#422006;--bandfg:#fde68a;--ok:#86efac;--no:#fdba74}}
body{background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif;margin:0;padding:0 16px 32px}
main{max-width:1100px;margin:0 auto}
.band{background:var(--band);color:var(--bandfg);padding:8px 12px;margin:0 -16px 16px;font-weight:600}
a{color:var(--link)}
table{border-collapse:collapse;width:100%;background:var(--card)}
th,td{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
th{font-weight:700}
.muted{color:var(--muted)}
.ok{color:var(--ok);font-weight:600}.no{color:var(--no);font-weight:600}
.wrap{overflow-x:auto}
"""


def _page(title: str, body: str) -> bytes:
    doc = ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
           "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
           f"<title>{html.escape(title)}</title><style>{_STYLE}</style></head><body><main>"
           f"<p class=\"band\" data-testid=\"preview-checklist-band\">{html.escape(_pv.BAND)}</p>{body}</main>"
           "</body></html>")
    return doc.encode("utf-8")


def _e(v: Any) -> str:
    return html.escape("" if v is None else str(v))


def index_page() -> bytes:
    try:
        r = rows()
    except Exception:                               # noqa: BLE001 - said, never a partial list
        return _page(TITLE, f"<h1>{TITLE}</h1><p>{NOT_READ}</p>")
    shown = sum(1 for x in r["rows"] if x["shown_in_preview"])
    feats = "".join(f"<li><a href=\"{_e(f['link'])}\">{_e(f['id'])}: {_e(f['title'])}</a></li>" for f in r["features"])
    body = [f"<h1>{TITLE}</h1>",
            f"<p>{_e(r['said'])}</p>",
            f"<p class=\"muted\" data-testid=\"preview-checklist-count\">{len(r['rows'])} holds in the register; "
            f"{shown} shown in this preview. The made-up people: {_e(_pv.VIEW_SAID['owner'])}; "
            f"{_e(_pv.VIEW_SAID['adult'])}; {_e(_pv.VIEW_SAID['child'])}.</p>",
            "<h2>Review checklists, one per feature</h2>", f"<ul data-testid=\"preview-checklist-features\">{feats}</ul>",
            "<h2>Every hold</h2><div class=\"wrap\"><table data-testid=\"preview-checklist-holds\"><thead><tr>"
            "<th>Hold</th><th>What it holds</th><th>In preview</th><th>Look as</th><th>What to try</th>"
            "<th>The public waits for</th></tr></thead><tbody>"]
    for x in r["rows"]:
        state = ("<span class=\"ok\">shown</span>" if x["shown_in_preview"]
                 else f"<span class=\"no\">not shown</span>: {_e(x['why_not'])}")
        body.append(f"<tr id=\"{_e(x['id'])}\"><td><a href=\"{_e(x['link'])}\">{_e(x['id'])}</a></td>"
                    f"<td>{_e(x['what'])}</td><td>{state}</td><td>{_e(_pv.VIEW_SAID.get(x['view'], x['view']))}</td>"
                    f"<td>{_e(x['try'])}</td><td>{_e(x['public_waits_for'])}</td></tr>")
    body.append("</tbody></table></div>")
    return _page(TITLE, "".join(body))


def feature_page(item: str) -> Optional[bytes]:
    """The review checklist page of one P6.16-P6.20 feature; None for any other item."""
    if item not in FEATURES:
        return None
    try:
        r = rows()
    except Exception:                               # noqa: BLE001
        return _page(TITLE, f"<h1>{TITLE}</h1><p>{NOT_READ}</p>")
    f = next((x for x in r["features"] if x["id"] == item), None)
    if f is None:
        return None
    by = {x["id"]: x for x in r["rows"]}
    holds = "".join(f"<li><a href=\"{_e(SEE + h)}\">{_e(h)}</a>: {_e((by.get(h) or {}).get('what'))} "
                    f"({'shown' if (by.get(h) or {}).get('shown_in_preview') else 'not shown'})</li>"
                    for h in f["holds"])
    steps = []
    for i, s in enumerate(f["steps"], 1):
        where = (f"<a href=\"{_e(s['page'])}\">{_e(s['page'])}</a>" if s.get("page") else "no page")
        steps.append(f"<tr><td>{i}</td><td>{_e(_pv.VIEW_SAID.get(s['view'], s['view']))}</td><td>{where}</td>"
                     f"<td>{_e(s['try'])}</td><td>{_e(s['data'])}</td><td>{_e(s['expect'])}</td></tr>")
    body = (f"<p><a href=\"{INDEX_PAGE}\">The preview's checklist</a></p><h1>{_e(item)}: {_e(f['title'])}</h1>"
            f"<p>For the Owner and reviewers: what to try, as whom, with which made-up data, and what to expect. "
            f"Nothing here approves or releases anything.</p><h2>Its holds</h2><ul>{holds}</ul>"
            "<h2>Steps</h2><div class=\"wrap\"><table data-testid=\"preview-feature-steps\"><thead><tr><th>#</th>"
            "<th>Look as</th><th>Page</th><th>What to try</th><th>Made-up data</th><th>What to expect</th></tr></thead>"
            f"<tbody>{''.join(steps)}</tbody></table></div>")
    return _page(f"{item}: {f['title']}", body)


def _same_site(page: Any) -> bool:
    """FU-2968 (G57 review) - SEE redirects only to a path on this site: one '/', then no second '/' or '\\', no
    scheme, no control or space character; anything else is shown as a page, never followed."""
    return (isinstance(page, str) and page.startswith("/") and not page.startswith(("//", "/\\"))
            and "\\" not in page and ":" not in page.split("?", 1)[0]
            and not any(ord(c) < 33 or ord(c) == 127 for c in page))


def see(hold_id: str) -> Dict[str, Any]:
    """Where SEE sends the browser: {'go': page, 'view': view} for a shown hold with a page, else {'page': bytes}."""
    if not HOLD_ID.match(hold_id or ""):
        return {"page": None}
    try:
        r = rows()
    except Exception:                               # noqa: BLE001
        return {"page": _page(TITLE, f"<h1>{TITLE}</h1><p>{NOT_READ}</p>")}
    x = next((y for y in r["rows"] if y["id"] == hold_id), None)
    if x is None:
        return {"page": None}
    if x["shown_in_preview"] and _same_site(x["page"]) and x["view"] in _pv.VIEWS:
        return {"go": x["page"], "view": x["view"]}
    why = (x["why_not"] if not x["shown_in_preview"] else "no page draws it yet")
    body = (f"<p><a href=\"{INDEX_PAGE}#{_e(hold_id)}\">The preview's checklist</a></p>"
            f"<h1>{_e(hold_id)}: {_e(x['what'])}</h1><p data-testid=\"preview-see-why\">Not opened as a page: "
            f"{_e(why)}.</p><p>What to try: {_e(x['try'])}</p><p>The public waits for: {_e(x['public_waits_for'])}</p>")
    return {"page": _page(f"{hold_id}: not opened as a page", body)}
