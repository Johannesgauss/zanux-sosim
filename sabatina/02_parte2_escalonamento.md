# Parte 2 — O Problema do Escalonamento e Métricas (Slides 12–16)

Este guia detalha os **Slides 12 a 16**: os conceitos teóricos de escalonamento, as fórmulas de métricas, o impacto real do overhead de troca de contexto e como interpretar o diagrama de Gantt do SIMSO.

---

## Slide 13 — O Problema: 1 CPU, N Processos

Com apenas **1 núcleo de CPU** e vários processos prontos na fila (`READY`), o escalonador (`pick_*()`) precisa escolher **1 processo** para ocupar a CPU a cada decisão.

### As Duas Famílias de Políticas
1. **Não preemptivas (`FCFS`, `SJF`):**
   - Quem ganhou a CPU **fica até terminar** (`TASK_DONE`).
   - O escalonador só troca de processo quando o atual encerra (ou bloqueia).
   - **Vantagem:** poucas trocas de contexto (baixo overhead).
   - **Desvantagem:** um processo longo bloqueia processos curtos ou urgentes atrás dele (*efeito comboio*).
2. **Preemptivas (`RR`, `PRIO`, `EDF`, `CFS`, `AUTORAL`):**
   - O escalonador pode **tirar da CPU** quem ainda está rodando (porque acabou a fatia/quantum, ou porque chegou outro processo mais prioritário/urgente) e devolvê-lo para `READY`.
   - **Vantagem:** melhor responsividade, justiça e capacidade de cumprir deadlines apertados.
   - **Desvantagem:** cada preempção paga **overhead de troca de contexto**.

---

## Slide 14 — As Métricas de Cada Processo (e Globais)

Usando como base o **`caso1`**:
- `P1`: chegada = `0`, execução (`burst`) = `5`, deadline = `8`, prioridade = `2`
- `P2`: chegada = `1`, execução (`burst`) = `4`, deadline = `12`, prioridade = `1`
- `P3`: chegada = `3`, execução (`burst`) = `2`, deadline = `20`, prioridade = `3`

### Fórmulas por Processo
| Métrica | Fórmula | Significado |
|---|---|---|
| **Turnaround** | `término − chegada` | Tempo total que o processo passou no sistema (desde que chegou até finalizar). |
| **Espera (`wait`)** | `turnaround − execução` | Quanto tempo o processo ficou parado na fila esperando CPU. |
| **`deadline_ok?`** | `término ≤ deadline` | Se conseguiu finalizar antes ou exatamente no prazo absoluto. |
| **Início (`start`)** | 1º tick em que rodou | Marca o tempo de resposta inicial (`start − arrival`). |
| **Preempções** | nº de vezes cortado | Quantas vezes perdeu a CPU antes de terminar. |

> **Exemplo do Slide 14 (`P2` no `caso1` sob FCFS, versão com overhead após término):**
> `P1` roda `[0..5]`, 1 tick de overhead `[5..6]`, `P2` (chegou em `1`) inicia em `6` e termina em `10`:
> - `turnaround = 10 − 1 = 9`
> - `espera = 9 − 4 = 5`
> - `deadline_ok? = (10 ≤ 12) → SIM`
>
> **Nota importante sobre o código atual (`sim_core.c`):** após o ajuste mais recente do simulador, a sobrecarga de contexto (`overhead`) só é cobrada em **preempções** (quando o processo anterior ainda estava `TASK_RUNNING`) ou na **expiração do quantum do EDF** — quando o processo anterior já terminou (`TASK_DONE`), o próximo inicia direto sem overhead. No FCFS/SJF (que não têm preempção), o overhead atual é 0; saiba explicar os dois comportamentos se o professor perguntar!

### Métricas Globais da Simulação
- **Espera média** e **Turnaround médio** (média aritmética entre todos os processos).
- **Throughput:** `nº de processos ÷ tempo total (total_ticks)`.
- **% Ociosa / Overhead:** fração do tempo total desperdiçada em `IDLE` + `OVERHEAD`.
- **Trocas de contexto (`ctx_switches`)** e **Total de preempções (`total_preemptions`)**.

---

## Slide 15 — Troca de Contexto: O Custo de Mudar de Ideia

No Gantt, cada bloco **vermelho** (`TICK_OVERHEAD`) é 1 unidade de tempo em que **nenhum processo avança**.

### Por que trocar de processo custa caro na vida real?
1. Salvar registradores de uso geral e estado FPU/SSE (`fxsave`/`fxrstor`).
2. Trocar o registrador **`CR3`** (mudar a tabela de páginas).
3. **Flush da TLB (*Translation Lookaside Buffer*):** a TLB é o cache interno da CPU que guarda traduções recentes de endereço virtual → físico. Ao trocar o `CR3`, essas entradas são invalidadas e os primeiros acessos à memória do novo processo ficam mais lentos.
4. **"Esfriar o cache" (L1/L2):** os dados do processo anterior ocupavam os caches da CPU; o novo processo começa sofrendo *cache misses* até aquecer o cache novamente.

### Impacto real no `caso1` (com `sobrecarga_contexto = 1`)
| Algoritmo | Trocas | % CPU perdida | Tempo final |
|---|---:|---:|---:|
| FCFS | 2 | 15,4% | 13 |
| PRIO | 3 | 21,4% | 14 |
| RR (`q=2`) | 5 | 31,2% | 16 |
| **CFS** | **9** | **45,0%** | **20** |

**A grande lição:** sem overhead, RR e CFS parecem ideais em justiça. Com `overhead = 1`, quase **metade da CPU do CFS** (45%) é queimada só trocando de processo!

---

## Slide 16 — Como Ler o Gantt do SIMSO

### Legenda de Cores
- **Verde (`TICK_EXEC`):** processo executando normalmente (dentro do prazo, ou em política sem deadline).
- **Vermelho (`TICK_OVERHEAD`):** CPU parada pagando sobrecarga de troca de contexto.
- **Cinza (`TICK_MISS`):** processo executando **após** estourar seu deadline (`now >= deadline`).
- **Linha vertical amarela:** marca exatamente o tick do **deadline absoluto** na linha daquele processo.
- **Ciano (`TICK_IO`):** reservado para *page fault* / espera de disco (bônus de memória virtual).
- **Vazio (`TICK_IDLE`):** CPU ociosa (nenhum processo pronto).

### Exemplo visual: PRIO no `caso1`
- Uma linha por processo (`P1`, `P2`, `P3`).
- Em **`t=1`** (vermelho na linha de `P1`): `P2` chegou com prioridade 1 (mais alta que a prioridade 2 de `P1`) e **preemptou** `P1` → paga 1 tick de overhead e contabiliza 1 preempção.
- Em **`t=8, 9, 10`** (cinza na linha de `P1`): `P1` cruzou a linha amarela do deadline `8` e ainda tinha burst restante → cada tick executado após `t=8` fica **cinza** (`TICK_MISS`), resultando em `deadline_ok = NÃO`.
- Por baixo dos panos, o Gantt inteiro é apenas a renderização de **dois arrays** preenchidos tick a tick pelo motor: `tl_kind[t]` (o que aconteceu / cor) e `tl_task[t]` (quem rodou / linha).
