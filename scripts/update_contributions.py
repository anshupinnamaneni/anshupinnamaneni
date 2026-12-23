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

    if is_dark:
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
    else:
        bg_top = "#FAFDF9"
        bg_bot = "#EEF7EF"
        panel_fill = "#FFFFFF"
        panel_stroke = "#BFD5C2"
        bar_fill = "#E9F4EA"
        bar_stroke = "#C6DEC9"
        ink = "#38443B"
        ink_soft = "#5F7564"
        ink_muted = "#8FA493"
        accent = "#E47A9A"
        accent_soft = "#F6CAD6"
        yellow = "#C5A852"
        pill_bg = "#F9FBF8"
        pill_stroke = "#CEE0D0"
        lace_color = "#E3EFE4"
        # Soft cream -> Mint -> Matcha -> Sage -> Lotus pink peak
        levels = ["#F2F2EA", "#D6ECD8", "#A9D9A3", "#76AF98", "#F28CA6"]
        cell_stroke = ["#E4E5DB", "#C0DFC3", "#8FC988", "#5E9881", "#E27190"]
        gloss_opacity = "0.48"
        glow_color = "#F6CAD6"
        dot_pattern = "#D9E7DA"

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
