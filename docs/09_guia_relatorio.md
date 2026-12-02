# 09 — Guia de Redação do Relatório Final (4–6 páginas)

Este documento reúne a estrutura recomendada, os textos-base de arquitetura, os comandos para gerar prints/tabelas e **todos os dados quantitativos reais** obtidos diretamente do simulador (`sim_core.c` + as 7 políticas em `src/sched/policies/`) nos 3 casos de teste (`casos/caso1.json`, `casos/caso2.json` e `casos/caso3.json`).

---

## 1. Estrutura Sugerida (4 a 6 páginas)

Alinhada aos pesos da avaliação do enunciado (**40% correção**, **20% visualização**, **20% estrutura/documentação**, **20% análise quantitativa**):

| Página(s) | Seção | Conteúdo Essencial |
| :--- | :--- | :--- |
| **Pág. 1** | **1. Introdução e Design / Decisões de Implementação** | Objetivo, arquitetura do **Zanux** (kernel `x86_64` freestanding + processos Ring 3 reais), contrato congelado (`sim.h`), aritmética inteira sem FPU, modelo de ticks/overhead/deadlines. |
| **Pág. 2** | **2. Políticas Implementadas (7 Algoritmos)** | Resumo técnico de FCFS, SJF, RR, Prioridades, EDF, CFS-Sim (com peso inteiro em Ring 0) e **Autoral** (fórmula de score dinâmico e justificativa dos pesos). |
| **Pág. 3–4** | **3. Visualização: Prints de Gantts e Tabelas** | Legenda de cores do Gantt, prints dos 7 algoritmos no Caso Base (`caso1.json`), print representativo do Caso com Ociosidade (`caso2.json`) e destaques do Caso de Estresse (`caso3.json`). |
| **Pág. 4–5** | **4. Análise Quantitativa Comparativa** | Tabelas consolidadas dos 3 cenários, 1–2 gráficos de barras (Espera/Turnaround e Trocas/Overhead), discussão dos trade-offs (justiça vs. overhead, deadlines, starvation). |
| **Pág. 6** | **5. Memória Virtual (Bônus) e Conclusão** | Paginação real `x86_64` (PML4/CR3) no kernel Zanux, preparação do contrato para *page faults* simulados (`TICK_IO`, `custo_disco`) e impacto nas métricas + conclusão. |

---

## 2. Seção 1 — Design e Decisões de Implementação (Base de Texto)

Pontos-chave que valorizam o trabalho (diferencial técnico do grupo):

1. **Simulador integrado a um Kernel Real (`Zanux`):**
   - Em vez de rodar apenas como script em espaço de usuário no Linux, o simulador foi integrado ao **Zanux**, um kernel freestanding `x86_64` (C11 + Assembly GAS + Rust `no_std`), inicializado via bootloader Limine (BIOS/UEFI) e executável em máquina real via pendrive USB.
   - O motor de simulação controla processos reais em **Ring 3** (`SORT.BIN`, `LIFE.BIN`, `PLASMA.BIN`, `WORKER.BIN`) carregados de uma partição **FAT32/GPT**, alternando espaços de endereçamento reais (`CR3`) no timer PIT (`IRQ0`), enquanto o frontend gráfico (`SIMSO.BIN`) desenha o gráfico de Gantt diretamente no framebuffer via syscall (`sys_fb_blit`).
2. **Contrato Único Compartilhado (`src/sched/contract/sim.h`):**
   - Um único header congelado define `struct task`, `struct sim`, `enum alg_id`, `enum tick_kind` e as assinaturas `pick_<alg>(...)`.
   - O mesmo núcleo discreto (`src/sched/sim/sim_core.c`) e as mesmas 7 políticas (`src/sched/policies/*.c`) são compilados sem modificação tanto no **kernel (Ring 0)** quanto na **ferramenta CLI de host (`tools/simso`)**, garantindo **determinismo 100% idêntico** entre testes automatizados no host e execução no SO real.
3. **Restrições de Ring 0 e Aritmética Inteira (Sem FPU):**
   - Como o kernel não utiliza ponto flutuante em Ring 0, todo o escalonamento usa aritmética inteira determinística.
   - No **CFS-Sim**, o `vruntime` usa escala de ponto fixo `CFS_SCALE = 1024` (inspirado no `NICE_0_LOAD` do Linux), inicializado em `now * CFS_SCALE` na chegada e incrementado a cada tick por `priority * CFS_SCALE` (`src/sched/sim/sim_core.c`). *(Nota transparente para o relatório: optou-se pelo peso linear inteiro `priority * 1024` em vez de `1.25^(priority - 1)` em ponto flutuante para manter o código 100% livre de FPU em Ring 0, preservando a propriedade central do CFS de penalizar proporcionalmente prioridades menores.)*
4. **Regras do Motor Discreto (`sim_step` em `src/sched/sim/sim_core.c`):**
   - A cada tick `now`: (1) admite chegadas (`arrival <= now`), (2) consome overhead pendente (`TICK_OVERHEAD`), (3) consulta `pick_<alg>()`, (4) contabiliza troca de contexto e preempção iniciando overhead se `overhead > 0`, (5) executa 1 tick (`TICK_EXEC` ou `TICK_MISS` se `now >= deadline`) e calcula `turnaround = finish - arrival`, `wait = turnaround - burst` e `ok = (finish <= deadline)`.
5. **Resumo das 7 Políticas (`src/sched/policies/`):**
   - **FCFS** (`fcfs.c`): não preemptivo; escolhe a tarefa pronta com menor `arrival`.
   - **SJF** (`sjf.c`): não preemptivo; escolhe a pronta com menor `burst` (desempate por `arrival`).
   - **Round-Robin** (`rr.c`): preemptivo com `quantum` fixo; usa `user_data` como sequência FIFO monotônica para rotacionar a fila ao fim do quantum.
   - **Prioridades** (`prio.c`): preemptivo; escolhe a menor `priority` (1 = maior prioridade), mantendo o processo atual em caso de empate.
   - **EDF** (`edf.c`): preemptivo; escolhe o menor `deadline` absoluto, mantendo o atual em caso de empate.
   - **CFS-Sim** (`cfs.c`): preemptivo sem quantum fixo; escolhe o menor `vruntime` a cada tick.
   - **Autoral** (`autoral.c`): preemptivo por **score dinâmico inteiro** (ver parágrafo pronto abaixo).

### Texto pronto para o Algoritmo Autoral (de `docs/equipe/dante/autoral_justificativa.md`)

> O algoritmo Autoral é um escalonador preemptivo baseado em **score dinâmico**, calculado a cada tick em aritmética inteira (o código roda em Ring 0, sem FPU). Cada tarefa pronta recebe a nota `4·urgência + 3·prioridade + 1·idade`, e a de maior nota executa. A *urgência* mede quão perto a tarefa está de perder o deadline (`folga = deadline − agora − tempo restante`; folga pequena gera urgência alta), a *prioridade* respeita a prioridade estática (`1` = mais importante) e a *idade* soma o tempo de espera, o que impede *starvation*. Tarefas cujo deadline já está perdido (`folga < 0`) recebem urgência zero, para não desperdiçar CPU em uma causa perdida, mas a idade as traz de volta ao final. Um bônus de permanência (`+32`) para a tarefa que já está na CPU evita trocas de contexto — e, portanto, overhead — por diferenças pequenas de nota. Empates são resolvidos pelo menor índice, garantindo determinismo.

| Constante (`autoral.c`) | Valor | Papel |
| :--- | :---: | :--- |
| `W_URG` | `4` | Peso da urgência (proximidade do deadline) |
| `W_PRIO` | `3` | Peso da prioridade estática |
| `W_AGE` | `1` | Peso da idade (anti-starvation) |
| `W_STICK` | `32` | Bônus de permanência na CPU (histerese contra overhead) |
| `URG_MAX` | `32` | Folga máxima considerada urgente (ticks) |
| `PRIO_MAX` | `8` | Prioridades `>= 8` pontuam `0` |

---

## 3. Seção 2 — Como Gerar os Prints de Gantts e Tabelas

### Legenda visual usada no `SIMSO.BIN` e nos `.ppm` (`sim.h`)

- **Verde (`#2ECC71`):** execução normal dentro do deadline (`TICK_EXEC`)
- **Vermelho (`#E74C3C`):** sobrecarga de troca de contexto (`TICK_OVERHEAD`)
- **Cinza (`#88929E`):** execução após estouro do deadline (`TICK_MISS`)
- **Linha vertical amarela (`#F1C40F`):** instante do deadline absoluto de cada processo
- **Ciano (`#00BCD4`):** espera por disco / *page fault* (`TICK_IO`, módulo VM)
- **Fundo escuro (`#242B35`):** CPU ociosa (`TICK_IDLE`)

### Comandos para gerar todos os Gantts (`.ppm` / `.png`) e `.log` no host

> **Nota rápida:** se `make -C tools simso` reclamar do include `"user/simso/simso_json.h"`, compile incluindo `-I .` (ou use o comando abaixo diretamente da raiz do repositório):

```bash
# 1. Compilar o CLI do simulador no host
cc -O2 -Wall -Wextra -std=gnu11 \
  -I . -I src/sched/contract -I src -I user/simso -idirafter user/libc/include \
  tools/simso_cli.c user/simso/simso_render.c user/simso/simso_json.c \
  user/libc/zgfx.c src/sched/sim/sim_core.c src/sched/policies/*.c \
  -o /tmp/simso_host

# 2. Gerar Gantts (.ppm) e logs (.log) para todos os 7 algoritmos nos 3 casos
mkdir -p /tmp/relatorio_out
for caso in caso1 caso2 caso3; do
  for alg in FCFS SJF RR PRIO EDF CFS AUTORAL; do
    /tmp/simso_host --alg "$alg" --input "casos/${caso}.json" \
      --gantt "/tmp/relatorio_out/${caso}_${alg}.ppm" \
      --log   "/tmp/relatorio_out/${caso}_${alg}.log" > /dev/null
  done
done

# 3. (Opcional) Converter .ppm para .png se tiver ImageMagick (convert) ou ffmpeg
for f in /tmp/relatorio_out/*.ppm; do
  convert "$f" "${f%.ppm}.png" 2>/dev/null || ffmpeg -y -loglevel error -i "$f" "${f%.ppm}.png"
done
```

### Sugestão de quais prints incluir (para caber bem em 4–6 páginas)

- **1 print do Zanux rodando no QEMU / pendrive USB** (mostrando o `SIMSO.BIN` no kernel real).
- **Caso 1 (Base):** grade 2×4 ou 2×3 com os Gantts de todos os 7 algoritmos (ou destacar **FCFS, SJF, RR, PRIO, EDF, CFS, AUTORAL** em miniaturas nítidas).
- **Caso 2 (Ociosidade):** apenas **1 print** (ex.: RR ou FCFS), pois todos os 7 algoritmos produzem exatamente o mesmo Gantt com 4 ticks de CPU ociosa.
- **Caso 3 (Estresse):** **4 prints lado a lado** que contam a história toda: **RR** (muitas trocas), **PRIO** (duplo overhead consecutivo), **EDF** (3/4 deadlines) e **AUTORAL** (3/4 deadlines com menor espera/turnaround).

---

## 4. Seção 3 — Dados Reais e Análise Quantitativa Comparativa

Todos os números abaixo foram gerados exatamente pelo binário atual do simulador (`quantum = 2`, `sobrecarga_contexto = 1`, `seed = 42`).

### 4.1. Caso 1 — Caso Base (`casos/caso1.json`)

**Entradas:** `P1(cheg=0, exec=5, dead=8, prio=2)`, `P2(cheg=1, exec=4, dead=12, prio=1)`, `P3(cheg=3, exec=2, dead=20, prio=3)`.

| Algoritmo | Média Espera | Média Turnaround | Throughput (proc/u.t.) | CPU Ociosa + OV | Trocas Ctx | Preempções | Deadlines OK |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **FCFS** | 4,33 | 8,00 | 0,231 | 15,4% (0+2 / 13) | 2 | 0 | **3 / 3** |
| **SJF** | **3,67** | **7,33** | 0,231 | 15,4% (0+2 / 13) | 2 | 0 | 2 / 3 (P2) |
| **RR** | 8,67 | 12,33 | 0,188 | 31,2% (0+5 / 16) | 5 | 3 | 1 / 3 (P1, P2) |
| **PRIO** | 5,33 | 9,00 | 0,214 | 21,4% (0+3 / 14) | 3 | 1 | 2 / 3 (P1) |
| **EDF** | 4,33 | 8,00 | 0,231 | 15,4% (0+2 / 13) | 2 | 0 | **3 / 3** |
| **CFS-Sim** | 12,33 | 16,00 | 0,150 | 45,0% (0+9 / 20) | 9 | 7 | 1 / 3 (P1, P2) |
| **AUTORAL** | 4,33 | 8,00 | 0,231 | 15,4% (0+2 / 13) | 2 | 0 | **3 / 3** |

**Gantts em texto (para conferência):**
- `FCFS / EDF / AUTORAL`: `[P1][P1][P1][P1][P1][OV][P2][P2][P2][P2][OV][P3][P3]`
- `SJF`: `[P1][P1][P1][P1][P1][OV][P3][P3][OV][P2][P2][P2][P2!]`
- `PRIO`: `[P1][OV][P2][P2][P2][P2][OV][P1][P1!][P1!][P1!][OV][P3][P3]`
- `RR`: `[P1][P1][OV][P2][P2][OV][P1][P1][OV][P3][P3][OV][P2!][P2!][OV][P1!]`
- `CFS`: `[P1][OV][P2][P2][OV][P1][OV][P2][OV][P3][OV][P1!][OV][P2!][OV][P1!][OV][P3][OV][P1!]`

**Pontos de análise para o texto:**
- **Menor espera média vs. deadlines:** o **SJF** atinge o menor tempo médio de espera (`3,67`) e turnaround (`7,33`) ao antecipar `P3` (execução curta = 2), mas isso atrasa `P2` em 1 tick além do deadline (`termino = 13 > 12`).
- **Conformidade de deadlines:** **FCFS**, **EDF** e **AUTORAL** cumprem **3/3 deadlines** sem preempções desnecessárias (`ov = 2`, total = `13` ticks).
- **Custo da preempção com `sobrecarga = 1`:** **PRIO** preempta `P1` no tick 1 para rodar `P2` (prioridade 1), estourando `P1` (`termino = 11 > 8`). Já **RR** (`5` trocas, `31,2%` de overhead) e **CFS-Sim** (`9` trocas, `45,0%` de overhead) degradam fortemente o throughput e estouram `P1` e `P2` porque cada alternância fina paga `1 u.t.` inteiro de sobrecarga.

---

### 4.2. Caso 2 — Ociosidade (`casos/caso2.json`)

**Entradas:** `P1(cheg=0, exec=3, dead=5, prio=1)`, `P2(cheg=7, exec=3, dead=12, prio=2)`.

| Algoritmo | Média Espera | Média Turnaround | Throughput | CPU Ociosa + OV | Trocas Ctx | Preempções | Deadlines OK |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Todos os 7** | 0,50 | 3,50 | 0,182 | **45,5% (idle=4, ov=1 / 11)** | 1 | 0 | **2 / 2** |

**Gantt:** `[P1][P1][P1][..][..][..][..][OV][P2][P2][P2]`

**Pontos de análise para o texto:**
- Como `P1` termina em `t = 3` e `P2` só chega em `t = 7`, não há concorrência pela CPU: todos os 7 algoritmos produzem o mesmo resultado.
- O caso valida o tratamento de **CPU ociosa (`TICK_IDLE`)** nos ticks `3..6` (`4` ticks ociosos) e a contabilização da troca de contexto ao despachar `P2` (`t = 7`, `ov = 1`), totalizando `45,5%` de CPU não produtiva (`(4 + 1) / 11`).

---

### 4.3. Caso 3 — Estresse / Deadlines Apertados (`casos/caso3.json`)

**Entradas:** `P1(cheg=0, exec=6, dead=20, prio=3)`, `P2(cheg=1, exec=3, dead=6, prio=2)`, `P3(cheg=2, exec=2, dead=30, prio=1)`, `P4(cheg=3, exec=4, dead=8, prio=4)`.

| Algoritmo | Média Espera | Média Turnaround | Throughput (proc/u.t.) | CPU Ociosa + OV | Trocas Ctx | Preempções | Deadlines OK |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **FCFS** | 6,50 | 10,25 | 0,222 | 16,7% (0+3 / 18) | 3 | 0 | 2 / 4 (P2, P4) |
| **SJF** | **6,25** | **10,00** | 0,222 | 16,7% (0+3 / 18) | 3 | 0 | 2 / 4 (P2, P4) |
| **RR** | 11,00 | 14,75 | 0,182 | 31,8% (0+7 / 22) | 7 | 4 | 2 / 4 (P2, P4) |
| **PRIO** | 7,00 | 10,75 | 0,200 | 25,0% (0+5 / 20) | 5 | 2 | 2 / 4 (P2, P4) |
| **EDF** | 7,25 | 11,00 | 0,211 | 21,1% (0+4 / 19) | 4 | 1 | **3 / 4** (P4) |
| **CFS-Sim** | 12,75 | 16,50 | 0,148 | 44,4% (0+12 / 27) | 12 | 9 | 1 / 4 (P1, P2, P4) |
| **AUTORAL** | 7,00 | 10,75 | 0,211 | 21,1% (0+4 / 19) | 4 | 1 | **3 / 4** (P4) |

**Gantts em texto:**
- `FCFS`: `[P1][P1][P1][P1][P1][P1][OV][P2!][P2!][P2!][OV][P3][P3][OV][P4!][P4!][P4!][P4!]`
- `SJF`: `[P1][P1][P1][P1][P1][P1][OV][P3][P3][OV][P2!][P2!][P2!][OV][P4!][P4!][P4!][P4!]`
- `RR`: `[P1][P1][OV][P2][P2][OV][P3][P3][OV][P1][P1][OV][P4!][P4!][OV][P2!][OV][P1][P1][OV][P4!][P4!]`
- `PRIO`: `[P1][OV][OV][P3][P3][OV][P2!][P2!][P2!][OV][P1][P1][P1][P1][P1][OV][P4!][P4!][P4!][P4!]`
- `EDF`: `[P1][OV][P2][P2][P2][OV][P4][P4][P4!][P4!][OV][P1][P1][P1][P1][P1][OV][P3][P3]`
- `CFS`: `[P1][OV][P2][OV][P3][P3][OV][P1][OV][P2!][OV][P4!][OV][P2!][OV][P1][OV][P4!][OV][P1][OV][P4!][OV][P1!][P1!][OV][P4!]`
- `AUTORAL`: `[P1][OV][P2][P2][P2][OV][P1][P1][P1][P1][P1][OV][P3][P3][OV][P4!][P4!][P4!][P4!]`

**Pontos fortes de análise para o relatório:**
1. **Limite teórico de deadlines (3/4):** `P2` (deadline 6, burst 3) e `P4` (deadline 8, burst 4) não cabem ambos: o tick `0` é obrigatoriamente de `P1` e o tick `1` é overhead; sobram apenas os ticks `2..7` (`6` ticks) para `3 + 4 + 1(ov) = 8` ticks. Logo, **3/4 é o ótimo possível**, alcançado apenas por **EDF** e **AUTORAL**.
2. **Vantagem do Autoral sobre o EDF:** ambos cumprem 3/4 deadlines com `4` trocas de contexto e `19` ticks totais, mas o **AUTORAL** obtém menor espera média (`7,00` vs. `7,25`) e menor turnaround (`10,75` vs. `11,00`). Motivo: ao concluir `P2` em `t = 5`, o EDF ainda prioriza `P4` mesmo com o deadline de `P4` já inviável (`5 + 1(ov) + 4 = 10 > 8`), atrasando `P1` e `P3`. O Autoral detecta folga negativa em `P4`, zera sua urgência e conclui `P1` e `P3` antes, executando `P4` ao final via *aging*.
3. **Efeito cascata no PRIO (`[P1][OV][OV][P3]...`):** no tick `1`, `P2` (prio 2) preempta `P1` (prio 3) gerando `OV`; durante o tick `2`, chega `P3` (prio 1) e preempta `P2` antes mesmo de `P2` rodar, gerando um segundo `OV` consecutivo. Resultado: `P2` perde o deadline (`termino = 9 > 6`).
4. **Trade-off de justiça no CFS-Sim:** sem granularidade mínima de fatia (`min_granularity`) e com `sobrecarga = 1`, o CFS-Sim alterna a cada 1–2 ticks (`12` trocas de contexto, `9` preempções, `44,4%` do tempo em overhead), causando efeito dominó de estouro de deadlines (`1/4` OK). Essa observação conecta diretamente com o kernel Linux real, que adota `sched_min_granularity_ns` justamente para limitar trocas excessivas.

### Gráficos sugeridos (fáceis de fazer no Google Sheets / Python)

1. **Gráfico de barras agrupadas (Caso 1 e Caso 3):** *Média de Espera* e *Média de Turnaround* por algoritmo — mostra visualmente o salto de RR e CFS quando há overhead.
2. **Gráfico de barras (Caso 3):** *% de CPU em Overhead* vs. *Deadlines Cumpridos (0–4)* — evidencia o ponto de equilíbrio de **EDF** e **AUTORAL**.

---

## 5. Seção 4 — (Bônus) Influência da Memória Virtual nas Métricas

> **Importante (honestidade técnica):** o relatório deve separar claramente o que **já opera em hardware real no kernel Zanux** do que está **preparado no contrato do simulador discreto**.

1. **Memória Virtual Real no Kernel Zanux (`src/arch/vmm.c`, `src/mem/pmm.c`):**
   - Cada processo Ring 3 possui sua própria hierarquia de tabelas de páginas `x86_64` de 4 níveis (`PML4 → PDPT → PD → PT`) e seu próprio `CR3`.
   - Toda troca de contexto real entre processos no `sim_engine.c` recarrega `CR3`, causando invalidação de entradas da TLB (*TLB flush*) e recarregamento de traduções de endereço — o que representa, na prática, a motivação física do parâmetro `sobrecarga_contexto` no simulador.
2. **Suporte no Contrato do Simulador Discreto (`sim.h`, `simso_json.c`, `simso_render.c`):**
   - O contrato, o parser JSON e o renderizador de Gantt já contemplam integralmente os campos de memória virtual: `num_pages`, `disk_cost` (`custo_disco`), `seed`, `page_faults`, estado `TASK_BLOCKED` e cor `TICK_IO` (ciano `#00BCD4`).
   - No estado atual de `sim_core.c`, o sorteio de *page faults* está desativado (os testes comparativos acima rodam com `page_faults = 0` para isolar o comportamento puro das 7 políticas).
3. **Impacto Esperado da VM nas Métricas (Análise Conceitual / Caso ativem o bônus):**
   - Quando um processo sofre *page fault*, ele passa para `TASK_BLOCKED` por `custo_disco` ticks (`3 u.t.` nos JSONs), liberando a CPU para outro processo pronto (ou gerando `TICK_IO` / ociosidade se não houver outro pronto).
   - **Efeitos diretos:** aumento do *turnaround* e do risco de estouro de *deadline* (especialmente em processos com `num_pages` alto, como `P1` com 6 páginas no Caso 1), aumento de trocas de contexto (pois bloqueios forçam novos despachos) e penalização de políticas não preemptivas/rígidas caso o bloqueio permita que processos mais curtos ou mais urgentes avancem.
   - *(Se o grupo ativar o módulo de page fault em `sim_core.c` antes de 04/Dez, basta reexecutar o script da Seção 3 com `custo_disco=0` vs. `custo_disco=3` e colocar uma tabelinha de delta: `Espera`, `Turnaround`, `Deadlines OK`, `Total Page Faults`.)*

---

## 6. Checklist Rápido Antes de Exportar o PDF

- [ ] Documento tem entre **4 e 6 páginas** (nem menos de 4, nem mais de 6).
- [ ] Capa/cabeçalho com nome da disciplina, título do trabalho e os **4 integrantes** (Paulo, Dante, Petra, João Vitor).
- [ ] Design/arquitetura explica claramente o kernel **Zanux**, o contrato `sim.h`, a ausência de FPU em Ring 0 e o algoritmo **Autoral**.
- [ ] Prints dos Gantts legíveis com legenda de cores (verde, vermelho, cinza, linha amarela de deadline).
- [ ] Tabelas completas (incluindo colunas `Chegada`, `Execução`, `Deadline`, `Prioridade`, `Início(s)`, `Término`, `Espera`, `Turnaround`, `OK?` para ao menos o Caso Base) + resumo comparativo dos 7 algoritmos.
- [ ] Análise quantitativa discute **por que** cada algoritmo ganhou ou perdeu em espera, turnaround, throughput, overhead e deadlines.
- [ ] Seção de Memória Virtual (bônus) presente e coerente com o código entregue.
