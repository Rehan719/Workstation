"""W1263 - THE PUBLIC NAMES' SEARCH SET-UP: on every page, a canonical address on the host it was served from and
hreflang alternates naming the same page on each name; on each name, a sitemap and a robots.txt of its own.

The release machine serves the same platform on every name of its domain (W1250), each over HTTPS, and none is
redirected to another. The Owner's rule (their report of 2026-11-27): the .co.uk is the site for the UK, the .com the
site for everywhere else, and
  - every page carries <link rel="canonical"> naming that page on the host it was served from: no page names another
    host as its canonical;
  - every page carries hreflang alternates naming the same page on each name: a name ending in .uk is
    hreflang="en-GB"; any other name is hreflang="en", and also x-default;
  - each name has a sitemap of its own, /sitemap.xml, listing its public pages, each with its alternates;
  - each name has a robots.txt that points at its own sitemap.

THE NAMES are a setting, SITE_HOSTS, read at each request (parsed once per value): host names separated by commas or
spaces, as deploy/gcp/startup.sh hands the machine's domain to the platform behind the front. No name is written in
the tree. Unset or empty, as everywhere but behind the release machine's front, nothing here is written and every page
is served exactly as before. One entry that is not a host name (an address, a port, a bare word, a character a host
name cannot hold) leaves the whole list unread, and the log says so once, naming it: a list read in part would give
one name its tags and leave its pair pointing at a page that says nothing back.

THE REQUEST'S HOST IS NEVER WRITTEN BACK. Exactly one Host header is read as a host name (request_guard.host_of: its
port and a trailing dot dropped, lower-cased) and looked up in the list, and what is written is the listed name. A
request with no Host, with two, or with one that is not listed gets no canonical, no alternate and no verification tag:
the page is the built file, byte for byte, and /sitemap.xml and /robots.txt are what they were before (the page
fallback's answer).

THE ALTERNATES need two names, each of its own hreflang: a .uk name and one other. Two names that would claim the same
hreflang (two names not ending in .uk, or two that do) would each say they are that language's page, so no alternate
is written on any page or in any sitemap, and the log says so once; each name keeps its canonical, its sitemap and its
robots.txt. One name alone has no alternate.

THE PUBLIC PAGES are listed once, in PUBLIC_PAGES, for the sitemaps. A name is served publicly only with sign-in on
(W1191), and with sign-in on a signed-out visitor who opens any page but the sign-in page is sent to it as the page
boots (apps/workstation-superapp/src/lib/auth.ts, sendSignedOutToLogin, W1233): /login is the one page such a
visitor, a search engine's crawler among them, actually reaches. A page made for signed-out visitors is added here,
and only here.

A SEARCH CONSOLE VERIFICATION TOKEN may be given for a name in a second setting, SITE_VERIFICATION: NAME=TOKEN pairs
separated by commas or spaces, each NAME a name of SITE_HOSTS given once, each TOKEN letters, digits, '-' and '_' (at
most 128). That name's pages then carry <meta name="google-site-verification" content="TOKEN" />, Search Console's HTML
tag. Unset, as it is by default, no such tag is served; a value that is not read whole serves none, and the log says
which entry, by its place, once. Verifying by a DNS TXT record instead needs nothing here (docs/DEPLOYMENT.md, step 12).
"""
from __future__ import annotations

import html
import logging
import os
import re
from urllib.parse import quote
from xml.sax.saxutils import escape as _xml_escape

from starlette.responses import PlainTextResponse, Response

from agentic_core.request_guard import host_of

logger = logging.getLogger("workstation.site_hosts")

HOSTS_VAR = "SITE_HOSTS"
VERIFICATION_VAR = "SITE_VERIFICATION"

#  THE ONE LIST of the pages a signed-out visitor reaches with sign-in on (W1233): each is in every name's sitemap
PUBLIC_PAGES = ("/login",)

#  what a listed name answers at its root, from the page fallback's paths
HOST_FILES = ("sitemap.xml", "robots.txt")

#  the sitemap protocol's namespace, and the one its hreflang links are written in
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
XHTML_NS = "http://www.w3.org/1999/xhtml"

#  as deploy/gcp/startup.sh's valid_domain: lower-case labels of letters, digits and hyphens joined by dots, the last
#  beginning with a letter, so never an address, a bare name or anything with a port
_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_NAME = re.compile(rf"^(?:{_LABEL}\.)+[a-z](?:[a-z0-9-]{{0,61}}[a-z0-9])?$")
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_HEAD_END = re.compile(r"</head\s*>", re.IGNORECASE)


def _attr(text: str) -> str:
    """Text for an XML attribute in double quotes."""
    return _xml_escape(text, {'"': "&quot;"})


def hreflang_of(name: str) -> str:
    """The Owner's rule, from the name alone: a name ending in .uk is the UK's site, en-GB; any other name is en."""
    return "en-GB" if name.endswith(".uk") else "en"


class Sites:
    """What SITE_HOSTS and SITE_VERIFICATION hold, as read: the names, each once and in the order given; whether
    alternates are written; and the verification token of each name that has one."""

    def __init__(self, names=(), alternates: bool = False, tokens=None):
        self.names, self.alternates, self.tokens = tuple(names), alternates, dict(tokens or {})


_CACHE: dict = {}
_SAID: set = set()


def _say_once(key, message: str) -> None:
    if key not in _SAID:
        _SAID.add(key)
        logger.warning("%s", message)


def _entries(raw: str) -> list:
    return [e for e in re.split(r"[,\s]+", raw or "") if e]


def sites(environ=None) -> Sites:
    """Read the two settings, at each request; each value is parsed once."""
    env = os.environ if environ is None else environ
    key = (env.get(HOSTS_VAR, ""), env.get(VERIFICATION_VAR, ""))
    if key not in _CACHE:
        _CACHE[key] = _read(*key)
    return _CACHE[key]


def _read(raw_hosts: str, raw_tokens: str) -> Sites:
    names = []
    for entry in _entries(raw_hosts):
        name = entry.lower()
        if len(name) > 253 or not _NAME.match(name):
            _say_once(("hosts", raw_hosts),
                      f"{HOSTS_VAR}={raw_hosts!r} holds {entry!r}, which is not a host name: no canonical address, "
                      "alternate, sitemap or robots.txt is written for any name (W1263)")
            return Sites()
        if name not in names:
            names.append(name)
    if not names:
        return Sites()
    langs = [hreflang_of(n) for n in names]
    alternates = len(names) > 1 and len(set(langs)) == len(langs)
    if len(names) > 1 and not alternates:
        _say_once(("langs", raw_hosts),
                  f"{HOSTS_VAR}={raw_hosts!r}: " + ", ".join(f"{n} is {lang}" for n, lang in zip(names, langs))
                  + ", so two names would claim one hreflang and no alternate is written; each name keeps its "
                    "canonical address, its sitemap and its robots.txt (W1263)")
    return Sites(names, alternates, _tokens(raw_tokens, names))


def _tokens(raw: str, names: list) -> dict:
    tokens: dict = {}
    for place, entry in enumerate(_entries(raw), start=1):
        name, sep, token = entry.partition("=")
        name = name.lower()
        if not sep or name not in names or name in tokens or not _TOKEN.match(token):
            #  the entry is named by its place, never shown: what was pasted there is not known to be a token
            _say_once(("tokens", raw, tuple(names)),
                      f"{VERIFICATION_VAR}'s entry {place} is not NAME=TOKEN for a name of {HOSTS_VAR} given once, "
                      "its token letters, digits, '-' and '_': no verification tag is served (W1263)")
            return {}
        tokens[name] = token
    return tokens


def listed_name(request, state: Sites = None):
    """The listed name the request's one Host header names, or None. The header itself is never returned."""
    state = sites() if state is None else state
    if not state.names:
        return None
    given = request.headers.getlist("host")
    if len(given) != 1:
        return None
    name = host_of(given[0])
    return state.names[state.names.index(name)] if name in state.names else None


def page_url(name: str, path: str) -> str:
    """https://NAME and the path, every character of it but '/' and the unreserved ones percent-encoded; no query."""
    return "https://" + name + quote(path or "/", safe="/")


def alternates(path: str, state: Sites) -> list:
    """(hreflang, address) for the same page on each name, then x-default for the name that is not .uk; none when the
    names do not have one hreflang each."""
    if not state.alternates:
        return []
    pairs = [(hreflang_of(n), page_url(n, path)) for n in state.names]
    return pairs + [("x-default", page_url(n, path)) for n in state.names if hreflang_of(n) == "en"]


def head_tags(name: str, path: str, state: Sites) -> list:
    """The tags a page served on NAME carries: its canonical, its alternates, and the name's verification tag if any."""
    a = html.escape
    tags = [f'<link rel="canonical" href="{a(page_url(name, path))}" />']
    tags += [f'<link rel="alternate" hreflang="{lang}" href="{a(url)}" />' for lang, url in alternates(path, state)]
    if state.tokens.get(name):
        tags.append(f'<meta name="google-site-verification" content="{a(state.tokens[name])}" />')
    return tags


def with_tags(text: str, tags: list):
    """The page with the tags put just before its </head>, on lines of their own at its children's indent; None when
    it has no </head>."""
    end = _HEAD_END.search(text)
    if end is None:
        return None
    line = text.rfind("\n", 0, end.start()) + 1
    indent = text[line:end.start()]
    if indent.strip():                       # </head> does not begin its line: the tags go right before it
        return text[:end.start()] + "".join(tags) + text[end.start():]
    return text[:line] + "".join(f"{indent}  {t}\n" for t in tags) + text[line:]


def page_for(request, index_path):
    """The built page for this request with its name's tags in its head; None (the file is served as built) when the
    request's host is not listed, or the file has no </head> or is not UTF-8."""
    state = sites()
    name = listed_name(request, state)
    if name is None:
        return None
    try:
        text = index_path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    return with_tags(text, head_tags(name, request.scope.get("path") or "/", state))


def sitemap_xml(name: str, state: Sites) -> str:
    """NAME's sitemap: each public page on NAME, with the same page's alternates on every name."""
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           f'<urlset xmlns="{SITEMAP_NS}" xmlns:xhtml="{XHTML_NS}">']
    for path in PUBLIC_PAGES:
        out.append("  <url>")
        out.append(f"    <loc>{_xml_escape(page_url(name, path))}</loc>")
        out += [f'    <xhtml:link rel="alternate" hreflang="{lang}" href="{_attr(url)}"/>'
                for lang, url in alternates(path, state)]
        out.append("  </url>")
    out.append("</urlset>")
    return "\n".join(out) + "\n"


def robots_txt(name: str) -> str:
    """NAME's robots.txt: every page may be crawled, and the sitemap is NAME's own."""
    return f"User-agent: *\nAllow: /\n\nSitemap: {page_url(name, '/sitemap.xml')}\n"


def host_file_for(request, path: str):
    """The answer to /sitemap.xml or /robots.txt for a listed name; None for any other path or host, which the page
    fallback then answers as it did before."""
    if path not in HOST_FILES:
        return None
    state = sites()
    name = listed_name(request, state)
    if name is None:
        return None
    if path == "sitemap.xml":
        return Response(sitemap_xml(name, state), media_type="application/xml")
    return PlainTextResponse(robots_txt(name))
