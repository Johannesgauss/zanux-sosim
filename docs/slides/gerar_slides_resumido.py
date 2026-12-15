#!/usr/bin/env python3
"""Gera docs/slides/zanux_simso_resumido.pptx (versão enxuta, ~20 slides).

Parte de zanux_simso_apresentacao.pptx (rode gerar_slides_apresentacao.py antes),
mantém só os slides essenciais e adiciona um slide de resultados com os números
atuais do simulador (caso3). A divisão de falas fica em docs/12_roteiro_resumido.md.

Uso:
    uv run --with python-pptx python3 docs/slides/gerar_slides_resumido.py
"""
import os
import sys

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gerar_slides_apresentacao import (  # noqa: E402
    BG, PANEL, GRID, GREEN, YELLOW, CYAN, WHITE, MUTED, GRAY, ORANGE,
    delete_slide, move_slide, make_base_slide, tb, box, rgb, _runs,
)

# Slides (numeração do deck completo de 53) que entram na versão resumida.
KEEP = [1, 2, 5, 10, 13, 18, 19, 24, 27, 30, 32, 33, 36, 39, 41, 43, 47, 52, 53]
AFTER = 33  # o slide de resultados entra logo depois deste

DARKBLUE = 0x1F3A5F


def cell(s, x, y, w, h, text, fill, bold=False, align=PP_ALIGN.CENTER, color=WHITE):
    sh = box(s, x, y, w, h, fill=fill, shape=MSO_SHAPE.RECTANGLE, align=align)
    tf = sh.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    par = tf.paragraphs[0]
    par.alignment = align
    _runs(par, text, 10.5, color, bold, "Calibri")


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    prs = Presentation(os.path.join(here, "zanux_simso_apresentacao.pptx"))

    # Slide de resultados (números reais do simulador atual, caso3, q=2, ov=1)
    s = make_base_slide(prs, "Resultados: as 7 políticas no caso3", "Parte 3 · src/sched")
    rows = [
        ["Política", "Trocas", "Overhead", "Deadlines", "Espera média", "Turnaround"],
        ["FCFS", "0", "0,0%", "—", "5,00", "8,75"],
        ["SJF", "0", "0,0%", "—", "4,75", "8,50"],
        ["RR", "4", "21,1%", "—", "9,50", "13,25"],
        ["PRIO", "2", "11,8%", "—", "5,50", "9,25"],
        ["EDF", "4", "21,1%", "2/4", "8,50", "12,25"],
        ["CFS-Sim", "9", "37,5%", "—", "11,25", "15,00"],
        ["AUTORAL", "1", "6,2%", "3/4", "5,50", "9,25"],
    ]
    colw = [1.6, 1.2, 1.4, 1.4, 1.8, 1.7]
    x0, y0, rh = 0.45, 1.2, 0.36
    for ri, row in enumerate(rows):
        x = x0
        for ci, txt in enumerate(row):
            if ri == 0:
                fill = DARKBLUE
            elif row[0] == "AUTORAL":
                fill = 0x1E5631
            elif row[0] == "SJF":
                fill = 0x1F3A5F
            else:
                fill = PANEL if ri % 2 else 0x161C25
            cell(s, x, y0 + ri * rh, colw[ci], rh, txt, fill, bold=(ri == 0),
                 align=PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER)
            x += colw[ci]
    box(s, 0.45, 4.3, 0.07, 0.85, fill=YELLOW, shape=MSO_SHAPE.RECTANGLE)
    box(s, 0.52, 4.3, 9.03, 0.85, fill=PANEL, shape=MSO_SHAPE.RECTANGLE)
    tb(s, 0.65, 4.34, 8.8, 0.8, [
        "**Leitura:** SJF tem a menor espera (4,75), mas ignora deadlines. "
        "AUTORAL cumpre 3/4 deadlines (máximo possível) com 1 preempção e 6,2% de overhead; "
        "o EDF cumpre 2/4 com 21,1%. CFS e RR sofrem com a sobrecarga de troca.",
        "Deadlines só são avaliados em EDF e AUTORAL. Overhead cobrado apenas em preempção.",
    ], size=10.5, after=3)
    move_slide(prs, len(prs.slides) - 1, AFTER)  # logo após o slide 33

    # Remove os slides que não entram (do fim para o começo; o novo ficou na pos. AFTER)
    keep_idx = {k - 1 for k in KEEP}
    for i in range(len(prs.slides) - 1, -1, -1):
        orig_idx = i if i < AFTER else i - 1  # compensa o slide inserido
        if i == AFTER:
            continue
        if orig_idx not in keep_idx:
            delete_slide(prs, i)

    # Renumera
    for n, sl in enumerate(prs.slides, 1):
        for sh in sl.shapes:
            if sh.has_text_frame and sh.left is not None and sh.top is not None:
                if sh.left >= Inches(8.5) and sh.top >= Inches(5.0):
                    t = sh.text_frame.text.strip()
                    if t.isdigit():
                        par = sh.text_frame.paragraphs[0]
                        if par.runs:
                            par.runs[0].text = str(n)
                            for r in par.runs[1:]:
                                r.text = ""
    out = os.path.join(here, "zanux_simso_resumido.pptx")
    prs.save(out)
    print(f"Gerado: {out} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
