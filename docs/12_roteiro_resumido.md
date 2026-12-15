# 12 — Divisão de Falas (versão resumida, 20 slides)

Deck: [`slides/zanux_simso_resumido.pptx`](./slides/zanux_simso_resumido.pptx) (gerado por `slides/gerar_slides_resumido.py` a partir do deck completo de 53 slides). A divisão abaixo **não aparece nos slides**.

| Slides | Título | Quem fala |
| :---: | :--- | :--- |
| 1 | Capa | **Paulo** |
| 2 | Roteiro da apresentação | **Paulo** |
| 3 | Ring 0 vs Ring 3 | **Paulo** |
| 4 | O que acontece a cada IRQ0 | **Paulo** |
| 5 | O problema: 1 CPU, N processos | **Petra** |
| 6 | As 4 camadas do simulador | **Paulo** |
| 7 | Um código, vários lugares (contrato) | **Paulo** |
| 8 | `sim_step()`: o motor avança 1 tick | **Paulo** |
| 9 | Uma política é só uma função | **Petra** |
| 10 | PRIO, EDF e CFS: mesmo esqueleto | **Petra** |
| 11 | Autoral: score dinâmico | **Dante** |
| 12 | Autoral: conta à mão (caso3, tick 1) | **Dante** |
| 13 | Resultados: as 7 políticas no caso3 | **João Vitor** |
| 14 | Mapa ponta a ponta | **Paulo** |
| 15 | Ritmo ao vivo: 24 IRQs por tick | **Paulo** |
| 16 | Start e poll: nunca bloquear em Ring 0 | **Paulo** |
| 17 | Resumo das funções: `sim_core.c` e `sim_engine.c` | **Paulo** |
| 18 | Como a tela de 640×400 é montada | **Dante** |
| 19 | Bônus de memória virtual | **João Vitor** |
| 20 | Conclusão e demonstração ao vivo | **João Vitor** |

## O que cada um diz

**Paulo (1–4, 6–8, 14–17)**
- Zanux é um kernel x86_64 real; o simulador roda dentro dele, com processos Ring 3 de verdade.
- Ring 0 sem FPU/`malloc` → políticas só com inteiros. O `IRQ0` (10 ms) devolve o controle ao kernel, e `proc_sched()` desvia para `sim_engine_tick()` quando há simulação.
- 4 camadas sobre o contrato `sim.h`; o mesmo C compila no kernel e no host (`tools/`).
- `sim_step()` = 1 tick; overhead só é cobrado em **preempção** (`cur` RUNNING e `next != cur`).
- `sim_engine`: pool de workers em `PROC_BLOCK`, 24 IRQs por tick (UI a ~25 FPS), `START` retorna na hora e `POLL` consulta (dormir com `sti; hlt` corromperia o `int_frame`).

**Petra (5, 9, 10)**
- 1 CPU / N processos; famílias não preemptivas (FCFS, SJF) e preemptivas (RR, PRIO, EDF, CFS, AUTORAL).
- Política = função `pick_*()` que devolve índice ou `-1`, em C inteiro.
- PRIO, EDF e CFS são o mesmo laço com `<` estrito (empate mantém quem roda); muda só o campo (`priority`, `deadline`, `vruntime`). CFS usa ponto fixo `CFS_SCALE = 1024`.

**Dante (11, 12, 18)**
- `score = 4·urgência + 3·prioridade + 1·idade (+32 se está na CPU)`; urgência zera se `folga < 0`; idade evita starvation; +32 evita troca por diferença pequena.
- Tick 1 do caso3: P1 = 119, P2 = 138 → P2 preempta e cumpre o deadline.
- Tela 640×400 num buffer Ring 3, enviada por `SYS_FB_BLIT`; Gantt vem de `tl_kind[]` e `tl_task[]`; janelinhas 144×72 dos workers ao vivo.

**João Vitor (13, 19, 20)**
- SJF tem a menor espera (4,75) mas ignora deadlines; CFS paga 37,5% de overhead; AUTORAL cumpre 3/4 deadlines (máximo possível) com 1 preempção e 6,2%, contra 2/4 e 21,1% do EDF.
- VM (bônus): paginação real e contrato prontos; sorteio de page fault e bloqueio por `disk_cost` ficaram como trabalho futuro (`page_faults = 0`).
- Conclusão: não existe algoritmo universalmente ótimo; custo da preempção pesa. Demo: `simso --alg AUTORAL --input CASO4.JSN`, teclas `1–7`, `A`, `ESPAÇO`.
