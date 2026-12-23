"""G62 (FU-2186, P2.41) - A WEBSITE A MODEL WROTE IS KEPT INERT: NO SCRIPT, NO GENERATED STYLE CONTENT.

The synthesis studio's website output is a page a model writes whole. W738's Arabic rule (with W1972's escape reading)
reads the page's text: literal Arabic, JSON \\uXXXX escapes and HTML numeric references. It cannot read a letter a
script builds from its number (String.fromCharCode(1575)), a script's own escape ('\\u0627' inside a <script>, which
the rule reads as text but the page could equally build by arithmetic), or a style sheet's generated content
(::before { content: "\\0627" }), and the studio's preview drew each of them as Arabic. So the page is kept without
the routes that build text by code, before it is stored and again where it is drawn (lib/inertPage.ts):

  * every <script> element, and every element that can run or embed another document (iframe, object, embed,
    frame, frameset, applet, base, meta http-equiv refresh), is taken out with its content;
  * every on* event attribute and every javascript:, vbscript: or data:text/html address is taken out;
  * in every style sheet and style attribute, the declarations that draw text the page does not hold as text
    (content, quotes, and a string or counter list marker) and every @counter-style rule are taken out, and a
    style sheet's escape that stands for an Arabic-script character is withheld.

The page's text is untouched (W738's rule has already read it). Nothing is added. The function is a pure string
transform so the stored copy, the download and the preview are the same inert page.
"""
from __future__ import annotations

import re

from agentic_core.religious_domain.composed_text import ARABIC_SCRIPT_RE, WITHHELD_MARK

#  elements that run code or load another document: taken out with everything inside them
_RUNNING = ("script", "iframe", "object", "embed", "frame", "frameset", "applet", "noscript", "template")
_PAIRED = re.compile(r"<\s*(" + "|".join(_RUNNING) + r")\b[^>]*>.*?<\s*/\s*\1\s*>", re.I | re.S)
_SINGLE = re.compile(r"<\s*/?\s*(?:" + "|".join(_RUNNING) + r"|base)\b[^>]*>", re.I)
_REFRESH = re.compile(r"<\s*meta\b[^>]*http-equiv\s*=\s*['\"]?\s*refresh[^>]*>", re.I)
#  an event attribute, quoted or not, after white space or a slash (<svg/onload=...> is an attribute too)
_ON_ATTR = re.compile(r"""[\s/]+on[a-z]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)""", re.I)
#  an address that runs code or is a document of its own
_BAD_URL = re.compile(r"""(\s(?:href|src|action|formaction|xlink:href|data|poster|background)\s*=\s*)("|')?\s*"""
                      r"""(?:javascript|vbscript|data\s*:\s*text/html)\s*:?[^"'\s>]*("|')?""", re.I)
#  style: generated text
_COUNTER_STYLE = re.compile(r"@counter-style\b[^{]*\{[^}]*\}", re.I)
_GEN_DECL = re.compile(r"""(?:^|(?<=[;{\s"']))(?:content|quotes)\s*:[^;}"']*(?:(?:"[^"]*"|'[^']*')[^;}"']*)*;?""",
                       re.I)
_MARKER_DECL = re.compile(r"""(?:^|(?<=[;{\s"']))list-style(?:-type)?\s*:[^;}]*(?:"|'|symbols\s*\()[^;}]*;?""", re.I)
_STYLE_EL = re.compile(r"(<\s*style\b[^>]*>)(.*?)(<\s*/\s*style\s*>)", re.I | re.S)
_STYLE_ATTR = re.compile(r"""(\sstyle\s*=\s*)("([^"]*)"|'([^']*)')""", re.I)
#  a CSS escape: a backslash, one to six hex digits, an optional white space
_CSS_ESCAPE = re.compile(r"\\([0-9a-fA-F]{1,6})\s?")


def _css(text: str) -> str:
    t = _COUNTER_STYLE.sub("", text)
    t = _GEN_DECL.sub("", t)
    t = _MARKER_DECL.sub("", t)

    def esc(m: "re.Match") -> str:
        cp = int(m.group(1), 16)
        if cp <= 0x10FFFF and ARABIC_SCRIPT_RE.match(chr(cp)):
            return WITHHELD_MARK
        return m.group(0)
    return _CSS_ESCAPE.sub(esc, t)


def inert(html: str) -> str:
    """The page without its scripts, its embedded documents, its event attributes, its code addresses and its
    generated style content (module docstring). Idempotent."""
    s = str(html or "")
    for _ in range(4):      # a nest (<scr<script></script>ipt>) is peeled one layer each pass
        #  review 1 - a removed element leaves a space, never nothing: "&#x6<script></script>27;" joined to "&#x627;",
        #  an Arabic reference W738's rule (which read the page before this) never saw
        t = _PAIRED.sub(" ", s)
        t = _SINGLE.sub(" ", t)
        t = _REFRESH.sub(" ", t)
        t = _ON_ATTR.sub("", t)
        t = _BAD_URL.sub(lambda m: m.group(1) + '"#"', t)
        if t == s:
            break
        s = t
    s = _STYLE_EL.sub(lambda m: m.group(1) + _css(m.group(2)) + m.group(3), s)

    def attr(m: "re.Match") -> str:
        body = m.group(3) if m.group(3) is not None else m.group(4)
        q = '"' if m.group(3) is not None else "'"
        return f"{m.group(1)}{q}{_css(body)}{q}"
    return _STYLE_ATTR.sub(attr, s)
