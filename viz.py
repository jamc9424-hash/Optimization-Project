"""CU-themed HTML rotation heatmap (easier to read than a styled dataframe)."""
from html import escape

import pandas as pd

GOLD, BLACK, DGRAY, LGRAY = "#CFB87C", "#000000", "#565A5C", "#A2A4A3"


def _clock(s: int) -> str:
    k = (s - 1) % 5
    return f"{20 - 4 * k}–{16 - 4 * k}"


def rotation_html(plan: pd.DataFrame, roster: pd.DataFrame, base: pd.DataFrame | None = None,
                  current: int = 1, caps: dict | None = None, closing_stints: int = 2,
                  stint_minutes: int = 4) -> str:
    """Rows = players (most minutes first), columns = 10 stints split into halves.
    Gold = on the floor; gray = already played; IN/OUT = changed vs. `base`."""
    n = len(plan.columns)
    half = n // 2
    pos = roster.set_index("player")["position"].to_dict()
    mins = plan.sum(axis=1) * stint_minutes
    order = mins.sort_values(ascending=False, kind="stable").index
    max_min = max(40, max(caps.values()) if caps else 40)

    css = f"""
<style>
.rot {{border-collapse:separate;border-spacing:3px;width:100%;table-layout:fixed;font-family:Helvetica,Arial,sans-serif;font-size:13px}}
.rot th {{color:{GOLD};font-weight:700;padding:4px 2px;text-align:center;font-size:12px}}
.rot th.half {{background:{BLACK};border-bottom:2px solid {GOLD};font-size:13px;letter-spacing:1px}}
.rot th.close {{color:#fff}}
.rot td {{height:26px;text-align:center;border-radius:5px}}
.rot td.name {{text-align:left;color:#f2f2f2;white-space:nowrap;padding-right:8px;font-weight:600}}
.rot td.name span {{display:inline-block;width:20px;color:{BLACK};background:{LGRAY};border-radius:3px;
   text-align:center;font-size:11px;margin-right:6px}}
.rot td.on {{background:{GOLD}}}
.rot td.off {{background:#1e1e1e}}
.rot td.pon {{background:{DGRAY}}}
.rot td.poff {{background:#141414}}
.rot td.in {{background:#fff;color:{BLACK};font-weight:800;font-size:10px;box-shadow:inset 0 0 0 2px {GOLD}}}
.rot td.out {{background:#6b1d1d;color:#fff;font-weight:800;font-size:10px}}
.rot td.gap {{width:10px;background:transparent}}
.rot td.bar {{text-align:left;width:150px}}
.rot .barbg {{background:#1e1e1e;border-radius:4px;height:16px;position:relative}}
.rot .barfg {{background:{GOLD};height:16px;border-radius:4px}}
.rot .cap {{position:absolute;top:-2px;width:2px;height:20px;background:#fff}}
.rot .bartxt {{color:#f2f2f2;font-size:12px;margin-left:6px}}
.rot tr.sum td {{color:{LGRAY};font-size:11px}}
.legend {{font-family:Helvetica,Arial,sans-serif}}
.legend span {{display:inline-block;width:14px;height:14px;border-radius:3px;vertical-align:middle;margin:0 4px 0 12px}}
</style>"""
    hdr1 = ('<tr><th></th>'
            f'<th class="half" colspan="{half}">1ST HALF</th><th></th>'
            f'<th class="half" colspan="{n - half}">2ND HALF</th><th>MINUTES</th></tr>')
    cells = ""
    for s in plan.columns:
        cls = "close" if s > n - closing_stints else ""
        star = " ★" if s > n - closing_stints else ""
        cells += f'<th class="{cls}">{_clock(s)}{star}</th>'
        if s == half:
            cells += "<th></th>"
    hdr2 = f"<tr><th style='text-align:left'>Player</th>{cells}<th></th></tr>"

    rows = ""
    for p in order:
        tds = f'<td class="name"><span>{escape(str(pos.get(p, "")))}</span>{escape(p)}</td>'
        for s in plan.columns:
            on = int(plan.at[p, s]) == 1
            if s < current:
                cls, txt = ("pon" if on else "poff"), ""
            elif base is not None and int(base.at[p, s]) != int(plan.at[p, s]):
                cls, txt = ("in", "IN") if on else ("out", "OUT")
            else:
                cls, txt = ("on" if on else "off"), ""
            tds += f'<td class="{cls}">{txt}</td>'
            if s == half:
                tds += '<td class="gap"></td>'
        m = int(mins[p])
        cap_mark = ""
        if caps is not None and p in caps:
            cap_mark = f'<div class="cap" style="left:{min(100, 100 * caps[p] / max_min):.0f}%"></div>'
        tds += (f'<td class="bar"><div style="display:flex;align-items:center"><div class="barbg" style="flex:1">'
                f'<div class="barfg" style="width:{100 * m / max_min:.0f}%"></div>{cap_mark}</div>'
                f'<span class="bartxt">{m}</span></div></td>')
        rows += f"<tr>{tds}</tr>"

    legend = (f'<div class="legend" style="color:#ccc;font-size:12px;margin-top:6px">'
              f'<span style="background:{GOLD}"></span>on floor'
              f'<span style="background:{DGRAY}"></span>already played'
              + (f'<span style="background:#fff;box-shadow:inset 0 0 0 2px {GOLD}"></span>IN = new vs. plan'
                 f'<span style="background:#6b1d1d"></span>OUT = removed' if base is not None else "")
              + f' &nbsp; ★ = closing stints (weighted more) &nbsp; │ white tick = minutes cap</div>')
    cols = ('<colgroup><col style="width:190px">' + '<col>' * half + '<col style="width:10px">'
            + '<col>' * (n - half) + '<col style="width:150px"></colgroup>')
    out = f'{css}<table class="rot">{cols}{hdr1}{hdr2}{rows}</table>{legend}'
    return " ".join(line.strip() for line in out.splitlines() if line.strip())


def grouped_hbar_spec(cat: str, val: str, group: str, order: list, groups: list, colors: list,
                      height: int = 360, fmt: str = ".0f", title: str | None = None) -> dict:
    """Vega-Lite spec: horizontal bars, one row per `cat`, bars within a row per `group`."""
    spec = {
        "width": "container",
        "height": height,
        "mark": {"type": "bar", "cornerRadiusEnd": 3, "tooltip": True},
        "encoding": {
            "y": {"field": cat, "type": "nominal", "sort": order, "title": None,
                  "axis": {"labelLimit": 220, "labelFontSize": 12}},
            "x": {"field": val, "type": "quantitative", "title": val},
            "yOffset": {"field": group, "sort": groups},
            "color": {"field": group, "type": "nominal",
                      "scale": {"domain": groups, "range": colors},
                      "legend": {"orient": "top", "title": None}},
        },
        "layer": None,
    }
    spec.pop("layer")
    if title:
        spec["title"] = title
    return spec


def single_hbar_spec(cat: str, val: str, order: list, colors: dict, height: int = 220) -> dict:
    """Vega-Lite spec: one horizontal bar per category, color by category, value labels."""
    return {
        "width": "container",
        "height": height,
        "encoding": {
            "y": {"field": cat, "type": "nominal", "sort": order, "title": None,
                  "axis": {"labelLimit": 260, "labelFontSize": 12}},
            "x": {"field": val, "type": "quantitative", "title": val, "scale": {"zero": False}},
        },
        "layer": [
            {"mark": {"type": "bar", "cornerRadiusEnd": 3, "tooltip": True},
             "encoding": {"color": {"field": cat, "type": "nominal", "legend": None,
                                    "scale": {"domain": list(colors), "range": list(colors.values())}}}},
            {"mark": {"type": "text", "align": "left", "dx": 4, "color": "#f2f2f2", "fontWeight": "bold"},
             "encoding": {"text": {"field": val, "type": "quantitative", "format": ".1f"}}},
        ],
    }
