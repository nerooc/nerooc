#!/usr/bin/env python3
"""Build every SVG used by the profile README.

    pip install fonttools uharfbuzz
    python3 scripts/build_art.py

Text is shaped and written as outlines, and screenshots are embedded, because
GitHub serves README images in isolation: no web fonts, no external files.
Edit the copy and colours below, run the script, commit assets/.
"""

from __future__ import annotations

import base64
from html import escape
import json
from pathlib import Path
import re

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
import uharfbuzz as hb

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "art"
OUT = ROOT / "assets"

# Colours are the studio site's own stage colours, one pair per project.
PROJECTS = [
    # key, name, kind, background, ink
    ("vydma", "Vydma", "Seaside houses", "#0d2fd6", "#ffffff"),
    ("toni", "Toni Pepperoni", "Pizzeria", "#d13020", "#ffffff"),
    ("okt", "Oktanina", "Clothing shop", "#004d38", "#f3ebe4"),
    ("nolimits", "NO LIMITS", "Personal trainer", "#5cefbe", "#0e1714"),
    ("waymark", "Waymark Garage", "Car parts", "#ffc20a", "#14120b"),
    ("tea", "Tea with Asia", "English lessons", "#cfdcf8", "#12306b"),
    ("carafka", "carafka", "Automotive photography", "#0b0b0b", "#ffffff"),
]
SCREENS = (540, 162, 26, 5)  # header: desktop width, phone width, gap, frame
HOLD, WIPE = 3.2, 0.9  # seconds per project, and per colour change
EASE = "cubic-bezier(.76,0,.24,1)"

# Neutral panels follow the GitHub theme: panel, ink, quiet text.
THEMES = {"light": ("#f2f3f5", "#121316", "#5b5f68"), "dark": ("#1a1c21", "#f2f3f5", "#a3a7b0")}
BLUE = "#0d2fd6"


class Face:
    """One static weight, shaped with HarfBuzz so kerning is kept."""

    def __init__(self, file: str, weight: int | None = None) -> None:
        font = TTFont(ART / "fonts" / file)
        if weight:
            font = instantiateVariableFont(font, {"wght": weight})
        tmp = Path("/tmp") / f"profile-{file}-{weight}.ttf"
        font.save(tmp)
        self.hb = hb.Font(hb.Face(hb.Blob(tmp.read_bytes())))
        tmp.unlink()
        self.glyphs, self.order = font.getGlyphSet(), font.getGlyphOrder()
        self.upm = font["head"].unitsPerEm

    def _shape(self, text: str):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf, {"kern": True, "liga": False})
        return list(zip(buf.glyph_infos, buf.glyph_positions))

    def width(self, text: str, size: float, track: float = 0) -> float:
        run = self._shape(text)
        return sum(p.x_advance for _, p in run) * size / self.upm + track * size * (len(run) - 1)

    def path(self, text: str, size: float, x: float, y: float, track: float = 0,
             anchor: str = "start") -> str:
        x -= {"start": 0, "middle": .5, "end": 1}[anchor] * self.width(text, size, track)
        scale, pen = size / self.upm, SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        for info, pos in self._shape(text):
            name = self.order[info.codepoint]
            self.glyphs[name].draw(TransformPen(
                pen, (scale, 0, 0, -scale, x + pos.x_offset * scale, y - pos.y_offset * scale)))
            x += pos.x_advance * scale + track * size
        return pen.getCommands()


DISPLAY = Face("Sora.ttf", 600)
TEXT = Face("Hanken.ttf", 450)
STRONG = Face("Hanken.ttf", 600)
POSTER = Face("BarlowCondensed.ttf")
ICONS = json.loads((ART / "icons.json").read_text())
WORDMARK = re.search(r'\bd="([^"]+)"', (ART / "wordmark.svg").read_text()).group(1)


def p(d: str, fill: str = "currentColor", extra: str = "") -> str:
    return f'<path fill="{fill}" d="{d}"{extra}/>'


def picture(name: str, x: float, y: float, w: float, h: float, extra: str = "") -> str:
    data = base64.b64encode((ART / "img" / f"{name}.webp").read_bytes()).decode()
    return (f'<image x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMin slice" '
            f'href="data:image/webp;base64,{data}"{extra}/>')


def wordmark(x: float, y: float, w: float) -> str:
    """Studio wordmark with its top-left corner at x, y."""
    s = w / 6565
    return f'<path fill="currentColor" transform="translate({x - 43 * s:.2f} {y + 759 * s:.2f}) scale({s:.5f})" d="{WORDMARK}"/>'


def ampersand(x: float, y: float, h: float) -> str:
    """The & cut out of the studio wordmark, with its top-left corner at x, y."""
    glyph = "".join(c + "Z" for c in WORDMARK.split("Z") if c and 2540 < float(re.match(r"M([\d.]+)", c).group(1)) < 3200)
    s = h / 759
    return f'<path fill="currentColor" transform="translate({x - 2554 * s:.2f} {y + 739 * s:.2f}) scale({s:.5f})" d="{glyph}"/>'


def icon(name: str, x: float, y: float, size: float) -> str:
    return f'<path fill="currentColor" transform="translate({x:g} {y:g}) scale({size / 24:.4f})" d="{ICONS[name]}"/>'


def rect(x: float, y: float, w: float, h: float, fill: str = "currentColor") -> str:
    return f'<path fill="{fill}" d="M{x:g} {y:g}h{w:g}v{h:g}h-{w:g}z"/>'


def lines(d: str) -> str:
    return f'<path fill="none" stroke="currentColor" stroke-opacity=".24" stroke-width="1.5" d="{d}"/>'


def save(path: str, w: int, h: int, label: str, body: str, css: str = "") -> None:
    style = f"<style>{css}</style>" if css else ""
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
           f'role="img" aria-label="{escape(label)}">{style}{body}</svg>\n')
    target = OUT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(svg)
    print(f"{len(svg) / 1024:7.0f} KB  {path}")


# --- Hero -------------------------------------------------------------------
# Each project is a full copy of the panel behind a clip. The clip slides up
# while its contents slide down by the same amount, so the words stay still and
# only the colour edge travels through them.

def hero(mobile: bool, still: bool = False) -> None:
    w, h, m = (640, 936, 36) if mobile else (1280, 548, 40)
    bar = 72 if mobile else 64  # strip along the bottom that names the project
    y = h - bar
    if mobile:
        shared = (wordmark(m, 38, 204)
                  + "".join(p(DISPLAY.path(t, 136, m - 3, 224 + i * 124, -.055)) for i, t in enumerate(["Tomasz", "Gajda"]))
                  + p(STRONG.path("Senior Frontend Developer", 34, m, 414))
                  + p(STRONG.path("Web and motion designer", 34, m, 458)))
    else:
        shared = (wordmark(m, 40, 196)
                  + "".join(p(DISPLAY.path(t, 116, m - 2, 223 + i * 106, -.055)) for i, t in enumerate(["Tomasz", "Gajda"]))
                  + p(STRONG.path("Senior Frontend Developer", 29, m, 396))
                  + p(STRONG.path("Web and motion designer", 29, m, 436)))
        cell = w / len(PROJECTS)
        shared += "".join(p(STRONG.path(n, 20.5, cell * (i + .5), y + 37, 0, "middle")) for i, (_, n, *_) in enumerate(PROJECTS))
        shared += lines(f"M0 {y}H{w}" + "".join(f"M{cell * i:.1f} {y}V{h}" for i in range(1, len(PROJECTS))))

    slides = []
    for i, (key, name, kind, bg, ink) in enumerate(PROJECTS):
        if mobile:
            dw, dh = w - 2 * m, (w - 2 * m) / 1.6
            shot = rect(m - 5, y - dh - 5, dw + 10, dh + 5) + picture(f"desk-{key}", m, y - dh, dw, dh)
            tab = rect(0, y, w, bar, bg) + p(STRONG.path(name, 30, m, y + 46)) + p(TEXT.path(kind, 28, w - m, y + 46, 0, "end")) + lines(f"M0 {y}H{w}")
        else:
            # Both screens show the whole first view and stand side by side, so neither hides the other.
            dw, pw, gap, line = SCREENS
            dh, ph = dw / 1.6, pw * 2.1
            px = w - m - pw
            dx = px - gap - dw if pw else w - m - dw
            shot = rect(dx - line, y - dh - line, dw + 2 * line, dh + line) + picture(f"desk-{key}", dx, y - dh, dw, dh)
            if pw:
                outer, inner = f"a{pw * .13:g} {pw * .13:g} 0 0 1", f"a{pw * .1:g} {pw * .1:g} 0 0 1"
                ro, ri, t = pw * .13, pw * .1, y - ph
                shot += (f'<path fill="currentColor" d="M{px - line:g} {y}V{t - line + ro:g}{outer} {ro:g} -{ro:g}h{pw + 2 * line - 2 * ro:g}{outer} {ro:g} {ro:g}V{y}z"/>'
                         f'<clipPath id="p{i}"><path d="M{px:g} {y}V{t + ri:g}{inner} {ri:g} -{ri:g}h{pw - 2 * ri:g}{inner} {ri:g} {ri:g}V{y}z"/></clipPath>'
                         + picture(f"phone-{key}", px, t, pw, ph, f' clip-path="url(#p{i})"'))
            mark = STRONG.width(name, 20.5)
            tab = rect(cell * (i + .5) - mark / 2, y + 46, mark, 3.5)
        slides.append(f'<g id="s{i}" color="{ink}">{rect(0, 0, w, h, bg)}<use href="#t"/>{shot}{tab}</g>')

    label = "Tomasz Gajda, Senior Frontend Developer, web and motion designer."
    defs = f'<defs><clipPath id="k"><path d="M0 0h{w}v{h}H0z"/></clipPath><g id="t">{shared}</g></defs>'
    name = f"hero{'-mobile' if mobile else ''}"
    if still:
        return save(f"still/{name}.svg", w, h, label, defs + slides[0])

    n = len(PROJECTS)
    total = n * (HOLD + WIPE)
    pct = lambda t: f"{t / total * 100:.3f}%"
    css = [f".w{{transform:translateY({h}px)}}.c{{transform:translateY(-{h}px)}}",
           "@media(prefers-reduced-motion:no-preference){"]
    body, frames = [defs, slides[0]], []
    for i in range(1, n + 1):  # the last layer is project one again, which closes the loop
        a, b = i * (HOLD + WIPE) - WIPE, i * (HOLD + WIPE)
        end = "100%" if i == n else f"{pct(b)},100%"
        css.append(f".w{i}{{animation:w{i} {total:g}s infinite}}.c{i}{{animation:c{i} {total:g}s infinite}}")
        for cls, sign in (("w", 1), ("c", -1)):
            frames.append(f"@keyframes {cls}{i}{{0%,{pct(a)}{{transform:translateY({sign * h}px);"
                          f"animation-timing-function:{EASE}}}{end}{{transform:translateY(0)}}}}")
        inner = slides[i] if i < n else '<use href="#s0"/>'
        body.append(f'<g class="w w{i}" clip-path="url(#k)"><g class="c c{i}">{inner}</g></g>')
    save(f"{name}.svg", w, h, label, "".join(body), "".join(css) + "}" + "".join(frames))


# --- Contact ----------------------------------------------------------------
# Four quarter-width cells that read as one bar. Each is its own link.

def envelope(x: float, y: float, s: float) -> str:
    return (f'<path fill="none" stroke="currentColor" stroke-width="{s / 11:.2f}" '
            f'd="M{x:g} {y + s * .12:g}h{s:g}v{s * .76:g}h-{s:g}zl{s / 2:g} {s * .42:g} {s / 2:g} -{s * .42:g}"/>')


def contact() -> None:
    cells = [("email", "Email", "hello@codeandvisuals.dev"), ("studio", "Studio", "codeandvisuals.dev"),
             ("linkedin", "LinkedIn", "in/gajdat"), ("figma", "Figma", "@nerooc")]
    for theme, (panel, ink, quiet) in THEMES.items():
        for i, (key, name, value) in enumerate(cells):
            bg, fg, sub = (ink, panel, panel) if i == 0 else (panel, ink, quiet)
            for mobile in (False, True):
                w, h, s = (320, 300, 76) if mobile else (320, 116, 27)
                x, y = ((w - s) / 2, 62) if mobile else (w - 34 - s, 26)
                mark = {"email": lambda: envelope(x, y, s), "studio": lambda: ampersand(x, y, s)}.get(key, lambda: icon(key, x, y, s))()
                text = (p(STRONG.path(name, 58, w / 2, 232, 0, "middle")) if mobile
                        else p(STRONG.path(name, 28, 40, 50)) + p(TEXT.path(value, 20.5, 40, 86), sub))
                rule = lines(f"M.75 0V{h}") if i > 1 else ""
                save(f"links/{key}{'-mobile' if mobile else ''}-{theme}.svg", w, h, f"{name}: {value}",
                     f'<g color="{fg}">{rect(0, 0, w, h, bg)}{rule}{mark}{text}</g>')


# --- Selected work ----------------------------------------------------------
# Every tile has the same anatomy: picture on top, one caption bar below.

def caption(w: int, y: int, bg: str, ink: str, name: str, kind: str, mobile: bool = False, half: bool = False) -> str:
    bar = lambda h: rect(0, y - 1, w, h + 1, bg)  # overlaps the picture so no seam shows between them
    if mobile and half:
        return bar(118) + p(DISPLAY.path(name, 60, 36, y + 80, -.045), ink)
    if mobile:
        return bar(92) + p(DISPLAY.path(name, 42, 36, y + 60, -.04), ink) + p(TEXT.path(kind, 28, w - 36, y + 59, 0, "end"), ink)
    return bar(92) + p(DISPLAY.path(name, 34, 40, y + 57, -.035), ink) + p(TEXT.path(kind, 23, w - 40, y + 56, 0, "end"), ink)


def work() -> None:
    label = "Oktanina: brand and demo shop."
    save("work/oktanina.svg", 1280, 692, label, picture("okt", 0, 0, 1280, 600)
         + caption(1280, 600, "#004d38", "#f3ebe4", "Oktanina", "Brand and demo shop"))
    save("work/oktanina-mobile.svg", 640, 572, label, picture("okt-mobile", 0, 0, 640, 480)
         + caption(640, 480, "#004d38", "#f3ebe4", "Oktanina", "Brand and demo shop", True))

    # Half tiles sit edge to edge in the README, so the gap is drawn here.
    label = "Waymark Garage: brand and catalogue."
    save("work/waymark.svg", 640, 532, label, picture("waymark", 0, 0, 628, 440)
         + caption(628, 440, "#ffc20a", "#14120b", "Waymark Garage", "Brand and catalogue"))
    save("work/waymark-mobile.svg", 640, 558, label, picture("waymark", 0, 0, 622, 440)
         + caption(622, 440, "#ffc20a", "#14120b", "Waymark", "", True, True))


def rerousel(mobile: bool, still: bool = False) -> None:
    gutter = 18 if mobile else 12
    w, ih, sh = 640 - gutter, 440, 118 if mobile else 92
    cw, ch, gap, top, size = 448, 352, 20, 40, 122
    cards = [("#f0ff6a", "#262923", ["MAKE", "SOME", "MOVES."]), ("#e9d6fb", "#453156", ["LESS", "IS", "MORE."]),
             ("#f4a976", "#502f22", ["LOOP", "IT", "AGAIN."]), ("#a4d3c5", "#213c32", ["MAKE", "IT", "YOURS."])]
    track = ""
    for i in range(len(cards) + 2):
        bg, ink, words = cards[i % len(cards)]
        x = 40 + i * (cw + gap)
        track += rect(x, top, cw, ch, bg)
        track += "".join(p(POSTER.path(t, size, x + 28, top + size * .88 + j * size * .87, -.01), ink) for j, t in enumerate(words))
    step, n = cw + gap, len(cards)
    frames = "".join(f"{i * 25 + 16}%{{transform:translateX(-{i * step}px);animation-timing-function:{EASE}}}"
                     f"{i * 25 + 25}%{{transform:translateX(-{(i + 1) * step}px)}}" for i in range(n))
    css = ("@media(prefers-reduced-motion:no-preference){.t{animation:t 11s infinite}}"
           f"@keyframes t{{0%{{transform:translateX(0)}}{frames}}}")
    save(f"{'still' if still else 'work'}/rerousel{'-mobile' if mobile else ''}.svg", 640, ih + sh,
         "Rerousel: open-source React carousel.",
         f'<defs><clipPath id="k"><path d="M0 0h{w}v{ih + sh}H0z"/></clipPath></defs>'
         f'<g transform="translate({gutter} 0)"><g clip-path="url(#k)">{rect(0, 0, w, ih + sh, "#8f2326")}<g class="t">{track}</g></g>'
         + caption(w, ih, "#8f2326", "#ffffff", "Rerousel", "Open-source React carousel", mobile, mobile) + "</g>",
         "" if still else css)


# --- Tools ------------------------------------------------------------------

TOOLS = [
    ("Frontend and design", [("react", "React"), ("typescript", "TypeScript"), ("nextdotjs", "Next.js"),
                             ("tanstack", "TanStack"), ("graphql", "GraphQL"), ("figma", "Figma")]),
    ("Backend and delivery", [("nodedotjs", "Node.js"), ("nestjs", "NestJS"), ("postgresql", "PostgreSQL"),
                              ("docker", "Docker"), ("microsoftazure", "Azure"), ("googlecloud", "Google Cloud")]),
]
STEPS = [("Spec", "I write it"), ("Agents", "build from it"), ("Review", "I read the diff"), ("Verify", "I test the result")]


def tools(theme: str, mobile: bool) -> None:
    panel, ink, _ = THEMES[theme]
    lw, rw, pad = (640, 640, 36) if mobile else (840, 416, 40)
    block = 344 if mobile else 254
    cols, rh, size, mark = (2, 78, 32, 38) if mobile else (3, 66, 26, 30)
    head = 34 if mobile else 30
    gap = 24
    lh = block * 2
    w, h = (640, lh + gap + 500) if mobile else (1280, lh)

    left = rect(0, 0, lw, lh, panel) + lines(f"M{pad} {block}H{lw - pad}")
    for b, (title, items) in enumerate(TOOLS):
        y0 = b * block
        left += p(DISPLAY.path(title, head, pad, y0 + (62 if mobile else 64), -.035))
        for i, (key, name) in enumerate(items):
            x = pad + (i % cols) * ((lw - 2 * pad) / cols)
            y = y0 + (96 if mobile else 100) + (i // cols) * rh
            left += icon(key, x, y + (rh - mark) / 2, mark) + p(STRONG.path(name, size, x + mark + 16, y + rh / 2 + size * .35))

    rows, top = 84 if mobile else 80, 150 if mobile else 148
    right = rect(0, 0, rw, 500 if mobile else lh, BLUE) + p(DISPLAY.path("AI, with intent.", 44 if mobile else 40, pad, 71, -.04))
    for i, (step, what) in enumerate(STEPS):
        y = top + i * rows
        right += lines(f"M{pad} {y}H{rw - pad}")
        right += p(STRONG.path(step, size, pad, y + rows / 2 + size * .35)) + p(TEXT.path(what, size - 2, rw - pad, y + rows / 2 + size * .35, 0, "end"))
    at = f"0 {lh + gap}" if mobile else f"{1280 - rw} 0"
    save(f"stack/tools{'-mobile' if mobile else ''}-{theme}.svg", w, h,
         "Frontend and design: " + ", ".join(n for _, n in TOOLS[0][1]) + ". Backend and delivery: " + ", ".join(n for _, n in TOOLS[1][1])
         + ". AI, with intent: I write the spec, agents build from it, I read the diff and test the result.",
         f'<g color="{ink}">{left}</g><g color="#ffffff" transform="translate({at})">{right}</g>')


if __name__ == "__main__":
    contact()
    work()
    for mobile in (False, True):
        for theme in THEMES:
            tools(theme, mobile)
        for still in (False, True):  # stills are for visitors who ask for reduced motion
            hero(mobile, still)
            rerousel(mobile, still)
