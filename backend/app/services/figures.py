"""
Data-driven figures for questions.

A figure is stored as an editable spec (JSON) and rendered to SVG from that spec, so
the picture is always drawn from the same numbers the question states. Supported
specs:
  {"type": "graph",   "nodes": [...], "edges": [{"from","to","weight"}], "directed": bool}
  {"type": "scatter", "points": [[x, y], ...], "x_label", "y_label", "line": [m, c]?}
  {"type": "line",    "series": [{"name", "points": [[x, y], ...]}], "x_label", "y_label"}
  {"type": "bar",     "labels": [...], "values": [...], "y_label"}
  {"type": "table",   "columns": [...], "rows": [[...], ...]}
  {"type": "flow",    "steps": ["A", "B", ...]}             block diagram, left to right
                      (a step written as "P" or "Q" is a blank the student must identify)
Every spec may carry a "title". Faculty can edit the spec and re-render.
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List

FONT = "font-family=\"Arial, Helvetica, sans-serif\""
INK, MUTED, GRID, ACCENT = "#1e293b", "#64748b", "#e2e8f0", "#2563eb"


def _esc(s: Any) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _frame(w: int, h: int, title: str, body: str) -> str:
    t = f'<text x="16" y="22" {FONT} font-size="13" font-weight="700" fill="{INK}">{_esc(title)}</text>' if title else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%" height="{h}" '
            f'class="smartqp-diagram smartqp-figure"><rect width="{w}" height="{h}" fill="#ffffff" stroke="{GRID}"/>{t}{body}</svg>')


def _nice_ticks(lo: float, hi: float, n: int = 5) -> List[float]:
    if hi <= lo:
        hi = lo + 1
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = min((s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw), default=raw)
    start = math.floor(lo / step) * step
    ticks, v = [], start
    while v <= hi + step * 0.5 and len(ticks) < 12:
        ticks.append(round(v, 6))
        v += step
    return ticks


def _fmt(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


def render_graph(spec: Dict[str, Any]) -> str:
    nodes = [str(n) for n in spec.get("nodes", [])]
    edges = spec.get("edges", [])
    directed = bool(spec.get("directed"))
    w, h = 560, 320
    cx, cy, r = w / 2, h / 2 + 12, min(w, h) / 2 - 50
    pos = {n: (cx + r * math.cos(2 * math.pi * i / max(1, len(nodes)) - math.pi / 2),
               cy + r * math.sin(2 * math.pi * i / max(1, len(nodes)) - math.pi / 2)) for i, n in enumerate(nodes)}
    body = ['<defs><marker id="fgArrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path d="M0 1 L9 5 L0 9z" fill="{MUTED}"/></marker></defs>']
    for e in edges:
        a, b = str(e.get("from")), str(e.get("to"))
        if a not in pos or b not in pos:
            continue
        (x1, y1), (x2, y2) = pos[a], pos[b]
        d = math.hypot(x2 - x1, y2 - y1) or 1
        ux, uy = (x2 - x1) / d, (y2 - y1) / d
        sx, sy, ex, ey = x1 + ux * 20, y1 + uy * 20, x2 - ux * 22, y2 - uy * 22
        mk = ' marker-end="url(#fgArrow)"' if directed else ""
        body.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{MUTED}" stroke-width="1.8"{mk}/>')
        if e.get("weight") is not None:
            mx, my = (x1 + x2) / 2 - uy * 10, (y1 + y2) / 2 + ux * 10
            body.append(f'<rect x="{mx - 11:.1f}" y="{my - 9:.1f}" width="22" height="16" rx="3" fill="#ffffff" stroke="{GRID}"/>'
                        f'<text x="{mx:.1f}" y="{my + 3:.1f}" {FONT} font-size="11" font-weight="700" fill="{INK}" '
                        f'text-anchor="middle">{_esc(e["weight"])}</text>')
    for n, (x, y) in pos.items():
        body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="18" fill="#eff6ff" stroke="{ACCENT}" stroke-width="2"/>'
                    f'<text x="{x:.1f}" y="{y + 4:.1f}" {FONT} font-size="13" font-weight="700" fill="{INK}" text-anchor="middle">{_esc(n)}</text>')
    return _frame(w, h, spec.get("title", ""), "".join(body))


def _axes_plot(spec: Dict[str, Any], series: List[Dict[str, Any]], scatter: bool) -> str:
    w, h = 560, 320
    L, R, T, B = 60, 20, 40, 50
    xs = [p[0] for s in series for p in s["points"]] or [0, 1]
    ys = [p[1] for s in series for p in s["points"]] or [0, 1]
    xt, yt = _nice_ticks(min(xs + [0]), max(xs)), _nice_ticks(min(ys + [0]), max(ys))
    x0, x1, y0, y1 = xt[0], xt[-1], yt[0], yt[-1]
    X = lambda v: L + (v - x0) / ((x1 - x0) or 1) * (w - L - R)
    Y = lambda v: h - B - (v - y0) / ((y1 - y0) or 1) * (h - T - B)
    body = []
    for v in yt:
        body.append(f'<line x1="{L}" y1="{Y(v):.1f}" x2="{w - R}" y2="{Y(v):.1f}" stroke="{GRID}"/>'
                    f'<text x="{L - 6}" y="{Y(v) + 4:.1f}" {FONT} font-size="10" fill="{MUTED}" text-anchor="end">{_fmt(v)}</text>')
    for v in xt:
        body.append(f'<text x="{X(v):.1f}" y="{h - B + 16}" {FONT} font-size="10" fill="{MUTED}" text-anchor="middle">{_fmt(v)}</text>')
    body.append(f'<line x1="{L}" y1="{h - B}" x2="{w - R}" y2="{h - B}" stroke="{INK}"/><line x1="{L}" y1="{T}" x2="{L}" y2="{h - B}" stroke="{INK}"/>')
    body.append(f'<text x="{(L + w - R) / 2}" y="{h - 12}" {FONT} font-size="11" fill="{INK}" text-anchor="middle">{_esc(spec.get("x_label", "x"))}</text>')
    body.append(f'<text transform="translate(16 {(T + h - B) / 2}) rotate(-90)" {FONT} font-size="11" fill="{INK}" text-anchor="middle">{_esc(spec.get("y_label", "y"))}</text>')
    palette = [ACCENT, "#ea580c", "#16a34a", "#9333ea"]
    for i, s in enumerate(series):
        col = palette[i % len(palette)]
        pts = sorted(s["points"], key=lambda p: p[0])
        if scatter:
            body += [f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="4.5" fill="{col}"/>' for x, y in pts]
        else:
            body.append('<polyline fill="none" stroke="%s" stroke-width="2.2" points="%s"/>'
                        % (col, " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in pts)))
        if s.get("name") and len(series) > 1:
            body.append(f'<rect x="{w - R - 130}" y="{T + i * 16 - 8}" width="10" height="10" fill="{col}"/>'
                        f'<text x="{w - R - 115}" y="{T + i * 16 + 1}" {FONT} font-size="10" fill="{INK}">{_esc(s["name"])}</text>')
    if spec.get("line") and scatter:
        m, c = spec["line"]
        body.append(f'<line x1="{X(x0):.1f}" y1="{Y(m * x0 + c):.1f}" x2="{X(x1):.1f}" y2="{Y(m * x1 + c):.1f}" stroke="#ea580c" stroke-dasharray="5 4"/>')
    return _frame(w, h, spec.get("title", ""), "".join(body))


def render_bar(spec: Dict[str, Any]) -> str:
    labels, values = spec.get("labels", []), [float(v) for v in spec.get("values", [])]
    w, h, L, B, T = 560, 300, 60, 50, 40
    top = _nice_ticks(0, max(values or [1]))[-1] or 1
    bw = (w - L - 20) / max(1, len(values))
    body = [f'<line x1="{L}" y1="{h - B}" x2="{w - 20}" y2="{h - B}" stroke="{INK}"/>']
    for i, (lab, v) in enumerate(zip(labels, values)):
        bh = v / top * (h - T - B)
        x = L + i * bw + bw * 0.15
        body.append(f'<rect x="{x:.1f}" y="{h - B - bh:.1f}" width="{bw * 0.7:.1f}" height="{bh:.1f}" fill="{ACCENT}"/>'
                    f'<text x="{x + bw * 0.35:.1f}" y="{h - B - bh - 4:.1f}" {FONT} font-size="10" fill="{INK}" text-anchor="middle">{_fmt(v)}</text>'
                    f'<text x="{x + bw * 0.35:.1f}" y="{h - B + 16}" {FONT} font-size="10" fill="{MUTED}" text-anchor="middle">{_esc(lab)}</text>')
    return _frame(w, h, spec.get("title", ""), "".join(body))


def render_table(spec: Dict[str, Any]) -> str:
    cols, rows = spec.get("columns", []), spec.get("rows", [])
    ncol = max([len(cols)] + [len(r) for r in rows]) or 1
    cw = max(80, min(170, 540 // ncol))
    rh, top = 26, 36
    w = cw * ncol + 20
    h = top + rh * (len(rows) + (1 if cols else 0)) + 14
    body, y = [], top
    if cols:
        for j, c in enumerate(cols):
            body.append(f'<rect x="{10 + j * cw}" y="{y}" width="{cw}" height="{rh}" fill="#f1f5f9" stroke="{MUTED}"/>'
                        f'<text x="{10 + j * cw + cw / 2}" y="{y + 17}" {FONT} font-size="11" font-weight="700" fill="{INK}" text-anchor="middle">{_esc(c)}</text>')
        y += rh
    for r in rows:
        for j in range(ncol):
            v = r[j] if j < len(r) else ""
            body.append(f'<rect x="{10 + j * cw}" y="{y}" width="{cw}" height="{rh}" fill="#ffffff" stroke="{MUTED}"/>'
                        f'<text x="{10 + j * cw + cw / 2}" y="{y + 17}" {FONT} font-size="11" fill="{INK}" text-anchor="middle">{_esc(v)}</text>')
        y += rh
    return _frame(w, h, spec.get("title", ""), "".join(body))


def render_flow(spec: Dict[str, Any]) -> str:
    steps = [str(x) for x in spec.get("steps", [])][:12]
    per_row = 4 if len(steps) > 5 else max(1, len(steps))
    bw, bh, gap = 118, 50, 26
    rows = [steps[i:i + per_row] for i in range(0, len(steps), per_row)]
    w = per_row * bw + (per_row - 1) * gap + 40
    h = 46 + len(rows) * (bh + 34)
    body = ['<defs><marker id="flArrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path d="M0 1 L9 5 L0 9z" fill="{MUTED}"/></marker></defs>']
    pos = []
    for r, row in enumerate(rows):
        for c, label in enumerate(row):
            x, y = 20 + c * (bw + gap), 40 + r * (bh + 34)
            pos.append((x, y))
            blank = bool(re.fullmatch(r"[A-Z]|\?", label.strip()))
            fill = "#fff7ed" if blank else "#eff6ff"
            stroke = "#ea580c" if blank else ACCENT
            body.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.8"'
                        f'{" stroke-dasharray=\"5 3\"" if blank else ""}/>')
            words, lines, cur = label.split(), [], ""
            for wd in words:
                if len(cur) + len(wd) + 1 > 16 and cur:
                    lines.append(cur)
                    cur = wd
                else:
                    cur = (cur + " " + wd).strip()
            lines.append(cur)
            lines = lines[:3]
            for k, ln in enumerate(lines):
                ty = y + bh / 2 + 4 + (k - (len(lines) - 1) / 2) * 13
                body.append(f'<text x="{x + bw / 2}" y="{ty:.1f}" {FONT} font-size="{15 if blank else 11}" '
                            f'font-weight="{700 if blank else 600}" fill="{INK}" text-anchor="middle">{_esc(ln)}</text>')
    for k in range(len(pos) - 1):
        (x1, y1), (x2, y2) = pos[k], pos[k + 1]
        if y1 == y2:
            body.append(f'<line x1="{x1 + bw}" y1="{y1 + bh / 2}" x2="{x2 - 2}" y2="{y2 + bh / 2}" stroke="{MUTED}" stroke-width="1.8" marker-end="url(#flArrow)"/>')
        else:   # wrap to the next row
            body.append(f'<path d="M{x1 + bw / 2} {y1 + bh} V{y1 + bh + 17} H{x2 + bw / 2} V{y2 - 2}" fill="none" stroke="{MUTED}" '
                        f'stroke-width="1.8" marker-end="url(#flArrow)"/>')
    return _frame(w, h, spec.get("title", ""), "".join(body))


def validate_spec(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Cleans a faculty-edited spec (types, sizes) so it can always be rendered; raises ValueError if unusable."""
    if not isinstance(spec, dict):
        raise ValueError("figure must be an object")
    t = spec.get("type")
    out: Dict[str, Any] = {"type": t, "title": str(spec.get("title") or "")[:120]}
    num = lambda v: float(v) if not isinstance(v, bool) and str(v).strip() not in ("", "None") else 0.0
    if t == "graph":
        nodes = [str(n)[:30] for n in spec.get("nodes", []) if str(n).strip()][:16]
        edges = []
        for e in spec.get("edges", [])[:40]:
            a, b = str(e.get("from", "")), str(e.get("to", ""))
            if a in nodes and b in nodes:
                w = e.get("weight")
                edges.append({"from": a, "to": b, "weight": (None if w in (None, "") else (int(num(w)) if float(num(w)).is_integer() else num(w)))})
        out.update(nodes=nodes, edges=edges, directed=bool(spec.get("directed")))
    elif t in ("scatter",):
        out.update(points=[[num(p[0]), num(p[1])] for p in spec.get("points", [])[:200] if len(p) >= 2],
                   x_label=str(spec.get("x_label") or "x")[:40], y_label=str(spec.get("y_label") or "y")[:40])
    elif t == "line":
        out.update(series=[{"name": str(sr.get("name") or "")[:30], "points": [[num(p[0]), num(p[1])] for p in sr.get("points", [])[:200] if len(p) >= 2]}
                           for sr in spec.get("series", [])[:6]],
                   x_label=str(spec.get("x_label") or "x")[:40], y_label=str(spec.get("y_label") or "y")[:40])
    elif t == "bar":
        labels = [str(x)[:20] for x in spec.get("labels", [])][:30]
        values = [num(v) for v in spec.get("values", [])][:len(labels)]
        out.update(labels=labels[:len(values)], values=values, y_label=str(spec.get("y_label") or "")[:40])
    elif t in ("table", "matrix"):
        out.update(type="table", columns=[str(c)[:30] for c in spec.get("columns", [])][:12],
                   rows=[[str(v)[:30] for v in r][:12] for r in spec.get("rows", [])][:30])
    elif t == "flow":
        out.update(steps=[str(x)[:40] for x in spec.get("steps", []) if str(x).strip()][:12])
    else:
        raise ValueError(f"unsupported figure type {t!r}")
    render_figure(out)   # raises if still empty
    return out


def render_figure(spec: Dict[str, Any]) -> str:
    """SVG for a figure spec; raises ValueError for an unknown or empty spec."""
    if not isinstance(spec, dict):
        raise ValueError("figure spec must be an object")
    t = spec.get("type")
    if t == "graph" and spec.get("nodes"):
        return render_graph(spec)
    if t == "scatter" and spec.get("points"):
        return _axes_plot(spec, [{"name": spec.get("name", ""), "points": spec["points"]}], True)
    if t == "line" and spec.get("series"):
        return _axes_plot(spec, spec["series"], False)
    if t == "bar" and spec.get("values"):
        return render_bar(spec)
    if t in ("table", "matrix") and spec.get("rows"):
        return render_table(spec)
    if t == "flow" and spec.get("steps"):
        return render_flow(spec)
    raise ValueError(f"unsupported figure spec type {t!r}")
