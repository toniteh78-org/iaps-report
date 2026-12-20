import io
import os
from datetime import date as ddate

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

import core
from i18n import T

FONTS = os.path.join(os.path.dirname(__file__), "fonts")
pdfmetrics.registerFont(TTFont("Sans", os.path.join(FONTS, "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("SansB", os.path.join(FONTS, "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("SerifB", os.path.join(FONTS, "DejaVuSerif-Bold.ttf")))

INK, MUTED, TEAL = HexColor("#14282E"), HexColor("#4F6166"), HexColor("#0E7C7B")
CREAM, MINT, LINE = HexColor("#F5F2EC"), HexColor("#E3F1EC"), HexColor("#E0DACD")
Z_LOW, Z_OK, Z_HIGH, Z_VHIGH = HexColor("#D64545"), HexColor("#1F9D78"), HexColor("#F0A34A"), HexColor("#E3703A")
W, H = A4
M = 36
CW = W - 2 * M


class Fmt:
    def __init__(self, lang, unit):
        self.lang, self.unit = lang, unit
        self.dec = "." if lang == "en" else ","

    def num(self, x, d=1):
        if x is None:
            return "–"
        return f"{x:.{d}f}".replace(".", self.dec)

    def glu(self, mgdl, d=None):
        if mgdl is None:
            return "–"
        v = core.to_unit(mgdl, self.unit)
        return self.num(v, 1 if self.unit == "mmol" else 0)

    def day(self, iso_date):
        d = ddate.fromisoformat(iso_date)
        if self.lang == "en":
            return d.strftime("%d %b").lstrip("0")
        if self.lang == "de":
            return f"{d.day:02d}.{d.month:02d}."
        return f"{d.day}.{d.month}."

    def full(self, iso_date):
        d = ddate.fromisoformat(iso_date)
        if self.lang == "en":
            return d.strftime("%d %b %Y").lstrip("0")
        if self.lang == "de":
            return f"{d.day:02d}.{d.month:02d}.{d.year}"
        return f"{d.day}.{d.month}.{d.year}"


def unit_label(unit):
    return "mmol/L" if unit == "mmol" else "mg/dL"


def curve(path, pts, move=True):
    """Catmull-Rom spline through pts as bezier segments."""
    if move:
        path.moveTo(*pts[0])
    else:
        path.lineTo(*pts[0])
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < n else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6.0, p1[1] + (p2[1] - p0[1]) / 6.0)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6.0, p2[1] - (p3[1] - p1[1]) / 6.0)
        path.curveTo(c1[0], c1[1], c2[0], c2[1], p2[0], p2[1])


def render(rep, settings, lang, unit):
    t = T.get(lang, T["bg"])
    f = Fmt(lang, unit)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(t["title"])
    c.setAuthor("iAPS Report")
    state = {"page": 1}

    def header(first):
        y = H - M
        if first:
            cx, cy = M + 18, y - 18
            c.setStrokeColor(TEAL)
            c.setLineWidth(3.2)
            c.circle(cx, cy, 15, stroke=1, fill=0)
            c.setStrokeColor(INK)
            c.setLineWidth(1.6)
            p = c.beginPath()
            p.moveTo(cx - 11, cy - 1)
            for dx, dy in ((-6, -1), (-2, 8), (3, -9), (7, 2), (12, 2)):
                p.lineTo(cx + dx, cy + dy)
            c.drawPath(p, stroke=1, fill=0)
            c.setFillColor(INK)
            c.setFont("SerifB", 20)
            c.drawString(M + 46, y - 16, t["title"])
            c.setFont("Sans", 9)
            c.setFillColor(MUTED)
            c.drawString(M + 46, y - 31, f'{t["period"]}: {f.full(rep["from"])} – {f.full(rep["to"])}')
            c.setFont("Sans", 8.5)
            c.drawRightString(W - M, y - 12, f'{t["name"]}: {settings.get("name") or "[ … ]"}')
            c.drawRightString(W - M, y - 25, f'{t["dob"]}: {settings.get("dob") or "[ … ]"}')
            c.setStrokeColor(TEAL)
            c.setLineWidth(2)
            c.line(M, y - 42, W - M, y - 42)
            return y - 58
        c.setFillColor(INK)
        c.setFont("SansB", 9)
        c.drawString(M, H - M - 8, t["title"])
        c.setFillColor(MUTED)
        c.setFont("Sans", 9)
        c.drawRightString(W - M, H - M - 8, f'{f.full(rep["from"])} – {f.full(rep["to"])}')
        c.setStrokeColor(TEAL)
        c.setLineWidth(1)
        c.line(M, H - M - 14, W - M, H - M - 14)
        return H - M - 30

    def footer():
        c.setFont("Sans", 7)
        c.setFillColor(MUTED)
        c.drawString(M, 22, t["disclaimer"])
        c.drawRightString(W - M, 22, f'{t["page"]} {state["page"]}')

    y = header(True)

    # KPI row
    ul = unit_label(unit)
    kpis = [
        (t["tir"] + " " + f.glu(rep["low"]) + "–" + f.glu(rep["high"]), f'{rep["zones"]["range"]:.0f}%' if rep["has_data"] else "–", "", MINT),
        (t["avg"], f.glu(rep["mean"]), ul, CREAM),
        (t["gmi_short"], (f.num(rep["gmi"]) + "%") if rep["gmi"] else "–", "", CREAM),
        (t["insulin_day"], f.num(rep["insulin_day"]), t["u_ins"], CREAM),
        (t["carbs_day"], f.num(rep["carbs_day"], 0), t["u_carb"], CREAM),
    ]
    gap = 7
    bw = (CW - 4 * gap) / 5
    bh = 58
    for i, (lab, val, unit_s, bg) in enumerate(kpis):
        x = M + i * (bw + gap)
        c.setFillColor(bg)
        c.roundRect(x, y - bh, bw, bh, 7, stroke=0, fill=1)
        c.setFillColor(MUTED)
        c.setFont("Sans", 6.6)
        words, line, lines = lab.split(), "", []
        for w_ in words:
            test = (line + " " + w_).strip()
            if pdfmetrics.stringWidth(test, "Sans", 6.6) > bw - 12:
                lines.append(line)
                line = w_
            else:
                line = test
        lines.append(line)
        for j, ln in enumerate(lines[:2]):
            c.drawString(x + 6, y - 11 - j * 8, ln)
        c.setFillColor(INK)
        c.setFont("SerifB", 15)
        c.drawString(x + 6, y - 46, val)
        if unit_s:
            vw = pdfmetrics.stringWidth(val, "SerifB", 15)
            c.setFont("Sans", 7)
            c.setFillColor(MUTED)
            c.drawString(x + 9 + vw, y - 46, unit_s)
    y -= bh + 16

    # zone bar
    z = rep["zones"]
    parts = [(z["low"], Z_LOW, t["low"]), (z["range"], Z_OK, t["in_range"]), (z["high"], Z_HIGH, t["high"]), (z["vhigh"], Z_VHIGH, t["very_high"])]
    c.setFillColor(LINE)
    c.roundRect(M, y - 12, CW, 12, 6, stroke=0, fill=1)
    if rep["has_data"]:
        x = M
        c.saveState()
        p = c.beginPath()
        p.roundRect(M, y - 12, CW, 12, 6)
        c.clipPath(p, stroke=0, fill=0)
        for v, col, _ in parts:
            wv = CW * v / 100.0
            if wv > 0:
                c.setFillColor(col)
                c.rect(x, y - 12, max(wv - 1.2, 0.5), 12, stroke=0, fill=1)
                x += wv
        c.restoreState()
    lx = M
    c.setFont("Sans", 8)
    for v, col, lab in parts:
        c.setFillColor(col)
        c.roundRect(lx, y - 25, 7, 7, 2, stroke=0, fill=1)
        c.setFillColor(INK)
        s = f"{lab} {v:.0f}%"
        c.drawString(lx + 11, y - 24.5, s)
        lx += 11 + pdfmetrics.stringWidth(s, "Sans", 8) + 16
    y -= 44

    # AGP
    c.setFillColor(INK)
    c.setFont("SansB", 10)
    c.drawString(M, y, f'{t["typical_day"]} ({t["median_range"]})')
    y -= 8
    ch = 120
    cx0, cx1 = M + 28, W - M
    cy0, cy1 = y - ch - 4, y - 4
    agp = [b for b in rep["agp"] if b["p50"] is not None]
    if len(agp) >= 6:
        vmax = max(max(b["p90"] for b in agp), rep["high"] + 20, 250 if rep["zones"]["vhigh"] > 0 else 0)
        vmax = ((int(vmax) // 50) + 1) * 50
        vmin = 40

        def X(h):
            return cx0 + (cx1 - cx0) * h / 24.0

        def Y(v):
            return cy0 + (cy1 - cy0) * (v - vmin) / (vmax - vmin)

        c.setFillColor(MINT)
        c.rect(cx0, Y(rep["low"]), cx1 - cx0, Y(rep["high"]) - Y(rep["low"]), stroke=0, fill=1)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.5)
        c.line(cx0, cy0, cx1, cy0)
        c.setFont("Sans", 7)
        c.setFillColor(MUTED)
        for v in (rep["low"], rep["high"]):
            c.drawRightString(cx0 - 4, Y(v) - 2.5, f.glu(v))
        for hh in (0, 6, 12, 18, 24):
            c.drawCentredString(X(hh), cy0 - 10, str(hh))
        for lo, hi, alpha in (("p10", "p90", 0.14), ("p25", "p75", 0.26)):
            top = [(X(b["h"] + 0.25), Y(b[hi])) for b in agp]
            bot = [(X(b["h"] + 0.25), Y(b[lo])) for b in agp][::-1]
            p = c.beginPath()
            curve(p, top, True)
            curve(p, bot, False)
            p.close()
            c.setFillColor(TEAL)
            c.setFillAlpha(alpha)
            c.drawPath(p, stroke=0, fill=1)
            c.setFillAlpha(1)
        med = [(X(b["h"] + 0.25), Y(b["p50"])) for b in agp]
        p = c.beginPath()
        curve(p, med, True)
        c.setStrokeColor(TEAL)
        c.setLineWidth(1.8)
        c.drawPath(p, stroke=1, fill=0)
    else:
        c.setFillColor(MUTED)
        c.setFont("Sans", 9)
        c.drawString(M, y - 40, t["no_data"])
    y = cy0 - 24

    # coverage line
    c.setFillColor(MUTED)
    c.setFont("Sans", 7.6)
    bits = [f'{t["coverage"]}: {rep["coverage"]:.0f}% ({rep["readings"]} {t["readings"]})']
    if rep["sd"] is not None:
        bits.append(f'{t["sd"]}: {f.glu(rep["sd"])} {ul}')
        bits.append(f'{t["cv"]}: {rep["cv"]:.0f}%')
    if rep["loop_pct"] is not None:
        bits.append(f'{t["loop"]}: {rep["loop_pct"]:.0f}%')
    c.drawString(M, y, "  ·  ".join(bits))
    y -= 8
    c.drawString(M, y - 4, t["no_data_note"] + "  " + t["basal_note"])
    y -= 34

    # table
    cols = [0.12, 0.13, 0.15, 0.15, 0.17, 0.13, 0.15]
    heads = [t["date"], t["carbs_g"], t["bolus_u"], t["basal_u"], f'{t["mean"]} {ul}', t["in_range"], t["coverage"]]
    xs = [M]
    for cw in cols:
        xs.append(xs[-1] + CW * cw)

    def table_head(yy):
        c.setFillColor(INK)
        c.setFont("SansB", 8.5)
        c.drawString(M, yy + 8, t["daily_values"])
        yy -= 6
        c.setFont("SansB", 7.4)
        c.setFillColor(MUTED)
        for i, h_ in enumerate(heads):
            c.drawString(xs[i] + 2, yy - 8, h_)
        c.setStrokeColor(INK)
        c.setLineWidth(1)
        c.line(M, yy - 12, W - M, yy - 12)
        return yy - 12

    y = table_head(y)
    rh = 17
    for d in rep["daily"]:
        if y - rh < 44:
            footer()
            c.showPage()
            state["page"] += 1
            y = header(False)
            y = table_head(y)
        y -= rh
        nodata = d["coverage"] < 10
        c.setFillColor(INK if not nodata else MUTED)
        c.setFont("SansB", 8)
        c.drawString(xs[0] + 2, y + 5, f.day(d["date"]))
        c.setFont("Sans", 8)
        vals = [
            f.num(d["carbs"], 0) if d["has_carbs"] else "–",
            f.num(d["bolus"]) if d["has_ins"] else "–",
            f.num(d["basal"]) if d["has_ins"] else "–",
            f.glu(d["avg"]) if not nodata else t["no_data"],
            f'{d["tir"]:.0f}%' if not nodata else "–",
            f'{d["coverage"]:.0f}%',
        ]
        for i, v in enumerate(vals, start=1):
            c.drawString(xs[i] + 2, y + 5, v)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.5)
        c.line(M, y, W - M, y)
    footer()
    c.save()
    return buf.getvalue()
