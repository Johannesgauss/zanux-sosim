# Parte 1 — O Kernel em Detalhes (Slides 1–11)

Este guia destrincha minuciosamente os **Slides 1 a 11** da apresentação (`Zanux + SIMSO`), unindo o conteúdo visual dos slides, as notas do apresentador e o comportamento exato do código em `src/`.

---

## Slides 1–2 — Visão Geral e Analogia Guia

O projeto **Zanux + SIMSO** é um kernel x86-64 próprio (escrito em C, Assembly e Rust, sem libc do Linux) que executa um simulador de escalonamento de processos (**SIMSO**) diretamente sobre **processos reais em Ring 3**.

- **Analogia guia:** o computador é uma cozinha com **um único cozinheiro** (1 núcleo de CPU). Os **processos** são os pedidos dos clientes. O **escalonador** é quem decide qual pedido o cozinheiro prepara agora.
- **As 4 grandes peças do sistema:**
  1. **Kernel (`src/`):** Ring 0/3, syscalls, PCB (`struct proc`), memória virtual (`CR3`), timer (`IRQ0`).
  2. **Escalonamento (teoria e métricas):** turnaround, espera, deadline, overhead, Gantt.
  3. **`src/sched/` (núcleo do simulador):** contrato `sim.h`, motor `sim_core.c`, 7 políticas em `policies/` e ponte `sim_engine.c`.
  4. **`SIMSO.BIN` (`user/simso/`):** interface em Ring 3, parser JSON, renderização 640×400, janelas ao vivo, atalhos de teclado e exportação (`.log` e `.ppm`).

---

## Slide 4 — O que é um Kernel?

O kernel fica exatamente entre os **programas de usuário** (`SHELL.BIN`, `SIMSO.BIN`, `DOOM.BIN`, `WORKER.BIN`, `SORT.BIN`, `LIFE.BIN`, `PLASMA.BIN`) e o **hardware** (CPU, RAM, disco, tela, teclado, timer).

- **Analogia:** o kernel é o **gerente do prédio**. Nenhum morador (programa) mexe direto no quadro de luz (hardware): se precisar de algo, pede ao gerente.
- **Os 3 trabalhos fundamentais do kernel:**
  1. **Repartir a CPU** entre os programas → isso é **escalonamento** (o foco do trabalho).
  2. **Repartir a memória** → dar a cada programa a ilusão de que a memória é exclusiva dele (isolamento via paginação).
  3. **Mediar o acesso ao hardware** → disco, framebuffer da tela, teclado e áudio sempre passam pelo kernel.

---

## Slide 5 — Ring 0 vs Ring 3 (Anéis de Privilégio)

A arquitetura x86-64 impõe níveis de privilégio em hardware:

| Característica | Ring 3 (Modo Usuário) | Ring 0 (Modo Kernel) |
|---|---|---|
| **O que roda** | `SHELL.BIN`, `SIMSO.BIN`, `WORKER.BIN`, `SORT/LIFE/PLASMA.BIN`, `DOOM.BIN` | Tudo em `src/` (incluindo `sim_core.c`, `sim_engine.c` e todas as 7 `policies/*.c`) |
| **Acesso ao hardware** | **Nenhum** acesso direto a portas de I/O ou memória de outros processos | Acesso total a CPU, RAM, registradores de controle (`CR3`) e portas de I/O |
| **Se der erro** | Apenas aquele processo morre (exceção/falha isolada) | **Kernel Panic** — a máquina inteira trava |
| **Recursos de C** | Pode usar FPU/SSE (`float`/`double`), `libzanuxc`, `zgfx` | **Sem FPU/SSE**, sem `malloc`/`printf` do Linux (ambiente freestanding) |

### Pergunta clássica de arguição (Slide 5 vs Slides 7 e 10)
> **"Ué, se não tem FPU em Ring 0, por que os Slides 7 e 10 dizem que o kernel salva/restaura o estado FPU na troca de contexto?"**
>
> **Resposta:** o **código do kernel** em Ring 0 é compilado sem usar FPU/SSE (`-mgeneral-regs-only` / sem float) para não sujar registradores nem pagar custo extra em cada interrupção. **Porém**, processos em **Ring 3** (como `SIMSO.BIN` calculando médias com `%.2f`, ou `DOOM.BIN`) **usam** FPU/SSE. Se o kernel não executasse `fxsave`/`fxrstor` por processo na troca de contexto, um processo em Ring 3 corromperia os registradores `XMM` do outro!

### Consequência direta nas políticas
Como `sim_core.c` e `policies/*.c` rodam em **Ring 0**, eles usam **apenas aritmética inteira**. Por isso o **CFS-Sim** usa ponto fixo escalado (`CFS_SCALE = 1024`) em vez de `double`.

---

## Slide 6 — Syscalls (Como Ring 3 Pede Algo ao Kernel)

- **Analogia:** o **garçom**. O cliente (Ring 3) não entra na cozinha (Ring 0); faz o pedido pelo número da syscall e recebe o resultado de volta.
- **Mecanismo em x86-64 (`user/lib/syscall.h` → `src/arch/sys/syscall.S`):**
  1. O programa em Ring 3 coloca o número da syscall em `%rax` e os argumentos em `%rdi, %rsi, %rdx, %r10, %r8, %r9`, e executa a instrução `syscall`.
  2. Em `syscall.S`, o kernel troca para a pilha de kernel (`tss.rsp0`), salva os registradores e executa **`mov %r10, %rcx`** (obrigatório porque a instrução `syscall` da CPU sobrescreve `%rcx` com o `%rip` de retorno, mas a ABI C espera o 4º argumento em `%rcx`).
  3. Despacha para `syscall_table[%rax]`.
  4. Ao terminar, restaura os registradores e volta a Ring 3 com `sysretq`.

### Tabela completa das syscalls usadas pelo `SIMSO.BIN` (`user/lib/syscall.h`)

| Syscall | Nº | O que faz na prática |
|---|---:|---|
| `SYS_READ_FILE` | 5 | Lê arquivos do sistema de arquivos FAT32 (ex.: `CASO1.JSN`, `CASO2.JSN`). |
| `SYS_FB_BLIT` | 6 | Copia o framebuffer de 640×400 de Ring 3 para o framebuffer real da tela (escalando 2× para 1280×800). |
| `SYS_POLL_SCANCODE` | 7 | Lê o teclado sem bloquear (permite responder a `1`–`7`, `Space`, `Enter`, `ESC` durante a animação). |
| `SYS_TICKS_MS` | 8 | Devolve o relógio em milissegundos (usado para cadenciar ~25 FPS e `--delay`). |
| `SYS_SIM_START` | 12 | Envia `struct sim` + flags (`SIM_START_LIVE` ou `0`); prepara workers, chama `sim_init()`, liga `SIM_STATE_RUNNING` e **retorna imediatamente sem bloquear**. |
| `SYS_SIM_POLL` | 13 | Copia o snapshot atual de `struct sim` para o `SIMSO.BIN`. Retorna `0` enquanto roda; retorna `1` ao terminar (e volta o motor para `IDLE`). |
| `SYS_GET_ARGS` | 15 | Recupera os argumentos digitados no shell (ex.: `--alg RR --input CASO1.JSN`). |
| `SYS_WIN_BLIT` | 16 | Chamada pelos **workers** (`SORT`, `LIFE`, `PLASMA`): envia sua miniatura 144×72 para o slot no kernel. |
| `SYS_WIN_READ` | 17 | Chamada pelo **`SIMSO.BIN`**: lê o último frame 144×72 de um worker no kernel para compor os cartões ao vivo. |
| `SYS_WRITE_FILE` | 18 | Grava arquivos no FAT32 (usado por `--log` e `--gantt OUT.PPM`). |

---

## Slide 7 — Processo e PCB (`struct proc` em `src/sched/proc.h`)

- **Analogia:** o PCB (*Process Control Block*) é a **ficha do paciente** no hospital — contém tudo o que o kernel precisa para pausar um processo e retomá-lo exatamente de onde parou.
- **Campos principais de `struct proc`:**
  - `id`: PID numérico do processo (`SHELL.BIN` = 0).
  - `state`: estado real do processo no kernel (`PROC_DEAD`, `PROC_EXEC`, `PROC_BLOCK`, `PROC_READY`).
  - `ctx`: registradores salvos + **`CR3`** (espaço de endereçamento) + buffer de estado **FPU/SSE**.
  - `sched`: uma `struct task` embutida onde o simulador sincroniza os dados da tarefa.
  - `stack_base`: endereço base da pilha do processo.
  - `next` / `prev`: ponteiros para encadeamento na tabela hash de PIDs.

### Atenção: Por que os workers ficam em `PROC_BLOCK`?
Em `sim_engine.c` (`ensure_workers()`), `proc_create_sized()` cria o worker como `PROC_READY`, mas logo em seguida `ensure_workers()` muda `w->state = PROC_BLOCK`.
- **Motivo:** se ficassem `PROC_READY`, o escalonador normal do kernel (`sched.c`) ficaria executando os workers em segundo plano junto com o shell e o `SIMSO.BIN`!
- Mantendo-os em `PROC_BLOCK`, eles ficam "estacionados" no pool. Durante a simulação, `sim_engine_tick()` devolve explicitamente `s_worker_pool[s_active_slot]` e `proc_int()` marca `PROC_EXEC`. Ao fim da simulação, todos voltam para `PROC_BLOCK`.

> **Não confunda na arguição:** `struct proc` tem os estados do **kernel real** (`PROC_DEAD/EXEC/BLOCK/READY`). Já `struct task` (Parte 3) tem os estados do **simulador discreto** (`TASK_PENDING/READY/RUNNING/BLOCKED/DONE`). São duas máquinas de estados independentes.

---

## Slide 8 — Memória Virtual e `CR3`

- **Analogia:** mesmo número de apartamento (`0x400000`) em prédios diferentes (quadros físicos distintos na RAM).
- Cada processo enxerga seu próprio código mapeado no endereço virtual **`0x400000`**, mas sua tabela de páginas (**PML4**, apontada pelo registrador **`CR3`**) traduz `0x400000` para endereços físicos diferentes na RAM.
- A metade superior da PML4 (espaço do kernel) é compartilhada entre todos os processos para que syscalls e interrupções funcionem sem trocar o mapa do kernel.
- **Como `proc_create_sized()` (`src/sched/proc.c`) cria um processo sem corromper o pai (3 passos):**
  1. Salva o `CR3` atual (`arch_addr_space_save`) e cria uma nova PML4 vazia para o filho (`arch_proc_init` já carrega o `CR3` do filho).
  2. Aloca a pilha de usuário (`usr_kmalloc`), mapeia `code_size + bss_size` páginas em `0x400000` com bit de usuário (`SET_US`), copia o binário para `0x400000` e configura `RIP = 0x400000` e `RSP = topo da pilha`.
  3. Restaura o `CR3` do chamador (`arch_addr_space_restore`) e insere o novo processo na tabela hash de PIDs.

---

## Slide 9 — O Timer (`PIT` / `IRQ0` a 100 Hz)

- O **PIT** (*Programmable Interval Timer*) dispara a interrupção de hardware **`IRQ0`** a cada **10 ms** (100 vezes por segundo).
- **Por que ele é vital:** sem o timer, um processo que executasse um loop infinito (`jmp .`) monopolizaria a CPU para sempre. O timer força a CPU a pausar o processo de usuário e devolver o controle ao kernel — isso é o que torna a **preempção** possível.
- **Tipos de workers no Zanux (para não confundir):**
  - **`WORKER.BIN` (10 bytes):** worker padrão/dummy (`inc; pause; jmp` em loop infinito), usado quando o JSON não define `bin_name`. Ele nunca termina sozinho — só o timer devolve a CPU ao kernel.
  - **`jmp .` (2 bytes):** fallback de emergência embutido direto no kernel caso `WORKER.BIN` não exista no disco.
  - **`SORT.BIN`, `LIFE.BIN`, `PLASMA.BIN`:** workers gráficos reais em Ring 3, carregados quando o JSON especifica `bin_name` (como no `caso1` e `caso4`).

---

## Slide 10 — O que Acontece a Cada `IRQ0` (`proc_int` + `proc_sched`)

A cada 10 ms, a sequência exata é:
1. **`IRQ0`** interrompe o processo atual em Ring 3.
2. **`proc_int()` (`src/sched/proc.c`):** salva o contexto completo do processo interrompido (registradores na pilha / `struct proc`).
3. **`proc_sched()` (`src/sched/sched.c`):** decide **quem roda agora**:
   - **Se `sim_engine_is_active()` for `true`:** delega para **`sim_engine_tick()`** (o simulador assume o comando do escalonamento!).
   - **Se for `false`:** executa o **Round-Robin padrão do kernel** — percorre circularmente os PIDs `0..63` (`(current_proc->id + step) % SCHED_MAX_PROCS`), pulando `PROC_DEAD` e `PROC_BLOCK` (quantum de 1 tick do PIT = 10 ms).
4. **Troca de contexto real:** se mudou de processo, troca `CR3` e restaura o estado FPU (`fxrstor`).
5. **`iretq`:** devolve a CPU ao processo escolhido em Ring 3.

> **Frase-chave:** o simulador **não** é um programa isolado fingindo escalonar — ele é um **desvio direto dentro do escalonador real do kernel (`proc_sched`)**.

---

## Slide 11 — Da Tecla ao Gantt (Caminho Completo do Boot)

1. **Sequência de boot:**
   - **Limine:** bootloader moderno (ISO híbrida BIOS/UEFI) que carrega o kernel em modo 64 bits.
   - **`kmain()` (`src/main.c`):** inicializa todo o sistema.
   - **GDT / IDT / PIT:** tabelas de segmentos de privilégio (Ring 0/3), tabela de interrupções/exceções e timer 100 Hz.
   - **PMM / VMM / `kmalloc`:** gerenciador de memória física (frames de 4 KB), virtual (PML4/`CR3`) e alocador de heap do kernel.
   - **`blk` + FAT32:** camada de bloco (no pendrive USB real, o Limine carrega `boot/disk.img` de 32 MB como RAM-disk na memória — estilo `initramfs` — sem precisar de driver USB; no QEMU sem RAM-disk, usa fallback ATA PIO em `ata.rs`) + leitor/escritor FAT32.
   - **`SHELL.BIN`:** primeiro processo em Ring 3 (PID 0).
2. **Você digita `simso --alg RR --input CASO1.JSN` no shell:**
   - `SHELL.BIN` → `sys_exec` → carrega **`SIMSO.BIN`** (Ring 3).
   - `SIMSO.BIN` → `sys_sim_start` → ativa **`sim_engine`** (Ring 0) → chama **`sim_core` + políticas** (`sim_step`).
   - **Volta:** `SIMSO.BIN` chama `sys_sim_poll()` em loop, desenha o Gantt + mini-janelas no buffer local e joga na tela com `sys_fb_blit()`. Enquanto isso, a cada `IRQ0`, o `sim_engine` coloca de verdade os workers Ring 3 na CPU.
