# 10 — Roteiro Passo-a-Passo para o Vídeo (≤ 6 min)

Guia direto para o **João Vitor** gravar o vídeo obrigatório de **até 6 minutos** cobrindo todos os requisitos do enunciado:
1. Execução dos algoritmos;
2. Sobrecargas (vermelho) e deadlines (linha vertical amarela + estouro cinza) visíveis;
3. *(Opcional/Bônus)* Menção/demonstração da arquitetura de Memória Virtual.

---

## 1. Preparação Antes de Gravar (5 min)

### 1.1. Garantir que o Zanux roda na máquina

Se der erro do `rustup` no `make run`, rodar uma única vez:

```bash
rustup default stable
rustup target add x86_64-unknown-none
```

Depois subir o Zanux no QEMU:

```bash
make run
```

> **Dica:** feche notificações, aumente a janela do QEMU (ou capture só a janela do QEMU no OBS) em 1080p/720p para que o texto e as barras do Gantt fiquem bem legíveis.

### 1.2. Comandos prontos dentro do Shell do Zanux

No terminal do Zanux (`SHELL.BIN`), os casos já estão no FAT32 como `CASO1.JSN`, `CASO2.JSN`, `CASO3.JSN` (e qualquer novo `.json` em `casos/`):

```bash
simso --alg FCFS    --input CASO1.JSN
simso --alg RR      --input CASO1.JSN --delay 150
simso --alg CFS     --input CASO1.JSN
simso --alg FCFS    --input CASO2.JSN
simso --alg PRIO    --input CASO3.JSN
simso --alg EDF     --input CASO3.JSN
simso --alg AUTORAL --input CASO3.JSN
```

> **Alternativa no host (para mostrar logs/tabelas em alta definição lado a lado):**
> ```bash
> /tmp/simso_host --alg AUTORAL --input casos/caso3.json --delay 100
> ```

---

## 2. Roteiro Minuto a Minuto (Meta: ~5m30s)

### Bloco 1 — Abertura e Arquitetura (`0:00 – 0:45`)
- **Tela:** boot do Zanux no QEMU (ou foto/clipe rápido do pendrive USB real) chegando ao shell.
- **O que falar:**
  - Apresentar o grupo (Paulo, Dante, Petra, João Vitor) e o diferencial do projeto: em vez de um script isolado, o simulador roda **dentro de um kernel x86_64 real (Zanux)**, escalonando processos reais em Ring 3 com interface gráfica nativa em framebuffer.
  - Explicar que o mesmo núcleo (`sim_core.c`) e as 7 políticas (`FCFS`, `SJF`, `RR`, `PRIO`, `EDF`, `CFS-Sim`, `AUTORAL`) compartilham um único contrato (`sim.h`) sem FPU em Ring 0.

### Bloco 2 — Caso Base: Legenda, Sobrecargas e Deadlines (`0:45 – 2:00`)
- **Tela:** rodar `CASO1.JSN` (`quantum=2`, `sobrecarga=1`):
  1. `simso --alg FCFS --input CASO1.JSN`
  2. `simso --alg RR --input CASO1.JSN --delay 150` *(mostrando passo-a-passo)*
- **O que apontar na tela (obrigatório no enunciado):**
  - **Verde:** execução dentro do deadline.
  - **Vermelho:** sobrecarga de troca de contexto (`1 u.t.`).
  - **Linha vertical amarela:** deadline absoluto de cada processo.
  - **Cinza:** execução **após** estourar o deadline.
- **O que falar:**
  - No **FCFS**, há só 2 trocas de contexto e **3/3 deadlines cumpridos**.
  - No **Round-Robin** (passo-a-passo), mostrar as preempções a cada 2 ticks gerando blocos vermelhos de sobrecarga (`5` trocas, `31,2%` de overhead), o que empurra `P1` e `P2` para o **cinza** (estouro de deadline).

### Bloco 3 — CFS-Sim e Caso com Ociosidade (`2:00 – 3:15`)
- **Tela:**
  1. `simso --alg CFS --input CASO1.JSN`
  2. `simso --alg FCFS --input CASO2.JSN`
- **O que falar:**
  - No **CFS-Sim**, explicar que não há quantum fixo: o escalonador escolhe sempre o menor `vruntime` (em ponto fixo inteiro `CFS_SCALE = 1024`). Como há intercalação fina com `sobrecarga = 1`, o overhead sobe para `45%` (`9` trocas) — exatamente por isso o Linux real usa granularidade mínima.
  - No **Caso 2 (`CASO2.JSN`)**, mostrar rapidamente o trecho escuro de **CPU ociosa (`4` ticks)** entre o fim de `P1` (`t=3`) e a chegada de `P2` (`t=7`), validando o tratamento de `idle`.

### Bloco 4 — Caso de Estresse: PRIO vs. EDF vs. AUTORAL (`3:15 – 4:45`)
- **Tela:** rodar `CASO3.JSN` (`P1..P4` com deadlines apertados em `P2=6` e `P4=8`):
  1. `simso --alg PRIO --input CASO3.JSN`
  2. `simso --alg EDF --input CASO3.JSN`
  3. `simso --alg AUTORAL --input CASO3.JSN`
- **O que falar:**
  - **PRIO:** mostrar o efeito cascata de **dois blocos vermelhos consecutivos** (`P2` preempta `P1`, e `P3` chega no meio do overhead preemptando `P2`), fazendo `P2` estourar o deadline (`2/4` OK).
  - **EDF:** prioriza `P2` (deadline 6) e cumpre **3/4 deadlines** (o máximo teoricamente possível, já que `P2` e `P4` não cabem juntos).
  - **AUTORAL (score dinâmico `4·urgência + 3·prioridade + 1·idade + 32·permanência`):** também cumpre **3/4 deadlines**, mas com **menor espera média (7,00 vs. 7,25)** e **menor turnaround (10,75 vs. 11,00)** porque percebe que o deadline de `P4` já está perdido (folga negativa), zera sua urgência e termina `P1` e `P3` antes, trazendo `P4` de volta no fim via *aging*.

### Bloco 5 — Memória Virtual (Bônus) e Encerramento (`4:45 – 5:40`)
- **Tela:** voltar ao shell ou mostrar a tabela comparativa do `docs/09_guia_relatorio.md`.
- **O que falar:**
  - **Memória Virtual:** explicar que o kernel Zanux já opera com paginação real `x86_64` de 4 níveis (`PML4`/`CR3` isolado por processo Ring 3, com *TLB flush* real a cada troca), e que o contrato `sim.h` + renderizador já suportam `num_pages`, `custo_disco` e `TICK_IO` (ciano) para simulação de *page faults*.
  - **Conclusão (20s):** resumir o trade-off central — não existe algoritmo universalmente ótimo: **SJF** minimiza espera média, **EDF/Autoral** maximizam cumprimento de deadlines, e políticas muito preemptivas (**RR/CFS**) sofrem quando a sobrecarga de contexto é alta. Encerrar agradecendo.

---

## 3. Checklist Rápido Antes de Entregar

- [ ] Duração total **estritamente ≤ 6:00** (ideal: 5:15–5:45).
- [ ] Áudio claro e sem ruído alto.
- [ ] Cores do Gantt visíveis na gravação: **verde** (execução), **vermelho** (sobrecarga), **cinza** (estouro) e **linha amarela** (deadline).
- [ ] Pelo menos 1 execução em **modo passo-a-passo** (`--delay`).
- [ ] Comparação clara entre os algoritmos (incluindo **CFS-Sim** e **Autoral**).
