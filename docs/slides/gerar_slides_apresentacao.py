#!/usr/bin/env python3
"""Adapta Zanux-simso.pptx diretamente para docs/slides/zanux_simso_apresentacao.pptx.

Preserva 100% do layout, diagramas, mockups e imagens (incluindo image1.png) de Zanux-simso.pptx,
aplicando apenas edições cirúrgicas para a apresentação ao professor, removendo os 3 slides
de treino interno no final e adicionando:
- Slide 43: Resumo das funções (sim_core.c e sim_engine.c)
- Slide 53: Conclusão e Demonstração ao Vivo

Uso:
    uv run --with python-pptx python3 docs/slides/gerar_slides_apresentacao.py
"""
import os
import re

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt


def rgb(h):
    return RGBColor((h >> 16) & 255, (h >> 8) & 255, h & 255)


BG, PANEL, GRID = 0x12161C, 0x1B222C, 0x2B3544
GREEN, YELLOW, CYAN = 0x2ECC71, 0xF1C40F, 0x00BCD4
WHITE, MUTED, GRAY, ORANGE = 0xFFFFFF, 0xA9B4C2, 0x88929E, 0xE67E22
MONO = "Consolas"
TOKEN = re.compile(r"(\*\*.+?\*\*|`.+?`)")


def replace_in_slide(slide, old, new):
    """Substitui texto exato dentro de runs ou parágrafos preservando formatação."""
    for sh in slide.shapes:
        if not sh.has_text_frame:
            continue
        for par in sh.text_frame.paragraphs:
            full = par.text
            if old not in full:
                continue
            replaced_run = False
            for r in par.runs:
                if old in r.text:
                    r.text = r.text.replace(old, new)
                    replaced_run = True
            if not replaced_run and par.runs:
                par.runs[0].text = full.replace(old, new)
                for r in par.runs[1:]:
                    r.text = ""


def delete_slide(prs, index_0):
    """Remove um slide por índice 0-based limpando relacionamento e sldIdLst."""
    sldIdLst = prs.slides._sldIdLst
    sldId = list(sldIdLst)[index_0]
    rId = sldId.rId
    prs.part.drop_rel(rId)
    sldIdLst.remove(sldId)


def move_slide(prs, from_idx, to_idx):
    """Move um slide na ordem da apresentação (índices 0-based)."""
    sldIdLst = prs.slides._sldIdLst
    items = list(sldIdLst)
    el = items[from_idx]
    sldIdLst.remove(el)
    sldIdLst.insert(to_idx, el)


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


def tb(s, x, y, w, h, paras, size=18, color=WHITE, bold=False, align=PP_ALIGN.LEFT,
       anchor=MSO_ANCHOR.TOP, font="Calibri", after=4):
    sh = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = sh.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    if isinstance(paras, str):
        paras = [paras]
    for i, item in enumerate(paras):
        par = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        par.alignment = align
        par.space_after = Pt(after)
        _runs(par, item, size, color, bold, font)
    return sh


def box(s, x, y, w, h, text="", fill=PANEL, line=None, lw=1.5, radius=0.08,
        shape=MSO_SHAPE.ROUNDED_RECTANGLE, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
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
    if text:
        tf = sh.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        par = tf.paragraphs[0]
        par.alignment = align
        _runs(par, text, 15, WHITE, False, "Calibri")
    return sh


def make_base_slide(prs, title, section):
    blank = next(l for l in prs.slide_layouts if l.name == "BLANK")
    s = prs.slides.add_slide(blank)
    for ph in list(s.placeholders):
        ph._element.getparent().remove(ph._element)
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = rgb(BG)
    tb(s, 0.375, 0.165, 6.75, 0.225, section.upper(), size=9, color=CYAN, bold=True)
    tb(s, 0.375, 0.375, 9.225, 0.55, title, size=22.5, bold=True)
    box(s, 0.41, 0.96, 0.9, 0.038, fill=GREEN, shape=MSO_SHAPE.RECTANGLE)
    tb(s, 9.15, 5.325, 0.675, 0.225, "0", size=8.25, color=GRAY, align=PP_ALIGN.RIGHT)
    tb(s, 0.375, 5.325, 5.6, 0.225, "Zanux + SIMSO · Sistemas Operacionais (UFBA)", size=8.25, color=GRAY)
    return s


def main():
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    src_path = os.path.join(root_dir, "Zanux-simso.pptx")
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zanux_simso_apresentacao.pptx")

    prs = Presentation(src_path)

    # 1. Remove os 3 slides internos de treino do fim (52=Cola, 53=Treino, 54=Mão na massa)
    for idx in (53, 52, 51):
        delete_slide(prs, idx)

    # 2. Edições cirúrgicas globais e por slide
    for s in prs.slides:
        replace_in_slide(s, "Zanux + SIMSO · treinamento interno", "Zanux + SIMSO · Sistemas Operacionais (UFBA)")

    # Slide 1 (Capa)
    replace_in_slide(prs.slides[0], "Do kernel ao Gantt: entendendo tudo, passo a passo",
                     "Simulador de Escalonamento em Kernel x86_64")
    replace_in_slide(prs.slides[0], "Treinamento interno da equipe · Paulo · Dante · Petra · João Vitor",
                     "Paulo · Petra · Dante · João Vitor  —  Sistemas Operacionais (UFBA)")

    # Slide 2 (Roteiro)
    replace_in_slide(prs.slides[1], "O que você vai saber no final", "Roteiro e Divisão da Apresentação")
    replace_in_slide(prs.slides[1], "Regras do jogo", "Divisão da Equipe")
    replace_in_slide(
        prs.slides[1],
        "Cada slide tem UM conceito novo. Sempre: analogia → desenho → código real. Se algo não ficou claro, a gente para e volta.",
        "Paulo: Kernel Zanux, contrato sim.h, sim_core e sim_engine  ·  Petra: políticas clássicas (FCFS..CFS)  ·  Dante: Autoral e UI SIMSO.BIN  ·  João Vitor: métricas, testes, VM e demo."
    )

    # Slide 3 (Divisor 1)
    replace_in_slide(prs.slides[2], "O kernel em 10 minutos", "O kernel Zanux")
    replace_in_slide(prs.slides[2],
                     "Só o que você precisa para entender o escalonador e defender na arguição",
                     "Fundamentos de sistema operacional onde o simulador executa")

    # Slide 40 (sim_engine_tick)
    replace_in_slide(prs.slides[39], "Resumo para falar na sabatina:", "Resumo do ciclo:")

    # Slide 42 (Dois modos de tarefa)
    replace_in_slide(prs.slides[41], "Dica de arguição", "Integração com processos reais")

    # Slide 50 (Divisor 6)
    replace_in_slide(prs.slides[49], "Fechando", "Fechamento")
    replace_in_slide(prs.slides[49],
                     "O bônus de memória virtual, o resumo para decorar e treino de arguição",
                     "Memória virtual (bônus), conclusão e demonstração ao vivo")

    # Slide 51 (Bônus VM)
    replace_in_slide(prs.slides[50], "Bônus de memória virtual: o que existe de verdade",
                     "Bônus de memória virtual: status transparente")

    # 3. Novo Slide 43: Resumo das funções de sim_core.c e sim_engine.c (escala 10.0 x 5.625)
    s_resumo = make_base_slide(prs, "Resumo das funções: sim_core.c e sim_engine.c", "Parte 4 · sim_engine")
    box(s_resumo, 0.41, 1.16, 4.46, 3.98, fill=PANEL, line=GREEN, lw=1.5)
    tb(s_resumo, 0.55, 1.22, 4.2, 0.32, "sim_core.c  (Motor Discreto — Ring 0 + Host)", size=12.5, bold=True, color=GREEN)
    core_funcs = [
        ("sim_init(s)", "Zera métricas, vruntime e user_data; põe tarefas em PENDING."),
        ("sim_step(s, &active)", "Avança 1 tick: admissão, overhead, política, preempção, execução."),
        ("sim_notify_exit(s, idx)", "Encerra tarefa burst == 0 quando o worker chama sys_exit()."),
        ("dispatch_policy(s)", "Despacha para pick_fcfs / sjf / rr / prio / edf / cfs / autoral."),
        ("record_tick(s, k, idx)", "Grava tl_kind[now] e tl_task[now] para desenhar o Gantt."),
        ("policy_uses_deadline()", "Controla checagem e marcação de deadline por política."),
    ]
    for i, (fn, desc) in enumerate(core_funcs):
        y = 1.60 + i * 0.57
        tb(s_resumo, 0.55, y, 4.2, 0.22, f"`{fn}`", size=9.8, bold=True, after=1)
        tb(s_resumo, 0.62, y + 0.21, 4.1, 0.32, desc, size=9, color=MUTED, after=1)

    box(s_resumo, 5.10, 1.16, 4.49, 3.98, fill=PANEL, line=ORANGE, lw=1.5)
    tb(s_resumo, 5.24, 1.22, 4.2, 0.32, "sim_engine.c  (Ponte Kernel — Ring 0)", size=12.5, bold=True, color=ORANGE)
    eng_funcs = [
        ("sim_engine_start(in, owner, flags)", "Cria pool (ensure_workers), chama sim_init(), arma RUNNING."),
        ("sim_engine_poll(out)", "Devolve snapshot parcial (0) ou final (1, volta para IDLE)."),
        ("sim_engine_is_active()", "Consultada por proc_sched() a cada IRQ0 do PIT."),
        ("sim_engine_tick()", "Avança sim_step() no ritmo s_irq_pace; retorna proc* ativo."),
        ("sim_engine_on_proc_exit(p)", "Trata saída de worker (sim_notify_exit) ou owner (abort)."),
        ("sim_engine_win_blit / read()", "Transfere quadros 144×72 entre workers Ring 3 e SIMSO.BIN."),
    ]
    for i, (fn, desc) in enumerate(eng_funcs):
        y = 1.60 + i * 0.57
        tb(s_resumo, 5.24, y, 4.2, 0.22, f"`{fn}`", size=9.8, bold=True, after=1)
        tb(s_resumo, 5.31, y + 0.21, 4.1, 0.32, desc, size=9, color=MUTED, after=1)

    # Move para posição 43 (índice 42, logo após Slide 42 "Dois modos de tarefa")
    move_slide(prs, len(prs.slides) - 1, 42)

    # 4. Novo Slide 53 (no final): Conclusão e Demonstração ao Vivo (escala 10.0 x 5.625)
    s_fim = make_base_slide(prs, "Conclusão e Demonstração ao Vivo", "Fechamento")
    tb(s_fim, 0.45, 1.16, 9.10, 1.65, [
        "• **Não existe algoritmo universalmente ótimo:** SJF minimiza espera média; CFS prioriza justiça temporal; EDF e AUTORAL atendem prazos.",
        "• **Custo real da preempção:** políticas muito preemptivas (RR e CFS) sofrem forte queda de throughput sob sobrecarga de troca.",
        "• **Heurística adaptativa (AUTORAL):** combinar folga de deadline, prioridade, aging e histerese supera critérios isolados sob estresse.",
    ], size=11.5, after=8)

    box(s_fim, 0.45, 2.95, 9.10, 1.35, fill=0x0C0F14, line=GRID, radius=0.04)
    tb(s_fim, 0.60, 3.04, 8.80, 1.18, [
        "# Demonstração ao Vivo no Shell do Zanux:",
        "simso --alg AUTORAL --input CASO4.JSN   # janelas ao vivo (SORT/LIFE/PLASMA) + Gantt",
        "# Teclas [1-7]: alterna políticas (5=EDF, 6=CFS, 2=SJF)  |  [A]: repete  |  [ESPAÇO]: tick a tick",
    ], size=10, color=0xD6E2F0, font=MONO, after=5)

    box(s_fim, 0.45, 4.48, 0.07, 0.65, fill=GREEN, shape=MSO_SHAPE.RECTANGLE)
    box(s_fim, 0.52, 4.48, 9.03, 0.65, fill=PANEL, shape=MSO_SHAPE.RECTANGLE)
    tb(s_fim, 0.65, 4.52, 8.80, 0.58, [
        "Obrigado!",
        "Zanux + SIMSO — Paulo · Petra · Dante · João Vitor  |  Abertos para perguntas e arguição.",
    ], size=11.5, bold=False, color=WHITE, after=2)

    # 5. Renumera todos os slides de 1 a 53
    for idx, s in enumerate(prs.slides, 1):
        for sh in s.shapes:
            if sh.has_text_frame and sh.left is not None and sh.top is not None:
                if sh.left >= Inches(8.5) and sh.top >= Inches(5.0):
                    txt = sh.text_frame.text.strip()
                    if txt.isdigit() and 0 <= int(txt) <= 60:
                        par = sh.text_frame.paragraphs[0]
                        if par.runs:
                            par.runs[0].text = str(idx)
                            for r in par.runs[1:]:
                                r.text = ""
                        else:
                            par.text = str(idx)

    prs.save(out_path)
    print(f"Gerado: {out_path} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
