# Parte 5 — `SIMSO.BIN`, Host CLI, Bônus VM e Fechamento (Slides 41–52)

Este guia detalha os **Slides 41 a 52**: o programa de usuário `SIMSO.BIN` (Ring 3), a renderização da tela 640×400, as janelinhas ao vivo, os atalhos e exportação, o binário de host `tools/`, a situação real do bônus de memória virtual, a cola das 10 ideias essenciais e o quiz de arguição.

---

## Slide 42 — O que Tem Dentro de `user/simso/`

`SIMSO.BIN` é um binário flat carregado em `0x400000` e linkado com `libzanuxc.a` (nossa mini libc):

| Arquivo | Papel |
|---|---|
| `start.S` | Ponto de entrada `_start`: alinha a pilha em **16 bytes** (exigência da ABI System V x86-64 para chamadas em C e instruções SSE — sem alinhar pode gerar `#GP`), chama `simso_main()` e passa o valor de retorno para `SYS_EXIT`. |
| `simso_json.c / .h` | Parser JSON freestanding feito à mão (sem `malloc`): lê `quantum`, `sobrecarga_contexto`, `custo_disco`, `seed` e o array `processos[]`. |
| `simso_render.c` | `render_gantt()`: desenha cabeçalho, células do Gantt, linhas amarelas de deadline, resumo global e tabela final num buffer `uint32_t` de pixels. |
| `simso.c` | Cérebro do aplicativo: parse de CLI, `simso_main()`, `run_interactive()`, `run_kernel_sim()`, loop de `sys_sim_poll`, composição das janelas ao vivo, leitura de teclado e exportação `--log` / `--gantt`. |
| `../libc/zgfx.c` | Primitivas gráficas 2D (fonte bitmap, texto, retângulos, bordas de janelas `zgfx_window`). |

Build: `make -C user/simso` gera `SIMSO.BIN`, copiado para a partição FAT32 por `make disk.img`.

---

## Slide 43 — `simso_main()` Passo a Passo (`user/simso/simso.c`)

1. **Drena o teclado:** descarta teclas residuais digitadas no shell (para não dispararem atalhos acidentalmente).
2. **Lê argumentos (`sys_get_args`):** `--alg`, `--input`, `--gantt`, `--log`, `--delay`, `--seed`, `--quantum`, `--overhead`.
3. **Carrega o caso:** tenta o caminho passado em `--input`; se falhar, tenta `CASO1.JSN`, depois `CASO1.JSON`, e por fim o caso base embutido (`P1..P3`).
4. **Roda a simulação (`run_interactive` → `run_kernel_sim`):** chama `sys_sim_start(&s_sim, live ? SIM_START_LIVE : 0)`.
5. **Desenha enquanto roda:** loop `while (sys_sim_poll(&s_sim) == 0)` a cada ~40 ms → `draw_frame()` + `composite_live_windows()` + `sys_fb_blit()`.
6. **Exporta (se pedido na CLI):**
   - `--log OUT.LOG`: grava Gantt em texto (`[P1][OV][P2!]`), tabela por processo e resumo na FAT32 via `SYS_WRITE_FILE`.
   - `--gantt OUT.PPM`: grava imagem **PPM P6** (640×400) na FAT32.
   - *Por que PPM P6?* Formato de imagem sem compressão trivial (cabeçalho de texto `"P6 640 400 255\n"` + 3 bytes RGB por pixel) — dispensa `libpng` em Ring 3!
7. **Loop de teclado:** navega o resultado, troca algoritmo, repete animação ou sai de volta ao shell.

---

## Slide 44 — Como a Tela 640×400 é Montada

O `SIMSO.BIN` renderiza num buffer local de **640×400** (`uint32_t` no formato `0x00RRGGBB`) e, no final de cada frame, chama `sys_fb_blit()`, que copia e escala **2× para 1280×800** no framebuffer real:

1. **Topo (`y = 0..46`):** cabeçalho com as 7 abas de algoritmos.
2. **Faixa superior (`y = 46..136`):** até 4 cartões das **janelas ao vivo** dos workers.
3. **Centro (`y = 142..286`):** **diagrama de Gantt** (células quadradas `tick × tarefa`, cores por `tick_kind`, linhas amarelas de deadline; parâmetro `vis` limita quantos ticks exibir para o modo passo-a-passo).
4. **Inferior (`y = 286..364`):** resumo quantitativo + tabela final de métricas por processo.
5. **Rodapé (`y = 364..400`):** dicas de teclas.

---

## Slide 45 — As Janelinhas ao Vivo (`SYS_WIN_BLIT` → `SYS_WIN_READ`)

É a prova visual de que os processos são **processos Ring 3 reais**:

1. O worker (`SORT.BIN`, `LIFE.BIN`, `PLASMA.BIN`) pinta seu próprio canvas **144×72** em Ring 3 e chama `sys_win_blit(buf, 144, 72)`.
2. No kernel, `sim_engine_win_blit()` identifica qual slot pertence ao processo chamador e copia os pixels para `s_win_fb[slot]`.
3. O `SIMSO.BIN` chama `sys_win_read(slot, dst, max_pixels)` para puxar o último frame salvo.
4. `composite_live_windows()` desenha cada cartão (`zgfx_window`) com título e badge de estado: **`RUN`** (verde), **`MISS`** (cinza), **`OV`** (vermelho), **`WAIT`**, **`PEND`**, **`OK`**. (Até 4 janelas simultâneas; enquanto não há frame, exibe `"AGUARDANDO..."`.)

---

## Slide 46 — Teclas e Linha de Comando

As hotkeys funcionam **inclusive durante a animação ao vivo** (tratadas dentro de `run_kernel_sim()`):

| Tecla | Efeito |
|---|---|
| **`1` – `7`** | Troca imediatamente de algoritmo (execução rápida). |
| **`A`** | Repete a animação ao vivo (modo `SIM_START_LIVE`). |
| **`ESPAÇO`** | Modo passo-a-passo (`+1 tick` por toque). |
| **`ENTER`** | Pula direto para o Gantt completo. |
| **`ESC` / `Q`** | Encerra o `SIMSO.BIN` e volta para o `SHELL.BIN`. |

---

## Slide 47 — `tools/`: O Simulador no Host Linux

`tools/simso_cli.c` compila `sim_core.c` + as 7 políticas + `simso_render.c` + `simso_json.c` nativamente no Linux:
```bash
make -C tools test-sched                                    # roda os 7 algoritmos e imprime métricas
make -C tools test-ui                                       # gera tools/out_gantt.ppm
make -C tools run-simso ALG=EDF INPUT=../casos/caso3.json   # roda caso específico + log + PPM
```

---

## Slide 49 — Bônus de Memória Virtual (Honestidade na Arguição)

Saiba exatamente o que **já existe** e o que **falta** (não invente na banca!):

- **Já existe:**
  - Paginação real x86-64 no kernel (PML4/`CR3` isolado por processo).
  - Contrato pronto em `sim.h`: `num_pages`, `disk_cost`, `seed`, `page_faults`, `TASK_BLOCKED`, `TICK_IO`.
  - Parser JSON já lê `custo_disco` e `num_paginas`.
  - Renderizador já sabe pintar `TICK_IO` em **ciano**.
- **Ainda falta implementar:**
  - Lógica em `sim_core.c` para sortear *page fault* com `seed`, bloquear a tarefa por `disk_cost` ticks (`TASK_BLOCKED`), incrementar `page_faults` e gravar `TICK_IO`. Hoje `page_faults` é sempre `0`.
- **Glossário rápido caso perguntem:**
  - **`#PF` (*Page Fault*, exceção 14):** interrupção disparada pela CPU quando um processo acessa um endereço virtual não mapeado na tabela de páginas.
  - **`CR2`:** registrador especial x86-64 onde a CPU grava o endereço virtual exato que causou o `#PF`.

---

## Slide 50 — Cola: As 10 Coisas que Todo Mundo Tem que Saber

1. O **kernel** reparte CPU, memória e hardware; programas rodam em **Ring 3**.
2. O **timer (`IRQ0`)** a cada 10 ms devolve o controle ao kernel → permite **preempção**.
3. `proc_sched()` desvia para `sim_engine_tick()` quando `sim_engine_is_active()` é verdadeiro.
4. **`sim.h`** é o contrato único: ninguém altera sem combinar com o grupo.
5. **`sim_core.c`** avança 1 tick por `sim_step()` em 5 passos e grava `tl_kind`/`tl_task`.
6. Troca de contexto com overhead ocorre na **preempção** (quando o anterior ainda estava `RUNNING`, ou fim de quantum do EDF).
7. Cada **política** é uma função `pick_*()` que devolve índice (ou `-1`) — só aritmética inteira.
8. **PRIO, EDF e CFS** têm o mesmo esqueleto; muda apenas o campo comparado (`priority`, `deadline`, `vruntime`).
9. **`sim_engine`** liga o `sim_core` a processos reais em Ring 3; `start` e `poll` **nunca bloqueiam**.
10. **`SIMSO.BIN`** só desenha (`poll` → `render_gantt` → `sys_fb_blit`); o mesmo núcleo roda no host Linux.

---

## Slide 51 — Quiz Rápido de Arguição (6 Perguntas Clássicas)

1. **Por que o kernel não usa `double` no CFS?**
   → Ring 0 roda sem FPU/SSE → usamos ponto fixo inteiro (`CFS_SCALE = 1024`).
2. **Qual a diferença entre `cur` e `last`?**
   → `cur` é quem está na CPU agora (`-1` em `IDLE`/`OVERHEAD`/`DONE`); `last` é o último que rodou (permite detectar troca).
3. **Por que `sim_engine_start` não espera a simulação terminar?**
   → Dormir com `sti; hlt` em Ring 0 corromperia o `int_frame` de retorno ao Ring 3 e congelaria a UI; por isso o `SIMSO.BIN` faz `poll`.
4. **Quando conta como preempção?**
   → Quando há troca de processo e o anterior ainda estava `TASK_RUNNING` (não tinha terminado).
5. **Por que o Autoral vence o EDF no `caso3`?**
   → Ambos cumprem o máximo teórico (3/4 deadlines), mas quando `P4` fica com `folga < 0`, o Autoral zera sua urgência, finaliza `P1` e `P3` primeiro e só traz `P4` no fim via *aging* — obtendo menor espera e turnaround médios.
6. **Como garantem que o resultado no host é idêntico ao do kernel?**
   → `sim_core.c` e `policies/*.c` são compilados **sem nenhuma alteração** tanto no kernel quanto no binário `tools/simso`.

---

## Slide 52 — Foco Prático de Cada Integrante

- **Paulo:** explicar `sim_engine` + `IRQ0` + `syscall.S` + `CR3`/`fxsave` + boot USB RAM-disk sem olhar o código.
- **Dante:** explicar o score do `Autoral` fazendo uma conta nova à mão em outro tick do `caso3`.
- **Petra:** explicar por que `PRIO`/`EDF`/`CFS` compartilham o mesmo esqueleto (e o truque de senhas do `RR`).
- **João Vitor:** gerar prints/tabelas via `tools/` e narrar o Gantt do `caso1` explicando cada métrica.
