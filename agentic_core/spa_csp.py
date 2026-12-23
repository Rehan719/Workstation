"""G62 (FU-2189, P4.1) - THE SPA'S CONTENT-SECURITY-POLICY, SENT WITH THE SERVED SHELL.

The built pages are served by the backend (app_mvp._mount_pages); until now no policy was sent, so any inline script
in the shell ran as the pre-paint script does. The shell is now answered with this policy:

  * scripts: the app's own (same origin) and the pre-paint script of index.html by its SHA-256 (W2401 wrote it static,
    so its hash is fixed; .gitattributes keeps index.html's line endings LF on every checkout, so the hash holds on
    Windows too). Any other inline script is refused by the browser; the guard (test_g62_design3.py) reads the header
    from the served shell and fails on an inline script of the built shell the policy does not name;
  * no eval, no plugin objects, no base other than the app's own, forms to the app only, and the app framed by
    itself only;
  * styles: the app's own and inline styles (the pages and their libraries set style attributes and a few style
    elements; a style runs no code);
  * reads: the API and the streams socket on the same origin ('self'); images and media from the app, data: and blob:
    (an uploaded image, a recorded clip, a model's embedded textures, the synthesis preview's tab);
  * the recitation player's audio: the address the Quran Foundation's API returns (docs/PRIVACY_FACTS.json,
    recitation_audio). G62b (FU-2990): media is admitted from the publisher's audio hosts only, pinned once as
    religious_domain/quran_foundation.AUDIO_HOSTS and read here (G62 had admitted any https: host); nothing wider.

The synthesis studio's website preview is a srcdoc frame: it inherits this policy and also carries its own, which
runs no script (lib/inertPage.ts). Nothing here connects outward; it is a response header.
"""
from __future__ import annotations

import ast as _ast
import pathlib as _pathlib


def _pinned_audio_hosts() -> tuple:
    """G62b (FU-2990) - AUDIO_HOSTS, read from religious_domain/quran_foundation.py as a literal, never imported: W1724
    holds that only the religious domain's routes import the publisher's reading module (its terms keep the content to
    the routes that answer with it), and a response header needs only the host names."""
    src = (_pathlib.Path(__file__).resolve().parent / "religious_domain" / "quran_foundation.py").read_text(encoding="utf-8")
    for node in _ast.parse(src).body:
        if isinstance(node, _ast.Assign) and any(getattr(t, "id", None) == "AUDIO_HOSTS" for t in node.targets):
            return tuple(_ast.literal_eval(node.value))
    raise RuntimeError("the publisher's audio hosts are not pinned (AUDIO_HOSTS) in religious_domain/quran_foundation.py")


AUDIO_HOSTS = _pinned_audio_hosts()

HEADER = "Content-Security-Policy"
#  W2401's pre-paint script in apps/workstation-superapp/index.html, its text between <script> and </script> exactly
PRE_PAINT_SHA256 = "6JpOL7aLofXgjebu0XL8pli5kcGDrI0cKdEhMPJPbu0="
SCRIPT_HASHES = (PRE_PAINT_SHA256,)

DIRECTIVES = (
    ("default-src", "'self'"),
    ("script-src", "'self' " + " ".join(f"'sha256-{h}'" for h in SCRIPT_HASHES)),
    ("style-src", "'self' 'unsafe-inline'"),
    ("img-src", "'self' data: blob:"),
    ("media-src", "'self' data: blob: " + " ".join(f"https://{h}" for h in AUDIO_HOSTS)),   # G62b (FU-2990)
    ("font-src", "'self' data:"),
    ("connect-src", "'self'"),
    ("worker-src", "'self'"),
    ("manifest-src", "'self'"),
    ("frame-src", "'self' blob:"),
    ("object-src", "'none'"),
    ("base-uri", "'self'"),
    ("form-action", "'self'"),
    ("frame-ancestors", "'self'"),
)
POLICY = "; ".join(f"{k} {v}" for k, v in DIRECTIVES)


def with_policy(response):
    """The response with the policy set (the shell's answer, as a file or as a listed name's page)."""
    response.headers[HEADER] = POLICY
    return response
