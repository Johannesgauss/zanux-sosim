# Parte 4 — `sim_engine`: A Ponte com o Kernel Real (Slides 34–40)

Este guia detalha os **Slides 34 a 40**: como as decisões puramente matemáticas do `sim_core.c` se transformam em **processos reais em Ring 3** ocupando a CPU a cada `IRQ0`.

---

## Slide 35 — Por que Precisa de uma Ponte?

- **`sim_core.c`** é matemática pura: recebe uma tabela e responde *"no tick 7, P1 deve rodar"*. Não sabe o que é registrador, `CR3`, `IRQ0` ou framebuffer.
- **`sim_engine.c`** é quem faz o **kernel obedecer** a essas contas:
  1. Cada tarefa do JSON vira um **processo Ring 3 real** (`WORKER.BIN`, `SORT.BIN`, `LIFE.BIN`, `PLASMA.BIN`).
  2. A cada `IRQ0`, `proc_sched()` chama `sim_engine_tick()`, que coloca o `struct proc *` escolhido na CPU de verdade.
  3. Os workers gráficos desenham ao vivo em uma miniatura de 144×72 e enviam ao kernel via `SYS_WIN_BLIT`, provando visualmente que são processos reais se revezando na CPU.

---

## Slide 36 — O Pool de Workers (`ensure_workers`)

O `sim_engine.c` mantém um pool reaproveitável de processos Ring 3 (1 slot por tarefa do JSON):

| Variável global | Papel |
|---|---|
| `s_worker_pool[i]` | Ponteiro `struct proc *` do processo Ring 3 real da tarefa `i` (reaproveitado entre execuções). |
| `s_worker_bin[i]` | Nome do binário atualmente carregado no slot `i` — só destrói/recria o processo se o `bin_name` mudar. |
| `s_worker_pool_count` | Quantidade de slots ativos no pool. |
| `s_owner` | Ponteiro para o processo `SIMSO.BIN` que iniciou a simulação (recebe a CPU no `IDLE`, no `OVERHEAD`, nas fatias de UI e ao terminar). |

- **`ensure_workers()`:** lê o binário pedido na FAT32 (ou usa o fallback embutido de 2 bytes `jmp .`), cria o processo com `proc_create_sized()` e imediatamente coloca `w->state = PROC_BLOCK` para que o escalonador normal do kernel não o execute fora da simulação.

---

## Slide 37 — Ritmo ao Vivo: `s_irq_pace = 24` (~25 FPS)

No modo animado (`SIM_START_LIVE`), se o simulador avançasse 1 tick a cada `IRQ0` (10 ms), uma simulação de 15 ticks acabaria em 150 ms — rápido demais para o olho humano ver as mini-janelas dos workers!

- **`s_irq_pace = 24`** (modo `SIM_START_LIVE` com workers gráficos):
  - **1 tick lógico (`s->now`) = 24 interrupções `IRQ0` = 240 ms reais.**
  - Apenas na IRQ `0` de cada bloco de 24 (`s_irq_subtick == 0`), `sim_step()` avança o simulador.
  - Dentro dessas 24 IRQs:
    - **18 IRQs (30 ms a cada 40 ms):** CPU vai para o **worker real escolhido** (`s_worker_pool[s_active_slot]`).
    - **6 IRQs (`(sub & 3) == 3`, 10 ms a cada 40 ms):** CPU vai para **`s_owner` (`SIMSO.BIN`)** redesenhar o Gantt e as mini-janelas → **UI a ~25 FPS** sem alterar as métricas (pois `s->now` só avança 1 unidade a cada 24 IRQs!).
- **`s_irq_pace = 1`** (modo rápido — teclas `1`–`7`, ou JSON sem `bin_name` gráfico):
  - 1 `IRQ0` por tick → Gantt calculado quase instantaneamente.

---

## Slide 38 — Fluxo Interno de `sim_engine_tick()`

Chamada por `proc_sched()` a cada `IRQ0` (10 ms) enquanto `sim_engine_is_active()` for `true`:

1. **Se `s_irq_subtick == 0`:** chama `running = sim_step(&s_sim, &active)` e guarda `s_active_slot = active`.
   - **Se `!running` (simulação inteira terminou):**
     - Muda `s_state = SIM_STATE_DONE`.
     - Estaciona todos os workers do pool em `PROC_BLOCK`.
     - Garante `s_owner->state = PROC_READY` e retorna `s_owner` (devolve a CPU ao `SIMSO.BIN`).
2. **Avança o subtick:** `sub = s_irq_subtick; s_irq_subtick = (s_irq_subtick + 1) % s_irq_pace`.
3. **Fatia da UI (modo live):** se `s_irq_pace > 1 && (sub & 3) == 3`, retorna `s_owner` (`SIMSO.BIN` desenha a tela).
4. **Worker ativo:** se `s_active_slot >= 0` e o worker existe no pool, sincroniza `worker->sched = s_sim.tasks[s_active_slot]` e retorna `s_worker_pool[s_active_slot]`.
5. **Fallback (`IDLE` / `OVERHEAD`):** retorna `s_owner`.

---

## Slide 39 — `SYS_SIM_START` e `SYS_SIM_POLL`: Por que Nunca Bloquear em Ring 0?

- **Analogia:** lanchonete com senha. Você faz o pedido (`SYS_SIM_START`), recebe o OK na hora e volta a fazer outras coisas (desenhar a tela / ler teclado); de tempos em tempos olha o painel (`SYS_SIM_POLL`) para ver se já ficou pronto.
- **Máquina de estados do motor:** `IDLE` → (`start`) → `RUNNING` → (`sim_step() == false`) → `DONE` → (`poll` em `DONE`) → `IDLE`.
- **Por que `sim_engine_start()` NÃO pode esperar a simulação terminar com `sti; hlt` dentro da syscall?**
  - `sti; hlt` liga interrupções e coloca a CPU para dormir dentro de **Ring 0**.
  - `int_frame` é a "foto" dos registradores do programa de usuário (Ring 3) que a CPU salva na pilha ao entrar no kernel.
  - Se o kernel dormisse em Ring 0 dentro da syscall e a `IRQ0` trocasse de processo, o `int_frame` de Ring 0 sobrescreveria/corromperia o contexto de retorno de Ring 3 do `SIMSO.BIN` — além de congelar a UI e o teclado!
- **Atenção ao "Start (or replace)":** se o `SIMSO.BIN` chamar `SYS_SIM_START` enquanto já existe uma simulação rodando (ex.: você apertou `1`–`7` para trocar de algoritmo), o kernel **aborta a simulação antiga e inicia a nova** no mesmo `SIMSO.BIN`, reutilizando os workers.

---

## Slide 40 — Dois Modos de Tarefa: `burst > 0` vs `burst == 0`

| Modo | Como funciona | Quando usar |
|---|---|---|
| **`burst > 0`** (JSON padrão) | O motor conta regressivamente (`remaining--` no Passo 5 do `sim_step`). Ao zerar, marca `TASK_DONE` e estaciona o worker em `PROC_BLOCK`. | Casos determinísticos oficiais (`caso1`, `caso2`, `caso3`, `caso4`) para comparar com o cálculo teórico. |
| **`burst == 0`** (binário real até sair) | O worker roda até chamar **`sys_exit()`** por conta própria. O fluxo `proc_exit()` → `sim_engine_on_proc_exit()` → `sim_notify_exit()` encerra a tarefa, e o burst final passa a ser o nº real de ticks que ela executou no Gantt. | Demonstrar um programa real cujo tempo de execução não é pré-fixado no JSON. |

> **Detalhe do hook `sim_engine_on_proc_exit(proc)`:**
> - Se quem saiu foi um **worker**, ele libera o slot, chama `sim_notify_exit()` e retorna **`true`** para que `proc_exit()` **não acorde o shell** enquanto o `SIMSO.BIN` ainda está aberto.
> - Se quem saiu foi o próprio **`s_owner` (`SIMSO.BIN`)**, ele aborta a simulação ativa e limpa `s_owner` (retorna `false`), para o escalonador nunca devolver a CPU a um processo morto.
