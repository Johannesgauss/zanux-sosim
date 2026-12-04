#!/usr/bin/env python3
"""Gera docs/slides/zanux_simso_equipe.pptx (treinamento interno da equipe).

Uso:
    pip install python-pptx
    python3 docs/slides/gerar_slides.py

Todos os numeros dos slides vieram de execucoes reais do simulador
(casos/caso1.json e casos/caso3.json, quantum=2, sobrecarga=1).
"""
import os
import re

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt
from lxml import etree

# ----------------------------------------------------------------- palette --
def rgb(h):
    return RGBColor((h >> 16) & 255, (h >> 8) & 255, h & 255)

BG, PANEL, GRID = 0x12161C, 0x1B222C, 0x2B3544
GREEN, RED, GRAY, YELLOW, CYAN = 0x2ECC71, 0xE74C3C, 0x88929E, 0xF1C40F, 0x00BCD4
WHITE, MUTED, BLUE, PURPLE, ORANGE = 0xFFFFFF, 0xA9B4C2, 0x4C9BE8, 0x9B59B6, 0xE67E22
IDLE = 0x242B35
DARKGREEN, DARKRED, DARKBLUE = 0x1E5631, 0x6B2A24, 0x1F3A5F

W, H = 13.333, 7.5
MONO = "Consolas"

prs = Presentation()
prs.slide_width = Inches(W)
prs.slide_height = Inches(H)
BLANK = prs.slide_layouts[6]
_counter = {"n": 0}


# ----------------------------------------------------------------- helpers --
TOKEN = re.compile(r"(\*\*.+?\*\*|`.+?`)")


def _runs(par, text, size, color, bold, font):
    for part in TOKEN.split(text):
        if not part:
            continue
        r = par.add_run()
        if part.startswith("**"):
            r.text = part[2:-2]
            r.font.bold = True
            r.font.color.rgb = rgb(YELLOW)
            r.font.name = font
        elif part.startswith("`"):
            r.text = part[1:-1]
            r.font.name = MONO
            r.font.color.rgb = rgb(CYAN)
            r.font.bold = bold
        else:
            r.text = part
            r.font.bold = bold
            r.font.color.rgb = rgb(color)
            r.font.name = font
        r.font.size = Pt(size)


def P(text, size=None, color=None, bold=None, align=None, after=None, font=None):
    return dict(t=text, size=size, color=color, bold=bold, align=align, after=after, font=font)


def tb(s, x, y, w, h, paras, size=18, color=WHITE, bold=False, align=PP_ALIGN.LEFT,
       anchor=MSO_ANCHOR.TOP, font="Calibri", after=4, margin=0.05):
    box_ = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box_.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    if isinstance(paras, str):
        paras = [paras]
    first = True
    for item in paras:
        if isinstance(item, str):
            item = P(item)
        par = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        par.alignment = item["align"] or align
        par.space_after = Pt(item["after"] if item["after"] is not None else after)
        _runs(par, item["t"], item["size"] or size, item["color"] or color,
              item["bold"] if item["bold"] is not None else bold, item["font"] or font)
    return box_


def bullets(s, x, y, w, h, items, size=18, color=WHITE, after=7):
    paras = []
    for it in items:
        if isinstance(it, tuple):
            lvl, text = it
        else:
            lvl, text = 0, it
        mark = "• " if lvl == 0 else "– "
        pad = "" if lvl == 0 else "      "
        paras.append(P(pad + mark + text, size=size if lvl == 0 else size - 2,
                       color=color if lvl == 0 else MUTED, after=after))
    return tb(s, x, y, w, h, paras, size=size, color=color)


def box(s, x, y, w, h, text="", fill=PANEL, fg=WHITE, size=16, bold=False, line=None,
        shape=MSO_SHAPE.ROUNDED_RECTANGLE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
        font="Calibri", lw=1.5, radius=0.12):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    sh.fill.solid()
    sh.fill.fore_color.rgb = rgb(fill)
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(lw)
    sh.shadow.inherit = False
    tf = sh.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = Inches(0.04)
    lines = text if isinstance(text, list) else [text]
    first = True
    for item in lines:
        if isinstance(item, str):
            item = P(item)
        par = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        par.alignment = item["align"] or align
        par.space_after = Pt(item["after"] if item["after"] is not None else 2)
        _runs(par, item["t"], item["size"] or size, item["color"] or fg,
              item["bold"] if item["bold"] is not None else bold, item["font"] or font)
    return sh


def arrow(s, x1, y1, x2, y2, color=MUTED, width=2.5, label=None, lsize=12, both=False,
          dash=False):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    ln = c.line._get_or_add_ln()
    if dash:
        d = etree.SubElement(ln, qn("a:prstDash"))
        d.set("val", "dash")
    if both:
        he = etree.SubElement(ln, qn("a:headEnd"))
        he.set("type", "triangle")
    te = etree.SubElement(ln, qn("a:tailEnd"))
    te.set("type", "triangle")
    te.set("w", "med")
    te.set("len", "med")
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        tb(s, mx - 1.0, my - 0.34, 2.0, 0.3, label, size=lsize, color=color,
           align=PP_ALIGN.CENTER)
    return c


def code(s, x, y, w, h, text, size=14, hl=None):
    """Code block. `hl` = set of 0-based line numbers to highlight in yellow."""
    hl = hl or set()
    sh = box(s, x, y, w, h, "", fill=0x0C0F14, line=GRID, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, radius=0.04)
    tf = sh.text_frame
    tf.margin_left = Inches(0.15)
    tf.margin_top = Inches(0.08)
    first = True
    for i, ln in enumerate(text.split("\n")):
        par = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        par.alignment = PP_ALIGN.LEFT
        par.space_after = Pt(0)
        r = par.add_run()
        r.text = ln if ln else " "
        r.font.name = MONO
        r.font.size = Pt(size)
        r.font.bold = i in hl
        r.font.color.rgb = rgb(YELLOW if i in hl else 0xD6E2F0)
    return sh


def callout(s, x, y, w, h, title, body, color=BLUE, size=15):
    bar = box(s, x, y, 0.09, h, "", fill=color, shape=MSO_SHAPE.RECTANGLE)
    box(s, x + 0.09, y, w - 0.09, h,
        [P(title, size=size, bold=True, color=color, align=PP_ALIGN.LEFT, after=3),
         P(body, size=size, color=WHITE, align=PP_ALIGN.LEFT)],
        fill=PANEL, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE, shape=MSO_SHAPE.RECTANGLE)


def slide(title, section="", notes=""):
    s = prs.slides.add_slide(BLANK)
    _counter["n"] += 1
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = rgb(BG)
    if section:
        tb(s, 0.5, 0.22, 9, 0.3, section.upper(), size=12, color=CYAN, bold=True)
    tb(s, 0.5, 0.5, 12.3, 0.8, title, size=30, bold=True)
    box(s, 0.55, 1.28, 1.2, 0.05, "", fill=GREEN, shape=MSO_SHAPE.RECTANGLE)
    tb(s, 12.2, 7.1, 0.9, 0.3, str(_counter["n"]), size=11, color=GRAY, align=PP_ALIGN.RIGHT)
    tb(s, 0.5, 7.1, 6, 0.3, "Zanux + SIMSO · treinamento interno", size=11, color=GRAY)
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def divider(num, title, subtitle):
    s = prs.slides.add_slide(BLANK)
    _counter["n"] += 1
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = rgb(PANEL)
    tb(s, 0.9, 2.2, 3, 1.4, str(num), size=96, bold=True, color=GREEN)
    tb(s, 2.9, 2.45, 9.5, 1.0, title, size=40, bold=True)
    tb(s, 2.9, 3.5, 9.5, 1.2, subtitle, size=20, color=MUTED)
    box(s, 2.95, 3.35, 2.0, 0.06, "", fill=GREEN, shape=MSO_SHAPE.RECTANGLE)
    tb(s, 12.2, 7.1, 0.9, 0.3, str(_counter["n"]), size=11, color=GRAY, align=PP_ALIGN.RIGHT)
    return s


KIND_COLOR = {"E": GREEN, "O": RED, "M": GRAY, "I": IDLE}


def parse_timeline(txt):
    """'P1 P1 OV P2! ..' -> [(kind, task_idx)]"""
    out = []
    for tok in txt.split():
        if tok == "OV":
            out.append(("O", -1))
        elif tok == "..":
            out.append(("I", -1))
        elif tok.endswith("!"):
            out.append(("M", int(tok[1:-1]) - 1))
        else:
            out.append(("E", int(tok[1:]) - 1))
    return out


def gantt(s, x, y, cell, names, timeline, deadlines=None, show_ticks=True, label_w=0.6,
          fs=11, upto=None):
    """Mini Gantt like SIMSO: one row per task, overhead stays in the row of the previous task."""
    tl = parse_timeline(timeline) if isinstance(timeline, str) else timeline
    rows = len(names)
    n = len(tl) if upto is None else upto
    for r, nm in enumerate(names):
        tb(s, x, y + r * cell, label_w, cell, nm, size=fs + 2, color=WHITE, bold=True,
           anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.LEFT)
        for t in range(n):
            box(s, x + label_w + t * cell, y + r * cell, cell, cell, "", fill=0x181E27,
                shape=MSO_SHAPE.RECTANGLE, line=0x222B38, lw=0.5)
    last = -1
    for t, (k, ti) in enumerate(tl[:n]):
        if k == "I":
            continue
        row = ti if ti >= 0 else last
        if row < 0:
            row = 0
        if ti >= 0:
            last = ti
        box(s, x + label_w + t * cell + 1.5 / 72, y + row * cell + 1.5 / 72, cell - 3 / 72,
            cell - 3 / 72, "", fill=KIND_COLOR[k], shape=MSO_SHAPE.RECTANGLE)
    if deadlines:
        for ti, d in deadlines.items():
            if d <= n:
                xx = x + label_w + d * cell
                ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(xx), Inches(y + ti * cell),
                                            Inches(xx), Inches(y + (ti + 1) * cell))
                ln.line.color.rgb = rgb(YELLOW)
                ln.line.width = Pt(2.5)
    if show_ticks:
        for t in range(n):
            tb(s, x + label_w + t * cell, y + rows * cell, cell, 0.25, str(t), size=fs - 1,
               color=GRAY, align=PP_ALIGN.CENTER, margin=0)
    return y + rows * cell + 0.3


def legend(s, x, y, size=13):
    items = [(GREEN, "executando"), (RED, "overhead de troca"),
             (GRAY, "executando após o deadline"), (YELLOW, "linha = deadline"),
             (CYAN, "page fault (bônus)")]
    cx = x
    for col, txt in items:
        box(s, cx, y + 0.05, 0.22, 0.22, "", fill=col, shape=MSO_SHAPE.RECTANGLE)
        wtxt = 0.1 * len(txt) + 0.1
        tb(s, cx + 0.28, y, wtxt, 0.3, txt, size=size, color=MUTED)
        cx += 0.28 + wtxt + 0.15


def table(s, x, y, colw, rows, header=True, size=14, rowh=0.38, hl_rows=None, aligns=None):
    hl_rows = hl_rows or {}
    cy = y
    for ri, row in enumerate(rows):
        cx = x
        for ci, cell in enumerate(row):
            is_h = header and ri == 0
            fill = DARKBLUE if is_h else (hl_rows.get(ri, PANEL if ri % 2 else 0x161C25))
            al = (aligns[ci] if aligns else PP_ALIGN.LEFT)
            box(s, cx, cy, colw[ci], rowh, cell, fill=fill, size=size, bold=is_h,
                shape=MSO_SHAPE.RECTANGLE, align=al, line=0x0F1319, lw=0.5)
            cx += colw[ci]
        cy += rowh
    return cy


# =============================================================== SLIDES ====
# ---------------------------------------------------------------- 1. capa --
s = prs.slides.add_slide(BLANK)
_counter["n"] += 1
s.background.fill.solid()
s.background.fill.fore_color.rgb = rgb(BG)
tb(s, 0.8, 1.5, 11.5, 1.2, "Zanux + SIMSO", size=64, bold=True)
tb(s, 0.8, 2.7, 11.5, 0.8, "Do kernel ao Gantt: entendendo tudo, passo a passo", size=28, color=GREEN)
tb(s, 0.8, 3.5, 11.5, 0.8,
   "Treinamento interno da equipe · Paulo · Dante · Petra · João Vitor",
   size=18, color=MUTED)
gantt(s, 0.8, 4.7, 0.36, ["P1", "P2", "P3"],
      "P1 OV P2 P2 P2 P2 OV P1 P1! P1! P1! OV P3 P3", show_ticks=False, label_w=0.5)
tb(s, 0.8, 6.45, 11, 0.4, "(isso aqui é um Gantt de verdade, gerado pelo nosso simulador)",
   size=13, color=GRAY)

# ----------------------------------------------------------- 2. roteiro ----
s = slide("O que você vai saber no final", "Introdução",
          "Combinar com o grupo: 1 conceito por slide. Pode interromper a qualquer momento.")
cols = [
    (BLUE, "1. Kernel", "O mínimo que precisa:\nRing 0/3, syscall, processo,\nmemória virtual, timer"),
    (GREEN, "2. Escalonamento", "O problema: 1 CPU, vários\nprocessos. Espera, turnaround,\ndeadline, overhead, Gantt"),
    (ORANGE, "3. src/sched/", "Contrato sim.h, motor sim_core,\n7 políticas, ponte sim_engine\n(TUDO, linha a linha)"),
    (PURPLE, "4. SIMSO.BIN", "A tela: JSON, render, janelas\nao vivo, teclas, exportar\nPPM/log"),
]
for i, (c, t, d) in enumerate(cols):
    x = 0.6 + i * 3.1
    box(s, x, 1.7, 2.9, 0.7, t, fill=c, fg=BG, size=22, bold=True)
    box(s, x, 2.4, 2.9, 1.8, d.split("\n"), fill=PANEL, size=16, align=PP_ALIGN.LEFT)
callout(s, 0.6, 4.6, 12.1, 1.0, "Regras do jogo",
        "Cada slide tem UM conceito novo. Sempre: analogia → desenho → código real. "
        "Se algo não ficou claro, a gente para e volta.", GREEN, 17)
callout(s, 0.6, 5.8, 12.1, 1.0, "Analogia guia",
        "O computador é uma cozinha com UM só cozinheiro (a CPU). Os processos são pedidos de clientes. "
        "O escalonador é quem decide qual pedido o cozinheiro faz agora.", YELLOW, 17)

# ====================================================== PARTE 1: KERNEL ====
divider(1, "O kernel em 10 minutos", "Só o que você precisa para entender o escalonador e defender na arguição")

# ----------------------------------------------------------- 4. o que e ----
s = slide("O que é um kernel?", "Parte 1 · Kernel",
          "Analogia: o kernel e o gerente do predio. Morador (programa) nao mexe no quadro de luz: pede ao gerente.")
box(s, 0.7, 1.7, 5.6, 1.2, ["Programas", P("SHELL.BIN · SIMSO.BIN · DOOM.BIN · WORKER.BIN", size=14, color=BG)],
    fill=BLUE, fg=BG, size=22, bold=True)
box(s, 0.7, 3.25, 5.6, 1.2, ["KERNEL (Zanux)", P("o único com permissão total", size=14, color=BG)],
    fill=GREEN, fg=BG, size=22, bold=True)
box(s, 0.7, 4.8, 5.6, 1.2, ["Hardware", P("CPU · RAM · disco · tela · teclado · timer", size=14, color=BG)],
    fill=ORANGE, fg=BG, size=22, bold=True)
arrow(s, 3.5, 2.9, 3.5, 3.25, WHITE, both=True)
arrow(s, 3.5, 4.45, 3.5, 4.8, WHITE, both=True)
tb(s, 6.8, 1.7, 6, 0.5, "O kernel faz 3 trabalhos:", size=22, bold=True, color=GREEN)
bullets(s, 6.8, 2.3, 6, 3, [
    "**Reparte a CPU** entre os programas → isso é **escalonar** (nosso trabalho!)",
    "**Reparte a memória** → cada programa acha que tem a memória só pra ele",
    "**Dá acesso ao hardware** → disco, tela, teclado, sempre através dele",
], size=19, after=12)
callout(s, 6.8, 5.0, 5.9, 1.2, "Analogia", "Kernel = gerente do prédio. Morador (programa) não mexe no quadro de luz: pede ao gerente.", YELLOW, 16)
tb(s, 0.7, 6.2, 12, 0.5, "No Zanux: kernel em C + Assembly + Rust, sem libc do Linux. Pasta `src/`.", size=15, color=MUTED)

# ----------------------------------------------------------- 5. ring 0/3 ---
s = slide("Ring 0 vs Ring 3: quem pode o quê", "Parte 1 · Kernel",
          "Pergunta óbvia que alguém pode fazer (comparando com os Slides 7 e 10):\n"
          "- 'Ué, se não tem FPU em Ring 0, por que os Slides 7 e 10 falam em salvar/restaurar estado FPU?'\n"
          "- Resposta: o CÓDIGO DO KERNEL (Ring 0) é compilado sem usar FPU/SSE para não poluir registradores nem gastar tempo. "
          "Mas processos de usuário (Ring 3, como o DOOM) PODEM usar FPU/SSE — então na troca de contexto o kernel salva/restaura os registradores FPU do usuário via fxsave/fxrstor.")
box(s, 0.7, 1.7, 5.9, 3.6, "", fill=PANEL, line=BLUE, lw=3)
tb(s, 0.9, 1.8, 5.5, 0.5, "RING 3 — modo usuário", size=22, bold=True, color=BLUE)
bullets(s, 0.9, 2.4, 5.5, 2.8, [
    "Roda: `SHELL.BIN`, `SIMSO.BIN`, `WORKER.BIN`, DOOM...",
    "**Não** acessa hardware nem memória de outro processo",
    "Se travar ou errar: só ele morre",
    "Pra qualquer coisa importante: **pede ao kernel** (syscall)",
], size=17)
box(s, 6.9, 1.7, 5.9, 3.6, "", fill=PANEL, line=GREEN, lw=3)
tb(s, 7.1, 1.8, 5.5, 0.5, "RING 0 — modo kernel", size=22, bold=True, color=GREEN)
bullets(s, 7.1, 2.4, 5.5, 2.8, [
    "Roda: tudo em `src/` (incluindo **sim_core.c e as políticas**)",
    "Acesso total: CPU, RAM, portas de I/O",
    "Se errar: **KERNEL PANIC** (máquina trava)",
    "**Sem FPU/float**; sem malloc nem printf como no Linux",
], size=17)
callout(s, 0.7, 5.6, 12.1, 1.2, "Consequência direta no nosso código",
        "As políticas rodam em Ring 0 → só aritmética **inteira**. Por isso o CFS (que veremos na Parte 3) "
        "usa inteiros escalados (ponto fixo, `CFS_SCALE = 1024`) em vez de `double`.", YELLOW, 17)

# ----------------------------------------------------------- 6. syscall ----
s = slide("Syscall: como um programa pede algo ao kernel", "Parte 1 · Kernel",
          "Analogia: garçom. O cliente (Ring 3) não entra na cozinha (Ring 0); faz o pedido ao garçom.\n\n"
          "Detalhamento rápido para falar na hora (user/lib/syscall.h):\n"
          "- SYS_SIM_START (12): envia struct sim + flags (SIM_START_LIVE ou 0); kernel prepara workers, chama sim_init(), liga RUNNING e retorna na hora.\n"
          "- SYS_SIM_POLL (13): copia snapshot atual do struct sim pro SIMSO.BIN (retorna 0 enquanto roda; 1 ao terminar e reseta pra IDLE).\n"
          "- SYS_FB_BLIT (6): copia buffer 640x400 de Ring 3 pro framebuffer real (escala 2x pra 1280x800).\n"
          "- SYS_WIN_BLIT (16) / WIN_READ (17): worker entrega miniatura 144x72 pro kernel; SIMSO lê do kernel pros cartões ao vivo.\n"
          "- SYS_READ_FILE (5) / WRITE_FILE (18): lê CASO*.JSN da FAT32 e grava --log / --gantt (PPM).\n"
          "- POLL_SCANCODE (7) / TICKS_MS (8) / GET_ARGS (15): teclado sem travar, relógio em ms (~25 FPS / --delay) e args do shell.")
box(s, 0.6, 1.8, 3.2, 1.3, ["Programa", P("Ring 3 (SIMSO.BIN)", size=14, color=BG)], fill=BLUE, fg=BG, size=22, bold=True)
box(s, 5.0, 1.8, 3.2, 1.3, ["Kernel", P("Ring 0 (Zanux)", size=14, color=BG)], fill=GREEN, fg=BG, size=22, bold=True)
box(s, 9.4, 1.8, 3.3, 1.3, ["Hardware / dados", P("disco, tela, simulador", size=14, color=BG)], fill=ORANGE, fg=BG, size=22, bold=True)
arrow(s, 3.8, 2.15, 5.0, 2.15, WHITE, label="1. syscall")
arrow(s, 8.2, 2.15, 9.4, 2.15, WHITE, label="2. serviço")
arrow(s, 9.4, 2.75, 8.2, 2.75, MUTED, label="3. resultado")
arrow(s, 5.0, 2.75, 3.8, 2.75, MUTED, label="4. retorno")
tb(s, 0.6, 3.35, 12, 0.4, "As syscalls que o SIMSO.BIN usa (`user/lib/syscall.h`):", size=18, bold=True)
table(s, 0.6, 3.85, [3.2, 0.8, 8.1], [
    ["Syscall", "Nº", "Para que serve"],
    ["SYS_SIM_START", "12", "Começa a simulação no kernel (não bloqueia!)"],
    ["SYS_SIM_POLL", "13", "Pergunta: terminou? Já devolve o Gantt parcial"],
    ["SYS_FB_BLIT", "6", "Joga o buffer 640×400 na tela"],
    ["SYS_WIN_BLIT / WIN_READ", "16/17", "Janelinhas dos workers ao vivo"],
    ["SYS_READ_FILE / WRITE_FILE", "5/18", "Ler JSON, gravar log e PPM no FAT32"],
    ["POLL_SCANCODE / TICKS_MS / GET_ARGS", "7/8/15", "Teclado, relógio, argumentos da linha de comando"],
], size=13, rowh=0.4)

# ----------------------------------------------------------- 7. processo ---
s = slide("Processo e PCB: a “ficha” de cada programa", "Parte 1 · Kernel",
          "Arquivo: src/sched/proc.h. O campo sched (struct task) é onde o simulador escreve os dados dele.\n\n"
          "Por que os workers ficam em PROC_BLOCK (sim_engine.c:150-157)?\n"
          "- proc_create_sized() até cria o worker como PROC_READY, mas logo na linha 156 ensure_workers() seta w->state = PROC_BLOCK.\n"
          "- Motivo: se ficassem READY, o escalonador normal do kernel (sched.c) ficaria rodando os workers em segundo plano junto com o shell/SIMSO!\n"
          "- Em BLOCK, eles ficam 'estacionados' no pool. Durante a simulação, sim_engine_tick() devolve direto s_worker_pool[s_active_slot] e proc_int() marca EXEC. No fim da simulação (linha 269), todos voltam pra BLOCK.")
box(s, 0.6, 1.65, 6.4, 4.4, "", fill=PANEL, line=GREEN, lw=2.5)
tb(s, 0.8, 1.7, 6, 0.45, "struct proc  (src/sched/proc.h)", size=19, bold=True, color=GREEN)
fields = [
    ("id", "PID — o número do processo (shell = 0)", BLUE),
    ("state", "PROC_DEAD / EXEC / BLOCK / READY", YELLOW),
    ("ctx", "registradores salvos + **CR3** + estado FPU", ORANGE),
    ("sched", "struct task — dados que o SIMULADOR usa", PURPLE),
    ("stack_base", "onde fica a pilha do processo", GRAY),
    ("next / prev", "liga na tabela hash de PIDs", GRAY),
]
for i, (f, d, c) in enumerate(fields):
    y = 2.3 + i * 0.6
    box(s, 0.85, y, 1.9, 0.5, f, fill=c, fg=BG, size=15, bold=True, font=MONO)
    tb(s, 2.9, y, 4.0, 0.5, d, size=14, anchor=MSO_ANCHOR.MIDDLE)
tb(s, 7.4, 1.65, 5.4, 0.5, "Estados de um processo", size=20, bold=True, color=GREEN)
box(s, 7.5, 2.4, 1.7, 0.7, "READY", fill=DARKBLUE, size=17, bold=True, line=BLUE)
box(s, 10.9, 2.4, 1.7, 0.7, "EXEC", fill=DARKGREEN, size=17, bold=True, line=GREEN)
box(s, 7.5, 4.3, 1.7, 0.7, "BLOCK", fill=0x4A3A12, size=17, bold=True, line=YELLOW)
box(s, 10.9, 4.3, 1.7, 0.7, "DEAD", fill=DARKRED, size=17, bold=True, line=RED)
arrow(s, 9.2, 2.6, 10.9, 2.6, WHITE, label="escolhido")
arrow(s, 10.9, 2.95, 9.2, 2.95, MUTED, label="timer (IRQ0)")
arrow(s, 8.35, 3.1, 8.35, 4.3, MUTED)
tb(s, 8.45, 3.45, 1.4, 0.4, "espera algo", size=11, color=MUTED)
arrow(s, 11.75, 3.1, 11.75, 4.3, MUTED)
tb(s, 11.85, 3.45, 1.0, 0.4, "exit()", size=11, color=MUTED)
tb(s, 7.4, 5.3, 5.4, 0.9, "No simulador, os workers ficam em **BLOCK** e só o escolhido da vez vira EXEC.", size=15, color=MUTED)
callout(s, 0.6, 6.2, 12.1, 0.75, "Analogia", "PCB = ficha do paciente: tudo que o hospital (kernel) precisa pra retomar o atendimento de onde parou.", YELLOW, 15)

# ----------------------------------------------------------- 8. mem virtual
s = slide("Memória virtual: cada processo tem seu “mapa”", "Parte 1 · Kernel",
          "Endereços físicos do desenho são ilustrativos. O importante: mesmo endereço virtual, lugares diferentes na RAM.\n\n"
          "O que proc_create_sized() faz em 3 passos (src/sched/proc.c:84-117):\n"
          "1. Salva o CR3 do chamador (arch_addr_space_save) e cria uma nova tabela de páginas (PML4) vazia pro filho (arch_proc_init já carrega o CR3 do filho).\n"
          "2. Mapeia em 0x400000: aloca pilha de usuário (usr_kmalloc), mapeia code_size + bss_size páginas com bit usuário (SET_US), copia o binário pra 0x400000 e monta RIP=0x400000 / RSP=pilha.\n"
          "3. Restaura o CR3 do chamador (arch_addr_space_restore) e insere o processo na hash table de PIDs.")
box(s, 0.6, 1.7, 3.2, 1.0, ["Processo A", P("enxerga código em 0x400000", size=13, color=BG)], fill=BLUE, fg=BG, size=20, bold=True)
box(s, 0.6, 4.3, 3.2, 1.0, ["Processo B", P("enxerga código em 0x400000", size=13, color=BG)], fill=PURPLE, fg=BG, size=20, bold=True)
box(s, 4.7, 1.7, 3.0, 1.0, ["tabela de páginas A", P("CR3 = A", size=13, color=BG)], fill=GREEN, fg=BG, size=18, bold=True)
box(s, 4.7, 4.3, 3.0, 1.0, ["tabela de páginas B", P("CR3 = B", size=13, color=BG)], fill=GREEN, fg=BG, size=18, bold=True)
box(s, 9.0, 1.7, 3.7, 4.0, "", fill=PANEL, line=ORANGE, lw=2)
tb(s, 9.1, 1.75, 3.5, 0.4, "RAM física", size=18, bold=True, color=ORANGE, align=PP_ALIGN.CENTER)
box(s, 9.3, 2.3, 3.1, 0.7, "quadro 0x1A000  (código de A)", fill=BLUE, fg=BG, size=14, bold=True)
box(s, 9.3, 3.3, 3.1, 0.7, "(outros dados...)", fill=GRID, size=14)
box(s, 9.3, 4.3, 3.1, 0.7, "quadro 0x7C000  (código de B)", fill=PURPLE, fg=BG, size=14, bold=True)
arrow(s, 3.8, 2.2, 4.7, 2.2, WHITE)
arrow(s, 7.7, 2.2, 9.3, 2.65, WHITE)
arrow(s, 3.8, 4.8, 4.7, 4.8, WHITE)
arrow(s, 7.7, 4.8, 9.3, 4.65, WHITE)
bullets(s, 0.6, 5.5, 8.2, 1.5, [
    "**Mesmo endereço virtual, lugares diferentes na RAM**",
    "Trocar de processo = trocar o registrador **CR3**",
    "No Zanux: `proc_create_sized()` mapeia em `0x400000`",
], size=15, after=4)
tb(s, 9.0, 5.85, 3.8, 0.6, "Analogia: mesmo número de apartamento em prédios diferentes.", size=13, color=MUTED)

# ----------------------------------------------------------- 9. timer ------
s = slide("O timer: o despertador que dá poder ao kernel", "Parte 1 · Kernel",
          "PIT = Programmable Interval Timer (chip clássico de relógio do PC, configurado para 100 Hz = 1 interrupção a cada 10 ms).\n\n"
          "Esclarecimento sobre os tipos de worker (para não confundir com os Slides 35/38):\n"
          "- WORKER.BIN (10 bytes): worker padrão/dummy (inc; pause; jmp) usado quando o JSON NÃO define bin_name.\n"
          "- jmp . (2 bytes): fallback de emergência embutido no kernel caso WORKER.BIN não exista no disco.\n"
          "- SORT.BIN / LIFE.BIN / PLASMA.BIN: workers gráficos reais usados quando o JSON especifica bin_name (como no caso1).")
tb(s, 0.6, 1.55, 12, 0.5, "O PIT dispara a interrupção **IRQ0** a cada 10 ms (100 vezes por segundo):", size=19)
xs = 0.7
labels = ["A", "A", "B", "B", "C", "A", "A", "B"]
cols_ = [BLUE, BLUE, PURPLE, PURPLE, ORANGE, BLUE, BLUE, PURPLE]
for i, (l, c) in enumerate(zip(labels, cols_)):
    box(s, xs + i * 1.5, 2.4, 1.4, 0.9, f"processo {l}", fill=c, fg=BG, size=16, bold=True)
    box(s, xs + i * 1.5 + 1.4, 2.3, 0.1, 1.1, "", fill=RED, shape=MSO_SHAPE.RECTANGLE)
tb(s, 0.7, 3.45, 12, 0.4, "cada barra vermelha = IRQ0: a CPU para o processo e chama o kernel   (10 ms entre uma e outra)", size=14, color=RED)
bullets(s, 0.6, 4.1, 7.5, 2.7, [
    "Sem timer, um processo com `jmp .` (loop infinito) **travaria a máquina para sempre**",
    "O timer **devolve o controle ao kernel** → ele pode trocar de processo (**preempção**)",
    "É exatamente nisso que o simulador “pega carona”: cada IRQ0 é uma chance de decidir quem roda",
], size=18, after=12)
callout(s, 8.4, 4.1, 4.3, 2.4, "Esse WORKER.BIN", "É literalmente `inc; pause; jmp` num loop infinito (10 bytes). Ele nunca sai sozinho: só o timer permite o kernel tomar a CPU de volta.", YELLOW, 15)

# ----------------------------------------------------------- 10. proc_int --
s = slide("O que acontece a cada IRQ0 (o coração do sistema)", "Parte 1 · Kernel",
          "Arquivos: src/sched/proc.c (proc_int) e src/sched/sched.c (proc_sched). Esse é o ponto onde o simulador se encaixa.\n\n"
          "Onde está o Round-Robin do kernel? Em src/sched/sched.c (linhas 22-27):\n"
          "  for (int step = 1; step <= SCHED_MAX_PROCS; step++) {\n"
          "      ushort id = (current_proc->id + step) % SCHED_MAX_PROCS;\n"
          "      struct proc *p = hash_table_id_search(id);\n"
          "      if (p && p->state != PROC_DEAD && p->state != PROC_BLOCK) return p;\n"
          "  }\n"
          "Ou seja: a cada IRQ0 (10 ms), fora da simulação, gira circularmente nos PIDs 0..63 pulando DEAD/BLOCK = Round-Robin com quantum de 1 tick do PIT (10 ms).")
steps = [
    ("1", "IRQ0 interrompe\no processo atual", BLUE),
    ("2", "proc_int(): salva o\ncontexto dele (registradores)", BLUE),
    ("3", "proc_sched():\nQUEM RODA AGORA?", YELLOW),
    ("4", "troca CR3 + estado FPU\n(se mudou de processo)", GREEN),
    ("5", "iretq: volta a rodar\no processo escolhido", GREEN),
]
for i, (n, t, c) in enumerate(steps):
    x = 0.5 + i * 2.55
    box(s, x, 1.8, 2.3, 1.3, t.split("\n"), fill=PANEL, line=c, lw=3, size=14)
    box(s, x + 0.8, 1.55, 0.7, 0.4, n, fill=c, fg=BG, size=16, bold=True)
    if i < 4:
        arrow(s, x + 2.3, 2.45, x + 2.55, 2.45, WHITE)
tb(s, 0.6, 3.45, 12, 0.5, "Dentro do passo 3 — `proc_sched()` em `sched.c`:", size=19, bold=True, color=YELLOW)
box(s, 0.9, 4.1, 4.2, 1.1, ["há simulação rodando?", P("sim_engine_is_active()", size=13, font=MONO, color=BG)],
    fill=YELLOW, fg=BG, size=18, bold=True)
box(s, 6.0, 3.9, 3.1, 0.9, ["SIM → delega ao simulador", P("sim_engine_tick()", size=13, font=MONO, color=BG)], fill=GREEN, fg=BG, size=15, bold=True)
box(s, 6.0, 5.0, 3.1, 0.9, ["NÃO → round-robin comum", P("PIDs 0..63, pula DEAD/BLOCK", size=13, color=BG)], fill=BLUE, fg=BG, size=15, bold=True)
arrow(s, 5.1, 4.45, 6.0, 4.35, WHITE)
arrow(s, 5.1, 4.8, 6.0, 5.4, WHITE)
callout(s, 9.4, 3.9, 3.4, 2.0, "Guarde isso", "O simulador não é um programa à parte: ele é um **desvio dentro do escalonador do kernel**.", GREEN, 15)

# ----------------------------------------------------------- 11. boot ------
s = slide("Da tecla ao Gantt: o caminho completo", "Parte 1 · Kernel",
          "Resumo do boot — avise o grupo que o professor já confirmou que ninguém precisa decorar essas tabelas!\n\n"
          "Cola de 1 frase caso alguém pergunte uma sigla:\n"
          "- Limine: bootloader moderno que carrega nosso kernel em 64 bits.\n"
          "- GDT / IDT: tabelas de segmentos de privilégio (Ring 0/3) e de interrupções/exceções da CPU.\n"
          "- PMM / VMM: gerenciadores de memória física (frames de 4 KB) e virtual (tabelas de páginas CR3).\n"
          "- kmalloc: alocador de heap do kernel.\n"
          "- blk + FAT32: camada de disco (RAM-disk no pendrive USB ou ATA no QEMU) + sistema de arquivos.")
chain = [
    ("Limine", "bootloader\nBIOS/UEFI", ORANGE),
    ("kmain()", "src/main.c\ninicializa tudo", GREEN),
    ("GDT/IDT\nPIT", "CPU, interrupções,\ntimer 100 Hz", GREEN),
    ("PMM/VMM\nkmalloc", "memória física,\npaginação", GREEN),
    ("blk + FAT32", "disco\n(ram-disk/ATA)", GREEN),
    ("SHELL.BIN", "Ring 3, PID 0", BLUE),
]
for i, (t, d, c) in enumerate(chain):
    x = 0.4 + i * 2.15
    box(s, x, 1.8, 1.95, 0.9, t.split("\n"), fill=c, fg=BG, size=15, bold=True)
    tb(s, x, 2.75, 1.95, 0.8, d.split("\n"), size=12, color=MUTED, align=PP_ALIGN.CENTER)
    if i < 5:
        arrow(s, x + 1.95, 2.25, x + 2.15, 2.25, WHITE)
tb(s, 0.6, 3.8, 12, 0.5, "Você digita no shell:  `simso --alg RR --input CASO1.JSN`", size=19, bold=True)
flowbox = [("shell\n(Ring 3)", BLUE), ("SIMSO.BIN\n(Ring 3)", PURPLE), ("sim_engine\n(Ring 0)", ORANGE), ("sim_core +\npolíticas", GREEN)]
for i, (t_, c_) in enumerate(flowbox):
    box(s, 0.7 + i * 3.1, 4.5, 2.5, 1.0, t_.split("\n"), fill=c_, fg=BG, size=16, bold=True)
    if i < 3:
        arrow(s, 3.2 + i * 3.1, 4.85, 3.8 + i * 3.1, 4.85, WHITE)
tb(s, 2.4, 4.2, 1.8, 0.3, "sys_exec", size=12, color=MUTED, align=PP_ALIGN.CENTER)
tb(s, 5.5, 4.2, 1.8, 0.3, "sys_sim_start", size=12, color=MUTED, align=PP_ALIGN.CENTER)
tb(s, 8.6, 4.2, 1.8, 0.3, "sim_step", size=12, color=MUTED, align=PP_ALIGN.CENTER)
arrow(s, 7.9, 5.5, 7.9, 5.95, MUTED, dash=True)
box(s, 0.7, 5.95, 11.9, 0.8, "Volta: sys_sim_poll() devolve o estado → SIMSO desenha → sys_fb_blit() joga na tela. A cada IRQ0 o engine escolhe quem roda de verdade.",
    fill=PANEL, size=14, line=GRID)

# ================================================ PARTE 2: ESCALONAMENTO ===
divider(2, "O problema do escalonamento", "Uma CPU, vários processos: quem roda agora? E como medir se foi uma boa escolha?")

# ----------------------------------------------------------- 13. problema --
s = slide("O problema: 1 CPU, N processos", "Parte 2 · Escalonamento",
          "Analogia: um cozinheiro e varios pedidos. O escalonador escolhe o proximo pedido.")
for i, (n, c) in enumerate([("P1", BLUE), ("P2", PURPLE), ("P3", ORANGE)]):
    box(s, 0.6 + i * 1.3, 2.4, 1.1, 0.8, n, fill=c, fg=BG, size=20, bold=True)
tb(s, 0.8, 1.7, 5, 0.5, "Fila de prontos (READY)", size=18, bold=True, color=MUTED)
box(s, 5.5, 2.2, 2.6, 1.2, ["ESCALONADOR", P("pick_*()", size=14, color=BG, font=MONO)], fill=YELLOW, fg=BG, size=18, bold=True)
box(s, 9.0, 2.2, 2.0, 1.2, "CPU", fill=GREEN, fg=BG, size=26, bold=True)
box(s, 11.5, 2.4, 1.3, 0.8, "pronto!", fill=GRID, size=16)
arrow(s, 4.3, 2.8, 5.5, 2.8, WHITE)
arrow(s, 8.1, 2.8, 9.0, 2.8, WHITE, label="escolhe 1")
arrow(s, 11.0, 2.8, 11.5, 2.8, WHITE)
arrow(s, 10.0, 3.4, 2.5, 3.5, MUTED, dash=True)
tb(s, 4.5, 3.55, 4.0, 0.3, "preempção: volta pra fila", size=13, color=MUTED, align=PP_ALIGN.CENTER)
tb(s, 0.8, 4.4, 5.9, 0.5, "Duas famílias de política", size=21, bold=True, color=GREEN)
box(s, 0.8, 5.0, 5.9, 1.7, [P("NÃO preemptivas", size=19, bold=True, color=BLUE, align=PP_ALIGN.LEFT),
                            P("Quem começou, termina. Só troca quando acaba.", size=16, align=PP_ALIGN.LEFT),
                            P("FCFS, SJF", size=16, color=MUTED, align=PP_ALIGN.LEFT)], fill=PANEL, line=BLUE, align=PP_ALIGN.LEFT)
box(s, 6.9, 5.0, 5.9, 1.7, [P("Preemptivas", size=19, bold=True, color=ORANGE, align=PP_ALIGN.LEFT),
                            P("Podem tirar da CPU quem está rodando (outro é mais urgente, ou acabou a fatia).", size=16, align=PP_ALIGN.LEFT),
                            P("RR, PRIO, EDF, CFS, AUTORAL", size=16, color=MUTED, align=PP_ALIGN.LEFT)], fill=PANEL, line=ORANGE, align=PP_ALIGN.LEFT)

# ----------------------------------------------------------- 14. metricas --
s = slide("Os números de cada processo", "Parte 2 · Escalonamento",
          "Exemplo real: P2 do caso1 sob FCFS (P1 chega em 0 e roda 5 ticks [0..5], +1 tick de overhead [5..6], por isso P2 que chegou em 1 só começa em 6 e termina em 10).")
tb(s, 0.6, 1.38, 12.2, 0.4, "Exemplo real: **P2** do `caso1` rodando FCFS   |   `caso1`: P1(cheg=0, exec=5, dead=8, prio=2) · P2(1, 4, 12, 1) · P3(3, 2, 20, 3)", size=14)
base_x, cell, by = 1.3, 0.8, 3.0
for t in range(0, 14):
    tb(s, base_x + t * cell * 0.75 - 0.2, by + 1.3, 0.4, 0.3, str(t), size=12, color=GRAY, align=PP_ALIGN.CENTER)
u = cell * 0.75
box(s, base_x + 1 * u, by + 0.2, 5 * u, 0.7, "ESPERA = 5 (na fila)", fill=DARKRED, size=14, bold=True, line=RED)
box(s, base_x + 6 * u, by + 0.2, 4 * u, 0.7, "EXECUTA = 4", fill=GREEN, fg=BG, size=14, bold=True)
for lab, tpos, c in [("chegada\n(1)", 1, BLUE), ("início\n(6)", 6, WHITE), ("término\n(10)", 10, WHITE), ("deadline\n(12)", 12, YELLOW)]:
    box(s, base_x + tpos * u - 0.02, by, 0.04, 1.2, "", fill=c, shape=MSO_SHAPE.RECTANGLE)
    tb(s, base_x + tpos * u - 0.6, by - 0.7, 1.2, 0.65, lab.split("\n"), size=12, color=c, align=PP_ALIGN.CENTER, bold=True)
table(s, 0.6, 4.75, [3.4, 5.2, 3.5], [
    ["Métrica", "Fórmula", "No exemplo"],
    ["turnaround", "término − chegada", "10 − 1 = 9"],
    ["espera", "turnaround − execução", "9 − 4 = 5"],
    ["deadline_ok?", "término ≤ deadline", "10 ≤ 12 → SIM"],
], size=14, rowh=0.38)
tb(s, 0.6, 6.4, 12.2, 0.6, "Globais: média de espera/turnaround, **throughput** = processos ÷ tempo total, **% ociosa (+overhead)**, **trocas de contexto**, **preempções**.",
   size=15, color=MUTED)

# ----------------------------------------------------------- 15. overhead --
s = slide("Troca de contexto: o custo de mudar de ideia", "Parte 2 · Escalonamento",
          "Overhead é CPU parada: ninguém avança. Preemptar demais é pagar caro.\n\n"
          "Se alguém perguntar:\n"
          "- TLB (Translation Lookaside Buffer): cache interno da CPU que guarda traduções recentes de endereço virtual -> físico. Ao trocar CR3, a TLB é limpa (flush) e os primeiros acessos ficam mais lentos.\n"
          "- 'Esfriar o cache': os dados do processo anterior ocupavam o cache L1/L2; o processo novo começa com cache misses até aquecer de novo.")
gantt(s, 0.7, 1.8, 0.55, ["P1", "P2"], "P1 P1 OV P2 P2 OV P1 P1", show_ticks=True)
tb(s, 0.7, 3.9, 6.2, 0.5, "Cada bloco vermelho = 1 u.t. em que **ninguém trabalha**", size=17)
bullets(s, 0.7, 4.5, 6.2, 2.4, [
    "Na vida real: salvar registradores, trocar **CR3**, esvaziar a TLB, esfriar o cache",
    "No simulador: `sobrecarga_contexto` ticks de CPU “perdida”",
    "Preemptar muito = justo, mas **gasta CPU só trocando**",
], size=16, after=8)
tb(s, 7.4, 1.7, 5.3, 0.5, "O mesmo caso1, custo real do overhead:", size=17, bold=True, color=GREEN)
table(s, 7.4, 2.3, [1.6, 1.2, 1.4, 1.1], [
    ["Algoritmo", "Trocas", "% perdido", "Fim"],
    ["FCFS", "2", "15,4%", "13"],
    ["PRIO", "3", "21,4%", "14"],
    ["RR (q=2)", "5", "31,2%", "16"],
    ["CFS", "9", "45,0%", "20"],
], size=15, rowh=0.45, aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER],
      hl_rows={4: 0x3A1E1B})
callout(s, 7.4, 4.75, 5.3, 1.6, "A lição", "Sem overhead, RR/CFS seriam ótimos em justiça. Com overhead = 1, quase metade da CPU do CFS vai pro lixo.", YELLOW, 15)

# ----------------------------------------------------------- 16. gantt -----
s = slide("Como ler o Gantt do SIMSO", "Parte 2 · Escalonamento",
          "Exemplo: PRIO no caso1. P1 estoura o deadline 8 e roda 3 ticks em cinza.")
legend(s, 0.6, 1.5, 13)
end = gantt(s, 0.7, 2.1, 0.6, ["P1", "P2", "P3"], "P1 OV P2 P2 P2 P2 OV P1 P1! P1! P1! OV P3 P3",
            deadlines={0: 8, 1: 12, 2: 20}, show_ticks=True)
tb(s, 0.7, 4.4, 12, 0.4, "Exemplo: **PRIO** no caso1. Uma linha por processo; o overhead aparece na linha de quem rodava antes.", size=15, color=MUTED)
bullets(s, 0.7, 4.95, 12, 2.1, [
    "**t=1** vermelho: P2 (prio 1) chegou e tirou P1 da CPU → paga troca (e conta 1 **preempção**)",
    "**t=8,9,10** cinza: P1 passou do deadline 8 (linha amarela) e ainda estava rodando → `deadline_ok? = NÃO`",
    "O Gantt é só **desenhar dois arrays** (`tl_kind` e `tl_task`), que o motor preenche tick a tick",
], size=16, after=8)

# ============================================== PARTE 3: src/sched/ =========
divider(3, "src/sched/ por dentro", "Contrato, motor, políticas e a ponte com o kernel — tudo, linha a linha")

# ----------------------------------------------------------- 18. mapa ------
s = slide("As 4 camadas do simulador", "Parte 3 · src/sched",
          "Mnemonico: policies decidem, sim_core aplica as regras, sim_engine liga ao mundo real, SIMSO mostra.")
layers = [
    (PURPLE, "SIMSO.BIN  (user/simso/)", "MOSTRA na tela e lê o teclado — Ring 3"),
    (ORANGE, "sim_engine.c  (src/sched/sim/)", "LIGA o simulador a processos reais (IRQ0, workers, janelas) — Ring 0"),
    (GREEN, "sim_core.c  (src/sched/sim/)", "APLICA AS REGRAS: tick, overhead, métricas, Gantt — puro, sem hardware"),
    (YELLOW, "policies/*.c  (src/sched/policies/)", "DECIDE quem roda: fcfs, sjf, rr, prio, edf, cfs, autoral"),
]
for i, (c, t, d) in enumerate(layers):
    y = 1.7 + i * 1.15
    box(s, 0.7, y, 5.0, 0.95, t, fill=c, fg=BG, size=16, bold=True)
    box(s, 5.8, y, 7.0, 0.95, d, fill=PANEL, size=15, line=c, align=PP_ALIGN.LEFT)
    if i < 3:
        arrow(s, 3.2, y + 0.95, 3.2, y + 1.15, WHITE, both=True)
box(s, 0.7, 6.35, 12.1, 0.6, "Por baixo de tudo: `contract/sim.h` — o header que TODOS incluem (structs, enums, cores, assinaturas)",
    fill=DARKBLUE, size=15, line=BLUE)

# ----------------------------------------------------------- 19. codigo compartilhado
s = slide("Um código, vários lugares (o contrato)", "Parte 3 · src/sched",
          "Por isso o resultado no host e identico ao do kernel: e literalmente o mesmo C.")
box(s, 4.7, 1.7, 3.9, 1.3, [P("sim.h  (contrato)", size=20, bold=True, color=BG),
                            P("structs · enums · cores", size=14, color=BG)], fill=BLUE, fg=BG)
box(s, 0.6, 3.9, 3.8, 1.5, [P("sim_core.c + policies/*.c", size=15, bold=True, color=BG, font=MONO),
                            P("compilados no KERNEL (Ring 0) e no HOST (Linux)", size=13, color=BG)], fill=GREEN, fg=BG)
box(s, 4.8, 3.9, 3.7, 1.5, [P("simso_render.c", size=15, bold=True, color=BG, font=MONO),
                            P("compilado no SIMSO.BIN (Ring 3) e no HOST", size=13, color=BG)], fill=PURPLE, fg=BG)
box(s, 8.9, 3.9, 3.9, 1.5, [P("simso_json.c", size=15, bold=True, color=BG, font=MONO),
                            P("lê o JSON — SIMSO.BIN e HOST", size=13, color=BG)], fill=ORANGE, fg=BG)
arrow(s, 5.4, 3.0, 2.5, 3.9, WHITE)
arrow(s, 6.65, 3.0, 6.65, 3.9, WHITE)
arrow(s, 7.9, 3.0, 10.8, 3.9, WHITE)
callout(s, 0.6, 5.7, 12.2, 1.2, "Por que isso importa",
        "`make -C tools test-sched` roda o MESMO sim_core e as MESMAS políticas do kernel, no Linux, em 1 segundo. "
        "Sem QEMU, sem pendrive. Se passou no host, o motor está certo no kernel.", GREEN, 16)

# ----------------------------------------------------------- 20. struct task
s = slide("struct task: a ficha do processo simulado", "Parte 3 · src/sched",
          "Três grupos de campos: o que você entrega, o que muda durante a simulação, o que sai no final.\n\n"
          "ATENÇÃO para não misturar na arguição (Slide 7 vs Slide 20):\n"
          "- struct proc (Slide 7) = estados do KERNEL REAL (PROC_DEAD, PROC_EXEC, PROC_BLOCK, PROC_READY).\n"
          "- struct task (Slide 20) = estados do SIMULADOR DISCRETO (TASK_PENDING, TASK_READY, TASK_RUNNING, TASK_BLOCKED, TASK_DONE).\n"
          "São duas máquinas de estados separadas: o sim_core só enxerga struct task.")
groups = [
    (BLUE, "ENTRADA (do JSON)", [("name, bin_name", "\"P1\", \"SORT.BIN\""), ("arrival", "chegada"), ("burst", "tempo de CPU (0 = até sys_exit)"),
                                 ("priority", "1 = mais importante"), ("deadline", "absoluto"), ("num_pages", "bônus VM")]),
    (ORANGE, "RUNTIME (muda a cada tick)", [("remaining", "quanto falta"), ("vruntime", "tempo virtual do CFS"),
                                           ("slice_used", "ticks seguidos (quantum RR)"), ("state", "PENDING/READY/RUNNING/BLOCKED/DONE"),
                                           ("user_data", "rascunho da política")]),
    (GREEN, "RESULTADO (tabela final)", [("start", "1º tick que rodou"), ("finish", "término"), ("wait / turnaround", "métricas"),
                                        ("preemptions", "quantas vezes foi cortado"), ("ok", "1 se finish ≤ deadline"), ("page_faults", "bônus VM")]),
]
for i, (c, t, fl) in enumerate(groups):
    x = 0.5 + i * 4.2
    box(s, x, 1.65, 4.0, 0.6, t, fill=c, fg=BG, size=17, bold=True)
    box(s, x, 2.25, 4.0, 4.1, "", fill=PANEL, line=c, lw=2)
    for j, (f, d) in enumerate(fl):
        tb(s, x + 0.1, 2.35 + j * 0.66, 1.65, 0.6, f, size=13, color=c, bold=True, font=MONO, anchor=MSO_ANCHOR.MIDDLE)
        tb(s, x + 1.8, 2.35 + j * 0.66, 2.15, 0.6, d, size=13, anchor=MSO_ANCHOR.MIDDLE)
tb(s, 0.5, 6.5, 12.3, 0.5, "Estados: `PENDING` (não chegou) → `READY` → `RUNNING` → `DONE`  (`BLOCKED` = esperando disco, bônus)", size=14, color=MUTED)

# ----------------------------------------------------------- 21. struct sim
s = slide("struct sim: o estado do mundo inteiro", "Parte 3 · src/sched",
          "Uma unica struct guarda tudo. E ela que o SIMSO.BIN recebe via SYS_SIM_POLL e desenha.")
box(s, 0.6, 1.65, 12.1, 5.2, "", fill=PANEL, line=GRID)
sections = [
    (BLUE, "Configuração", "alg · quantum · overhead\ndisk_cost · seed · n\ntasks[64]  (as struct task)"),
    (GREEN, "Linha do tempo (o Gantt)", "tl_kind[512]  → O QUE houve no tick (cor)\ntl_task[512]  → QUEM rodou (linha)"),
    (YELLOW, "Contadores globais", "total_ticks · idle_ticks · overhead_ticks\nctx_switches · total_preemptions"),
    (ORANGE, "Cursores internos do motor", "now (relógio) · done_count · finished\ncur · last · pending_next · overhead_left"),
]
for i, (c, t, d) in enumerate(sections):
    x = 0.8 + (i % 2) * 6.0
    y = 1.85 + (i // 2) * 2.45
    box(s, x, y, 5.7, 0.55, t, fill=c, fg=BG, size=17, bold=True)
    box(s, x, y + 0.55, 5.7, 1.6, d.split("\n"), fill=0x161C25, size=15, line=c, font=MONO)

# ----------------------------------------------------------- 22. timeline arrays
s = slide("O Gantt é só dois arrays", "Parte 3 · src/sched",
          "record_tick() grava um quadradinho. render_gantt() só lê esses arrays e pinta.\n\n"
          "Pergunta óbvia (comparando com o Slide 16): 'Se tl_task[t] é -1 no OVERHEAD, como o render sabe em qual linha pintar o bloco vermelho?'\n"
          "- Resposta: no simso_render.c (função prev_task(s, t), linha 213), quando o tick é TICK_OVERHEAD e tl_task == -1, o renderizador olha para trás no array até achar o último processo que rodou e pinta o bloco vermelho na linha dele (ex.: t=1 fica na linha de P1).")
tb(s, 0.6, 1.5, 12, 0.5, "Exemplo: os 7 primeiros ticks do PRIO no caso1:", size=18)
ticks = list(range(7))
kinds = ["EXEC", "OVERHEAD", "EXEC", "EXEC", "EXEC", "EXEC", "OVERHEAD"]
tasks_ = ["0", "-1", "1", "1", "1", "1", "-1"]
kc = [GREEN, RED, GREEN, GREEN, GREEN, GREEN, RED]
tb(s, 0.5, 2.15, 1.8, 0.5, "tick", size=14, color=GRAY, bold=True, font=MONO, anchor=MSO_ANCHOR.MIDDLE)
tb(s, 0.5, 2.8, 1.8, 0.6, "tl_kind[t]", size=14, color=GRAY, bold=True, font=MONO, anchor=MSO_ANCHOR.MIDDLE)
tb(s, 0.5, 3.55, 1.8, 0.6, "tl_task[t]", size=14, color=GRAY, bold=True, font=MONO, anchor=MSO_ANCHOR.MIDDLE)
for i in ticks:
    x = 2.3 + i * 1.45
    box(s, x, 2.15, 1.35, 0.5, str(i), fill=GRID, size=16, bold=True, shape=MSO_SHAPE.RECTANGLE)
    box(s, x, 2.8, 1.35, 0.6, kinds[i], fill=kc[i], fg=BG, size=12, bold=True, shape=MSO_SHAPE.RECTANGLE)
    box(s, x, 3.55, 1.35, 0.6, tasks_[i], fill=0x161C25, size=18, bold=True, shape=MSO_SHAPE.RECTANGLE, line=GRID)
code(s, 0.6, 4.55, 6.5, 1.8,
     "static void record_tick(struct sim *s,\n"
     "                        enum tick_kind kind, int idx)\n"
     "{\n"
     "    if (s->now < SIM_MAX_TICKS) {\n"
     "        s->tl_kind[s->now] = kind;\n"
     "        s->tl_task[s->now] = idx;\n"
     "    }\n}", size=13)
bullets(s, 7.4, 4.55, 5.4, 2.4, [
    "`tl_task = -1` → ninguém na CPU (idle ou overhead)",
    "Teto de **512 ticks** (`SIM_MAX_TICKS`)",
    "Render lê do tick 0 até `total_ticks-1` e pinta cada célula",
], size=16, after=8)

# ----------------------------------------------------------- 23. sim_step
s = slide("sim_step(): o motor avança 1 tick", "Parte 3 · src/sched",
          "Arquivo: src/sched/sim/sim_core.c. Cada chamada = exatamente 1 tick (s->now++). Memorize a ordem dos 5 passos.")
flow = [
    ("0", "Acabou?", "todos DONE ou now ≥ 512\n→ total_ticks, retorna false", GRAY),
    ("1", "Admitir chegadas", "PENDING com arrival ≤ now\n→ READY (vruntime = now·1024)", BLUE),
    ("2", "Overhead pendente?", "overhead_left > 0\n→ grava OV, now++, return", RED),
    ("3", "Perguntar à política", "next = pick_*()\nse -1 → grava IDLE, return", YELLOW),
    ("4", "Troca de contexto?", "next ≠ last → conta troca/\npreempção, paga overhead", ORANGE),
    ("5", "Executar 1 tick", "grava EXEC/MISS, remaining--,\nse 0 → DONE + métricas", GREEN),
]
for i, (n, t, d, c) in enumerate(flow):
    x = 0.45 + (i % 3) * 4.2
    y = 1.7 + (i // 3) * 2.4
    box(s, x, y, 3.9, 0.6, f"{n}.  {t}", fill=c, fg=BG, size=18, bold=True)
    box(s, x, y + 0.6, 3.9, 1.3, d.split("\n"), fill=PANEL, size=14, line=c, font=MONO)
for i in range(5):
    if i == 2:
        arrow(s, 12.3, 3.6, 12.3, 4.1, MUTED, dash=True)
        continue
    x = 0.45 + (i % 3) * 4.2 + 3.9
    y = 1.7 + (i // 3) * 2.4 + 0.3
    arrow(s, x, y, x + 0.3, y, WHITE)
tb(s, 0.5, 6.55, 12.3, 0.5, "Passos 2, 3 e 4 podem terminar o tick antes (`return true`): só o passo 5 de fato executa o processo.", size=15, color=MUTED)

# ----------------------------------------------------------- 24. trace
s = slide("Rodando o motor à mão: PRIO no caso1", "Parte 3 · src/sched",
          "Siga a tabela olhando o Gantt. Resultado: 3 trocas de contexto e 1 preempcao, igual ao simulador.")
gantt(s, 0.5, 1.5, 0.4, ["P1", "P2", "P3"], "P1 OV P2 P2 P2 P2 OV P1 P1! P1! P1! OV P3 P3",
      deadlines={0: 8, 1: 12, 2: 20}, show_ticks=True, label_w=0.45, fs=10)
table(s, 0.5, 3.2, [0.9, 1.0, 10.4], [
    ["tick", "quem", "o que o motor fez"],
    ["0", "P1", "Só P1 chegou → pick=P1. `last=-1` (1ª vez) → sem troca, sem overhead. Executa."],
    ["1", "OV", "P2 chegou (prio 1 < 2) → pick=P2 ≠ last. P1 ainda RUNNING → **PREEMPÇÃO**. ctx=1, paga overhead."],
    ["2–5", "P2", "P2 executa 4 ticks. remaining chega a 0 → DONE, finish=6, `cur=-1`."],
    ["6", "OV", "pick=P1 (prio 2 < 3). last=P2 ≠ P1, mas P2 já acabou → troca **sem** preempção. ctx=2."],
    ["7", "P1", "Executa; now=7 < deadline 8 → verde."],
    ["8–10", "P1!", "now ≥ 8 → **TICK_MISS** (cinza). finish=11 > 8 → `ok=0`."],
    ["11", "OV", "Troca para P3. ctx=3.     12–13: P3 executa e termina em 14 (ok)."],
], size=12, rowh=0.4)

# ----------------------------------------------------------- 25. cur/last/pending
s = slide("cur, last e pending_next: os 3 ponteiros", "Parte 3 · src/sched",
          "Esse é o trecho mais confuso do motor — explique comparando overhead == 1 vs overhead >= 2:\n"
          "- Com overhead == 1: no tick 1, o passo 4 grava o único tick de OV, faz overhead_left = 1 - 1 = 0 e JÁ promove pending_next -> cur no final do próprio tick 1! Por isso no tick 2, P2 já entra executando direto (o passo 2 nunca chega a rodar).\n"
          "- Com overhead == 2 (ou mais): no tick 1, overhead_left = 1, então cur fica -1 e P2 fica estacionado em pending_next. No tick 2, o passo 2 consome o 2º tick de OV, zera overhead_left e aí sim promove pending_next -> cur para P2 rodar no tick 3.")
for i, (c, n, d) in enumerate([
    (GREEN, "cur", "Quem está na CPU **agora**.\n`-1` se idle ou pagando overhead."),
    (BLUE, "last", "Quem foi o **último** a rodar.\nContinua valendo mesmo após DONE ou idle."),
    (ORANGE, "pending_next", "Quem **vai** rodar depois do overhead.\nFica “estacionado” aqui."),
]):
    x = 0.6 + i * 4.15
    box(s, x, 1.65, 3.9, 0.6, n, fill=c, fg=BG, size=22, bold=True, font=MONO)
    box(s, x, 2.25, 3.9, 1.3, d.split("\n"), fill=PANEL, line=c, size=15)
tb(s, 0.6, 3.8, 12, 0.5, "Como eles mudam numa troca P1 → P2 (exemplo com `overhead = 2` para ver o `pending_next`):", size=17, bold=True)
table(s, 0.6, 4.35, [2.7, 1.5, 1.5, 2.0, 4.4], [
    ["momento", "cur", "last", "pending_next", "o que aconteceu"],
    ["tick 0 (P1 roda)", "P1", "P1", "−", "execução normal"],
    ["tick 1: política diz P2", "− (-1)", "P2", "P2", "passo 4: 1º OV, estaciona P2 (`ov_left=1`)"],
    ["tick 2 (2º OV termina)", "P2", "P2", "−", "passo 2: `ov_left=0` → promove `pending → cur`"],
], size=14, rowh=0.5)
tb(s, 0.6, 6.5, 12.2, 0.5, "Com `overhead = 1`, `ov_left` já nasce 0 no tick 1 → a promoção ocorre no fim do próprio passo 4 e P2 já roda no tick 2.", size=14, color=MUTED)

# ----------------------------------------------------------- 26. contrato pick
s = slide("Uma política é só uma função", "Parte 3 · src/sched",
          "Isso e o que torna o trabalho do Petra e do Dante independente do resto do kernel.")
box(s, 0.6, 2.0, 3.6, 1.8, ["tabela de tarefas", P("estado, remaining,\ndeadline, priority,\nvruntime...", size=13, color=MUTED)], fill=PANEL, line=BLUE, size=17, bold=True)
box(s, 5.2, 2.0, 3.0, 1.8, [P("pick_*()", size=24, bold=True, color=BG, font=MONO), P("a política", size=14, color=BG)], fill=YELLOW, fg=BG)
box(s, 9.3, 2.0, 3.4, 1.8, [P("índice da tarefa", size=17, bold=True), P("0..n-1, ou -1 = CPU ociosa", size=13, color=MUTED)], fill=PANEL, line=GREEN)
arrow(s, 4.2, 2.9, 5.2, 2.9, WHITE)
arrow(s, 8.2, 2.9, 9.3, 2.9, WHITE)
code(s, 0.6, 4.2, 12.1, 0.9,
     "int pick_fcfs(struct task *t, uint32_t n, int cur, uint32_t now, uint32_t q);",
     size=17)
bullets(s, 0.6, 5.3, 12.1, 1.6, [
    "`t`/`n`: a tabela e quantas tarefas  ·  `cur`: quem está rodando  ·  `now`: tick atual  ·  `q`: quantum",
    "A política **só lê a tabela e responde**. Quem executa, conta overhead e mede é o `sim_core`.",
    "Regra: Ring 0 → só inteiros, sem malloc, sem stdio",
], size=16, after=8)

# ----------------------------------------------------------- 27. fcfs/sjf
s = slide("FCFS e SJF: as não preemptivas", "Parte 3 · src/sched · policies",
          "A linha amarela e o que faz a politica ser nao preemptiva: se ja ha alguem rodando, devolve ele.")
tb(s, 0.6, 1.5, 6, 0.5, "fcfs.c — menor chegada", size=20, bold=True, color=BLUE)
code(s, 0.6, 2.05, 6.0, 3.0,
     "if (cur >= 0 && t[cur].state == TASK_RUNNING)\n"
     "    return cur;          // ← NÃO PREEMPTIVO\n"
     "\n"
     "int best = -1; uint32_t best_arr = MAX;\n"
     "for (i = 0; i < n; i++)\n"
     "  if (t[i].state == TASK_READY &&\n"
     "      t[i].arrival < best_arr) {\n"
     "      best_arr = t[i].arrival; best = i; }\n"
     "return best;", size=13, hl={1})
tb(s, 6.9, 1.5, 6, 0.5, "sjf.c — menor burst", size=20, bold=True, color=GREEN)
code(s, 6.9, 2.05, 5.9, 3.0,
     "if (cur >= 0 && t[cur].state == TASK_RUNNING)\n"
     "    return cur;          // ← NÃO PREEMPTIVO\n"
     "\n"
     "for (i = 0; i < n; i++)\n"
     "  if (t[i].state == TASK_READY)\n"
     "    if (best < 0 ||\n"
     "        t[i].burst < t[best].burst ||\n"
     "        (== && arrival menor))   // desempate\n"
     "      best = i;", size=13, hl={1})
callout(s, 0.6, 5.35, 6.0, 1.5, "FCFS (fila do banco)", "Simples e justo na ordem de chegada, mas um processo longo na frente faz todo mundo esperar (efeito comboio).", BLUE, 14)
callout(s, 6.9, 5.35, 5.9, 1.5, "SJF (caixa rápido)", "Menor espera média possível (3,67 no caso1), mas ignora deadline: no caso1 P2 estoura (termina em 13 > 12).", GREEN, 14)

# ----------------------------------------------------------- 28. rr
s = slide("Round-Robin: cada um tem sua fatia", "Parte 3 · src/sched · policies",
          "user_data funciona como número de senha da fila. Quem estoura o quantum pega senha nova (fim da fila).\n\n"
          "De onde vem max_seq em rr.c (linhas 11-19)?\n"
          "- Não é uma variável global! A cada chamada de pick_rr(), um loop percorre t[0..n-1] e acha o maior user_data existente (max_seq).\n"
          "- Tarefas recém-chegadas têm user_data == 0, então recebem ++max_seq (entram no fim da fila).\n"
          "- Quando cur atinge slice_used >= q, também recebe ++max_seq e vai pro fim da fila.")
tb(s, 0.6, 1.5, 12, 0.5, "Truque do `rr.c`: usa `user_data` como **número de senha** (ordem na fila FIFO)", size=18)
rows_ = [
    ("t=0", "P1 chega → senha 1", [("P1", 1, BLUE)], "P1 roda"),
    ("t=1", "P2 chega → senha 2", [("P1", 1, BLUE), ("P2", 2, PURPLE)], "P1 continua (slice 1 < q=2)"),
    ("t=2", "quantum de P1 acabou", [("P2", 2, PURPLE), ("P1", 3, BLUE)], "P1 ganha senha 3 → fim da fila → roda P2"),
]
for i, (tt, ev, q, res) in enumerate(rows_):
    y = 2.2 + i * 1.0
    tb(s, 0.6, y, 0.9, 0.7, tt, size=16, bold=True, color=CYAN, anchor=MSO_ANCHOR.MIDDLE, font=MONO)
    tb(s, 1.5, y, 3.3, 0.7, ev, size=15, anchor=MSO_ANCHOR.MIDDLE)
    for j, (n, sq, c) in enumerate(q):
        box(s, 4.9 + j * 1.3, y + 0.05, 1.2, 0.6, f"{n}  #{sq}", fill=c, fg=BG, size=15, bold=True)
    tb(s, 7.7, y, 5.0, 0.7, res, size=14, anchor=MSO_ANCHOR.MIDDLE, color=MUTED)
code(s, 0.6, 5.35, 7.4, 1.55,
     "if (cur está RUNNING) {\n"
     "    if (t[cur].slice_used < q) return cur;   // ainda tem fatia\n"
     "    t[cur].user_data = ++max_seq;            // vai pro FIM da fila\n"
     "}   // depois: escolhe a menor senha (user_data)", size=12, hl={2})
callout(s, 8.2, 5.35, 4.6, 1.55, "Custo", "q=2 e overhead=1 → a cada 2 ticks de trabalho, 1 de troca: **31% de desperdício** no caso1.", YELLOW, 14)

# ----------------------------------------------------------- 29. prio/edf/cfs
s = slide("PRIO, EDF e CFS: mesmo esqueleto, critério diferente", "Parte 3 · src/sched · policies",
          "Insight: o Petra escreveu 3 politicas com o mesmo codigo, trocando so o campo comparado.")
code(s, 0.6, 1.6, 7.0, 3.0,
     "int best = -1;\n"
     "if (cur está RUNNING) best = cur;   // quem roda sai na frente\n"
     "for (i = 0; i < n; i++) {\n"
     "  if (t[i] é READY ou RUNNING) {\n"
     "    if (best < 0 || t[i].CAMPO < t[best].CAMPO)\n"
     "        best = i;\n"
     "  }\n"
     "}\n"
     "return best;", size=13, hl={4})
table(s, 7.9, 1.6, [1.3, 1.9, 1.7], [
    ["Política", "CAMPO", "escolhe"],
    ["PRIO", "priority", "o menor"],
    ["EDF", "deadline", "o menor"],
    ["CFS", "vruntime", "o menor"],
], size=15, rowh=0.55, aligns=[PP_ALIGN.LEFT] * 3)
tb(s, 7.9, 3.95, 4.9, 0.8, "Só a linha amarela muda. Comparar com `<` (estrito) faz **quem já está rodando vencer o empate** → evita troca à toa.", size=14, color=MUTED)
callout(s, 0.6, 4.95, 4.0, 1.9, "PRIO", "Preemptivo por prioridade (1 = maior). Risco: starvation e cascata de overheads (caso3).", BLUE, 14)
callout(s, 4.75, 4.95, 4.0, 1.9, "EDF", "Quem tem o deadline mais perto passa na frente. Ótimo p/ deadlines, mas roda tarefa mesmo já perdida.", GREEN, 14)
callout(s, 8.9, 4.95, 3.9, 1.9, "CFS", "Escolhe o menor tempo virtual. Justo, mas troca muito e sofre com overhead.", ORANGE, 14)

# ----------------------------------------------------------- 30. cfs
s = slide("CFS: tempo virtual, passo a passo", "Parte 3 · src/sched · policies",
          "vruntime sobe mais rápido para prioridade pior (número maior). Quem tem menor vruntime é quem está 'devendo' CPU.\n"
          "Note que nos ticks 1 e 4 ocorre OVERHEAD (OV), por isso o vruntime não muda nesses ticks — bate 100% com o Gantt real do caso1: [P1][OV][P2][P2][OV][P1]...")
bullets(s, 0.6, 1.5, 12.2, 1.3, [
    "Cada tick rodado soma `prio × 1024` ao `vruntime` da tarefa (`sim_core.c`). Chegada: `vruntime = now × 1024`.",
    "Prioridade 1 (importante) envelhece **devagar**; prioridade 4 envelhece **rápido**. Roda sempre o **menor** vruntime.",
], size=16, after=6)
table(s, 0.6, 3.0, [0.9, 2.2, 2.2, 2.2, 4.6], [
    ["tick", "na CPU", "vruntime P1", "vruntime P2", "decisão"],
    ["0", "P1", "0 → 2048", "−", "P1 prio 2: +2048 por tick"],
    ["1", "OV (→ P2)", "2048", "1024", "P2 chega (1024 < 2048) → troca (paga OV, sem somar)"],
    ["2", "P2", "2048", "1024 → 2048", "P2 prio 1: +1024 por tick"],
    ["3", "P2", "2048", "2048 → 3072", "empate (2048 == 2048): `<` estrito mantém P2"],
    ["4", "OV (→ P1)", "2048", "3072", "2048 < 3072 → troca de volta para P1 (paga OV)"],
], size=13, rowh=0.5, hl_rows={2: 0x3A1E1B, 5: 0x3A1E1B})
callout(s, 0.6, 6.15, 12.2, 0.8, "Resultado no caso1", "Muita alternância: 9 trocas, 45% de overhead. Justo, mas caro. (O Linux real usa uma granularidade mínima para evitar isso.)", YELLOW, 14)

# ----------------------------------------------------------- 31. autoral
s = slide("Autoral: score dinâmico (nossa política)", "Parte 3 · src/sched · policies",
          "Arquivo: src/sched/policies/autoral.c (Dante). Pesos heuristicos definidos a mao, sem treino.")
box(s, 0.6, 1.55, 12.1, 0.9, "score  =  4 × urgência  +  3 × prioridade  +  1 × idade  (+32 se está na CPU)",
    fill=DARKBLUE, size=18, bold=True, line=BLUE, font=MONO)
parts = [
    (RED, "urgência", "folga = deadline − agora − restante\nfolga pequena → urgência alta (máx 32)\nfolga < 0 → urgência 0 (causa perdida)"),
    (BLUE, "prioridade", "8 − priority\nprio 1 → 7 pontos\nprio ≥ 8 → 0 pontos"),
    (GREEN, "idade", "tempo esperando na fila\n= agora − chegada − já executado\nevita starvation"),
    (YELLOW, "bônus +32", "só para quem está na CPU\nevita trocar (e pagar overhead)\npor diferença pequena"),
]
for i, (c, t, d) in enumerate(parts):
    x = 0.6 + i * 3.05
    box(s, x, 2.7, 2.9, 0.55, t, fill=c, fg=BG, size=18, bold=True)
    box(s, x, 3.25, 2.9, 1.9, d.split("\n"), fill=PANEL, line=c, size=13)
callout(s, 0.6, 5.4, 12.1, 1.45, "Em uma frase",
        "Combina o que EDF (deadline), PRIO (prioridade) e FCFS (espera) olham separadamente. Desiste de tarefas "
        "com deadline já perdido, mas a idade as traz de volta no final.", GREEN, 16)

# ----------------------------------------------------------- 32. autoral ex
s = slide("Autoral: conta feita à mão (caso3, tick 1)", "Parte 3 · src/sched · policies",
          "Confere com o Gantt do caso3: [P1][OV][P2]... O Autoral preempta P1 no tick 1.\n"
          "Entradas completas do caso3 (quantum=2, overhead=1):\n"
          "- P1: cheg=0, exec=6, dead=20, prio=3\n"
          "- P2: cheg=1, exec=3, dead=6,  prio=2\n"
          "- P3: cheg=2, exec=2, dead=30, prio=1\n"
          "- P4: cheg=3, exec=4, dead=8,  prio=4")
tb(s, 0.6, 1.38, 12.2, 0.4, "`caso3`: P1(0,6,d=20,p=3) · P2(1,3,d=6,p=2) · P3(2,2,d=30,p=1) · P4(3,4,d=8,p=4)  |  now=1 (P1 rodou 1 tick, **P2 chegou**)", size=13)
table(s, 0.6, 2.0, [2.4, 3.8, 3.0, 2.9], [
    ["componente", "P1 (está na CPU)", "P2 (nova)", "comentário"],
    ["folga", "20−1−5 = 14", "6−1−3 = 2", "P2 está apertada"],
    ["urgência (32−folga)", "32−14 = 18", "32−2 = 30", "×4"],
    ["prioridade (8−p)", "8−3 = 5", "8−2 = 6", "×3"],
    ["idade", "1−0−1 = 0", "1−1−0 = 0", "×1"],
    ["bônus de permanência", "+32", "0", "só P1"],
], size=14, rowh=0.5)
box(s, 0.6, 5.5, 5.9, 1.2, [P("P1:  4×18 + 3×5 + 0 + 32", size=18, font=MONO, bold=True), P("= 119", size=26, bold=True, color=BLUE)], fill=PANEL, line=BLUE)
box(s, 6.9, 5.5, 5.9, 1.2, [P("P2:  4×30 + 3×6 + 0 + 0", size=18, font=MONO, bold=True), P("= 138   ← vence!", size=26, bold=True, color=GREEN)], fill=PANEL, line=GREEN)

# ----------------------------------------------------------- 33. resultados
s = slide("Comparando as 7 políticas (caso3)", "Parte 3 · src/sched · policies",
          "Caso3: P1(0,6,d=20,p=3), P2(1,3,d=6,p=2), P3(2,2,d=30,p=1), P4(3,4,d=8,p=4).\n"
          "Por que 3/4 é o máximo teórico? O tick 0 é obrigatoriamente de P1 e o tick 1 é OV; sobram só 6 ticks (2..7) para 3 de P2 + 4 de P4 + 1 de OV = 8 ticks. Logo P2 e P4 não cabem juntos.\n"
          "Por que Autoral (espera 7.00, turn 10.75) bate EDF (7.25, 11.00)? Quando P2 termina em t=5, P4 já não cabe no deadline 8. O EDF ainda roda P4 na hora (atrasando P1 e P3); o Autoral detecta folga < 0 em P4, zera sua urgência, termina P1 e P3 primeiro e traz P4 no fim via aging.")
cd = CategoryChartData()
cd.categories = ["FCFS", "SJF", "RR", "PRIO", "EDF", "CFS", "AUTORAL"]
cd.add_series("Espera média", (6.50, 6.25, 11.00, 7.00, 7.25, 12.75, 7.00))
cd.add_series("Turnaround médio", (10.25, 10.00, 14.75, 10.75, 11.00, 16.50, 10.75))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.5), Inches(1.5), Inches(7.4), Inches(4.4), cd)
ch = gf.chart
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.BOTTOM
ch.legend.include_in_layout = False
ch.legend.font.size = Pt(12)
ch.legend.font.color.rgb = rgb(WHITE)
for ser, col in zip(ch.series, [BLUE, ORANGE]):
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = rgb(col)
ch.category_axis.tick_labels.font.size = Pt(12)
ch.category_axis.tick_labels.font.color.rgb = rgb(WHITE)
ch.value_axis.tick_labels.font.size = Pt(12)
ch.value_axis.tick_labels.font.color.rgb = rgb(WHITE)
ch.value_axis.major_gridlines.format.line.color.rgb = rgb(GRID)
table(s, 8.2, 1.6, [1.5, 0.9, 1.1, 1.1], [
    ["alg", "trocas", "overhead", "deadlines"],
    ["FCFS", "3", "16,7%", "2/4"],
    ["SJF", "3", "16,7%", "2/4"],
    ["RR", "7", "31,8%", "2/4"],
    ["PRIO", "5", "25,0%", "2/4"],
    ["EDF", "4", "21,1%", "3/4"],
    ["CFS", "12", "44,4%", "1/4"],
    ["AUTORAL", "4", "21,1%", "3/4"],
], size=13, rowh=0.43, aligns=[PP_ALIGN.LEFT] + [PP_ALIGN.CENTER] * 3,
      hl_rows={5: 0x1E5631, 7: 0x1E5631})
callout(s, 0.5, 6.05, 12.3, 0.85, "Leitura", "Menor espera: SJF. Mais deadlines: EDF e AUTORAL. Pior: CFS e RR, penalizados pelo overhead. Não existe algoritmo universalmente melhor.", YELLOW, 14)

# ====================================================== PARTE 4: ENGINE =====
divider(4, "sim_engine: a ponte com o kernel", "Como as decisões do sim_core viram processos de verdade ocupando a CPU")

# ----------------------------------------------------------- 35. porque
s = slide("Por que precisa de uma ponte?", "Parte 4 · sim_engine",
          "O sim_core so faz contas. O engine faz o kernel OBEDECER a essas contas.")
box(s, 0.6, 1.7, 5.2, 2.1, [P("sim_core.c", size=22, bold=True, color=BG, font=MONO),
                            P("Matemática pura: “no tick 7, P1 roda”.\nNão toca em hardware.", size=15, color=BG)], fill=GREEN, fg=BG)
box(s, 7.5, 1.7, 5.2, 2.1, [P("sim_engine.c", size=22, bold=True, color=BG, font=MONO),
                            P("Faz o processo REAL de P1 ser o que ocupa a CPU de verdade naquele tick.", size=15, color=BG)], fill=ORANGE, fg=BG)
arrow(s, 5.8, 2.75, 7.5, 2.75, WHITE, label="active_slot")
tb(s, 0.6, 4.1, 12, 0.5, "Sem o engine: só um desenho. Com o engine: **processos reais** de verdade se revezando.", size=19)
bullets(s, 0.6, 4.8, 12.1, 2.2, [
    "Cada tarefa do JSON vira um processo Ring 3 real (`WORKER.BIN`, `SORT.BIN`, `LIFE.BIN`, `PLASMA.BIN`)",
    "O simulador diz **quem**; o kernel dá a CPU de verdade para esse processo (`proc_sched` → `sim_engine_tick`)",
    "Dados reais voltam: os workers desenham numa janelinha que aparece no SIMSO (SYS_WIN_BLIT)",
], size=17, after=10)

# ----------------------------------------------------------- 36. pool
s = slide("O pool de workers", "Parte 4 · sim_engine",
          "Vars globais do sim_engine.c: s_worker_pool, s_worker_bin, s_worker_pool_count, s_owner.\n"
          "Apresentamos o pool e o ritmo de 24 IRQs ANTES do código de sim_engine_tick() para todas as variáveis já fazerem sentido!")
tb(s, 0.6, 1.5, 12, 0.5, "1 slot por tarefa do JSON. Todos ficam **BLOCK**, só o escolhido da vez roda.", size=18)
slots = [("slot 0", "P1", "SORT.BIN", "RODANDO", GREEN), ("slot 1", "P2", "LIFE.BIN", "BLOCK", GRAY),
         ("slot 2", "P3", "PLASMA.BIN", "BLOCK", GRAY), ("slot 3", "-", "(vazio)", "", GRAY)]
for i, (a, b, c_, d, col) in enumerate(slots):
    x = 0.6 + i * 3.1
    box(s, x, 2.2, 2.9, 1.9, [P(a, size=13, color=BG), P(b + "  →  " + c_, size=17, bold=True, color=BG), P(d, size=14, bold=True, color=BG)],
        fill=col, fg=BG)
table(s, 0.6, 4.4, [3.3, 8.8], [
    ["variável", "papel"],
    ["s_worker_pool[i]", "o processo (struct proc) real da tarefa i; reaproveitado entre execuções"],
    ["s_worker_bin[i]", "nome do binário carregado ali → só recria o processo se o bin_name mudar"],
    ["s_owner", "o SIMSO.BIN que iniciou; recebe a CPU no idle/overhead e no fim"],
], size=13, rowh=0.5)
tb(s, 0.6, 6.5, 12.2, 0.5, "`ensure_workers()`: lê o binário da FAT32 (ou usa o fallback de 2 bytes `jmp .`) e chama `proc_create_sized`.", size=14, color=MUTED)

# ----------------------------------------------------------- 37. pacing
s = slide("Ritmo ao vivo: 24 IRQs por tick", "Parte 4 · sim_engine",
          "Com s_irq_pace=24, cada tick do simulador dura 240 ms para dar tempo de ver os workers. A cada 4 IRQs o SIMSO atualiza a tela (25 FPS).")
tb(s, 0.6, 1.4, 12.2, 0.5, "Modo animado (`SIM_START_LIVE`): 1 tick = **24 IRQ0 = 240 ms**. Cada célula = 1 IRQ0 (10 ms):", size=16)
for i in range(24):
    ui = (i & 3) == 3
    box(s, 0.55 + i * 0.5, 2.5, 0.46, 0.8, str(i), fill=CYAN if ui else GREEN, fg=BG, size=11, bold=True, shape=MSO_SHAPE.RECTANGLE)
box(s, 0.55, 2.0, 0.46, 0.4, "", fill=YELLOW, shape=MSO_SHAPE.RECTANGLE)
tb(s, 1.1, 1.95, 6, 0.45, "← IRQ 0: o `sim_step()` avança o simulador", size=13, color=YELLOW)
box(s, 0.6, 3.7, 0.3, 0.3, "", fill=GREEN, shape=MSO_SHAPE.RECTANGLE)
tb(s, 1.0, 3.62, 5.5, 0.4, "CPU → worker real escolhido (18 de 24)", size=14)
box(s, 6.6, 3.7, 0.3, 0.3, "", fill=CYAN, shape=MSO_SHAPE.RECTANGLE)
tb(s, 7.0, 3.62, 5.8, 0.4, "CPU → SIMSO.BIN redesenha (6 de 24 = a cada 40 ms)", size=14)
bullets(s, 0.6, 4.4, 12.2, 2.5, [
    "`(sub & 3) == 3` → a cada 4º IRQ a CPU vai para `s_owner`: **UI a ~25 FPS** sem atrapalhar o worker",
    "Modo rápido (teclas 1–7): `s_irq_pace = 1` → 1 IRQ0 por tick, o Gantt sai quase instantâneo",
    "Se não há `bin_name` nenhum (só WORKER.BIN) não há o que ver ao vivo → roda rápido",
], size=16, after=10)

# ----------------------------------------------------------- 38. tick fluxo
s = slide("Um tick, por dentro do sim_engine_tick()", "Parte 4 · sim_engine",
          "Arquivo: src/sched/sim/sim_engine.c, função sim_engine_tick(). Chamada a cada IRQ0 durante a simulação.\n"
          "Agora todas as variáveis (s_worker_pool, s_owner, s_irq_pace, s_irq_subtick) já foram explicadas nos 2 slides anteriores!")
seq = [
    ("IRQ0 (10 ms)", BLUE),
    ("proc_sched()\nengine ativo?", YELLOW),
    ("sim_engine_tick()", ORANGE),
    ("sim_step()\n(sim_core)", GREEN),
    ("active_slot\n→ worker real", PURPLE),
]
for i, (t, c) in enumerate(seq):
    x = 0.5 + i * 2.55
    box(s, x, 1.8, 2.3, 1.2, t.split("\n"), fill=c, fg=BG, size=15, bold=True)
    if i < 4:
        arrow(s, x + 2.3, 2.4, x + 2.55, 2.4, WHITE)
code(s, 0.6, 3.4, 12.1, 3.4,
     "struct proc *sim_engine_tick(void) {\n"
     "    if (s_irq_subtick == 0) {                // só 1 em cada 's_irq_pace' IRQs avança o simulador\n"
     "        bool running = sim_step(&s_sim, &active);\n"
     "        s_active_slot = active;               // quem o sim_core mandou rodar\n"
     "        if (!running) { s_state = DONE; ... return s_owner; }   // fim: devolve p/ SIMSO.BIN\n"
     "    }\n"
     "    ...\n"
     "    if (s_irq_pace > 1 && (sub & 3) == 3)  return s_owner;     // fatia do SIMSO.BIN (UI)\n"
     "    if (s_active_slot >= 0) return s_worker_pool[s_active_slot]; // o worker escolhido!\n"
     "    return s_owner;                         // idle/overhead: SIMSO usa a CPU\n"
     "}", size=13, hl={2, 7, 8})

# ----------------------------------------------------------- 39. start/poll
s = slide("Start e poll: nunca bloquear em Ring 0", "Parte 4 · sim_engine",
          "Analogia: lanchonete. Você faz o pedido (start), recebe uma senha e volta a fazer outra coisa; confere de tempos em tempos (poll).\n\n"
          "Explicação simples de sti; hlt e int_frame (cai na pergunta 3 do Slide 51!):\n"
          "- `sti; hlt`: liga interrupções e coloca a CPU para dormir esperando o próximo IRQ0.\n"
          "- `int_frame`: a 'foto' dos registradores do programa (Ring 3) que a CPU salva na pilha ao entrar no kernel para saber voltar depois.\n"
          "- Se o kernel dormisse dentro da syscall com `sti; hlt` e o IRQ0 trocasse de processo, o `int_frame` de Ring 0 sobrescreveria o contexto salvo de Ring 3 do SIMSO.BIN!")
for i, (t, c) in enumerate([("IDLE", GRAY), ("RUNNING", GREEN), ("DONE", BLUE)]):
    box(s, 0.8 + i * 3.4, 1.7, 2.6, 0.9, t, fill=c, fg=BG, size=22, bold=True, font=MONO)
arrow(s, 3.4, 2.15, 4.2, 2.15, WHITE, label="start")
arrow(s, 6.8, 2.15, 7.6, 2.15, WHITE, label="fim")
tb(s, 0.8, 2.7, 12, 0.4, "SYS_SIM_POLL em DONE: copia o resultado final e volta a IDLE.", size=14, color=MUTED)
table(s, 0.6, 3.35, [3.6, 8.5], [
    ["syscall → função", "o que faz"],
    ["SYS_SIM_START → sim_engine_start()", "prepara workers, `sim_init`, arma RUNNING e **retorna na hora**"],
    ["SYS_SIM_POLL → sim_engine_poll()", "RUNNING: copia o estado parcial (retorna 0)  ·  DONE: copia o final (retorna 1)"],
], size=14, rowh=0.6)
callout(s, 0.6, 5.3, 12.1, 1.6, "Por que não esperar dentro da syscall?",
        "Esperar com `sti; hlt` dentro do kernel corromperia o `int_frame` que o kernel guarda para voltar ao Ring 3. "
        "Por isso o start devolve na hora e o SIMSO.BIN fica perguntando (poll) — e desenhando enquanto isso.", YELLOW, 16)

# ----------------------------------------------------------- 40. burst/exit
s = slide("Dois modos de tarefa: burst fixo ou até sair", "Parte 4 · sim_engine",
          "sim_notify_exit(): usado quando um binario real chama sys_exit. O tempo medido vira o burst.")
box(s, 0.6, 1.7, 5.9, 3.0, [P("burst > 0  (JSON normal)", size=21, bold=True, color=BLUE, align=PP_ALIGN.LEFT),
                            P("O motor **conta regressivamente**: remaining--", size=16, align=PP_ALIGN.LEFT),
                            P("Quando chega a 0 → DONE e métricas calculadas no passo 5 do sim_step.", size=16, align=PP_ALIGN.LEFT),
                            P("Determinístico: sempre o mesmo resultado.", size=15, color=MUTED, align=PP_ALIGN.LEFT)],
    fill=PANEL, line=BLUE, align=PP_ALIGN.LEFT)
box(s, 6.8, 1.7, 5.9, 3.0, [P("burst = 0  (binário real)", size=21, bold=True, color=ORANGE, align=PP_ALIGN.LEFT),
                            P("Roda **até o programa chamar sys_exit()**.", size=16, align=PP_ALIGN.LEFT),
                            P("`proc_exit` → `sim_engine_on_proc_exit` → `sim_notify_exit()`.", size=16, align=PP_ALIGN.LEFT),
                            P("O burst final = nº de ticks que ele de fato rodou no Gantt.", size=15, color=MUTED, align=PP_ALIGN.LEFT)],
    fill=PANEL, line=ORANGE, align=PP_ALIGN.LEFT)
callout(s, 0.6, 5.0, 12.1, 1.6, "Dica de arguição", "Se perguntarem “como um programa real vira uma tarefa do simulador?”: pelo `bin_name` o engine cria um processo Ring 3; "
        "se `burst==0`, a duração é medida e o `sim_notify_exit` fecha as métricas quando ele sai.", YELLOW, 16)

# ====================================================== PARTE 5: SIMSO ======
divider(5, "SIMSO.BIN: o programa da tela", "Tudo o que roda em Ring 3: JSON, desenho, janelas ao vivo, teclado e exportação")

# ----------------------------------------------------------- 42. arquivos
s = slide("O que tem dentro de user/simso/", "Parte 5 · SIMSO.BIN",
          "Binário flat carregado em 0x400000. Linkado com libzanuxc.a (nossa mini libc).\n"
          "Se alguém perguntar por que alinhar a pilha em 16 bytes no start.S: exigência da ABI System V x86_64 para chamadas em C e instruções SSE (sem alinhar pode dar falha de proteção).")
table(s, 0.6, 1.6, [2.6, 9.5], [
    ["arquivo", "papel"],
    ["start.S", "ponto de entrada `_start`: alinha a pilha em 16 bytes, chama `simso_main()`, passa o retorno para `SYS_EXIT`"],
    ["simso_json.c / .h", "parser JSON feito à mão (sem malloc): lê `quantum`, `sobrecarga_contexto`, `custo_disco`, `seed`, `processos[]`"],
    ["simso_render.c", "`render_gantt()`: desenha cabeçalho, Gantt, linhas de deadline, resumo e tabela num buffer de pixels"],
    ["simso.c", "o cérebro: CLI, `run_interactive`, loop de poll, janelas ao vivo, teclas, `--log`, `--gantt`"],
    ["../libc/zgfx.c", "primitivas gráficas (texto, retângulos, janelas) usadas por tudo acima"],
], size=14, rowh=0.8)
tb(s, 0.6, 6.5, 12.2, 0.5, "Build: `make -C user/simso` → `SIMSO.BIN`  →  copiado para a FAT32 pelo `make disk.img`.", size=14, color=MUTED)

# ----------------------------------------------------------- 43. main flow
s = slide("simso_main(): passo a passo", "Parte 5 · SIMSO.BIN",
          "Função simso_main() em user/simso/simso.c. Leia na ordem 1..7.\n"
          "Se alguém perguntar o que é PPM P6: formato de imagem sem compressão super simples (cabeçalho de texto 'P6 640 400 255' + 3 bytes RGB por pixel) — assim exportamos o Gantt sem precisar de libpng no Ring 3!")
steps = [
    ("1", "Drena o teclado", "descarta as teclas digitadas\nno shell (senão viram atalhos)", BLUE),
    ("2", "Lê os argumentos", "sys_get_args → --alg, --input,\n--gantt, --log, --delay...", BLUE),
    ("3", "Carrega o caso", "--input → CASO1.JSN →\ncaso base embutido", GREEN),
    ("4", "Roda a simulação", "run_interactive:\nsys_sim_start (animado)", ORANGE),
    ("5", "Desenha enquanto roda", "loop de sys_sim_poll a cada\n40 ms + render + fb_blit", ORANGE),
    ("6", "Exporta", "--log → texto\n--gantt → PPM P6", PURPLE),
    ("7", "Loop de teclado", "navega o resultado,\nreinicia, sai", PURPLE),
]
for i, (n, t, d, c) in enumerate(steps):
    x = 0.5 + (i % 4) * 3.15
    y = 1.65 + (i // 4) * 2.55
    box(s, x, y, 2.95, 0.6, f"{n}. {t}", fill=c, fg=BG, size=15, bold=True)
    box(s, x, y + 0.6, 2.95, 1.45, d.split("\n"), fill=PANEL, line=c, size=13)
tb(s, 0.5, 6.7, 12.3, 0.4, "Se `--input` falhar, tenta `CASO1.JSN`, depois `CASO1.JSON`, e por último o caso base embutido (P1..P3).", size=13, color=MUTED)

# ----------------------------------------------------------- 44. tela
s = slide("Como a tela de 640×400 é montada", "Parte 5 · SIMSO.BIN",
          "SIMSO_FB_W x SIMSO_FB_H = 640x400, o kernel escala 2x para 1280x800 no sys_fb_blit.")
fx, fy, fw, fh = 0.6, 1.6, 6.4, 5.0
box(s, fx, fy, fw, fh, "", fill=0x0C0F14, line=GRAY, lw=2, shape=MSO_SHAPE.RECTANGLE)
zones = [
    (0, 0.46, PURPLE, "cabeçalho: 7 abas (algoritmos)"),
    (0.46, 1.36, ORANGE, "janelas ao vivo dos workers (y 46..136)"),
    (1.42, 2.86, GREEN, "GANTT: 1 linha por tarefa + linhas de deadline"),
    (2.86, 3.64, BLUE, "resumo + tabela final"),
    (3.64, 4.0, GRAY, "dicas de tecla"),
]
for a, b, c, t in zones:
    box(s, fx + 0.05, fy + a / 4.0 * fh + 0.03, fw - 0.1, (b - a) / 4.0 * fh - 0.06, t, fill=c, fg=BG, size=13, bold=True,
        shape=MSO_SHAPE.RECTANGLE)
tb(s, 7.3, 1.6, 5.5, 0.5, "`render_gantt()` só faz isto:", size=19, bold=True, color=GREEN)
bullets(s, 7.3, 2.2, 5.5, 4.6, [
    "Lê `tl_kind[]` e `tl_task[]` do `struct sim`",
    "Células **quadradas**: 1 célula = (tick × tarefa)",
    "Cor pelo `tick_kind` (verde, vermelho, cinza...)",
    "Overhead aparece na linha de quem rodou antes",
    "`vis` = quantos ticks mostrar (passo-a-passo!)",
    "Tudo vira pixels `0x00RRGGBB` num array `uint32_t`",
    "Só no fim `sys_fb_blit()` joga isso na tela",
], size=15, after=7)

# ----------------------------------------------------------- 45. janelas
s = slide("As janelinhas ao vivo", "Parte 5 · SIMSO.BIN",
          "Isso e o que 'prova' que sao processos de verdade: cada janelinha e desenhada pelo proprio worker em Ring 3.")
flow = [
    ("Worker\n(SORT/LIFE/PLASMA)\nRing 3", BLUE),
    ("sim_engine_win_blit()\ns_win_fb[slot]\nRing 0", ORANGE),
    ("sim_engine_win_read()\nSYS_WIN_READ", ORANGE),
    ("SIMSO.BIN\ncomposite_live_windows()", PURPLE),
]
for i, (t, c) in enumerate(flow):
    x = 0.5 + i * 3.2
    box(s, x, 1.8, 2.9, 1.6, t.split("\n"), fill=c, fg=BG, size=14, bold=True)
    if i < 3:
        lbl = ["SYS_WIN_BLIT", "buffer 144×72", "pixels"][i]
        arrow(s, x + 2.9, 2.6, x + 3.2, 2.6, WHITE)
        tb(s, x + 2.5, 3.45, 1.2, 0.3, lbl, size=11, color=MUTED, align=PP_ALIGN.CENTER)
bullets(s, 0.6, 4.1, 12.2, 2.8, [
    "Cada worker pinta um canvas **144×72** e chama `sys_win_blit` → o kernel guarda no slot dele",
    "O SIMSO lê com `sys_win_read(slot)` e desenha um “cartão” (`zgfx_window`) com título e badge",
    "Badges: **RUN** (verde), **MISS** (cinza), **OV** (vermelho), **WAIT**, **PEND**, **OK**",
    "Até 4 janelas (`LIVE_WIN_SLOTS = 4`); sem frame ainda → mostra “AGUARDANDO...”",
], size=16, after=10)

# ----------------------------------------------------------- 46. teclas
s = slide("Teclas, linha de comando e exportação", "Parte 5 · SIMSO.BIN",
          "As teclas funcionam inclusive DURANTE a animacao ao vivo (hotkeys tratadas no run_kernel_sim).")
table(s, 0.6, 1.6, [2.0, 4.0], [
    ["tecla", "efeito"],
    ["1 – 7", "troca de algoritmo (rápido)"],
    ["A", "repete a animação ao vivo"],
    ["ESPAÇO", "passo-a-passo (+1 tick)"],
    ["ENTER", "mostra o Gantt completo"],
    ["ESC / Q", "sai e volta pro shell"],
], size=15, rowh=0.52)
tb(s, 7.0, 1.55, 6, 0.5, "Linha de comando", size=19, bold=True, color=GREEN)
code(s, 7.0, 2.1, 5.8, 2.3,
     "simso --alg <FCFS|SJF|RR|PRIO|EDF|CFS|AUTORAL>\n"
     "      --input CASO1.JSN\n"
     "      --gantt OUT.PPM   --log OUT.LOG\n"
     "      --seed N  --delay ms\n"
     "      --quantum N  --overhead N", size=13)
tb(s, 0.6, 4.9, 12.2, 0.5, "Exportação:", size=19, bold=True, color=GREEN)
bullets(s, 0.6, 5.4, 12.2, 1.6, [
    "`--log`: Gantt em texto `[P1][OV][P2!]`, tabela por processo e resumo quantitativo (no FAT32)",
    "`--gantt`: renderiza o Gantt completo e grava uma imagem **PPM P6** 640×400 no FAT32",
], size=16, after=8)

# ----------------------------------------------------------- 47. host tool
s = slide("tools/: o simulador fora do Zanux", "Parte 5 · SIMSO.BIN",
          "Use isto para gerar prints e tabelas do relatorio sem abrir QEMU.")
box(s, 0.6, 1.7, 5.6, 2.2, [P("tools/simso_cli.c", size=20, bold=True, color=BG, font=MONO),
                            P("sim_core + 7 políticas + render + JSON compilados juntos no Linux", size=14, color=BG)], fill=GREEN, fg=BG)
box(s, 6.8, 1.7, 5.9, 2.2, [P("O que sai", size=20, bold=True, color=BG),
                            P("Gantt em texto, tabela, resumo no terminal + --gantt (PPM) e --log", size=14, color=BG)], fill=ORANGE, fg=BG)
arrow(s, 6.2, 2.8, 6.8, 2.8, WHITE)
code(s, 0.6, 4.2, 12.1, 2.3,
     "make -C tools test-sched     # roda os 7 algoritmos e imprime as métricas\n"
     "make -C tools test-ui        # gera tools/out_gantt.ppm\n"
     "make -C tools run-simso ALG=EDF INPUT=../casos/caso3.json\n"
     "\n"
     "# para o relatório (docs/09_guia_relatorio.md): todos os algoritmos x todos os casos\n"
     "for c in caso1 caso2 caso3; do for a in FCFS SJF RR PRIO EDF CFS AUTORAL; do ...", size=13)

# ====================================================== FECHAMENTO ==========
divider(6, "Fechando", "O bônus de memória virtual, o resumo para decorar e treino de arguição")

# ----------------------------------------------------------- 49. bonus vm
s = slide("Bônus de memória virtual: o que existe de verdade", "Fechamento",
          "Seja honesto na arguição: o encanamento existe, a lógica de page fault no sim_core ainda não.\n\n"
          "Se alguém perguntar o que é #PF e CR2:\n"
          "- #PF (Page Fault, exceção 14 da CPU): dispara automaticamente quando um processo tenta acessar um endereço virtual que não está mapeado na tabela de páginas.\n"
          "- CR2: registrador especial da CPU x86_64 que guarda exatamente o endereço virtual que causou o #PF.")
box(s, 0.6, 1.7, 5.9, 3.6, "", fill=PANEL, line=GREEN, lw=2.5)
tb(s, 0.8, 1.75, 5.5, 0.5, "Já existe", size=21, bold=True, color=GREEN)
bullets(s, 0.8, 2.35, 5.5, 2.9, [
    "Paginação real x86_64 no kernel (PML4/CR3 por processo)",
    "Contrato: `num_pages`, `disk_cost`, `seed`, `page_faults`, `TASK_BLOCKED`, `TICK_IO`",
    "JSON lê `custo_disco` e `num_paginas`",
    "Render sabe pintar `TICK_IO` em ciano",
], size=16, after=8)
box(s, 6.8, 1.7, 5.9, 3.6, "", fill=PANEL, line=RED, lw=2.5)
tb(s, 7.0, 1.75, 5.5, 0.5, "Falta", size=21, bold=True, color=RED)
bullets(s, 7.0, 2.35, 5.5, 2.9, [
    "A lógica em `sim_core.c`: sortear page fault com `seed`",
    "Bloquear a tarefa por `disk_cost` ticks (`TASK_BLOCKED`)",
    "Contar `page_faults` e gravar `TICK_IO`",
    "Hoje `page_faults` é sempre 0",
], size=16, after=8)
callout(s, 0.6, 5.6, 12.1, 1.3, "Próximo passo possível", "Caminho 1 (simulado, ~40 linhas em sim_core.c) é seguro. Caminho 2 (#PF real, lendo CR2 no handler) é bônus extra arriscado.", YELLOW, 15)

# ----------------------------------------------------------- 50. cheat sheet
s = slide("Cola: 10 coisas que todo mundo tem que saber", "Fechamento")
facts = [
    "O **kernel** reparte CPU, memória e hardware; programas rodam em Ring 3.",
    "O **timer (IRQ0)** a cada 10 ms devolve o controle ao kernel → permite trocar de processo.",
    "`proc_sched()` desvia para `sim_engine_tick()` quando há simulação ativa.",
    "**sim.h** é o contrato único: ninguém mexe sem combinar com o grupo.",
    "**sim_core.c** avança 1 tick por `sim_step()` em 5 passos e grava `tl_kind`/`tl_task`.",
    "Troca de contexto = `next != last`; se o anterior ainda estava rodando → **preempção**.",
    "Cada **política** é uma função `pick_*()` que devolve índice (ou -1). Só inteiros.",
    "PRIO, EDF e CFS: mesmo esqueleto; muda só o campo (priority, deadline, vruntime).",
    "**sim_engine** liga o sim_core a processos reais; start e poll nunca bloqueiam.",
    "**SIMSO.BIN** só desenha: poll → `render_gantt` → `sys_fb_blit`; mesmo código roda no host.",
]
for i, f in enumerate(facts):
    col = i // 5
    row = i % 5
    x = 0.5 + col * 6.3
    y = 1.6 + row * 1.08
    box(s, x, y, 0.55, 0.95, str(i + 1), fill=GREEN, fg=BG, size=20, bold=True)
    box(s, x + 0.55, y, 5.55, 0.95, f, fill=PANEL, size=13, align=PP_ALIGN.LEFT)

# ----------------------------------------------------------- 51. quiz
s = slide("Treino de arguição: responda sem olhar", "Fechamento",
          "Dividir em duplas. Quem erra explica ao grupo na proxima reuniao.")
qs = [
    ("1", "Por que o kernel não usa `double` no CFS?", "Ring 0 sem FPU → ponto fixo inteiro (CFS_SCALE=1024)."),
    ("2", "Diferença entre `cur` e `last`?", "cur = na CPU agora; last = último que rodou (detecta troca)."),
    ("3", "Por que `sim_engine_start` não espera terminar?", "sti;hlt em Ring 0 corromperia o int_frame; SIMSO faz poll."),
    ("4", "Quando conta como preempção?", "Troca com o anterior ainda RUNNING (não terminou)."),
    ("5", "Por que Autoral ≥ EDF no caso3?", "Zera urgência de P4 (folga<0): menor espera/turnaround, mesmos 3/4."),
    ("6", "Como o código do host é igual ao do kernel?", "sim_core.c e policies/ compilados sem alteração nos dois."),
]
for i, (n, q, a) in enumerate(qs):
    col, row = i % 2, i // 2
    x = 0.5 + col * 6.3
    y = 1.6 + row * 1.85
    box(s, x, y, 6.1, 0.65, f"{n}.  {q}", fill=DARKBLUE, size=14, bold=True, align=PP_ALIGN.LEFT)
    box(s, x, y + 0.65, 6.1, 0.95, a, fill=PANEL, size=13, fg=MUTED, align=PP_ALIGN.LEFT)

# ----------------------------------------------------------- 52. proximos
s = slide("Mão na massa (10 minutos cada um)", "Fechamento")
tb(s, 0.6, 1.5, 12, 0.5, "Para fixar de verdade, todo mundo faz isso sozinho depois:", size=19)
code(s, 0.6, 2.1, 12.1, 1.9,
     "make -C tools test-sched\n"
     "make -C tools run-simso ALG=AUTORAL INPUT=../casos/caso3.json\n"
     "# abra src/sched/sim/sim_core.c com este slide ao lado e siga o sim_step", size=14)
bullets(s, 0.6, 4.3, 12.1, 2.6, [
    "**Paulo**: explicar sim_engine + IRQ0 sem olhar o código",
    "**Dante**: explicar o score do Autoral com uma conta nova (outro tick do caso3)",
    "**Petra**: explicar por que PRIO/EDF/CFS são o mesmo esqueleto",
    "**João Vitor**: gerar os prints/tabelas do relatório e narrar o Gantt do caso1",
], size=18, after=12)

# ------------------------------------------------------------------- save --
out_dir = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(out_dir, "zanux_simso_equipe.pptx")
prs.save(out)
print("salvo:", out, "slides:", _counter["n"])
