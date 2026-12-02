# 02 — Motor do SIMSO, Processos Reais e Preempção

Este é o **arquivo mais importante para a arguição**, porque liga o seu kernel (processos, paginação, PIT/IRQ0) ao simulador de escalonamento.

---

## 1. Arquitetura em 3 Camadas

```text
  [SIMSO.BIN (Ring 3)]  ──SYS_SIM_START/POLL──▶  [sim_engine.c (Ring 0)]
                                                         │
                         IRQ0 (100 Hz)                   ▼
  [sched.c / proc.c] ──────────────────────────▶  [sim_core.c] ──▶ [policies/*.c]
        │                                          (discreto)        (7 algoritmos)
        ▼
  Troca real de CR3 + registradores + fxsave ──▶  [SORT/LIFE/PLASMA/WORKER.BIN (Ring 3)]
```

1. **Contrato único (`src/sched/contract/sim.h`):** Define `struct task`, `struct sim`, `enum alg` (`0..6`), `enum tick_kind` (`IDLE`, `EXEC`, `OVERHEAD`, `MISS`, `IO`) e o protótipo das 7 políticas:
   ```c
   int pick_<alg>(struct task *t, uint32_t n, int cur, uint32_t now, uint32_t q);
   ```
   É compilado **identicamente** no kernel (Ring 0), no `SIMSO.BIN` (Ring 3) e no `tools/simso` (Linux).

2. **Motor discreto (`src/sched/sim/sim_core.c`):** É 100% freestanding (sem `malloc`, sem `stdio`, sem FPU). A função `sim_step(struct sim *s, int *active_task)` avança **1 tick discreto** na seguinte ordem exata:
   1. **Admissão (`arrival <= now`):** tarefas `TASK_PENDING` viram `TASK_READY` e recebem `vruntime = now * CFS_SCALE` (`1024`).
   2. **Overhead pendente:** se `overhead_left > 0`, registra `TICK_OVERHEAD`, incrementa `overhead_ticks` e `now++`. Quando zera, ativa `pending_next`.
   3. **Escolha da política:** chama `dispatch_policy(s)` → uma das 7 funções em `src/sched/policies/*.c`. Se retornar `-1`, registra `TICK_IDLE` e `idle_ticks++`.
   4. **Detecção de troca de contexto e preempção:** se `last >= 0 && next != last`:
      - `ctx_switches++`.
      - Se o anterior ainda estava `TASK_RUNNING`, conta como **preempção** (`preemptions++`, `total_preemptions++`) e volta para `TASK_READY`.
      - Se `s->overhead > 0`, entra em modo overhead por `s->overhead` ticks antes de executar `next`.
   5. **Execução de 1 tick:**
      - Se `now >= t->deadline`, grava `TICK_MISS` (cinza); senão `TICK_EXEC` (verde).
      - Decrementa `remaining`, incrementa `slice_used`, soma `vruntime += priority * CFS_SCALE` e avança `now++`.
      - Se `remaining == 0`: marca `TASK_DONE`, calcula `finish = now`, `turnaround = finish - arrival`, `wait = turnaround - burst` e `ok = (finish <= deadline)`.

3. **Ponte para processos reais (`src/sched/sim/sim_engine.c`):**
   - `ensure_workers()` cria (ou reutiliza no pool `s_worker_pool[]`) **processos Ring 3 reais** via `proc_create()` — cada um com seu `struct proc`, PID, pilha, FPU (`fxsave`) e `CR3` próprio.
   - Se a tarefa tem `bin_name` (ex.: `SORT.BIN`, `LIFE.BIN`, `PLASMA.BIN`), carrega do FAT32; senão carrega `WORKER.BIN` (ou fallback de 2 bytes `jmp .`).

---

## 2. Por que `SYS_SIM_START` / `SYS_SIM_POLL` é Não-Bloqueante?

Se o kernel fizesse um loop `sti; hlt` dentro da syscall `SYS_SIM_START` esperando a simulação acabar:
- Quando a `IRQ0` disparasse, o `int_handler.S` salvaria um `int_frame` de **Ring 0** em vez de **Ring 3**, e o escalonador tentaria trocar de processo a partir de uma pilha de kernel — corrompendo o retorno da syscall.

**Solução:**
- `SYS_SIM_START` só prepara os workers, seta `s_state = SIM_STATE_RUNNING` e **retorna imediatamente para Ring 3**.
- Quem dirige a simulação é a interrupção de hardware **IRQ0 (PIT 100 Hz)** em `proc_int()` → `proc_sched()` → `sim_engine_tick()`.
- Enquanto isso, o `SIMSO.BIN` fica em loop chamando `SYS_SIM_POLL(&s_sim)` em Ring 3.

---

## 3. Como Funciona o Revezamento CPU vs. Framebuffer (Single-Core)

Em `sim_engine_tick()` (`src/sched/sim/sim_engine.c`):
- **Modo animado (`SIM_START_LIVE`, `s_irq_pace = 24`):**
  - 1 tick simulado dura **24 IRQs** (~240 ms a 100 Hz).
  - A cada 4 IRQs (40 ms = ~25 FPS), o kernel entrega **3 IRQs (30 ms)** para o worker escalonado rodar e **1 IRQ (10 ms)** para o `SIMSO.BIN` (`s_owner`) atualizar o framebuffer e checar hotkeys.
  - **Importante:** esse tempo do `SIMSO.BIN` **não entra** nas métricas — `sim_step()` só roda quando `s_irq_subtick == 0`.
- **Modo rápido (`s_irq_pace = 1`, teclas `1..7`):**
  - Avança 1 tick simulado por IRQ (10 ms/tick), rodando os workers direto e devolvendo a CPU ao `SIMSO.BIN` quando termina (`SIM_STATE_DONE`).

---

## 4. Mudanças da IA em `proc.c`, `arch_proc.h` e `sched.c`

- **`src/arch/int/arch_proc.h`:** Extraiu os helpers x86_64 (`arch_read_cr3`, `arch_write_cr3`, `arch_fpu_init`, `arch_fxsave`/`arch_fxrstor`) e adicionou o buffer `fxsave_raw[528]` (alinhado a 16 bytes) para que `float`/`double` funcionem isoladamente em cada processo Ring 3.
- **`src/sched/proc.c`:**
  - `proc_create_sized()`: salva o `CR3` atual, troca para o `CR3` do processo filho, mapeia o código em `0x400000` e a pilha, e restaura o `CR3` anterior (sem isso, mapearia no espaço do pai).
  - `g_timer_ticks`: contador global incrementado em `proc_int()` a cada IRQ0 (usado por `SYS_TICKS_MS`).
  - `proc_exit()`: chama `sim_engine_on_proc_exit()`, drena teclado (`kb_drain()`) e acorda a shell (PID 0) colocando `PROC_READY`.
- **`src/sched/sched.c`:**
  - Se `sim_engine_is_active()` for verdadeiro, delega direto para `sim_engine_tick()`.
  - Caso contrário, faz round-robin de PID `0..63` pulando `PROC_DEAD` e `PROC_BLOCK`.

---

## 5. Resumo dos 7 Algoritmos (`src/sched/policies/*.c`)

| Algoritmo | Preemptivo? | Regra de escolha |
| :--- | :--- | :--- |
| **FCFS** (`fcfs.c`) | Não | Mantém `cur`; senão escolhe menor `arrival`. |
| **SJF** (`sjf.c`, Petra) | Não | Mantém `cur`; senão escolhe menor `burst` (empate: menor `arrival`). |
| **RR** (`rr.c`) | Sim (quantum) | Usa `user_data` como sequência FIFO; quando `slice_used >= q`, joga `cur` pro fim da fila. |
| **PRIO** (`prio.c`, Petra) | Sim | Escolhe menor `priority` (`1` = maior prioridade). |
| **EDF** (`edf.c`, Petra) | Sim | Escolhe menor `deadline` absoluto. |
| **CFS-Sim** (`cfs.c`, Petra) | Sim | Escolhe menor `vruntime` (na chegada `vruntime = now * 1024`; a cada tick `+= priority * 1024`). |
| **Autoral** (`autoral.c`, Dante) | Sim | Score dinâmico: `4·urg + 3·prio + 1·idade + (32 se cur)`. Urgência = `32 - min(slack, 32)` (0 se deadline já perdido). |
