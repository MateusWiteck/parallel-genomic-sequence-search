"""Figuras (diagramas e graficos) e leitura dos resultados usados por gerar_relatorio.py."""
import argparse
import csv
import math
import statistics
from collections import defaultdict
from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing, Group, Line, Polygon, Rect, String, Circle
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
SCALING_CSV = ROOT / "benchmarks/assignment-scaling.csv"
FIXTURES_CSV = ROOT / "benchmarks/all_tests/results.csv"


# ---------------------------------------------------------------- fontes
def registra_fontes():
    candidatos = [
        ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/ariali.ttf", "C:/Windows/Fonts/consola.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
    ]
    for reg, bold, ital, mono in candidatos:
        if all(Path(p).exists() for p in (reg, bold, ital, mono)):
            pdfmetrics.registerFont(TTFont("Sans", reg))
            pdfmetrics.registerFont(TTFont("Sans-Bold", bold))
            pdfmetrics.registerFont(TTFont("Sans-Italic", ital))
            pdfmetrics.registerFont(TTFont("Mono", mono))
            registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans-Italic", boldItalic="Sans-Bold")
            return "Sans", "Sans-Bold", "Sans-Italic", "Mono"
    return "Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Courier"


FN, FB, FI, FM = registra_fontes()

# ---------------------------------------------------------------- estilo
INK = colors.HexColor("#1F2937")
MUTED = colors.HexColor("#5B6472")
GRID = colors.HexColor("#E3E6EA")
KIND = {
    "io": (colors.HexColor("#FFF4DC"), colors.HexColor("#B7791F"), "Leitura / E-S (sequencial)"),
    "seq": (colors.HexColor("#E8EDF5"), colors.HexColor("#4A5A75"), "Processamento sequencial"),
    "par": (colors.HexColor("#DDF3E3"), colors.HexColor("#25784A"), "Paralelo (OpenMP)"),
}
base = ParagraphStyle("b", fontName=FN, fontSize=10, leading=14, textColor=INK, alignment=TA_JUSTIFY, spaceAfter=6)
small = ParagraphStyle("s", parent=base, fontSize=8.5, leading=11, alignment=0, spaceAfter=0)
cap = ParagraphStyle("c", parent=base, fontSize=8.5, leading=11, textColor=MUTED, alignment=TA_CENTER, spaceAfter=10)
h1 = ParagraphStyle("h1", parent=base, keepWithNext=1, fontName=FB, fontSize=15, leading=19, spaceBefore=6, spaceAfter=8, alignment=0)
h2 = ParagraphStyle("h2", parent=base, keepWithNext=1, fontName=FB, fontSize=11.5, leading=15, spaceBefore=8, spaceAfter=4, alignment=0)
pergunta = ParagraphStyle("q", parent=base, fontName=FI, fontSize=9.5, leading=13, textColor=MUTED, leftIndent=10,
                          borderColor=colors.HexColor("#C9CED6"), borderWidth=0, borderPadding=0, spaceAfter=8)
titulo = ParagraphStyle("t", parent=base, fontName=FB, fontSize=22, leading=27, alignment=0, spaceAfter=4)
sub = ParagraphStyle("st", parent=base, fontSize=11, leading=15, textColor=MUTED, alignment=0, spaceAfter=14)
bullet = ParagraphStyle("bl", parent=base, leftIndent=14, bulletIndent=3, spaceAfter=3)
nota = ParagraphStyle("fn", parent=small, fontSize=7.5, textColor=MUTED, spaceBefore=3, spaceAfter=8)
W = A4[0] - 4 * cm


def P(t, s=base):
    return Paragraph(t, s)


def B(t):
    return Paragraph(t, bullet, bulletText="•")


def code(t):
    return f'<font name="{FM}" size="9">{t}</font>'


def num(v, casas=3):
    return f"{v:.{casas}f}".replace(".", ",")


def callout(texto, cor="#B7791F", fundo="#FFF8E8"):
    t = Table([[Paragraph(texto, ParagraphStyle("co", parent=small, fontSize=8.8, leading=12))]], colWidths=[W])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(fundo)),
                           ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(cor)),
                           ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t


def tabela(data, colw, extra=None, fs=8.5, zebra=True):
    rows = [[Paragraph(str(c), ParagraphStyle("tc", parent=small, fontSize=fs, leading=fs + 2.5,
                                              fontName=FB if r == 0 else FN)) for c in row] for r, row in enumerate(data)]
    t = Table(rows, colWidths=colw, repeatRows=1)
    st = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK),
          ("LINEBELOW", (0, -1), (-1, -1), 0.5, MUTED),
          ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if zebra:
        st += [("BACKGROUND", (0, r), (-1, r), colors.HexColor("#F6F7F9")) for r in range(2, len(data), 2)]
    t.setStyle(TableStyle(st + (extra or [])))
    return t


# ---------------------------------------------------------------- diagramas
def text_w(t, font, size):
    return pdfmetrics.stringWidth(t, font, size)


def box(g, x, y, w, h, kind, title, lines=(), n=None, tsize=9, lsize=7.6):
    fill, stroke, _ = KIND[kind]
    g.add(Rect(x, y, w, h, rx=5, ry=5, fillColor=fill, strokeColor=stroke, strokeWidth=1.1))
    total = tsize + len(lines) * (lsize + 2.2)
    ty = y + h / 2 + total / 2 - tsize + 1
    g.add(String(x + w / 2, ty, title, fontName=FB, fontSize=tsize, fillColor=INK, textAnchor="middle"))
    for i, ln in enumerate(lines):
        g.add(String(x + w / 2, ty - (i + 1) * (lsize + 2.2) - 1, ln, fontName=FN, fontSize=lsize, fillColor=MUTED, textAnchor="middle"))
    if n is not None:
        r = 8
        g.add(Rect(x - 2 * r - 6, y + h / 2 - r, 2 * r, 2 * r, rx=r, ry=r, fillColor=stroke, strokeColor=stroke))
        g.add(String(x - r - 6, y + h / 2 - 3.2, str(n), fontName=FB, fontSize=8.5, fillColor=colors.white, textAnchor="middle"))


def arrow(g, x1, y1, x2, y2, col=MUTED, w=1):
    g.add(Line(x1, y1, x2, y2, strokeColor=col, strokeWidth=w))
    a = math.atan2(y2 - y1, x2 - x1)
    L, s = 6, 0.45
    g.add(Polygon([x2, y2, x2 - L * math.cos(a - s), y2 - L * math.sin(a - s), x2 - L * math.cos(a + s), y2 - L * math.sin(a + s)],
                  fillColor=col, strokeColor=col, strokeWidth=0.5))


def legenda_cores():
    d = Drawing(W, 22)
    x = 0
    for k in ("io", "seq", "par"):
        fill, stroke, lab = KIND[k]
        d.add(Rect(x, 5, 16, 12, rx=3, ry=3, fillColor=fill, strokeColor=stroke))
        d.add(String(x + 22, 7.5, lab, fontName=FN, fontSize=8.5, fillColor=INK))
        x += 22 + text_w(lab, FN, 8.5) + 22
    return d


def fluxo(steps, bw=340, bh=40, gap=14, side=None):
    heights = [s.get("h", 124 if s.get("par") else bh) for s in steps]
    H = sum(heights) + gap * (len(steps) - 1) + 10
    d = Drawing(W, H)
    cx = W / 2 + 10
    y = H - 4
    centers = []
    for i, s in enumerate(steps):
        h = heights[i]
        top, bot = y, y - h
        if s.get("par"):
            pw = W - 40
            px = cx - pw / 2
            _, stroke, _ = KIND["par"]
            d.add(Rect(px, bot, pw, h, rx=7, ry=7, fillColor=colors.HexColor("#F3FBF5"), strokeColor=stroke, strokeWidth=1.2, strokeDashArray=[4, 3]))
            d.add(String(px + 10, top - 14, s["title"], fontName=FB, fontSize=9, fillColor=stroke))
            d.add(String(px + pw - 10, top - 14, s.get("tag", ""), fontName=FM, fontSize=8, fillColor=stroke, textAnchor="end"))
            r = 8
            d.add(Rect(px - 2 * r - 6, bot + h / 2 - r, 2 * r, 2 * r, rx=r, ry=r, fillColor=stroke, strokeColor=stroke))
            d.add(String(px - r - 6, bot + h / 2 - 3.2, str(s["n"]), fontName=FB, fontSize=8.5, fillColor=colors.white, textAnchor="middle"))
            lanes = s["lanes"]
            nl = len(lanes)
            lg = 10
            lw = (pw - 20 - lg * (nl - 1)) / nl
            lh = h - 58
            ly = bot + 22
            fy, jy = top - 22, bot + 12
            d.add(Line(px + 10 + lw / 2, fy, px + 10 + (nl - 1) * (lw + lg) + lw / 2, fy, strokeColor=stroke, strokeWidth=2))
            d.add(Line(px + 10 + lw / 2, jy, px + 10 + (nl - 1) * (lw + lg) + lw / 2, jy, strokeColor=stroke, strokeWidth=2))
            for j, (lt, ll) in enumerate(lanes):
                lx = px + 10 + j * (lw + lg)
                arrow(d, lx + lw / 2, fy, lx + lw / 2, ly + lh, stroke)
                box(d, lx, ly, lw, lh, "par", lt, ll, tsize=8.3, lsize=7)
                d.add(Line(lx + lw / 2, ly, lx + lw / 2, jy, strokeColor=stroke, strokeWidth=1))
            d.add(String(px + pw - 10, bot + 3, s.get("join", "barreira implícita (join)"), fontName=FI, fontSize=7.5, fillColor=stroke, textAnchor="end"))
        else:
            box(d, cx - bw / 2, bot, bw, h, s["kind"], s["title"], s.get("lines", ()), s.get("n"))
        centers.append((top, bot))
        if i > 0:
            arrow(d, cx, centers[i - 1][1], cx, top)
        y = bot - gap
    for a, b, lab in side or []:
        xr = cx + bw / 2
        ya = sum(centers[a]) / 2
        yb = sum(centers[b]) / 2
        xo = xr + 26
        d.add(Line(xr, ya, xo, ya, strokeColor=MUTED, strokeWidth=1, strokeDashArray=[3, 2]))
        d.add(Line(xo, ya, xo, yb, strokeColor=MUTED, strokeWidth=1, strokeDashArray=[3, 2]))
        arrow(d, xo, yb, xr, yb)
        g = Group(String(0, 0, lab, fontName=FI, fontSize=7.5, fillColor=MUTED, textAnchor="middle"))
        g.translate(xo + 9, (ya + yb) / 2)
        g.rotate(90)
        d.add(g)
    return d


def figura_fronteiras():
    """Duas situacoes dos testes adicionais na fronteira entre o bloco da thread 0 e o da thread 1."""
    d = Drawing(W, 196)
    lh, x0, lw = 15, 70, 300
    t0 = colors.HexColor("#DDF3E3")
    t1 = colors.HexColor("#E3ECFA")
    red = colors.HexColor("#B42318")

    def painel(ox, titulo_p, linhas, corte_y_idx, corte_x, ocorr, nota_txt):
        top = 178
        d.add(String(ox, top + 6, titulo_p, fontName=FB, fontSize=8.5, fillColor=INK))
        for i, (rot, txt, dono) in enumerate(linhas):
            y = top - (i + 1) * (lh + 3)
            d.add(String(ox + 26, y + 4, rot, fontName=FN, fontSize=7, fillColor=MUTED, textAnchor="end"))
            d.add(Rect(ox + 30, y, 190, lh, fillColor=t0 if dono == 0 else t1, strokeColor=None))
            d.add(String(ox + 34, y + 4, txt, fontName=FM, fontSize=6.6, fillColor=INK))
            if i in ocorr:
                d.add(Rect(ox + 30, y, 190, lh, fillColor=None, strokeColor=colors.HexColor("#25784A"), strokeWidth=1.4))
        yc = top - (corte_y_idx + 1) * (lh + 3)
        d.add(Line(ox + 30 + corte_x, yc - 2, ox + 30 + corte_x, yc + lh + 2, strokeColor=red, strokeWidth=1.6))
        d.add(Line(ox + 30 + corte_x, yc + lh + 2, ox + 222, yc + lh + 2, strokeColor=red, strokeWidth=1, strokeDashArray=[2, 2]))
        d.add(String(ox + 222, yc + lh + 4, "corte em bytes", fontName=FI, fontSize=6.5, fillColor=red, textAnchor="end"))
        for j, t in enumerate(nota_txt):
            d.add(String(ox, 56 - j * 10, t, fontName=FN, fontSize=7, fillColor=INK))

    painel(0, "Teste adicional 1 (arquivo1-t1, 4 threads)",
           [("95", "...", 0), ("96", "TACTGTTTACGG...GACTTAACCC", 0), ("97", "TTAGCATAGACAGTAAGC...", 1),
            ("98", "AGATTTCCTAATTTCGG", 1), ("99", "GTTACGTTAADATGATCC...", 1), ("100", "...", 1)],
           1, 73, (), ["O corte cai no meio da linha 96. O bloco 1 só começa", "no próximo início de linha (97), então o trecho",
                        "\"AACCC\" nunca é tratado como linha: sem falsa ocorrência."])
    painel(W / 2 + 6, "Teste adicional 2 (arquivo1-t2, 4 threads)",
           [("108", "...", 0), ("109", "TTAGCATAGACAGTAAGC...", 0), ("110", "TTAGCATAGACAGTAAGC...", 0),
            ("111", "AGATTTCCTAATTTCGG", 1), ("112", "GTTACGTTAADATGATCC...", 1), ("113", "...", 1)],
           3, 0, (1, 2, 3, 4), ["A ocorrência começa no bloco 0 (linha 109). A thread 0", "continua lendo além do fim do seu bloco (111–112)",
                                "e a registra: a ocorrência que cruza a fronteira é contada."])
    # legenda
    lx = 0
    for cor, lab in ((t0, "bloco da thread 0"), (t1, "bloco da thread 1")):
        d.add(Rect(lx, 4, 12, 9, fillColor=cor, strokeColor=None))
        d.add(String(lx + 16, 5, lab, fontName=FN, fontSize=7, fillColor=INK))
        lx += 16 + text_w(lab, FN, 7) + 16
    d.add(Rect(lx, 4, 12, 9, fillColor=None, strokeColor=colors.HexColor("#25784A"), strokeWidth=1.4))
    d.add(String(lx + 16, 5, "ocorrência", fontName=FN, fontSize=7, fillColor=INK))
    return d


# ---------------------------------------------------------------- dados
PROGRAMAS = [  # (chave no CSV, nome curto, item do enunciado, cor da serie)
    ("reference", "Fornecida (referência)", "—", "#257de0"),
    ("parallel", "Paralela da fornecida", "Item 1", "#f47230"),
    ("sequential-optimized", "Sequencial otimizada", "Item 2", "#00b894"),
    ("sequential-hash", "Sequencial hash + KMP", "Item 2 (alternativa)", "#f2a600"),
    ("parallel-optimized", "Paralela otimizada", "Item 3", "#ee7fac"),
]
NOME = {k: n for k, n, _, _ in PROGRAMAS}
COR = {k: colors.HexColor(c) for k, _, _, c in PROGRAMAS}
TAMANHOS = [1, 1000, 100000, 200000]
THREADS = [1, 2, 4, 8]


def le_escala():
    tempos, ocorr = defaultdict(list), {}
    if SCALING_CSV.exists():
        with SCALING_CSV.open(newline="") as f:
            for r in csv.DictReader(f):
                k = (r["group"], r["program"], int(r["threads"]))
                tempos[k].append(float(r["seconds"]))
                ocorr[k] = int(r["occurrences"])
    est = {k: (statistics.mean(v), statistics.stdev(v) if len(v) > 1 else 0.0, len(v)) for k, v in tempos.items()}
    return est, ocorr


def le_fixtures():
    res = defaultdict(lambda: {"ok": True, "n": 0})
    esperado = {}
    if FIXTURES_CSV.exists():
        with FIXTURES_CSV.open(newline="") as f:
            for r in csv.DictReader(f):
                par = f'{r["pattern"]} / {r["target"]}'
                k = (par, r["program"])
                res[k]["ok"] &= r["status"] == "PASS"
                res[k]["n"] += 1
                esperado[par] = int(r["reference_count"])
    return res, esperado


def grafico_linhas(series, xs, xlab, ylab, log_y=True, ideal=None, altura=210, fmt_x=str):
    """series: lista de (chave, [(x_index, y)]). Eixo x categórico; y em escala log (base 10) ou linear."""
    d = Drawing(W, altura)
    ml, mr, mb, mt = 46, 120, 30, 12
    pw, ph = W - ml - mr, altura - mb - mt
    todos = [y for _, pts in series for _, y in pts] + ([v for v in ideal] if ideal else [])
    if not todos:
        d.add(String(W / 2, altura / 2, "sem dados ainda — rode os benchmarks", fontName=FI, fontSize=9, fillColor=MUTED, textAnchor="middle"))
        return d
    if log_y:
        lo, hi = math.floor(math.log10(min(todos))), math.ceil(math.log10(max(todos)))
        ticks = [10 ** e for e in range(lo, hi + 1)]
        f = lambda v: mb + ph * (math.log10(v) - lo) / max(hi - lo, 1)
        lab = lambda v: (f"{v:.6f}".rstrip("0").rstrip(".") if v < 1 else f"{v:g}").replace(".", ",")
    else:
        hi = max(todos) * 1.1
        passo = [0.5, 1, 2, 5, 10][min(range(5), key=lambda i: abs(hi / [0.5, 1, 2, 5, 10][i] - 5))]
        ticks = [i * passo for i in range(int(hi / passo) + 1)]
        hi = max(hi, ticks[-1])
        f = lambda v: mb + ph * v / hi
        lab = lambda v: f"{v:g}".replace(".", ",")
    for t in ticks:
        y = f(t)
        d.add(Line(ml, y, ml + pw, y, strokeColor=GRID, strokeWidth=0.6))
        d.add(String(ml - 5, y - 3, lab(t), fontName=FN, fontSize=7, fillColor=MUTED, textAnchor="end"))
    xp = lambda i: ml + pw * (i + 0.5) / len(xs)
    for i, x in enumerate(xs):
        d.add(String(xp(i), mb - 12, fmt_x(x), fontName=FN, fontSize=7.5, fillColor=MUTED, textAnchor="middle"))
    d.add(String(ml + pw / 2, 2, xlab, fontName=FN, fontSize=7.5, fillColor=INK, textAnchor="middle"))
    g = Group(String(0, 0, ylab, fontName=FN, fontSize=7.5, fillColor=INK, textAnchor="middle"))
    g.translate(9, mb + ph / 2)
    g.rotate(90)
    d.add(g)
    d.add(Line(ml, mb, ml + pw, mb, strokeColor=MUTED, strokeWidth=0.8))
    if ideal:
        pts = [(xp(i), f(v)) for i, v in enumerate(ideal)]
        for (a, b), (c, e) in zip(pts, pts[1:]):
            d.add(Line(a, b, c, e, strokeColor=colors.HexColor("#9AA1AB"), strokeWidth=1, strokeDashArray=[3, 3]))
        d.add(String(pts[-1][0] + 6, pts[-1][1] - 3, "ideal", fontName=FI, fontSize=7, fillColor=MUTED))
    rotulos = []
    for chave, pts in series:
        if not pts:
            continue
        cor = COR[chave]
        coords = [(xp(i), f(y)) for i, y in pts]
        for (a, b), (c, e) in zip(coords, coords[1:]):
            d.add(Line(a, b, c, e, strokeColor=cor, strokeWidth=2))
        for a, b in coords:
            d.add(Circle(a, b, 3.6, fillColor=cor, strokeColor=colors.white, strokeWidth=1.2))
        rotulos.append([coords[-1][1], NOME[chave], cor])
    # rotulos diretos a direita, sem sobreposicao
    rotulos.sort(key=lambda r: r[0])
    for i in range(1, len(rotulos)):
        rotulos[i][0] = max(rotulos[i][0], rotulos[i - 1][0] + 10)
    for y, nome, cor in rotulos:
        d.add(Rect(ml + pw + 8, y - 3, 8, 3, fillColor=cor, strokeColor=None))
        d.add(String(ml + pw + 20, y - 4, nome, fontName=FN, fontSize=7.2, fillColor=INK))
    return d


