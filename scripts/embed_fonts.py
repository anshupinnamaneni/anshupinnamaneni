"""Embed subsetted webfonts into the profile SVGs.

GitHub serves README images through its camo proxy as <img>, so an SVG can't
load fonts from Google Fonts or any other URL. The only way to get real type
is to ship the font inside the SVG. This script:

  1. maps every font-family stack onto the profile's three typefaces
       serif  -> Instrument Serif (wordmark, titles)
       sans   -> Nunito           (body copy)
       mono   -> DM Mono          (terminal, labels, tags)
  2. subsets each font to just the characters that file uses
  3. inlines them as base64 WOFF2 @font-face rules

Glyphs the fonts don't have (kaomoji, ⊹ ˚ ₊ …) fall back to system fonts.
Safe to run repeatedly.

usage: python scripts/embed_fonts.py [file.svg ...]   (default: assets/*.svg)
"""

from __future__ import annotations

import base64
import html
import io
import re
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"

SERIF = "'Instrument Serif', Georgia, serif"
SANS = "'Nunito', 'Segoe UI', system-ui, sans-serif"
MONO = "'DM Mono', ui-monospace, Menlo, Consolas, monospace"

# family -> list of (file, css weight, css style)
FACES = {
    "serif-italic": [("InstrumentSerif-Italic.ttf", "400", "italic")],
    "serif-roman": [("InstrumentSerif-Regular.ttf", "400", "normal")],
    "sans": [("Nunito-Variable.ttf", "200 1000", "normal")],
    "mono": [("DMMono-Regular.ttf", "100 450", "normal"), ("DMMono-Medium.ttf", "451 1000", "normal")],
}
FAMILY_NAME = {"serif-italic": "Instrument Serif", "serif-roman": "Instrument Serif", "sans": "Nunito", "mono": "DM Mono"}

STYLE_ID = "embedded-fonts"
_cache: dict[tuple[str, str], str] = {}


def classify(stack: str) -> str | None:
    s = stack.lower()
    if "instrument serif" in s or "palatino" in s or "georgia" in s:
        return "serif"
    if "dm mono" in s or "monospace" in s:
        return "mono"
    if "nunito" in s or "segoe" in s or "sans-serif" in s:
        return "sans"
    return None


STACK = {"serif": SERIF, "sans": SANS, "mono": MONO}


def rewrite_families(svg: str) -> tuple[str, set[str]]:
    used: set[str] = set()

    def css_rule(m: re.Match) -> str:
        selector, body = m.group(1), m.group(2)
        fam = re.search(r"font-family:\s*([^;}]+)", body)
        kind = classify(fam.group(1)) if fam else None
        if not kind:
            return m.group(0)
        body = body.replace(fam.group(0), f"font-family: {STACK[kind]}")
        if kind == "serif":
            # Instrument Serif ships one weight; never let the browser fake-bold it.
            body = re.sub(r"\s*font-weight:\s*\d+;?", "", body)
            if "font-synthesis" not in body:
                body = body.rstrip().rstrip(";") + "; font-synthesis: none; "
            used.add("serif-italic" if "italic" in body else "serif-roman")
        else:
            used.add(kind)
        return f"{selector}{{{body}}}"

    svg = re.sub(r"(\.[\w-]+\s*)\{\{?([^{}]*font-family[^{}]*)\}\}?", css_rule, svg)

    def attr(m: re.Match) -> str:
        kind = classify(m.group(1))
        if not kind:
            return m.group(0)
        used.add(kind if kind != "serif" else "serif-italic")
        return f'font-family="{STACK[kind]}"'

    svg = re.sub(r'font-family="([^"]+)"', attr, svg)
    return svg, used


def text_chars(svg: str) -> str:
    chunks = re.findall(r"<text\b[^>]*>(.*?)</text>", svg, flags=re.S)
    plain = html.unescape(re.sub(r"<[^>]+>", "", "".join(chunks)))
    return "".join(sorted(set(plain) | {" "}))


def subset_woff2(filename: str, chars: str) -> str:
    key = (filename, chars)
    if key in _cache:
        return _cache[key]
    font = TTFont(FONTS / filename)
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga", "calt"]
    opts.name_IDs = []
    opts.notdef_outline = False
    sub = subset.Subsetter(options=opts)
    sub.populate(text=chars)
    sub.subset(font)
    buf = io.BytesIO()
    font.flavor = "woff2"
    font.save(buf)
    _cache[key] = base64.b64encode(buf.getvalue()).decode("ascii")
    return _cache[key]


def process(path: Path) -> None:
    svg = path.read_text(encoding="utf-8")
    svg = re.sub(rf'\s*<style id="{STYLE_ID}">.*?</style>', "", svg, flags=re.S)
    svg = re.sub(r"\n?[ \t]*<!--.*?-->", "", svg, flags=re.S)
    svg, used = rewrite_families(svg)
    if not used:
        path.write_text(svg, encoding="utf-8")
        return
    chars = text_chars(svg)
    rules = []
    for kind in sorted(used):
        for filename, weight, style in FACES[kind]:
            data = subset_woff2(filename, chars)
            rules.append(
                f"@font-face{{font-family:'{FAMILY_NAME[kind]}';font-style:{style};font-weight:{weight};"
                f"src:url(data:font/woff2;base64,{data}) format('woff2');}}"
            )
    block = f'<style id="{STYLE_ID}">{"".join(rules)}</style>'
    svg = re.sub(r"(<svg\b[^>]*>)", lambda m: m.group(1) + "\n  " + block, svg, count=1)
    path.write_text(svg, encoding="utf-8")
    print(f"{path.relative_to(ROOT)}: {', '.join(sorted(used))} ({len(svg) // 1024} KB)")


def main() -> None:
    targets = [Path(a).resolve() for a in sys.argv[1:]] or sorted((ROOT / "assets").glob("*.svg"))
    for p in targets:
        process(p)


if __name__ == "__main__":
    main()
