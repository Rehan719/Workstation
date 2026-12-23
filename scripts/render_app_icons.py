"""G62 (FU-2700, P11.11 clause 1) - the installed app's PNG icons, drawn from public/favicon.svg (the IDBO mark).

The build machine has no SVG rasteriser (no rsvg, no cairo), so this draws the favicon's own elements with Pillow:
the rounded canvas, the stroked paths (M, C and Z only, as the mark uses), circles and ellipses (one rotated), each
with its stroke width, fill and opacity, at four times the size and then reduced. It reads only the favicon, so the
icons follow the mark: re-run it when the mark changes, and the guard (test_g62_design3.py) compares its output.

    python scripts/render_app_icons.py          # writes public/icon-192.png and public/icon-512.png
    python scripts/render_app_icons.py --check  # exits 1 when a written icon differs from what the mark draws
"""
from __future__ import annotations

import io
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "apps" / "workstation-superapp" / "public"
SIZES = (192, 512)
SS = 4  # supersampling
NS = "{http://www.w3.org/2000/svg}"


def _rgb(hexs: str) -> tuple[int, int, int]:
    h = hexs.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _bezier(p0, p1, p2, p3, n=24):
    out = []
    for i in range(1, n + 1):
        t = i / n
        u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def _path_points(d: str):
    toks = re.findall(r"[MCZ]|-?\d*\.?\d+", d)
    pts, cur, i, closed = [], None, 0, False
    while i < len(toks):
        t = toks[i]
        if t == "M":
            cur = (float(toks[i + 1]), float(toks[i + 2]))
            pts.append(cur)
            i += 3
        elif t == "C":
            i += 1
            while i < len(toks) and toks[i] not in "MCZ":
                c1 = (float(toks[i]), float(toks[i + 1]))
                c2 = (float(toks[i + 2]), float(toks[i + 3]))
                e = (float(toks[i + 4]), float(toks[i + 5]))
                pts += _bezier(cur, c1, c2, e)
                cur = e
                i += 6
        elif t == "Z":
            closed = True
            i += 1
        else:
            raise ValueError(f"path command the mark does not use: {t}")
    return pts, closed


def _ellipse_points(cx, cy, rx, ry, rot_deg=0.0, n=96):
    a = math.radians(rot_deg)
    out = []
    for k in range(n):
        th = 2 * math.pi * k / n
        x, y = rx * math.cos(th), ry * math.sin(th)
        out.append((cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)))
    return out


def render(size: int) -> Image.Image:
    root = ET.parse(PUBLIC / "favicon.svg").getroot()
    vb = [float(v) for v in root.get("viewBox").split()]
    big = size * SS
    k = big / vb[2]
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))

    def layer(draw_fn, opacity: float):
        lay = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        draw_fn(ImageDraw.Draw(lay))
        if opacity < 1:
            alpha = lay.getchannel("A").point(lambda v: int(v * opacity))
            lay.putalpha(alpha)
        img.alpha_composite(lay)

    rect = root.find(f"{NS}rect")
    layer(lambda d: d.rounded_rectangle((0, 0, big - 1, big - 1), radius=float(rect.get("rx")) * k,
                                        fill=_rgb(rect.get("fill"))), 1.0)
    g = root.find(f"{NS}g")
    tx, ty = [float(v) for v in re.findall(r"-?\d*\.?\d+", g.get("transform"))]
    colour = _rgb(g.get("stroke"))

    def P(pts):
        return [((x + tx) * k, (y + ty) * k) for x, y in pts]

    for el in g:
        tag = el.tag.replace(NS, "")
        sw = float(el.get("stroke-width", "1")) * k
        op = float(el.get("opacity", "1"))
        if tag == "path":
            pts, closed = _path_points(el.get("d"))
            pts = P(pts + ([pts[0]] if closed else []))

            def draw_path(d, pts=pts, sw=sw):
                d.line(pts, fill=colour, width=max(1, round(sw)), joint="curve")
                r = sw / 2
                for x, y in (pts[0], pts[-1]):
                    d.ellipse((x - r, y - r, x + r, y + r), fill=colour)
            layer(draw_path, op)
        elif tag in ("circle", "ellipse"):
            cx, cy = float(el.get("cx")), float(el.get("cy"))
            rx = float(el.get("r") or el.get("rx"))
            ry = float(el.get("r") or el.get("ry"))
            rot = 0.0
            if el.get("transform"):
                rot = float(re.findall(r"-?\d*\.?\d+", el.get("transform"))[0])
            ring = P(_ellipse_points(cx, cy, rx, ry, rot))
            fo = float(el.get("fill-opacity", "1")) if el.get("fill") == "currentColor" else 0.0
            if fo:
                layer(lambda d, ring=ring: d.polygon(ring, fill=colour), fo * op)
            if sw > 0:
                layer(lambda d, ring=ring, sw=sw: d.line(ring + [ring[0]], fill=colour, width=max(1, round(sw)),
                                                         joint="curve"), op)
        else:
            raise ValueError(f"element the mark does not use: {tag}")
    return img.resize((size, size), Image.LANCZOS)


def _png(size: int) -> bytes:
    buf = io.BytesIO()
    render(size).save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def main(argv: list[str]) -> int:
    check = "--check" in argv
    bad = []
    for s in SIZES:
        out = PUBLIC / f"icon-{s}.png"
        want = _png(s)
        if check:
            if not out.exists() or out.read_bytes() != want:
                bad.append(out.name)
        else:
            out.write_bytes(want)
    if bad:
        print("app icons differ from the mark:", ", ".join(bad))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
