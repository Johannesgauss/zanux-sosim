# Sabatina — Guia Minucioso dos 52 Slides (`Zanux + SIMSO`)

Esta pasta destrincha **todo o conteúdo dos 52 slides** de [`docs/slides/zanux_simso_equipe.pptx`](../docs/slides/zanux_simso_equipe.pptx) (gerados por [`docs/slides/gerar_slides.py`](../docs/slides/gerar_slides.py)), incluindo as notas do apresentador, o mapeamento exato no código-fonte e as perguntas clássicas de arguição.

---

## Índice

| Arquivo | Slides | O que cobre |
|---|---|---|
| [`01_parte1_kernel.md`](01_parte1_kernel.md) | **1 – 11** | Visão geral, o que é um kernel, Ring 0 vs Ring 3 (e FPU/`fxsave`), syscalls (`syscall.S`, tabela das 18 syscalls), PCB (`struct proc` + `PROC_BLOCK`), memória virtual (`CR3`, `0x400000`), timer PIT 100 Hz (`IRQ0`), `proc_int`/`proc_sched` e fluxo completo de boot (Limine + RAM-disk USB). |
| [`02_parte2_escalonamento.md`](02_parte2_escalonamento.md) | **12 – 16** | 1 CPU / N processos, políticas preemptivas vs não preemptivas, fórmulas de métricas (turnaround, espera, deadline, throughput), custo real do overhead (TLB, cache L1/L2, `CR3`) e leitura do Gantt. |
| [`03_parte3_src_sched_e_politicas.md`](03_parte3_src_sched_e_politicas.md) | **17 – 33** | As 4 camadas, código compartilhado kernel ↔ host, contrato `sim.h`, `struct task` vs `struct proc`, `struct sim`, arrays `tl_kind`/`tl_task`, `sim_step()` passo a passo (0–5), `cur`/`last`/`pending_next`, contrato `pick_*()`, **todas as 7 políticas** (FCFS, SJF, RR com senhas, PRIO, EDF, CFS-Sim, Autoral + conta à mão + comparativo no `caso3`). |
| [`04_parte4_engine_e_workers.md`](04_parte4_engine_e_workers.md) | **34 – 40** | Ponte `sim_engine.c`, pool de workers Ring 3 (`ensure_workers`), ritmo `s_irq_pace = 24` (~25 FPS), fluxo interno de `sim_engine_tick()`, por que `SYS_SIM_START` nunca bloqueia em Ring 0 (`sti; hlt` vs `int_frame`), e modos `burst > 0` vs `burst == 0` (`sys_exit()`). |
| [`05_parte5_simso_e_fechamento.md`](05_parte5_simso_e_fechamento.md) | **41 – 52** | `user/simso/` (`start.S`, `simso_json.c`, `simso_render.c`, `simso.c`), `simso_main()` em 7 passos, layout 640×400, janelinhas ao vivo (`SYS_WIN_BLIT`/`READ`), hotkeys/CLI/PPM P6, host CLI (`tools/`), bônus VM (`#PF`/`CR2`), cola das 10 ideias, quiz de 6 perguntas e foco por integrante. |

---

## Como Usar Antes da Sabatina
1. **Revisão rápida (10 min):** leia a **Cola das 10 Coisas** e o **Quiz** no final de [`05_parte5_simso_e_fechamento.md`](05_parte5_simso_e_fechamento.md).
2. **Revisão da sua parte (15–20 min):**
   - **Paulo (Kernel & Engine):** `01_parte1_kernel.md` + `04_parte4_engine_e_workers.md`
   - **Dante & Petra (Motor & Políticas):** `02_parte2_escalonamento.md` + `03_parte3_src_sched_e_politicas.md`
   - **João Vitor (Gantt, UI & Host):** `02_parte2_escalonamento.md` + `05_parte5_simso_e_fechamento.md`
3. **Prática no terminal (5 min):**
   ```bash
   make -C tools test-sched
   make -C tools run-simso ALG=AUTORAL INPUT=../casos/caso3.json
   ```
