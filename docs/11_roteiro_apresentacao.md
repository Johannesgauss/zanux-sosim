# 11 — Roteiro e Falas da Apresentação ao Professor (`Zanux + SIMSO`)

Roteiro completo para a apresentação em equipe usando [`docs/slides/zanux_simso_apresentacao.pptx`](./slides/zanux_simso_apresentacao.pptx) (**53 slides**, adaptado diretamente de `Zanux-simso.pptx`), estruturado conforme a divisão de responsabilidades em [`docs/08_divisao_do_grupo.md`](./08_divisao_do_grupo.md).

> **Dica de tempo:** os slides **4 a 11** (fundamentos do kernel Zanux) estão marcados como **`[Opcional / Pode pular se o tempo apertar]`** — mesmo que você passe rápido ou pule alguns deles, eles ficam disponíveis para consulta caso o professor pergunte sobre Ring 0/3, as 19 syscalls, `CR3` ou `IRQ0`.

---

## Quadro-Resumo da Divisão

| Parte / Slides | Responsável | Foco Técnico |
| :--- | :--- | :--- |
| **Abertura (1 – 2)** | **Paulo** | Capa, visão geral e divisão do grupo |
| **Parte 1 · Kernel Zanux (3 – 11)** | **Paulo** | Ring 0/3, 19 syscalls, PCB, memória virtual, PIT (`IRQ0`), `proc_sched` e boot *(4–11 opcionais)* |
| **Parte 2 · Escalonamento (12 – 16)** | **João Vitor** | 1 CPU / N processos, métricas, custo de overhead e leitura do Gantt |
| **Parte 3 · `src/sched/` (17 – 26)** | **Paulo** | 4 camadas, contrato `sim.h`, `struct task`, `user_data`, `struct sim`, 2 arrays, `sim_step()`, trace PRIO (`caso1`) e ponteiros |
| **Parte 3 · Políticas Clássicas (27 – 31)** | **Petra** | Contrato `pick_*()`, `FCFS`, `SJF`, `RR`, `PRIO`, `EDF` e `CFS-Sim` (`CFS_SCALE = 1024`) |
| **Parte 3 · Autoral (32 – 33)** | **Dante** | Score dinâmico (`autoral.c`) e conta à mão no `caso3` (`tick 1`) |
| **Parte 3 · Comparativo (34)** | **João Vitor** | Gráfico e tabela comparativa das 7 políticas no `caso3` |
| **Parte 4 · `sim_engine` (35 – 43)** | **Paulo** | Mapa ponta a ponta, ponte com o kernel, pool, 24 IRQs/tick, `sim_engine_tick()` (2 fases), `START`/`POLL` (`int_handler.S`), `burst == 0` e **resumo das funções** |
| **Parte 5 · `SIMSO.BIN` (44 – 49)** | **Dante** | `user/simso/`, `simso_main()`, mockup da tela `640×400`, janelinhas ao vivo (`SYS_WIN_BLIT`/`READ`), hotkeys e exportação PPM/log |
| **Parte 5 · Host CLI (50)** | **João Vitor** | `tools/simso_cli.c` e execução fora do Zanux |
| **Parte 6 · Fechamento (51 – 53)** | **João Vitor** | Bônus de Memória Virtual (status transparente), conclusão e Demonstração ao Vivo (`CASO4.JSN`) |

---

## Abertura — Paulo (Slides 1 – 2)

### Slide 1 — Capa (`Zanux + SIMSO`)
- **Fala:**
  > "Bom dia, professor. Nós somos Paulo, Petra, Dante e João Vitor, e vamos apresentar o **Zanux + SIMSO**: um simulador de escalonamento de processos integrado diretamente a um kernel x86_64 real, capaz de rodar tanto no QEMU quanto em boot direto por pendrive USB."

### Slide 2 — Roteiro e Divisão da Apresentação
- **Fala:**
  > "Dividimos a apresentação exatamente conforme a divisão do grupo: eu apresento a base do kernel Zanux, o motor `sim_core` e a ponte `sim_engine`; o João Vitor cobre os fundamentos de escalonamento, comparativo quantitativo, ferramentas de host e memória virtual; a Petra apresenta as 6 políticas clássicas em C inteiro; e o Dante detalha a política `AUTORAL` e a interface gráfica nativa do `SIMSO.BIN`."

---

## Parte 1 · O Kernel Zanux — Paulo (Slides 3 – 11)

> **Se o tempo estiver curto:** após o Slide 3, use a frase-ponte: *"Vou passar rapidamente pelos mecanismos do Zanux que sustentam o simulador — se quiser aprofundar algum ponto de Ring 0/3, syscalls, paginação ou IRQ0, podemos voltar na arguição."*

### Slide 3 — Divisor: `1 · O kernel Zanux`
- **Fala:**
  > "Para contextualizar onde o simulador executa, vamos resumir os mecanismos do kernel Zanux."

### Slide 4 — O que é um kernel? `[Opcional / Pode pular se o tempo apertar]`
- **Fala:**
  > "O Zanux é um kernel *freestanding* em C, Assembly e Rust, sem libc do Linux. Ele intermedia todo acesso a CPU, memória e hardware para programas em espaço de usuário como `SHELL.BIN` e `SIMSO.BIN`."

### Slide 5 — Ring 0 vs Ring 3: quem pode o quê `[Opcional / Pode pular se o tempo apertar]`
- **Fala:**
  > "Em Ring 0 roda tudo em `src/`, incluindo `sim_core.c` e as políticas, compilado sem FPU/SSE e sem `malloc` padrão — por isso todas as políticas usam apenas aritmética inteira. Já processos Ring 3 podem usar FPU, com estado salvo via `fxsave`/`fxrstor`."

### Slide 6 — Syscall: como um programa pede algo ao kernel `[Opcional / Pode pular se o tempo apertar]`
- **Fala:**
  > "A `syscall_table[0..18]` do Zanux reúne as 19 syscalls do sistema: console e arquivos FAT32 (`SYS_READ_FILE`, `SYS_WRITE_FILE`), processos/memória (`SYS_EXEC`, `SYS_ALLOC`, `SYS_EXIT`), áudio/relógio/teclado (`SYS_POLL_SCANCODE`, `SYS_TICKS_MS`, `SYS_AUDIO_WRITE`) e as dedicadas ao simulador (`SYS_SIM_START`, `SYS_SIM_POLL`, `SYS_FB_BLIT`, `SYS_WIN_BLIT`, `SYS_WIN_READ`)."

### Slide 7 — Processo e PCB: a "ficha" de cada programa `[Opcional / Pode pular se o tempo apertar]`
- **Fala:**
  > "Cada processo real no kernel é representado por `struct proc`, com PID, estado (`READY`, `EXEC`, `BLOCK`, `DEAD`), contexto com `CR3` e FPU, e o campo `sched`. No simulador, os workers ficam estacionados em `BLOCK` para não concorrer com o Round-Robin padrão."

### Slide 8 — Memória virtual: cada processo tem seu "mapa" `[Opcional / Pode pular se o tempo apertar]`
- **Fala:**
  > "O Zanux implementa paginação real de 4 níveis (PML4/`CR3`) em x86_64. Cada binário Ring 3 é mapeado em `0x400000` em seu próprio espaço de endereçamento, garantindo isolamento real entre o `SIMSO.BIN` e os workers."

### Slide 9 — O timer: o despertador que dá poder ao kernel `[Opcional / Pode pular se o tempo apertar]`
- **Fala:**
  > "O PIT dispara `IRQ0` a 100 Hz (a cada 10 ms). Sem esse timer, um processo em loop infinito como o `WORKER.BIN` travaria a CPU para sempre; é o `IRQ0` que devolve o controle ao kernel e permite a preempção."

### Slide 10 — O que acontece a cada IRQ0 `[Opcional / Pode pular se o tempo apertar]`
- **Fala:**
  > "A cada `IRQ0`, `proc_int()` salva o contexto e chama `proc_sched()`. Se `sim_engine_is_active()` for verdadeiro, ele delega para `sim_engine_tick()`; caso contrário, segue o Round-Robin normal do kernel (PIDs `0..63`)."

### Slide 11 — Da tecla ao Gantt: o caminho completo `[Opcional / Pode pular se o tempo apertar]`
- **Fala:**
  > "De ponta a ponta: o Limine carrega o kernel (QEMU ou pendrive USB), `kmain()` inicializa GDT/IDT/PIT, paginação e FAT32, e sobe o `SHELL.BIN`. Ao executar `simso`, o `SIMSO.BIN` inicia o motor via `sys_sim_start` e redesenha a tela a cada `sys_sim_poll`."
- **Transição para João Vitor:**
  > "Com a base do kernel apresentada, passo para o João Vitor contextualizar o problema de escalonamento e as métricas."

---

## Parte 2 · O Problema do Escalonamento — João Vitor (Slides 12 – 16)

### Slide 12 — Divisor: `2 · O problema do escalonamento`
- **Fala:**
  > "Obrigado, Paulo. Vamos revisar o modelo single-core e as métricas que o simulador calcula."

### Slide 13 — O problema: 1 CPU, N processos
- **Fala:**
  > "Temos uma única CPU e uma fila de processos prontos (`READY`). Dividimos os 7 algoritmos entre não preemptivos (`FCFS`, `SJF`) e preemptivos (`RR`, `PRIO`, `EDF`, `CFS`, `AUTORAL`)."

### Slide 14 — Os números de cada processo
- **Fala:**
  > "Para cada processo calculamos `turnaround = término − chegada`, `espera = turnaround − execução` e `deadline_ok?`. Globalmente, medimos médias de espera e turnaround, throughput, % de CPU ociosa (+overhead), trocas de contexto e preempções."

### Slide 15 — Troca de contexto: o custo de mudar de ideia
- **Fala:**
  > "Cada bloco vermelho representa `sobrecarga_contexto` ticks de CPU sem trabalho útil, modelando o custo real de salvar registradores, trocar `CR3`, esvaziar TLB e esfriar caches. Preemptar com alta frequência melhora justiça, mas reduz o throughput."

### Slide 16 — Como ler o Gantt do SIMSO
- **Fala:**
  > "No Gantt do SIMSO, verde indica execução dentro do deadline, vermelho indica overhead de troca na linha do processo anterior, a linha vertical amarela marca o deadline absoluto e cinza indica execução após estourar o prazo."
- **Transição para Paulo:**
  > "Passo de volta para o Paulo mostrar como o motor em `src/sched/` funciona por dentro."

---

## Parte 3 · `src/sched/` por dentro — Paulo (Slides 17 – 26)

### Slide 17 — Divisor: `3 · src/sched/ por dentro`
- **Fala:**
  > "Vamos detalhar o contrato, as estruturas e o ciclo tick a tick dentro de `src/sched/`."

### Slide 18 — As 4 camadas do simulador
- **Fala:**
  > "São quatro camadas desacopladas sobre `sim.h`: `SIMSO.BIN` (Ring 3), `sim_engine.c` (ponte Ring 0), `sim_core.c` (motor discreto puro) e `policies/*.c` (as 7 funções de decisão)."

### Slide 19 — Um código, vários lugares (o contrato)
- **Fala:**
  > "Como `sim_core.c`, `policies/*.c`, `simso_render.c` e `simso_json.c` dependem apenas de `sim.h` e não acessam hardware, exatamente o mesmo código C compila no kernel Zanux e no host Linux (`tools/`)."

### Slide 20 — `struct task`: a ficha do processo simulado
- **Fala:**
  > "A `struct task` separa os dados em entrada do JSON (`arrival`, `burst`, `priority`, `deadline`, `bin_name`), estado em runtime (`remaining`, `vruntime`, `slice_used`, `state`, `user_data`) e resultados finais (`start`, `finish`, `wait`, `turnaround`, `preemptions`, `ok`)."

### Slide 21 — `user_data`: rascunho privado das políticas
- **Fala:**
  > "O campo `uint32_t user_data` em `struct task` é zerado em `sim_init()` e serve como rascunho privado para qualquer política guardar estado sem `malloc` nem variável global. No projeto, o `pick_rr()` o usa como senha sequencial para implementar uma fila FIFO completa."

### Slide 22 — `struct sim`: o estado do mundo inteiro
- **Fala:**
  > "Uma única `struct sim` guarda configuração, cursores internos do motor (`now`, `cur`, `last`, `pending_next`, `overhead_left`), os dois arrays da linha do tempo (`tl_kind[512]`, `tl_task[512]`) e os contadores globais — sendo copiada para Ring 3 via `SYS_SIM_POLL`."

### Slide 23 — O Gantt é só dois arrays
- **Fala:**
  > "A função `record_tick()` grava `tl_kind[now]` e `tl_task[now]` a cada tick (até `512` ticks). Quando `tl_task == -1` no overhead, o renderizador usa `prev_task()` para pintar o bloco vermelho na linha do processo anterior."

### Slide 24 — `sim_step()`: o motor avança 1 tick
- **Fala:**
  > "Cada chamada a `sim_step()` executa os passos em ordem: verifica término, admite chegadas (`PENDING → READY` com `vruntime = now * 1024`), consome overhead pendente, consulta `pick_*()`, detecta troca/preempção e executa 1 tick atualizando métricas quando `remaining` zera."

### Slide 25 — Rodando o motor à mão: `PRIO` no `caso1`
- **Fala:**
  > "Este slide ilustra o rastreamento tick a tick do motor: quando `P2` chega com prioridade maior, ocorre preempção com cobrança de overhead; quando `P1` ultrapassa o deadline `8`, os ticks passam a ser gravados como `TICK_MISS` (cinza)."

### Slide 26 — `cur`, `last` e `pending_next`: os 3 ponteiros
- **Fala:**
  > "Para suportar qualquer valor de `sobrecarga_contexto`, usamos `cur` (quem está na CPU agora), `last` (último selecionado) e `pending_next` (quem aguarda o término dos ticks de overhead para ser promovido a `cur`)."
- **Transição para Petra:**
  > "Agora a Petra apresenta como as seis políticas clássicas foram implementadas sobre esse contrato."

---

## Parte 3 · Políticas Clássicas — Petra (Slides 27 – 31)

### Slide 27 — Uma política é só uma função
- **Fala:**
  > "Obrigada, Paulo. Cada política é apenas uma função `pick_*()` em C inteiro no Ring 0 que lê a tabela de tarefas e devolve o índice escolhido ou `-1` se a CPU ficar ociosa."

### Slide 28 — `FCFS` e `SJF`: as não preemptivas
- **Fala:**
  > "Em `fcfs.c` e `sjf.c`, se `cur` está `TASK_RUNNING`, ele permanece na CPU. Quando livre, `FCFS` escolhe o menor `arrival` (sujeito ao efeito comboio) e `SJF` escolhe o menor `burst` com desempate por `arrival` (menor espera média)."

### Slide 29 — Round-Robin: cada um tem sua fatia
- **Fala:**
  > "No `rr.c`, `user_data` funciona como número de senha FIFO: enquanto `slice_used < q`, a tarefa continua; ao estourar o quantum, recebe `++max_seq` e vai para o fim da fila."

### Slide 30 — `PRIO`, `EDF` e `CFS`: mesmo esqueleto, critério diferente
- **Fala:**
  > "`PRIO`, `EDF` e `CFS` compartilham o mesmo laço preemptivo com comparação estrita `<`, fazendo com que empates mantenham quem já está rodando e evitem trocas à toa. Apenas `priority`, `deadline` ou `vruntime` muda na comparação."

### Slide 31 — `CFS`: tempo virtual, passo a passo
- **Fala:**
  > "No `CFS-Sim`, `vruntime` usa ponto fixo inteiro (`CFS_SCALE = 1024`), somando `prio × 1024` por tick executado. Prioridades melhores envelhecem mais devagar, e o escalonador escolhe sempre o menor `vruntime` — gerando alta alternância e overhead elevado quando `sobrecarga = 1` sem granularidade mínima."
- **Transição para Dante:**
  > "Passo para o Dante apresentar a nossa política `AUTORAL`."

---

## Parte 3 · Política Autoral & Comparativo — Dante (Slides 32 – 33) e João Vitor (Slide 34)

### Slide 32 — `Autoral`: score dinâmico (nossa política) *(Dante)*
- **Fala:**
  > "Obrigada, Petra. Nossa política `autoral.c` calcula um score inteiro combinando quatro fatores: `4 × urgência + 3 × prioridade + 1 × idade`, mais `+32` de bônus de permanência para quem já está na CPU. Quando `folga < 0`, a urgência zera para não desperdiçar CPU em deadlines já perdidos, e a idade (*aging*) evita starvation."

### Slide 33 — `Autoral`: conta feita à mão (`caso3`, tick 1) *(Dante)*
- **Fala:**
  > "No tick 1 do `caso3`, quando `P2` (deadline 6) chega, mesmo com o `+32` de histerese favorecendo `P1` (`119`), a folga apertada eleva o score de `P2` para `138`, justificando a preempção."

### Slide 34 — Comparando as 7 políticas (`caso3`) *(João Vitor)*
- **Fala:**
  > "Aqui vemos o comparativo das 7 políticas no `caso3`: o `SJF` obtém a menor espera média, `CFS` e `RR` são penalizados pelo excesso de trocas com overhead, e o `AUTORAL` empata ou supera o `EDF` em cumprimento de deadlines (`3/4`) com menor espera e turnaround. *(Na demonstração ao vivo veremos inclusive o resultado atualizado com overhead cobrado apenas em preempção, onde o `AUTORAL` cai para apenas 1 troca e `6,2%` de overhead!)*"
- **Transição para Paulo:**
  > "Agora o Paulo detalha a ponte `sim_engine.c` que leva essas decisões para processos reais."

---

## Parte 4 · `sim_engine`: a ponte com o kernel — Paulo (Slides 35 – 43)

### Slide 35 — Divisor: `4 · sim_engine: a ponte com o kernel`
- **Fala:**
  > "Vamos ver agora como `sim_engine.c` transforma as decisões do `sim_core` em processos Ring 3 reais ocupando a CPU."

### Slide 36 — Mapa ponta a ponta: do `SIMSO.BIN` até a política
- **Fala:**
  > "O fluxo ponta a ponta tem três etapas: 1) `SYS_SIM_START` cria os workers e inicializa `s_sim`; 2) a cada `IRQ0` (10 ms), `sim_engine_tick()` avança `sim_step()` no ritmo configurado e devolve `s_worker_pool[s_active_slot]` para `proc_sched()` trocar `CR3`; 3) o `SIMSO.BIN` lê `s_sim` via `SYS_SIM_POLL` e atualiza a tela."

### Slide 37 — Por que precisa de uma ponte?
- **Fala:**
  > "Sem `sim_engine`, o simulador seria só matemática. Com a ponte, cada tarefa do JSON vira um processo Ring 3 real (`WORKER.BIN`, `SORT.BIN`, `LIFE.BIN`, `PLASMA.BIN`) trocando de contexto de verdade."

### Slide 38 — O pool de workers
- **Fala:**
  > "`ensure_workers()` cria 1 slot por tarefa em `s_worker_pool[]` e reaproveita o processo se `s_worker_bin[]` não mudar. Todos ficam em `PROC_BLOCK`, e `s_owner` aponta para o `SIMSO.BIN`."

### Slide 39 — Ritmo ao vivo: 24 IRQs por tick
- **Fala:**
  > "No modo animado (`SIM_START_LIVE`), cada tick dura `24` interrupções `IRQ0` (240 ms): `18` vão para o worker escolhido e `6` (`(sub & 3) == 3`, a cada 40 ms) vão para o `SIMSO.BIN` atualizar a UI a ~25 FPS. No modo rápido, `s_irq_pace = 1`."

### Slide 40 — Um tick, por dentro do `sim_engine_tick()`
- **Fala:**
  > "`sim_engine_tick()` opera em duas fases: na Fase 1 (`s_irq_subtick == 0`), chama `sim_step()` e atualiza `s_active_slot` (ou encerra para `SIM_STATE_DONE`); na Fase 2, entrega a CPU para o worker ativo, para o `s_owner` na fatia da UI (~25 FPS) ou no fallback de idle/overhead."

### Slide 41 — Start e poll: nunca bloquear em Ring 0
- **Fala:**
  > "Como `int_handler.S` só salva `ctx.intf` ao interromper Ring 3, dormir com `sti; hlt` dentro da syscall corromperia o retorno ao `SIMSO.BIN`. Por isso `SYS_SIM_START` retorna imediatamente e `SYS_SIM_POLL` faz polling assíncrono."

### Slide 42 — Dois modos de tarefa: burst fixo ou até sair
- **Fala:**
  > "O engine aceita `burst > 0` (contagem regressiva determinística pelo JSON) e `burst == 0` (o binário Ring 3 executa até chamar `sys_exit()`, quando `sim_engine_on_proc_exit()` aciona `sim_notify_exit()` para fechar as métricas)."

### Slide 43 — Resumo das funções: `sim_core.c` e `sim_engine.c`
- **Fala:**
  > "Para fechar esta parte, este slide consolida todas as funções de `sim_core.c` (`sim_init`, `sim_step`, `sim_notify_exit`, `dispatch_policy`, `record_tick`, `policy_uses_deadline`) e de `sim_engine.c` (`sim_engine_start`, `poll`, `is_active`, `tick`, `on_proc_exit`, `win_blit`/`win_read`)."
- **Transição para Dante:**
  > "Passo agora para o Dante mostrar como o `SIMSO.BIN` em Ring 3 renderiza a interface."

---

## Parte 5 · `SIMSO.BIN`: o programa da tela — Dante (Slides 44 – 49) e João Vitor (Slide 50)

### Slide 44 — Divisor: `5 · SIMSO.BIN: o programa da tela`
- **Fala:**
  > "Obrigado, Paulo. Vamos ver a aplicação `SIMSO.BIN` em Ring 3 dentro de `user/simso/`."

### Slide 45 — O que tem dentro de `user/simso/`
- **Fala:**
  > "Temos `start.S` (alinhamento de pilha em 16 bytes pela ABI x86_64), `simso_json.c` (parser JSON feito à mão sem `malloc`), `simso_render.c` (sobre `zgfx.c`) e `simso.c` (CLI, loop de poll, janelas ao vivo e exportação)."

### Slide 46 — `simso_main()`: passo a passo
- **Fala:**
  > "`simso_main()` drena teclas residuais do shell, lê argumentos CLI, carrega o JSON, chama `sys_sim_start`, faz polling a cada 40 ms redesenhando ao vivo, exporta `--log`/`--gantt` se pedidos e entra no loop de teclado."

### Slide 47 — Como a tela de `640×400` é montada
- **Fala:**
  > "Como ilustrado no mockup à esquerda, `render_gantt()` monta tudo num buffer local `uint32_t fb[640×400]` em Ring 3: abas dos 7 algoritmos, mini-janelas ao vivo, Gantt (`tl_kind[]`/`tl_task[]`) com controle de ticks visíveis (`vis`), resumo + tabela de métricas e barra de atalhos — enviando o quadro completo via `SYS_FB_BLIT` (escala 2× para `1280×800`)."

### Slide 48 — As janelinhas ao vivo
- **Fala:**
  > "Cada worker (`SORT`, `LIFE`, `PLASMA`) pinta seu canvas `144×72` via `SYS_WIN_BLIT`, e o `SIMSO.BIN` lê os até 4 slots via `SYS_WIN_READ` para desenhar os cartões com badges (`RUN`, `MISS`, `OV`, `WAIT`, `PEND`, `OK`), provando que apenas o worker escalonado avança."

### Slide 49 — Teclas, linha de comando e exportação
- **Fala:**
  > "O usuário alterna algoritmos pelas teclas `1–7`, repete a animação com `A`, avança tick a tick com `ESPAÇO`, e pode exportar relatórios em texto (`--log`) e imagens **PPM P6** (`--gantt`) direto na FAT32."
- **Transição para João Vitor:**
  > "Passo para o João Vitor mostrar a CLI no host, o status de memória virtual e a demonstração ao vivo."

### Slide 50 — `tools/`: o simulador fora do Zanux *(João Vitor)*
- **Fala:**
  > "Na pasta `tools/`, o `simso_cli.c` compila exatamente o mesmo `sim_core`, as 7 políticas e o renderizador no Linux (`make -C tools test-sched` / `test-ui`), permitindo validar métricas e gerar imagens PPM em 1 segundo."

---

## Parte 6 · Fechamento — João Vitor (Slides 51 – 53)

### Slide 51 — Divisor: `6 · Fechamento`
- **Fala:**
  > "Para encerrar, vamos apresentar o status transparente do bônus de memória virtual, a conclusão e a demonstração ao vivo."

### Slide 52 — Bônus de memória virtual: status transparente
- **Fala:**
  > "Sobre o bônus de VM: a paginação real x86_64 (`PML4`/`CR3` por processo) já funciona no kernel, e o contrato `sim.h`, o parser JSON (`custo_disco`, `num_paginas`) e o renderizador (`TICK_IO` em ciano) já estão prontos. A lógica de sorteio de *page faults* e bloqueio em `TASK_BLOCKED` no `sim_core.c` ficou como trabalho futuro (`page_faults = 0`)."

### Slide 53 — Conclusão e Demonstração ao Vivo
- **Fala:**
  > "Concluindo: não há algoritmo universalmente ótimo; o custo de preempção pesa diretamente no throughput; e a heurística `AUTORAL` equilibra prazos e sobrecarga melhor do que critérios isolados. Vamos agora rodar o `CASO4.JSN` ao vivo no Zanux. Muito obrigado!"

---

## Roteiro Rápido da Demonstração ao Vivo (~2–3 min)

1. No shell do Zanux, executar:
   ```bash
   simso --alg AUTORAL --input CASO4.JSN
   ```
   - Apontar as **4 janelinhas ao vivo** (`SORT.BIN`, `LIFE.BIN`, `PLASMA.BIN`, `SORT.BIN`) avançando somente quando cada processo recebe a CPU.
   - Apontar os **3/4 deadlines cumpridos** e **1 preempção (`6,2%` overhead)**.
2. Usar as teclas **`5` (EDF)**, **`6` (CFS)** e **`2` (SJF)** para comparar instantaneamente.
3. Pressionar **`A`** ou **`ESPAÇO`** para demonstrar o modo passo-a-passo.
