"""
Python mirror of packages/design-core/src/geometry.ts. Keep these in sync, both
renderers must draw identical primitives from the same document.
"""
from __future__ import annotations

import math

from apps.calendars.engine import marks_for_year, month_grid, month_name, weekday_labels

from .text_layout import js_round, layout_text, measure_text

PT_TO_MM = 25.4 / 72
GRID_HEADER_RATIO = 0.14
GRID_LINE_WIDTH_MM = 0.2


def pt_to_mm(pt: float) -> float:
    return pt * PT_TO_MM


def rotated_size(width: float, height: float, rotate: int) -> tuple[float, float]:
    return (height, width) if rotate in (90, 270) else (width, height)


def compute_crop_rect(src_w: float, src_h: float, frame_w: float, frame_h: float, crop: dict) -> dict:
    zoom = max(1.0, float(crop.get("zoom", 1)))
    scale = max(frame_w / src_w, frame_h / src_h) * zoom
    width = min(src_w, frame_w / scale)
    height = min(src_h, frame_h / scale)
    pan_x = min(1.0, max(0.0, float(crop.get("panX", 0.5))))
    pan_y = min(1.0, max(0.0, float(crop.get("panY", 0.5))))
    return {"x": pan_x * (src_w - width), "y": pan_y * (src_h - height), "width": width, "height": height, "scale": scale}


def effective_dpi(src_w: float, src_h: float, frame_w_mm: float, frame_h_mm: float, crop: dict) -> int:
    rw, rh = rotated_size(src_w, src_h, int(crop.get("rotate", 0)))
    rect = compute_crop_rect(rw, rh, frame_w_mm, frame_h_mm, crop)
    return round(rect["width"] / (frame_w_mm / 25.4))


def resolve_text(el: dict, page: dict, document: dict) -> str:
    text = el.get("text", "")
    month = page.get("month") or 1
    locale = document["calendar"]["locale"]
    year = document["calendar"]["year"]
    binding = el.get("binding")
    if binding == "monthName":
        text = month_name(month, locale)
    elif binding == "monthNumber":
        text = f"{month:02d}"
    elif binding == "monthShort":
        text = month_name(month, locale, short=True)
    elif binding == "yearStart":
        text = str(year)[:2]
    elif binding == "yearEnd":
        text = str(year)[2:]
    elif binding == "year":
        text = str(year)
    elif binding == "monthYear":
        text = f"{month_name(month, locale)} {year}"
    return text.upper() if el.get("uppercase") else text


def compute_grid_primitives(el: dict, ctx: dict) -> list[dict]:
    s = el["style"]
    out: list[dict] = []
    weeks = month_grid(ctx["year"], el["month"], ctx["weekStart"])
    rows = len(weeks)
    header_h = el["height"] * GRID_HEADER_RATIO
    cell_w = el["width"] / 7
    cell_h = (el["height"] - header_h) / rows
    labels = weekday_labels(ctx["weekStart"], ctx["locale"], s["headerStyle"])
    order = [(i + ctx["weekStart"]) % 7 for i in range(7)]
    weekend = ctx["weekendDays"]

    if s.get("headerBackground"):
        out.append({"kind": "rect", "x": 0, "y": 0, "width": el["width"], "height": header_h, "fill": s["headerBackground"]})
    for c, label in enumerate(labels):
        out.append({"kind": "text", "x": c * cell_w, "y": 0, "width": cell_w, "height": header_h, "text": label, "fontFamily": s["fontFamily"],
                    "fontWeight": "bold", "fontSizePt": s["headerFontSize"],
                    "color": s["weekendColor"] if order[c] in weekend else s["headerColor"], "align": "center", "vAlign": "middle"})
    if s.get("gridLineColor"):
        for r in range(rows + 1):
            y = header_h + r * cell_h
            out.append({"kind": "line", "x1": 0, "y1": y, "x2": el["width"], "y2": y, "stroke": s["gridLineColor"], "strokeWidth": GRID_LINE_WIDTH_MM})
        for c in range(8 if s.get("gridLines") != "rows" else 0):
            x = c * cell_w
            out.append({"kind": "line", "x1": x, "y1": header_h, "x2": x, "y2": el["height"], "stroke": s["gridLineColor"], "strokeWidth": GRID_LINE_WIDTH_MM})

    event_marks = marks_for_year(ctx["year"], ctx["events"])
    holiday_marks: dict[str, list[dict]] = {}
    for h in ctx["holidays"]:
        holiday_marks.setdefault(h["date"], []).append(h)

    display = ctx.get("holidayDisplay") or {}
    show_names = display.get("showNames", True)
    highlight = display.get("highlight", True)

    def cell_labels(holidays: list[dict], events: list[dict]) -> list[dict]:
        out_labels = [{"text": h["name"], "color": (h.get("tone") or {}).get("label") or s["holidayColor"]} for h in holidays] if show_names else []
        return out_labels + [{"text": e["title"], "color": e["color"]} for e in events]

    # a month with any label reserves the label zone in every cell, so date numbers line up
    month_has_labels = any(
        cell is not None and any(l["text"].strip() for l in cell_labels(holiday_marks.get(cell.date, []), event_marks.get(cell.date, [])))
        for week in weeks for cell in week
    )

    for r, week in enumerate(weeks):
        for c, cell in enumerate(week):
            if cell is None:
                continue
            events = event_marks.get(cell.date, [])
            holidays = holiday_marks.get(cell.date, [])
            tone = holidays[0].get("tone") if holidays else None
            if holidays:
                base = tone["text"] if tone else s["holidayColor"]
            else:
                base = s["weekendColor"] if cell.weekday in weekend else s["textColor"]
            out.extend(layout_date_cell(
                x=c * cell_w, y=header_h + r * cell_h, width=cell_w, height=cell_h, day=cell.day, style=s,
                labels=cell_labels(holidays, events),
                event=events[0] if events else None,
                holiday=tone if (tone and highlight) else None,
                reserve_labels=bool(s.get("showEventLabels")) or month_has_labels,
                base_color=base,
            ))
    return out


# ---------------------------------------------------------------------------------------
# Masks & shapes, mirror of packages/design-core/src/geometry.ts (shapePolygon)
# ---------------------------------------------------------------------------------------

def regular_points(w: float, h: float, points: int, inner_ratio: float | None) -> list[float]:
    out: list[float] = []
    steps = points if inner_ratio is None else points * 2
    for i in range(steps):
        a = -math.pi / 2 + (i * 2 * math.pi) / steps
        r = inner_ratio if inner_ratio is not None and i % 2 == 1 else 1
        out += [w / 2 + math.cos(a) * r * w / 2, h / 2 + math.sin(a) * r * h / 2]
    return out


def shape_polygon(kind: str, w: float, h: float, sides: int = 6) -> list[float] | None:
    if kind == "triangle":
        return [w / 2, 0, w, h, 0, h]
    if kind == "diamond":
        return [w / 2, 0, w, h / 2, w / 2, h, 0, h / 2]
    if kind == "hexagon":
        return regular_points(w, h, 6, None)
    if kind == "polygon":
        return regular_points(w, h, max(3, min(24, sides)), None)
    if kind == "star":
        return regular_points(w, h, max(4, min(24, sides or 5)), 0.45)
    if kind == "arrow":
        shaft = h * 0.32
        head = min(w * 0.4, h)
        return [0, h / 2 - shaft / 2, w - head, h / 2 - shaft / 2, w - head, 0, w, h / 2, w - head, h, w - head, h / 2 + shaft / 2, 0, h / 2 + shaft / 2]
    if kind == "arch":
        r = min(w / 2, h)
        pts = [0.0, h]
        for i in range(33):
            a = math.pi + (i * math.pi) / 32
            pts += [w / 2 + math.cos(a) * (w / 2), r + math.sin(a) * r]
        pts += [w, h]
        return pts
    return None


# ---------------------------------------------------------------------------------------
# Date Cell Layout Engine, twin of layoutDateCell() in packages/design-core/src/geometry.ts
# ---------------------------------------------------------------------------------------
LABEL_LINE_HEIGHT = 1.15


SOFT_MARKER_TINT = 0.86

# Default holiday colours, mirror of HOLIDAY_TONES in geometry.ts
HOLIDAY_TONES = {
    "national": {"fill": "#FCE9E8", "border": "#E7B7B4", "text": "#A83232", "label": "#9E3434"},
    "kerala": {"fill": "#F0EDE4", "border": "#DDD3BD", "text": "#78633D", "label": "#78633D"},
}


def tint_color(hex_color: str, amount: float) -> str:
    """Pale tint of a colour (personal "soft" marker); Math.round semantics like the TS twin."""
    value = hex_color.strip().lstrip("#")
    if len(value) != 6 or any(ch not in "0123456789abcdefABCDEF" for ch in value):
        return hex_color
    n = int(value, 16)
    channels = [(n >> 16) & 255, (n >> 8) & 255, n & 255]
    return "#" + "".join(f"{js_round(ch + (255 - ch) * amount):02x}" for ch in channels).upper()


def layout_date_cell(*, x: float, y: float, width: float, height: float, day: int, style: dict, labels: list[dict],
                     event: dict | None, base_color: str, holiday: dict | None = None, reserve_labels: bool | None = None) -> list[dict]:
    s = style
    out: list[dict] = []
    pad = min(width, height) * 0.06
    inner_w = width - pad * 2
    inner_h = height - pad * 2
    items = [{"text": l["text"].strip(), "color": l["color"]} for l in labels]
    items = [l for l in items if l["text"]]
    # reserved in every cell of a labelled grid, so numbers line up whether or not a day has a label
    reserve = bool(s.get("showEventLabels")) if reserve_labels is None else bool(reserve_labels)
    show_label = reserve and len(items) > 0

    label_pt = s.get("labelFontSize") if s.get("labelFontSize") is not None else max(4, s["fontSize"] * 0.42)
    max_lines = s.get("labelMaxLines", 2)
    label_zone_h = min(max_lines * pt_to_mm(label_pt) * LABEL_LINE_HEIGHT, inner_h * 0.45) if reserve else 0

    gap = pad * 0.5 if reserve else 0
    zone_y = y + pad
    zone_h = inner_h - label_zone_h - gap
    day_text = str(day)
    num_pt = min(s["fontSize"], (zone_h * 0.78) / PT_TO_MM)
    while num_pt > 4 and measure_text("31", s["fontFamily"], num_pt, s["fontWeight"]) > inner_w * 0.8:
        num_pt -= 0.25
    num_pt = max(4, js_round(num_pt * 100) / 100)
    num_mm = pt_to_mm(num_pt)
    num_w = measure_text(day_text, s["fontFamily"], num_pt, s["fontWeight"])

    top_left = s["dayAlign"] == "topLeft"
    num_box_h = min(zone_h, num_mm * 1.35) if top_left else zone_h
    # one primary marker per date: a personal ring/fill wins over the holiday tile
    personal_marker = bool(event and event["marker"] != "dot")
    holiday_tile = holiday if (not personal_marker and holiday) else None
    has_ring = personal_marker or bool(holiday_tile)
    scale = min(1.6, max(0.6, s.get("markerScale") if s.get("markerScale") is not None else 1))
    max_r = max(0.5, min(num_box_h / 2 + pad * 0.5, width / 2 - pad * 0.5))
    r = min(max(num_mm, num_w) * 0.68 * scale, max_r)
    inset = max(pad, r - num_w / 2) if top_left and has_ring else pad
    num_box_x = x + inset
    marker_cx = num_box_x + num_w / 2 if top_left else x + width / 2
    marker_cy = max(zone_y + num_box_h / 2, y + r) if top_left and has_ring else zone_y + num_box_h / 2
    num_box_y = marker_cy - num_box_h / 2
    shape = s.get("markerShape") or "circle"

    def push_marker(fill, stroke, stroke_width):
        if shape == "circle":
            out.append({"kind": "circle", "cx": marker_cx, "cy": marker_cy, "r": r, "fill": fill, "stroke": stroke, "strokeWidth": stroke_width})
        else:
            out.append({"kind": "roundRect", "x": marker_cx - r, "y": marker_cy - r, "width": r * 2, "height": r * 2,
                        "radius": r * 0.38 if shape == "rounded" else r * 0.08, "fill": fill, "stroke": stroke, "strokeWidth": stroke_width})

    color = base_color
    if holiday_tile:
        push_marker(holiday_tile.get("fill"), holiday_tile.get("border"), 0.2 if holiday_tile.get("border") else 0)
        color = holiday_tile["text"]
    if event:
        m = event["marker"]
        if m == "dot":
            dot_r = max(0.35, num_mm * 0.12)
            out.append({"kind": "circle", "cx": marker_cx, "cy": min(marker_cy + num_mm * 0.62, num_box_y + num_box_h - dot_r), "r": dot_r,
                        "fill": event["color"], "stroke": None, "strokeWidth": 0})
        elif m == "fill":
            push_marker(event["color"], None, 0)
            color = s.get("markerTextColor") or "#FFFFFF"
        elif m == "soft":
            push_marker(tint_color(event["color"], SOFT_MARKER_TINT), None, 0)
            color = event["color"]
        else:
            push_marker(None, event["color"], 0.35)

    out.append({"kind": "text", "x": num_box_x if top_left else x, "y": num_box_y, "width": width - inset - pad if top_left else width, "height": num_box_h,
                "text": day_text, "fontFamily": s["fontFamily"], "fontWeight": s["fontWeight"], "fontSizePt": num_pt, "color": color,
                "align": "left" if top_left else "center", "vAlign": "middle"})

    if show_label and label_zone_h > 0:
        overflow = s.get("labelOverflow") or "shrink"
        top = y + height - pad - label_zone_h
        if len(items) == 1:
            fit = layout_text(items[0]["text"], width=inner_w, height=label_zone_h, font_family=s["fontFamily"], font_weight="normal",
                              size_pt=label_pt, min_size_pt=label_pt * 0.75, max_lines=max_lines, line_height=LABEL_LINE_HEIGHT,
                              overflow=overflow)
            rows = [{"text": line, "color": items[0]["color"]} for line in fit["lines"]]
            size_pt = fit["sizePt"]
            pitch = fit["lineHeightMm"]
        else:
            # several names: one row each in its own colour; the last row carries any names left over
            n = min(len(items), max_lines)
            groups = items[: n - 1] + [{"text": " · ".join(l["text"] for l in items[n - 1:]), "color": items[n - 1]["color"]}]
            row_h = label_zone_h / n
            start_pt = max(1, min(label_pt, math.floor((row_h / (PT_TO_MM * LABEL_LINE_HEIGHT)) * 4) / 4))

            def row(text, size, minimum):
                return layout_text(text, width=inner_w, height=row_h, font_family=s["fontFamily"], font_weight="normal", size_pt=size,
                                   min_size_pt=minimum, max_lines=1, line_height=LABEL_LINE_HEIGHT, overflow=overflow)

            size_pt = min(row(g["text"], start_pt, min(start_pt, label_pt * 0.75))["sizePt"] for g in groups)
            fits = [row(g["text"], size_pt, size_pt) for g in groups]
            rows = [{"text": (f["lines"][0] if f["lines"] else ""), "color": groups[i]["color"]} for i, f in enumerate(fits)]
            pitch = row_h
        for i, line in enumerate(rows):
            out.append({"kind": "text", "x": x + pad, "y": top + i * pitch, "width": inner_w, "height": pitch,
                        "text": line["text"], "fontFamily": s["fontFamily"], "fontWeight": "normal", "fontSizePt": size_pt, "color": line["color"],
                        "align": "left" if top_left else "center", "vAlign": "middle"})
    return out
