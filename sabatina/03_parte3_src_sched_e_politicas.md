# Parte 3 — `src/sched/` por Dentro: Contrato, Motor e 7 Políticas (Slides 17–33)

Esta é a parte mais densa e importante para a arguição. Cobre **Slides 17 a 33**: arquitetura em 4 camadas, o contrato congelado `sim.h`, as estruturas `struct task` e `struct sim`, o algoritmo completo de `sim_step()`, os 3 ponteiros (`cur`, `last`, `pending_next`), e todas as **7 políticas de escalonamento** com contas feitas à mão.

---

## Slide 18 — As 4 Camadas do Simulador

Mnemônico para decorar em 5 segundos: **policies decidem → `sim_core` aplica as regras → `sim_engine` liga ao mundo real → `SIMSO.BIN` mostra na tela.**

1. **`user/simso/` (`SIMSO.BIN` — Ring 3):** interface gráfica, leitura de teclado, parser JSON, renderização do Gantt e mini-janelas.
2. **`src/sched/sim/sim_engine.c` (Ring 0):** ponte com o hardware real — `IRQ0`, pool de workers em Ring 3, janelas (`SYS_WIN_BLIT`/`READ`), `SYS_SIM_START`/`POLL`.
3. **`src/sched/sim/sim_core.c` (puro, sem hardware):** aplica as regras do relógio discreto (`sim_step`), overhead, cálculo de métricas e gravação do Gantt (`tl_kind`/`tl_task`).
4. **`src/sched/policies/*.c`:** decide **quem** roda (`fcfs`, `sjf`, `rr`, `prio`, `edf`, `cfs`, `autoral`).

Por baixo das 4 camadas existe um único header congelado: **`src/sched/contract/sim.h`** (structs, enums, cores e assinaturas das funções).

---

## Slide 19 — Um Código, Vários Lugares (Código Compartilhado Kernel ↔ Host)

O motivo pelo qual o simulador no Linux (`make -C tools test-sched`) produz **métricas 100% idênticas** às do kernel Zanux é simples: **é literalmente o mesmo código C compilado nos dois lugares**:

- `sim.h` → incluído por tudo.
- `sim_core.c` + `policies/*.c` → compilados no **kernel (Ring 0)** e no **host Linux (`tools/simso`)**.
- `simso_render.c` → compilado no **`SIMSO.BIN` (Ring 3)** e no **host Linux** (para gerar `.ppm`).
- `simso_json.c` → compilado no **`SIMSO.BIN`** e no **host Linux**.

**Benefício prático:** a equipe testa políticas, UI e gera tabelas/prints do relatório no Linux em ~1 segundo, sem abrir QEMU nem gravar pendrive. Se passou no host, o motor está garantidamente certo no kernel.

---

## Slide 20 — `struct task`: A Ficha do Processo Simulado

Dividida em **3 grupos de campos**:

1. **ENTRADA (vem do JSON):**
   - `name`, `bin_name`: ex. `"P1"`, `"SORT.BIN"`.
   - `arrival`: tick de chegada.
   - `burst`: tempo total de CPU necessário (`0` = modo real, roda até chamar `sys_exit()`).
   - `priority`: prioridade numérica (**`1` = mais importante**).
   - `deadline`: prazo absoluto (em ticks).
   - `num_pages`: reservado para bônus de memória virtual.
2. **RUNTIME (muda a cada tick durante a execução):**
   - `remaining`: quantos ticks ainda faltam.
   - `vruntime`: tempo virtual acumulado (usado pelo CFS).
   - `slice_used`: quantos ticks seguidos já rodou no quantum atual (usado por RR e EDF).
   - `state`: máquina de estados do simulador — `TASK_PENDING` → `TASK_READY` → `TASK_RUNNING` → `TASK_DONE` (e `TASK_BLOCKED` para bônus de I/O).
   - `user_data`: campo inteiro livre de rascunho para a política (ex.: número de senha da fila FIFO no `rr.c`).
3. **RESULTADO (preenchido para a tabela final):**
   - `start`: 1º tick em que executou (`0xFFFFFFFF` enquanto ainda não começou).
   - `finish`: tick de término.
   - `wait` e `turnaround`: métricas finais.
   - `preemptions`: quantas vezes foi interrompido antes de terminar.
   - `ok`: `1` se `finish <= deadline` (ou se a política ignora deadline), `0` caso contrário.
   - `page_faults`: reservado para bônus VM.

---

## Slide 21 — `struct sim`: O Estado do Mundo Inteiro

Uma única `struct sim` guarda **todo o estado** de uma simulação — é essa struct que o `SIMSO.BIN` recebe via `SYS_SIM_POLL` para desenhar na tela:

- **Configuração:** `alg`, `quantum`, `overhead`, `disk_cost`, `seed`, `n`, `tasks[64]`.
- **Linha do tempo (Gantt):** `tl_kind[512]` (o que aconteceu no tick → cor) e `tl_task[512]` (índice de quem rodou → linha).
- **Contadores globais:** `total_ticks`, `idle_ticks`, `overhead_ticks`, `ctx_switches`, `total_preemptions`.
- **Cursores internos do motor:** `now` (relógio discreto), `done_count`, `finished`, `cur`, `last`, `pending_next`, `overhead_left`.

---

## Slide 22 — O Gantt é Só Dois Arrays (`tl_kind` e `tl_task`)

A cada tick, o motor chama `record_tick(s, kind, idx)`:
```c
static void record_tick(struct sim *s, enum tick_kind kind, int idx) {
    if (s->now < SIM_MAX_TICKS) {
        s->tl_kind[s->now] = kind;
        s->tl_task[s->now] = idx;
    }
}
```
- Quando ninguém está executando (`TICK_IDLE` ou `TICK_OVERHEAD`), `tl_task[t] = -1`.
- Limite máximo da timeline: **`SIM_MAX_TICKS = 512`**.
- **Pergunta clássica:** *"Se `tl_task[t]` é `-1` no `OVERHEAD`, como o render sabe em qual linha pintar o bloco vermelho?"*
  - **Resposta:** em `simso_render.c`, a função `prev_task(s, t)` olha para trás no array até encontrar o último processo que rodou antes daquele tick e pinta o bloco vermelho na linha dele (ex.: no `t=1`, pinta na linha de `P1`).

---

## Slide 23 — `sim_step()` Linha a Linha (`src/sched/sim/sim_core.c`)

Cada chamada de `sim_step(struct sim *s, int *active_task)` avança **exatamente 1 tick** (`s->now++`) seguindo **6 etapas (0 a 5)**:

### Passo 0 — Condição de parada
Se `!s || s->finished`, ou todos os processos já terminaram (`s->done_count >= s->n`), ou a timeline encheu (`s->now >= SIM_MAX_TICKS`), grava `s->total_ticks = s->now`, marca `s->finished = 1` e retorna **`false`**.

### Passo 1 — Admitir chegadas (`arrival <= now`)
Varre `tasks[0..n-1]`: qualquer tarefa `TASK_PENDING` com `arrival <= now` passa a **`TASK_READY`** e recebe `vruntime = now * CFS_SCALE` (`now * 1024`), para que chegadas tardias não comecem com `vruntime = 0` e não matem de fome quem já estava rodando.
> *Importante:* "admitir" **não depende da política** — apenas coloca o processo como disponível (`READY`). Quem decide se ele entra agora ou espera é a política no Passo 3.

### Passo 2 — Consumir overhead pendente (`s->overhead_left > 0`)
Usado quando `overhead >= 2` (pois com `overhead == 1`, o único tick já foi pago no Passo 4):
- Grava `TICK_OVERHEAD` (`idx = -1`), incrementa `overhead_ticks`, faz `overhead_left--` e `now++`.
- Se `overhead_left` zerou, promove `pending_next` → `s->cur` (`TASK_RUNNING`, `slice_used = 0`) para rodar no próximo tick.
- Retorna **`true`** (encerra este tick sem executar processo).

### Passo 3 — Perguntar à política (`dispatch_policy(s)`)
- Antes verifica se o quantum do EDF expirou (`edf_quantum_expired`: `alg == ALG_EDF && cur RUNNING && slice_used >= edf_q`).
- Chama `next = dispatch_policy(s)`.
- Se `next < 0` (nenhum processo pronto) ou inválido: grava `TICK_IDLE`, incrementa `idle_ticks`, faz `now++` e retorna **`true`**.

### Passo 4 — Detectar troca de contexto / preempção e cobrar overhead
- **Quando cobra overhead (código atual):** quando um processo ainda estava `TASK_RUNNING` e é preemptado (`next != s->cur`), **ou** quando o quantum do EDF expira num processo ainda `TASK_RUNNING`.
  - Incrementa `ctx_switches++`, devolve `s->cur` para `TASK_READY`, zera `slice_used`, incrementa `preemptions++` e `total_preemptions++`.
  - Se `s->overhead > 0`: gasta **este tick** gravando `TICK_OVERHEAD`, guarda `pending_next = next`, seta `overhead_left = overhead - 1` e avança `now++`. (Se `overhead == 1`, `overhead_left` já é `0`, então já promove `pending_next` → `s->cur` imediatamente para rodar no próximo tick.) Retorna **`true`**.
  - Se `s->overhead == 0`: troca `s->cur = next` direto e segue para o Passo 5 no mesmo tick.
- **Quando NÃO cobra overhead (`else if (s->cur != next)`):** primeiro despacho, retomada após `IDLE`, ou início da próxima tarefa após a anterior já ter terminado (`TASK_DONE`, `s->cur == -1`). Troca `s->cur = next` direto e vai para o Passo 5.

### Passo 5 — Executar 1 tick de `s->cur` e atualizar métricas
- Marca `t->state = TASK_RUNNING`; se for a primeira execução (`start == 0xFFFFFFFF`), grava `t->start = now`.
- Checa deadline: `miss = policy_uses_deadline(s->alg) && (now >= t->deadline)` (só `EDF` e `AUTORAL` usam deadline). Grava `TICK_MISS` (cinza) ou `TICK_EXEC` (verde), e devolve `*active_task = s->cur` para o `sim_engine`.
- Se `t->burst > 0`, decrementa `t->remaining--`.
- Incrementa `t->slice_used++`, soma `t->vruntime += prio * 1024` (aritmética inteira) e avança `s->now++`.
- Se `t->burst > 0 && t->remaining == 0`: marca `TASK_DONE`, calcula `finish = now`, `turnaround = finish - arrival`, `wait = turnaround - burst`, `ok = (!usa_deadline || finish <= deadline)`, soma `done_count++` e limpa `s->cur = -1`.
- Recheca se `done_count >= n || now >= SIM_MAX_TICKS` para fechar `total_ticks` exatamente no tick final (retorna `false` se acabou, `true` se continua).

---

## Slides 24–25 — Trace à Mão e os 3 Ponteiros (`cur`, `last`, `pending_next`)

### Papel dos 3 Ponteiros
- **`cur`:** quem está na CPU **agora** (`-1` se `IDLE`, `DONE` ou pagando `OVERHEAD`).
- **`last`:** quem foi o **último** a rodar (permanece válido mesmo depois de `DONE` ou `IDLE`).
- **`pending_next`:** quem **vai** assumir a CPU assim que os ticks de overhead terminarem ("estacionamento").

### Exemplo de `overhead = 2` numa troca `P1 → P2`
| Momento | `cur` | `last` | `pending_next` | O que aconteceu |
|---|---|---|---|---|
| `t=0` (`P1` roda) | `P1` | `P1` | `-1` | Execução normal. |
| `t=1` (política diz `P2`) | `-1` | `P2` | `P2` | Passo 4: grava 1º `OV`, estaciona `P2`, `overhead_left = 1`. |
| `t=2` (2º `OV` termina) | `P2` | `P2` | `-1` | Passo 2: grava 2º `OV`, `overhead_left = 0` → promove `pending_next → cur`. |
| `t=3` (`P2` roda) | `P2` | `P2` | `-1` | `P2` executa normalmente no Passo 5. |

*(Com `overhead = 1`, `overhead_left` já nasce `0` no final do `t=1`, então `P2` já é promovido no fim do Passo 4 e executa em `t=2`, sem nunca passar pelo Passo 2.)*

---

## Slide 26 — Contrato das Políticas (`pick_*()`)

Toda política tem exatamente a mesma assinatura:
```c
int pick_<alg>(struct task *t, uint32_t n, int cur, uint32_t now, uint32_t q);
```
- **Entradas:** array `t[0..n-1]`, `cur` (quem está rodando), `now` (tick atual), `q` (quantum).
- **Saída:** índice `0..n-1` da tarefa escolhida, ou **`-1`** se ninguém está pronto (`IDLE`).
- **Isolamento:** a política **só decide**; quem executa, cobra overhead e mede é o `sim_core.c`. Por rodar em Ring 0: apenas inteiros, sem `malloc`, sem `stdio`.

---

## Slides 27–33 — As 7 Políticas Explicadas em Detalhe

### 1. FCFS (`fcfs.c`) — Não preemptivo, menor chegada
- Se `cur` está `TASK_RUNNING`, retorna `cur` imediatamente (**não preemptivo**).
- Caso contrário, escolhe a tarefa `TASK_READY` com **menor `arrival`**.
- **Analogia:** fila única de banco. Simples, mas sofre de **efeito comboio** (um processo longo atrasa todos os curtos atrás dele).

### 2. SJF (`sjf.c`) — Não preemptivo, menor burst
- Se `cur` está `TASK_RUNNING`, retorna `cur` imediatamente (**não preemptivo**).
- Caso contrário, escolhe a tarefa `TASK_READY` com **menor `burst`** (desempate: menor `arrival`).
- **Analogia:** caixa rápido de supermercado. Alcança a **menor espera média possível** (ex.: 3,67 no `caso1`), mas ignora deadlines.

### 3. Round-Robin (`rr.c`) — Preemptivo por fatia de tempo (quantum)
- **Truque da senha de padaria (`user_data`):** como `struct sim` não tem lista ligada FIFO, `rr.c` usa `t[i].user_data` como número de senha!
  - A cada chamada de `pick_rr()`, um loop acha o maior `user_data` existente (`max_seq` — não precisa de variável global).
  - Tarefas recém-chegadas têm `user_data == 0` → recebem `++max_seq` (entram no fim da fila).
  - Se `cur` está `TASK_RUNNING` e `t[cur].slice_used < q`, continua rodando (`return cur`).
  - Se `t[cur].slice_used >= q` (quantum acabou), recebe `t[cur].user_data = ++max_seq` (vai para o **fim da fila**!).
  - Por fim, escolhe o processo `READY`/`RUNNING` com a **menor senha (`user_data`)**.
- **Custo:** com `q=2` e `overhead=1`, troca muito frequentemente (~31% de desperdício no `caso1`).

### 4, 5 e 6. PRIO, EDF e CFS (`prio.c`, `edf.c`, `cfs.c`) — Mesmo Esqueleto!
Os três compartilham exatamente a mesma estrutura de código:
```c
int best = -1;
if (cur >= 0 && t[cur].state == TASK_RUNNING) best = cur; // quem já roda sai na frente
for (uint32_t i = 0; i < n; i++) {
    if (t[i].state == TASK_READY || t[i].state == TASK_RUNNING) {
        if (best < 0 || t[i].CAMPO < t[best].CAMPO)
            best = (int)i;
    }
}
return best;
```
- **Por que `<` estrito?** Porque `best` começa com `cur`: em caso de empate, **quem já está na CPU vence**, evitando trocas de contexto desnecessárias.
- **PRIO (`CAMPO = priority`):** menor número = maior prioridade (`1` é a mais alta). Risco de *starvation* e cascata de overheads.
- **EDF (`CAMPO = deadline`):** *Earliest Deadline First* — escolhe quem tem o prazo absoluto mais próximo. Excelente para cumprir deadlines, mas continua tentando rodar uma tarefa mesmo quando o deadline dela já é matematicamente impossível de cumprir.
- **CFS-Sim (`CAMPO = vruntime`):** *Completely Fair Scheduler* simplificado em ponto fixo inteiro:
  - Na chegada: `vruntime = now * 1024`.
  - A cada tick executado: `vruntime += priority * 1024` (prioridade `1` acumula devagar → recebe mais CPU; prioridade `4` acumula rápido → cede CPU mais cedo).
  - Sempre roda quem tem o **menor `vruntime`** (quem está "devendo" CPU).
  - **Resultado no `caso1`:** alterna demais (9 trocas, 45% de overhead). No Linux real existe `sysctl_sched_min_granularity` para evitar essa alternância excessiva.

### 7. Autoral (`autoral.c`) — Score Dinâmico Inteiro (Política da Equipe)
Fórmula completa:
$$\text{score} = 4 \times \text{urgência} + 3 \times \text{prioridade} + 1 \times \text{idade} + (\text{+32 se já está na CPU})$$

- **Urgência (`×4`):** calcula `folga = deadline − now − remaining`.
  - Se `folga >= 0`: quanto menor a folga, maior a urgência (`32 − folga`, limitado a `[0..32]`).
  - **Se `folga < 0` (causa perdida):** **urgência zera (`0`)**! Em vez de insistir numa tarefa que já não cabe no deadline (como o EDF faz), o Autoral abre espaço para salvar as outras tarefas — e depois a **idade** traz a tarefa atrasada de volta no final.
- **Prioridade (`×3`):** `8 − priority` (prio 1 → 7 pts; prio ≥ 8 → 0 pts).
- **Idade / *Aging* (`×1`):** `now − arrival − executado` (tempo esperando na fila → impede *starvation*).
- **Bônus de permanência / *Stickiness* (`+32`):** só para quem já está em `cur` — evita trocar de processo (e pagar overhead) por uma diferença pequena de score.

#### Conta feita à mão (Slide 32 — `caso3`, `now = 1`)
`caso3` (`q=2, overhead=1`): `P1(0, 6, d=20, p=3)`, `P2(1, 3, d=6, p=2)`, `P3(2, 2, d=30, p=1)`, `P4(3, 4, d=8, p=4)`.
No tick `1`, `P1` já rodou 1 tick (`remaining=5`) e `P2` acabou de chegar (`remaining=3`):
- **P1 (na CPU):** folga `20−1−5 = 14` → urgência `32−14 = 18`; prio `8−3 = 5`; idade `1−0−1 = 0`; bônus `+32`.
  - $\text{score}(P1) = 4\times 18 + 3\times 5 + 0 + 32 = 72 + 15 + 32 = \mathbf{119}$.
- **P2 (nova):** folga `6−1−3 = 2` → urgência `32−2 = 30`; prio `8−2 = 6`; idade `0`; bônus `0`.
  - $\text{score}(P2) = 4\times 30 + 3\times 6 + 0 + 0 = 120 + 18 = \mathbf{138}$ → **P2 vence e preempta P1!**

#### Por que Autoral bate EDF no `caso3` (Slide 33)?
- **Por que `3/4` deadlines é o máximo teórico no `caso3`?** O tick `0` é obrigatoriamente de `P1` e o tick `1` é `OV`; sobram apenas 6 ticks (`2..7`) antes do deadline `8` de `P4`, mas `P2` (3 ticks) + `P4` (4 ticks) + `1 OV` precisam de **8 ticks** — logo é impossível cumprir `P2` e `P4` juntos.
- Quando `P2` termina em `t=5`, `P4` já tem `folga < 0` (não cabe mais no deadline `8`).
  - O **EDF** ainda roda `P4` na hora (atrasando `P1` e `P3` → espera média `7,25`, turnaround `11,00`).
  - O **Autoral** detecta `folga < 0` em `P4`, zera a urgência dele, finaliza `P1` e `P3` primeiro e só traz `P4` no fim via *aging* → mesmos **3/4 deadlines**, mas com **menor espera média (`7,00`) e menor turnaround (`10,75`)**!
