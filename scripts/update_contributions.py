#!/usr/bin/env python3
"""
Fetches real GitHub contribution data for anshupinnamaneni and generates
dreamy botanical/lotus-themed light & dark contribution garden SVGs.

Uses only the Python standard library so it runs anywhere with zero installs.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "anshupinnamaneni")
REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "assets"


def fetch_contributions(username: str) -> list[dict]:
    """Fetch last-year contribution days as [{'date': 'YYYY-MM-DD', 'count': int, 'level': int}]."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        try:
            query = """
            query($login: String!) {
              user(login: $login) {
                contributionsCollection {
                  contributionCalendar {
                    totalContributions
                    weeks {
                      contributionDays {
                        date
                        contributionCount
                        contributionLevel
                      }
                    }
                  }
                }
              }
            }
            """
            level_map = {
                "NONE": 0,
                "FIRST_QUARTILE": 1,
                "SECOND_QUARTILE": 2,
                "THIRD_QUARTILE": 3,
                "FOURTH_QUARTILE": 4,
            }
            payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
            req = urllib.request.Request(
                "https://api.github.com/graphql",
                data=payload,
                headers={
                    "Authorization": f"bearer {token}",
                    "Content-Type": "application/json",
                    "User-Agent": "lotus-contribution-garden",
                },
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            weeks = (
                data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
            )
            days = []
            for week in weeks:
                for day in week["contributionDays"]:
                    days.append(
                        {
                            "date": day["date"],
                            "count": int(day["contributionCount"]),
                            "level": level_map.get(day["contributionLevel"], 0),
                        }
                    )
            if days:
                return days
        except Exception as exc:
            print(f"[warn] GraphQL fetch failed, falling back to public endpoint: {exc}")

    # Fallback 1: jogruber public GitHub contributions JSON API
    try:
        url = f"https://github-contributions-api.jogruber.de/v4/{username}?y=last"
        req = urllib.request.Request(url, headers={"User-Agent": "lotus-contribution-garden"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        days = sorted(data.get("contributions", []), key=lambda d: d["date"])
        if days:
            return [
                {
                    "date": d["date"],
                    "count": int(d.get("count", 0)),
                    "level": max(0, min(4, int(d.get("level", 0)))),
                }
                for d in days
            ]
    except Exception as exc:
        print(f"[warn] JSON API fetch failed, falling back to GitHub HTML: {exc}")

    # Fallback 2: GitHub public contributions HTML fragment
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "lotus-contribution-garden"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        page = resp.read().decode("utf-8", errors="replace")

    matches = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', page)
    days = [
        {"date": d, "count": int(lvl), "level": max(0, min(4, int(lvl)))}
        for d, lvl in matches
    ]
    days.sort(key=lambda d: d["date"])
    if not days:
        raise RuntimeError("Could not parse contribution data from any source.")
    return days


def compute_stats(days: list[dict]) -> tuple[int, int, int, int]:
    """Return (total_contributions, active_days, longest_streak, current_streak)."""
    total = sum(d["count"] for d in days)
    active = sum(1 for d in days if d["count"] > 0 or d["level"] > 0)

    longest = 0
    run = 0
    for d in days:
        if d["count"] > 0 or d["level"] > 0:
            run += 1
            if run > longest:
                longest = run
        else:
            run = 0

    current = 0
    # Allow today to be 0 if yesterday had activity
    for idx in range(len(days) - 1, -1, -1):
        has = days[idx]["count"] > 0 or days[idx]["level"] > 0
        if has:
            current += 1
        elif idx == len(days) - 1:
            continue
        else:
            break

    return total, active, longest, current


def build_svg(days: list[dict], theme: str) -> str:
    """Render an 860x274 dreamy lotus-pond contribution garden SVG."""
    total, active, longest, current = compute_stats(days)
    is_dark = theme == "dark"

    if not is_dark:
        return build_light_aero_svg(days)

    bg_top = "#18201A"
    bg_bot = "#131915"
    panel_fill = "#1C251E"
    panel_stroke = "#4E6352"
    bar_fill = "#222E25"
    bar_stroke = "#3B4D3F"
    ink = "#E7EDE4"
    ink_soft = "#9DB19F"
    ink_muted = "#6E8271"
    accent = "#F29BB2"
    accent_soft = "#F6CAD6"
    yellow = "#EFE39C"
    pill_bg = "#253128"
    pill_stroke = "#455949"
    lace_color = "#3F5243"
    # Empty -> Peak lotus bloom
    levels = ["#202A22", "#2D4734", "#4D7E54", "#9BC56B", "#F28CA6"]
    cell_stroke = ["#29362C", "#385741", "#619868", "#B5D88A", "#F8BBD0"]
    gloss_opacity = "0.22"
    glow_color = "#F28CA6"
    dot_pattern = "#324235"

    # Build week columns (Sun=0 .. Sat=6)
    first_date = dt.date.fromisoformat(days[0]["date"])
    # Python weekday(): Mon=0..Sun=6 -> shift to Sun=0..Sat=6
    lead_pad = (first_date.weekday() + 1) % 7
    grid: list[dict | None] = [None] * lead_pad + list(days)
    num_weeks = (len(grid) + 6) // 7
    # Keep at most the most recent 53 weeks for a clean fit
    if num_weeks > 53:
        extra = (num_weeks - 53) * 7
        grid = grid[extra:]
        num_weeks = 53

    # Grid geometry
    cell = 11.5
    gap = 3.0
    step = cell + gap
    grid_w = num_weeks * step - gap
    grid_x = round((860 - grid_w) / 2 + 12, 1)
    grid_y = 98.0

    # Month labels
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    month_labels_svg = []
    last_month = None
    last_label_x = -999.0
    for w in range(num_weeks):
        col_day = next((grid[w * 7 + r] for r in range(7) if w * 7 + r < len(grid) and grid[w * 7 + r]), None)
        if not col_day:
            continue
        m = int(col_day["date"][5:7])
        d_num = int(col_day["date"][8:10])
        if m != last_month and (w == 0 or d_num <= 14):
            lx = grid_x + w * step
            if lx - last_label_x >= 32:
                month_labels_svg.append(
                    f'<text x="{lx:.1f}" y="{grid_y - 9:.1f}" class="mono-xs" fill="{ink_muted}">{month_names[m - 1]}</text>'
                )
                last_label_x = lx
            last_month = m

    # Weekday labels
    day_labels_svg = []
    for row_idx, lbl in [(1, "M"), (3, "W"), (5, "F")]:
        ly = grid_y + row_idx * step + 8.8
        day_labels_svg.append(
            f'<text x="{grid_x - 14:.1f}" y="{ly:.1f}" text-anchor="end" class="mono-xs" fill="{ink_muted}">{lbl}</text>'
        )

    # Cells + subtle sparkles on peak days
    cells_svg = []
    sparkles_svg = []
    for idx, item in enumerate(grid):
        if item is None:
            continue
        w = idx // 7
        r = idx % 7
        lvl = item["level"]
        cx = grid_x + w * step
        cy = grid_y + r * step
        fill = levels[lvl]
        stroke = cell_stroke[lvl]
        tip = html.escape(f'{item["date"]}: {item["count"]} contribution{"s" if item["count"] != 1 else ""}')
        cells_svg.append(
            f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="3.2" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="0.7"><title>{tip}</title></rect>'
        )
        # Frutiger-aero tiny glass sheen on active tiles
        if lvl >= 1:
            cells_svg.append(
                f'<rect x="{cx + 1.4:.1f}" y="{cy + 1.2:.1f}" width="{cell - 2.8:.1f}" height="2.4" rx="1.2" '
                f'fill="#FFFFFF" opacity="{gloss_opacity}" pointer-events="none"/>'
            )
        # Cute twinkling blossom star on peak (level 4) or high (level 3) days
        if lvl == 4:
            sx = cx + cell / 2
            sy = cy + cell / 2
            sparkles_svg.append(
                f'<g class="twinkle" style="animation-delay:{(idx % 7) * 0.4:.1f}s">'
                f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="1.45" fill="#FFFFFF" opacity="0.92"/>'
                f'</g>'
            )

    # Legend cells
    legend_x = 696
    legend_y = 224
    legend_svg = [
        f'<text x="{legend_x - 8}" y="{legend_y + 8.6}" text-anchor="end" class="mono-xs" fill="{ink_muted}">less</text>'
    ]
    for i, fill in enumerate(levels):
        lx = legend_x + i * 15
        legend_svg.append(
            f'<rect x="{lx}" y="{legend_y}" width="11" height="11" rx="3" fill="{fill}" stroke="{cell_stroke[i]}" stroke-width="0.7"/>'
        )
    legend_svg.append(
        f'<text x="{legend_x + 5 * 15 + 4}" y="{legend_y + 8.6}" class="mono-xs" fill="{ink_muted}">more</text>'
    )

    # Scalloped lace border along the bottom of the card
    lace_dots = []
    for x in range(28, 840, 18):
        lace_dots.append(f'<circle cx="{x}" cy="260" r="2.2" fill="{lace_color}"/>')
        if (x // 18) % 2 == 0:
            lace_dots.append(f'<circle cx="{x + 9}" cy="256.5" r="1.15" fill="{accent_soft}" opacity="0.75"/>')

    # Decorative floating lotus petals
    petals_svg = f"""
      <g class="petal-a" opacity="{0.65 if is_dark else 0.78}">
        <ellipse cx="798" cy="66" rx="5.5" ry="2.6" transform="rotate(-24 798 66)" fill="{accent_soft}"/>
      </g>
      <g class="petal-b" opacity="{0.55 if is_dark else 0.72}">
        <ellipse cx="56" cy="232" rx="4.8" ry="2.3" transform="rotate(18 56 232)" fill="{accent_soft}"/>
      </g>
      <g class="twinkle" style="animation-delay:0.8s">
        <path d="M824 226 l1.4 4.2 l4.2 1.4 l-4.2 1.4 l-1.4 4.2 l-1.4 -4.2 l-4.2 -1.4 l4.2 -1.4 z" fill="{accent}" opacity="0.75"/>
      </g>
      <g class="twinkle" style="animation-delay:1.9s">
        <path d="M36 68 l1.1 3.3 l3.3 1.1 l-3.3 1.1 l-1.1 3.3 l-1.1 -3.3 l-3.3 -1.1 l3.3 -1.1 z" fill="{yellow}" opacity="0.7"/>
      </g>
    """

    # Mini lotus blossom icon on top left
    lotus_icon = f"""
      <g transform="translate(26, 23)">
        <ellipse cx="0" cy="4" rx="8.5" ry="3.2" fill="{levels[2]}" opacity="0.7"/>
        <path d="M0 -7 C3 -3 3.5 1 0 4 C-3.5 1 -3 -3 0 -7 Z" fill="{accent}"/>
        <path d="M-1.5 3.5 C-5.5 2 -8.5 -1.5 -7.5 -4.5 C-4 -3.5 -2 -1 -1.5 3.5 Z" fill="{accent_soft}"/>
        <path d="M1.5 3.5 C5.5 2 8.5 -1.5 7.5 -4.5 C4 -3.5 2 -1 1.5 3.5 Z" fill="{accent_soft}"/>
        <circle cx="0" cy="0.2" r="1.15" fill="#FFF8DC"/>
      </g>
    """

    # Updated timestamp
    updated = dt.datetime.now(dt.timezone.utc).strftime("%b %d")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="274" viewBox="0 0 860 274" role="img" aria-label="Anshu's GitHub contribution garden: {total} contributions in the last year">
  <defs>
    <linearGradient id="cg-bg-{theme}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg_top}"/>
      <stop offset="100%" stop-color="{bg_bot}"/>
    </linearGradient>
    <radialGradient id="cg-glow-{theme}" cx="86%" cy="20%" r="36%">
      <stop offset="0%" stop-color="{glow_color}" stop-opacity="{0.20 if is_dark else 0.34}"/>
      <stop offset="100%" stop-color="{glow_color}" stop-opacity="0"/>
    </radialGradient>
    <pattern id="cg-dots-{theme}" width="14" height="14" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="0.85" fill="{dot_pattern}" opacity="{0.36 if is_dark else 0.55}"/>
    </pattern>
    <style>
      .serif-title {{ font-family: "Palatino Linotype", "Book Antiqua", Georgia, serif; font-style: italic; font-size: 16.5px; letter-spacing: 0.4px; }}
      .mono {{ font-family: ui-monospace, "Cascadia Code", "SFMono-Regular", Menlo, Consolas, "Courier New", monospace; font-size: 11px; }}
      .mono-sm {{ font-family: ui-monospace, "Cascadia Code", "SFMono-Regular", Menlo, Consolas, "Courier New", monospace; font-size: 10.2px; }}
      .mono-xs {{ font-family: ui-monospace, "Cascadia Code", "SFMono-Regular", Menlo, Consolas, "Courier New", monospace; font-size: 9.2px; }}
      .twinkle {{ animation: twinkle 3.2s ease-in-out infinite; }}
      .petal-a {{ animation: driftA 6.5s ease-in-out infinite; transform-origin: 798px 66px; }}
      .petal-b {{ animation: driftB 7.2s ease-in-out infinite; transform-origin: 56px 232px; }}
      @keyframes twinkle {{
        0%, 100% {{ opacity: 0.32; }}
        50% {{ opacity: 1; }}
      }}
      @keyframes driftA {{
        0%, 100% {{ transform: translate(0px, 0px) rotate(0deg); }}
        50% {{ transform: translate(-8px, 6px) rotate(-14deg); }}
      }}
      @keyframes driftB {{
        0%, 100% {{ transform: translate(0px, 0px) rotate(0deg); }}
        50% {{ transform: translate(7px, -5px) rotate(12deg); }}
      }}
      @media (prefers-reduced-motion: reduce) {{
        .twinkle, .petal-a, .petal-b {{ animation: none; }}
      }}
    </style>
  </defs>

  <!-- Outer window frame -->
  <rect x="4" y="4" width="852" height="266" rx="18" fill="url(#cg-bg-{theme})" stroke="{panel_stroke}" stroke-width="1.3"/>
  <rect x="4" y="4" width="852" height="266" rx="18" fill="url(#cg-dots-{theme})"/>
  <rect x="4" y="4" width="852" height="266" rx="18" fill="url(#cg-glow-{theme})"/>

  <!-- Top Y2K chrome bar -->
  <path d="M4 22 Q4 4 22 4 L838 4 Q856 4 856 22 L856 42 L4 42 Z" fill="{bar_fill}"/>
  <line x1="4" y1="42" x2="856" y2="42" stroke="{bar_stroke}" stroke-width="1"/>

  {lotus_icon}
  <text x="44" y="28.5" class="serif-title" fill="{ink}">contribution garden</text>
  <text x="193" y="27.5" class="mono-sm" fill="{ink_muted}">//  last 365 days  ·  synced {updated}</text>

  <!-- Mini window control dots -->
  <circle cx="808" cy="23" r="4.5" fill="{accent_soft}" stroke="{accent}" stroke-width="0.7" opacity="0.9"/>
  <circle cx="823" cy="23" r="4.5" fill="{levels[2]}" stroke="{levels[3]}" stroke-width="0.7" opacity="0.9"/>
  <circle cx="838" cy="23" r="4.5" fill="{yellow}" opacity="0.85"/>

  <!-- Stat pill bar -->
  <g transform="translate(26, 52)">
    <rect x="0" y="0" width="144" height="23" rx="11.5" fill="{pill_bg}" stroke="{pill_stroke}" stroke-width="1"/>
    <circle cx="13" cy="11.5" r="3.4" fill="{accent}"/>
    <text x="23" y="15.2" class="mono-sm" fill="{ink}"><tspan font-weight="600">{total}</tspan> blooms / yr</text>

    <rect x="154" y="0" width="132" height="23" rx="11.5" fill="{pill_bg}" stroke="{pill_stroke}" stroke-width="1"/>
    <circle cx="167" cy="11.5" r="3.4" fill="{levels[3]}"/>
    <text x="177" y="15.2" class="mono-sm" fill="{ink}"><tspan font-weight="600">{active}</tspan> active days</text>

    <rect x="296" y="0" width="136" height="23" rx="11.5" fill="{pill_bg}" stroke="{pill_stroke}" stroke-width="1"/>
    <circle cx="309" cy="11.5" r="3.4" fill="{yellow}"/>
    <text x="319" y="15.2" class="mono-sm" fill="{ink}">best streak <tspan font-weight="600">{longest}d</tspan></text>

    <rect x="442" y="0" width="122" height="23" rx="11.5" fill="{pill_bg}" stroke="{pill_stroke}" stroke-width="1"/>
    <text x="454" y="15.2" class="mono-sm" fill="{ink_soft}">current <tspan font-weight="600" fill="{ink}">{current}d</tspan>  ✧</text>

    <text x="808" y="15.2" text-anchor="end" class="mono-sm" fill="{accent}">₍^. .^₎⟆  ₊˚⊹</text>
  </g>

  <!-- Inner pond panel -->
  <rect x="22" y="82" width="816" height="130" rx="13" fill="{panel_fill}" stroke="{bar_stroke}" stroke-width="1" opacity="{0.92 if is_dark else 0.94}"/>

  <!-- Month & weekday labels -->
  {"".join(month_labels_svg)}
  {"".join(day_labels_svg)}

  <!-- Contribution tiles -->
  {"".join(cells_svg)}
  {"".join(sparkles_svg)}

  <!-- Footer kaomoji note & legend -->
  <text x="28" y="233" class="mono-sm" fill="{ink_soft}">(｡･ω･｡)  every tiny square is a late-night idea blooming into code  ♡</text>
  {"".join(legend_svg)}

  {petals_svg}

  <!-- Heart-lace inspired bottom dot trim -->
  <g>{"".join(lace_dots)}</g>
</svg>
"""


def build_light_aero_svg(days: list[dict]) -> str:
    """Render an 860x280 Y2K Pink Frutiger Aero lotus-pond contribution garden SVG."""
    total, active, longest, current = compute_stats(days)

    levels = ["#F4EDF2", "#CCF1F8", "#8CE0EE", "#F6A5C7", "#EC5C96"]
    cell_stroke = ["#E7DBE3", "#9ADAE8", "#58C2D6", "#E680AE", "#D4427D"]

    first_date = dt.date.fromisoformat(days[0]["date"])
    lead_pad = (first_date.weekday() + 1) % 7
    grid: list[dict | None] = [None] * lead_pad + list(days)
    num_weeks = (len(grid) + 6) // 7
    if num_weeks > 53:
        grid = grid[(num_weeks - 53) * 7 :]
        num_weeks = 53

    cell = 11.5
    gap = 3.0
    step = cell + gap
    grid_w = num_weeks * step - gap
    grid_x = round((860 - grid_w) / 2 + 12, 1)
    grid_y = 102.0

    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    month_labels_svg = []
    last_month = None
    last_label_x = -999.0
    for w in range(num_weeks):
        col_day = next((grid[w * 7 + r] for r in range(7) if w * 7 + r < len(grid) and grid[w * 7 + r]), None)
        if not col_day:
            continue
        m = int(col_day["date"][5:7])
        d_num = int(col_day["date"][8:10])
        if m != last_month and (w == 0 or d_num <= 14):
            lx = grid_x + w * step
            if lx - last_label_x >= 32:
                month_labels_svg.append(
                    f'<text x="{lx:.1f}" y="{grid_y - 9:.1f}" class="mono-xs" fill="#9A7288">{month_names[m - 1]}</text>'
                )
                last_label_x = lx
            last_month = m

    day_labels_svg = [
        f'<text x="{grid_x - 14:.1f}" y="{grid_y + row_idx * step + 8.8:.1f}" text-anchor="end" class="mono-xs" fill="#9A7288">{lbl}</text>'
        for row_idx, lbl in [(1, "M"), (3, "W"), (5, "F")]
    ]

    cells_svg = []
    sparkles_svg = []
    for idx, item in enumerate(grid):
        if item is None:
            continue
        w = idx // 7
        r = idx % 7
        lvl = item["level"]
        cx = grid_x + w * step
        cy = grid_y + r * step
        tip = html.escape(f'{item["date"]}: {item["count"]} contribution{"s" if item["count"] != 1 else ""}')
        cells_svg.append(
            f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="3.6" '
            f'fill="{levels[lvl]}" stroke="{cell_stroke[lvl]}" stroke-width="0.7"><title>{tip}</title></rect>'
        )
        # Iconic Frutiger Aero glossy top sheen on every active gel tile
        if lvl >= 1:
            cells_svg.append(
                f'<rect x="{cx + 1.4:.1f}" y="{cy + 1.1:.1f}" width="{cell - 2.8:.1f}" height="3.2" rx="1.6" '
                f'fill="#FFFFFF" opacity="0.68" pointer-events="none"/>'
            )
        if lvl == 4:
            sx = cx + cell / 2
            sy = cy + cell / 2 + 0.5
            sparkles_svg.append(
                f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="1.65" fill="#FFFFFF" class="twinkle" style="animation-delay:{(idx % 7) * 0.4:.1f}s"/>'
            )

    legend_x = 696
    legend_y = 229
    legend_svg = [
        f'<text x="{legend_x - 8}" y="{legend_y + 8.6}" text-anchor="end" class="mono-xs" fill="#9A7288">less</text>'
    ]
    for i, fill in enumerate(levels):
        lx = legend_x + i * 15
        legend_svg.append(
            f'<rect x="{lx}" y="{legend_y}" width="11.2" height="11.2" rx="3.4" fill="{fill}" stroke="{cell_stroke[i]}" stroke-width="0.7"/>'
        )
        if i >= 1:
            legend_svg.append(
                f'<rect x="{lx + 1.4}" y="{legend_y + 1.2}" width="8.4" height="2.8" rx="1.4" fill="#FFFFFF" opacity="0.68"/>'
            )
    legend_svg.append(
        f'<text x="{legend_x + 5 * 15 + 4}" y="{legend_y + 8.6}" class="mono-xs" fill="#9A7288">more</text>'
    )

    def orb(cx: float, cy: float, r: float, top: str, bot: str, stroke: str) -> str:
        return (
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{bot}" stroke="{stroke}" stroke-width="0.7"/>'
            f'<ellipse cx="{cx:.1f}" cy="{cy - r * 0.2:.1f}" rx="{r * 0.84:.1f}" ry="{r * 0.66:.1f}" fill="{top}" opacity="0.72"/>'
            f'<ellipse cx="{cx:.1f}" cy="{cy - r * 0.44:.1f}" rx="{r * 0.56:.1f}" ry="{r * 0.26:.1f}" fill="#FFFFFF" opacity="0.9"/>'
        )

    def bubble(cx: float, cy: float, r: float, delay: float) -> str:
        return (
            f'<g class="drift" style="animation-delay:{delay:.1f}s">'
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="url(#lacg-bub)" stroke="url(#lacg-brim)" stroke-width="{max(0.75, r * 0.08):.2f}"/>'
            f'<ellipse cx="{cx - r * 0.3:.1f}" cy="{cy - r * 0.32:.1f}" rx="{r * 0.34:.1f}" ry="{r * 0.17:.1f}" transform="rotate(-32 {cx - r * 0.3:.1f} {cy - r * 0.32:.1f})" fill="#FFFFFF" opacity="0.9"/>'
            f'</g>'
        )

    updated = dt.datetime.now(dt.timezone.utc).strftime("%b %d")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="280" viewBox="0 0 860 280" role="img" aria-label="Anshu's GitHub contribution garden: {total} contributions in the last year">
  <defs>
    <linearGradient id="lacg-bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#FFF5FA"/>
      <stop offset="48%" stop-color="#FFEAF4"/>
      <stop offset="100%" stop-color="#E3F7FD"/>
    </linearGradient>
    <linearGradient id="lacg-bar" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="49%" stop-color="#FBE8F2"/>
      <stop offset="52%" stop-color="#F2CEE0"/>
      <stop offset="100%" stop-color="#FCEBF3"/>
    </linearGradient>
    <radialGradient id="lacg-bloom" cx="84%" cy="18%" r="36%">
      <stop offset="0%" stop-color="#FFA5C9" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="#FFA5C9" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="lacg-aqua" cx="14%" cy="84%" r="36%">
      <stop offset="0%" stop-color="#87E3F7" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#87E3F7" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="lacg-bub" cx="35%" cy="30%" r="72%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.82"/>
      <stop offset="52%" stop-color="#E6F8FF" stop-opacity="0.28"/>
      <stop offset="86%" stop-color="#FFD4E6" stop-opacity="0.46"/>
      <stop offset="100%" stop-color="#C9F1FF" stop-opacity="0.62"/>
    </radialGradient>
    <linearGradient id="lacg-brim" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.95"/>
      <stop offset="50%" stop-color="#F7A7C8" stop-opacity="0.72"/>
      <stop offset="100%" stop-color="#8FDFF2" stop-opacity="0.82"/>
    </linearGradient>
    <style>
      .serif-title {{ font-family: "Palatino Linotype", "Book Antiqua", Georgia, serif; font-style: italic; font-weight: 700; font-size: 16.5px; letter-spacing: 0.4px; }}
      .mono-sm {{ font-family: ui-monospace, "Cascadia Code", Menlo, Consolas, monospace; font-size: 10.2px; }}
      .mono-xs {{ font-family: ui-monospace, "Cascadia Code", Menlo, Consolas, monospace; font-size: 9.2px; }}
      .twinkle {{ animation: twinkle 3s ease-in-out infinite; }}
      .drift {{ animation: drift 5.8s ease-in-out infinite; }}
      @keyframes twinkle {{ 0%,100% {{ opacity: 0.42; }} 50% {{ opacity: 1; }} }}
      @keyframes drift {{ 0%,100% {{ transform: translateY(0px); }} 50% {{ transform: translateY(-4px); }} }}
      @media (prefers-reduced-motion: reduce) {{ .twinkle, .drift {{ animation: none; }} }}
    </style>
  </defs>

  <rect x="4" y="4" width="852" height="272" rx="22" fill="url(#lacg-bg)" stroke="#EBBCD1" stroke-width="1.4"/>
  <rect x="4" y="4" width="852" height="272" rx="22" fill="url(#lacg-bloom)"/>
  <rect x="4" y="4" width="852" height="272" rx="22" fill="url(#lacg-aqua)"/>
  <rect x="6" y="6" width="848" height="268" rx="20" fill="none" stroke="#FFFFFF" stroke-width="1.3" opacity="0.88"/>

  <!-- Glossy Aero top window bar -->
  <path d="M5 24 Q5 5 24 5 L836 5 Q855 5 855 24 L855 44 L5 44 Z" fill="url(#lacg-bar)"/>
  <line x1="5" y1="44" x2="855" y2="44" stroke="#E4B2C9" stroke-width="1"/>

  <!-- Mini lotus blossom icon -->
  <g transform="translate(26, 25)">
    <ellipse cx="0" cy="4.6" rx="9" ry="3.0" fill="#8CD9B9" opacity="0.8"/>
    <path d="M-1.4 4 C-6.5 2.4 -9 -1.6 -7 -5 C-3.6 -3.8 -1.8 -1 -1.4 4 Z" fill="#F6B1CC"/>
    <path d="M1.4 4 C6.5 2.4 9 -1.6 7 -5 C3.6 -3.8 1.8 -1 1.4 4 Z" fill="#F6B1CC"/>
    <path d="M0 -8 C3.4 -3.5 3.8 1 0 4.6 C-3.8 1 -3.4 -3.5 0 -8 Z" fill="#EC6E9F"/>
    <circle cx="0" cy="1.2" r="1.1" fill="#FFF4B8"/>
  </g>
  <text x="45" y="29.5" class="serif-title" fill="#462A3B">contribution garden</text>
  <text x="206" y="28.5" class="mono-sm" fill="#9A7288">//  lotus pond  ·  synced {updated}</text>

  {orb(804, 24.5, 5.2, "#FFC2DC", "#EA659C", "#D44D85")}
  {orb(821, 24.5, 5.2, "#C8F5FF", "#5FCBE8", "#48AECB")}
  {orb(838, 24.5, 5.2, "#D2FFEA", "#6ED2A8", "#51B48B")}

  <!-- Glossy Aero stat pills -->
  <g transform="translate(26, 54)">
    <rect x="0" y="0" width="144" height="24" rx="12" fill="#FFFFFF" stroke="#E8B8CE" stroke-width="1"/>
    <rect x="4" y="2" width="136" height="9" rx="4.5" fill="#FDF1F7" opacity="0.88"/>
    {orb(14, 12, 4.1, "#FFC2DC", "#EC5C96", "#FFFFFF")}
    <text x="25" y="15.7" class="mono-sm" fill="#3E2535"><tspan font-weight="700">{total}</tspan> blooms / yr</text>

    <rect x="154" y="0" width="134" height="24" rx="12" fill="#FFFFFF" stroke="#B6E1EE" stroke-width="1"/>
    <rect x="158" y="2" width="126" height="9" rx="4.5" fill="#EEF9FD" opacity="0.9"/>
    {orb(168, 12, 4.1, "#C8F5FF", "#5BC3DF", "#FFFFFF")}
    <text x="179" y="15.7" class="mono-sm" fill="#3E2535"><tspan font-weight="700">{active}</tspan> active days</text>

    <rect x="298" y="0" width="136" height="24" rx="12" fill="#FFFFFF" stroke="#BBE8D3" stroke-width="1"/>
    <rect x="302" y="2" width="128" height="9" rx="4.5" fill="#EDFBF4" opacity="0.9"/>
    {orb(312, 12, 4.1, "#D2FFEA", "#61C99F", "#FFFFFF")}
    <text x="323" y="15.7" class="mono-sm" fill="#3E2535">best streak <tspan font-weight="700">{longest}d</tspan></text>

    <rect x="444" y="0" width="120" height="24" rx="12" fill="#FFFFFF" stroke="#E0CEF5" stroke-width="1"/>
    <rect x="448" y="2" width="112" height="9" rx="4.5" fill="#F5EEFD" opacity="0.9"/>
    <text x="458" y="15.7" class="mono-sm" fill="#6E4B5E">current <tspan font-weight="700" fill="#3E2535">{current}d</tspan>  ✧</text>

    <text x="808" y="15.7" text-anchor="end" class="mono-sm" fill="#E35994">₍^. .^₎⟆  ₊˚⊹</text>
  </g>

  <!-- Frosted glass pond panel -->
  <rect x="22" y="86" width="816" height="131" rx="15" fill="#FFFFFF" stroke="#E8C2D5" stroke-width="1.1" opacity="0.93"/>
  <rect x="25" y="89" width="810" height="20" rx="10" fill="#F7FCFE" opacity="0.78"/>

  {"".join(month_labels_svg)}
  {"".join(day_labels_svg)}
  {"".join(cells_svg)}
  {"".join(sparkles_svg)}

  <!-- Floating iridescent bubbles & mini lotus accent -->
  {bubble(826, 233, 6.4, 0.4)}
  {bubble(796, 62, 6.0, 0.9)}
  <g transform="translate(36, 233) scale(0.76)">
    <ellipse cx="0" cy="6" rx="11" ry="3.4" fill="#8CD9B9" opacity="0.82"/>
    <path d="M-1.5 5 C-8 3 -11 -2 -8.5 -6.5 C-4.2 -4.8 -2 -1 -1.5 5 Z" fill="#F8B6D2"/>
    <path d="M1.5 5 C8 3 11 -2 8.5 -6.5 C4.2 -4.8 2 -1 1.5 5 Z" fill="#F8B6D2"/>
    <path d="M0 -9.5 C4 -4 4.2 1 0 5.5 C-4.2 1 -4 -4 0 -9.5 Z" fill="#EC659B"/>
    <circle cx="0" cy="1.5" r="1.2" fill="#FFF3B8"/>
  </g>

  <text x="54" y="238" class="mono-sm" fill="#6F4C5F">(｡･ω･｡)  every tiny droplet blooms into a lotus  ♡</text>
  {"".join(legend_svg)}

  <!-- Soft pearlescent bottom water-light trim -->
  <line x1="28" y1="262" x2="832" y2="262" stroke="#FFFFFF" stroke-width="1.3" opacity="0.85"/>
  <path d="M140 264 Q430 250 720 264" fill="none" stroke="#9EE4F5" stroke-width="1" opacity="0.52"/>
</svg>
"""


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    days = fetch_contributions(USERNAME)
    total, active, longest, current = compute_stats(days)
    print(f"Fetched {len(days)} days for {USERNAME}: total={total}, active={active}, longest={longest}d, current={current}d")
    for theme in ("light", "dark"):
        out = ASSETS_DIR / f"contributions-{theme}.svg"
        out.write_text(build_svg(days, theme), encoding="utf-8")
        print(f"Wrote {out}")


if __name__ == "__main__":
    main()
