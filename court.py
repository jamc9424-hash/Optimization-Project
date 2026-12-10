"""CU-themed half-court SVG with five player markers placed by role."""
from html import escape

GOLD, BLACK, DGRAY, LGRAY = "#CFB87C", "#000000", "#565A5C", "#A2A4A3"

# (x, y) floor spots on a 500 x 470 half court, basket at the top
SPOTS = {
    "top": (250, 345),
    "left_wing": (85, 255),
    "right_wing": (415, 255),
    "left_block": (160, 120),
    "right_block": (340, 120),
}


def _assign(lineup, roles):
    """Map players to floor spots: bigs on the blocks, a handler up top, everyone else on the wings."""
    spots = {}
    inside = sorted([p for p in lineup if roles[p]["big"]], key=lambda p: roles[p]["wing"])
    for slot, p in zip(["left_block", "right_block"], inside[:2]):
        spots[slot] = p
    handlers = [p for p in lineup if roles[p]["handler"] and p not in spots.values()]
    if handlers:
        spots["top"] = handlers[0]
    leftovers = [p for p in lineup if p not in spots.values()]
    for slot in ["top", "left_wing", "right_wing", "left_block", "right_block"]:
        if slot not in spots and leftovers:
            spots[slot] = leftovers.pop(0)
    return spots


def court_svg(lineup, roles, subtitle="", values=None, highlight=None, width=460):
    """lineup: list of player names; roles: {player: {"handler","wing","big"}};
    values: optional {player: number} shown under each name; highlight: players to mark."""
    values = values or {}
    highlight = set(highlight or [])
    spots = _assign(list(lineup), roles)
    planks = "".join(f'<line x1="0" y1="{y}" x2="500" y2="{y}" stroke="#b9854a" stroke-width="1" opacity=".35"/>'
                     for y in range(18, 470, 18))
    short = {"top": "TOP", "left_wing": "WING", "right_wing": "WING",
             "left_block": "POST", "right_block": "POST"}
    markers = []
    for slot, p in spots.items():
        x, y = SPOTS[slot]
        last = p.split()[-1]
        first = p.split()[0]
        ring = "#ffffff" if p in highlight else BLACK
        tag = short[slot] + (f" · {values[p]}" if p in values else "")
        markers.append(f"""
        <g>
          <circle cx="{x}" cy="{y}" r="36" fill="{GOLD}" stroke="{ring}" stroke-width="{5 if p in highlight else 3}"/>
          <text x="{x}" y="{y - 4}" text-anchor="middle" font-size="11" fill="{BLACK}">{escape(first[:10])}</text>
          <text x="{x}" y="{y + 12}" text-anchor="middle" font-size="{14 if len(last) <= 7 else 12}" fill="{BLACK}" font-weight="800">{escape(last[:10])}</text>
          <rect x="{x - 42}" y="{y + 41}" width="84" height="19" rx="9" fill="{BLACK}" stroke="{GOLD}" stroke-width="1"/>
          <text x="{x}" y="{y + 55}" text-anchor="middle" font-size="11" fill="{GOLD}" font-weight="700">{escape(tag)}</text>
        </g>""")
    svg = f"""
<svg viewBox="0 0 500 500" xmlns="http://www.w3.org/2000/svg" style="width:{width}px;max-width:100%;height:auto;display:block;margin:0 auto;font-family:Helvetica,Arial,sans-serif">
  <defs>
    <linearGradient id="wood" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#e2b177"/><stop offset="1" stop-color="#c98f52"/>
    </linearGradient>
  </defs>
  <rect x="0" y="0" width="500" height="470" fill="url(#wood)"/>
  {planks}
  <!-- painted key and baseline band in CU black -->
  <rect x="170" y="0" width="160" height="190" fill="{BLACK}"/>
  <text x="250" y="228" text-anchor="middle" font-size="13" letter-spacing="3" fill="{BLACK}" opacity=".5" font-weight="800">COLORADO</text>
  <!-- lines in gold -->
  <g stroke="{GOLD}" stroke-width="4" fill="none">
    <rect x="2" y="2" width="496" height="466"/>
    <rect x="170" y="0" width="160" height="190"/>
    <circle cx="250" cy="190" r="60"/>
    <line x1="30" y1="0" x2="30" y2="104"/><line x1="470" y1="0" x2="470" y2="104"/>
    <path d="M30 104 A226 226 0 0 0 470 104"/>
    <path d="M220 470 A30 30 0 0 1 280 470"/>
    <path d="M190 470 A60 60 0 0 1 310 470"/>
    <path d="M220 52 A30 30 0 0 0 280 52"/>
  </g>
  <line x1="220" y1="40" x2="280" y2="40" stroke="#ffffff" stroke-width="4"/>
  <circle cx="250" cy="52" r="10" fill="none" stroke="#ff7a1a" stroke-width="3"/>
  <text x="250" y="455" text-anchor="middle" font-size="24" letter-spacing="6" fill="{BLACK}" opacity=".5" font-weight="900">BUFFS</text>
  {''.join(markers)}
  <rect x="0" y="470" width="500" height="30" fill="{BLACK}"/>
  <text x="250" y="490" text-anchor="middle" font-size="14" fill="{GOLD}" font-weight="700">{escape(subtitle)}</text>
</svg>"""
    # one line, no indentation: Markdown would otherwise render indented lines as a code block
    return " ".join(line.strip() for line in svg.splitlines() if line.strip())
