# 01 — Mapa Completo das Syscalls do Zanux (`0..18`)

> **O que é seu vs. IA:** A entrada em assembly (`src/arch/sys/syscall.S`) e a configuração dos MSRs (`src/arch/sys/syscall.c`) são **suas**. A IA apenas adicionou os `push`/`pop` de registradores caller-saved + `mov %r10, %rcx` no `syscall.S` e implementou a tabela + handlers em `src/sys/{syscall,io,exec}.{h,c}`.

---

## 1. Convenção de Chamada (ABI x86_64)

Em Ring 3 (`user/lib/syscall.h`), toda syscall segue a ABI do Linux x86_64:
- **Número da syscall:** `%rax` (`0..18`)
- **Argumentos:** `%rdi`, `%rsi`, `%rdx`, `%r10`, `%r8`, `%r9`
- **Retorno:** `%rax` (`< 0` indica erro)
- **Por que `%r10` em vez de `%rcx`?** A instrução de hardware `syscall` sobrescreve `%rcx` com o `%rip` de retorno (e `%r11` com `RFLAGS`). Por isso o Ring 3 passa o 4º argumento em `%r10`, e o `syscall.S` faz `mov %r10, %rcx` antes de chamar a função C em Ring 0.
- **Troca de pilha:** Ao entrar em Ring 0, `syscall` **não** troca `%rsp` sozinha; o `syscall.S` salva o `%rsp` do usuário e carrega `tss.rsp0` (`tss+4`).

---

## 2. Tabela Completa das 19 Syscalls (`src/sys/syscall.c`)

### Grupo A — Processos, Memória e Execução
| Nº | Nome | Arquivo | O que faz | Quem chama |
| :--- | :--- | :--- | :--- | :--- |
| `0` | `SYS_EXIT` | `src/arch/sys/syscall.S` → `proc_exit` | Encerra o processo atual, chama `sim_engine_on_proc_exit()`, drena teclado (`kb_drain`), desbloqueia a shell (PID 0) e força escalonamento. | Todos os binários Ring 3 |
| `3` | `SYS_EXEC` | `src/sys/exec.c` | Recebe `"BIN.BIN [args...]"`, separa o nome do binário dos argumentos, guarda os args em `s_exec_args[256]`, lê o binário do FAT32, cria processo (`proc_create`) e coloca o chamador (shell) em `PROC_BLOCK` até o filho terminar. | `SHELL.BIN` |
| `4` | `SYS_ALLOC` | `src/sys/exec.c` | Chama `usr_kmalloc(size)` para alocar e mapear páginas no espaço virtual (`CR3`) do processo atual. | `SHELL.BIN`, `SIMSO.BIN`, `VIM.BIN`, `DOOM.BIN` |
| `15` | `SYS_GET_ARGS` | `src/sys/exec.c` | Copia `s_exec_args` (salvo pelo último `SYS_EXEC`) para o buffer do processo filho. É assim que `simso --alg CFS ...` e `vim CASO1.JSN` leem seus argumentos. | `SIMSO.BIN`, `VIM.BIN` |

### Grupo B — E/S de Console, Teclado e Tempo
| Nº | Nome | Arquivo | O que faz | Quem chama |
| :--- | :--- | :--- | :--- | :--- |
| `1` | `SYS_WRITE` | `src/sys/io.c` | Escreve bytes no console gráfico (`fd 1` = stdout branco; `fd 2` = stderr vermelho) e espelha na serial COM1. Trata `\x0C` (Ctrl+L) limpando a tela. | `SHELL.BIN`, `SIMSO.BIN`, `user/libc` |
| `2` | `SYS_READ` | `src/sys/io.c` | Leitura **não-bloqueante** de `fd 0` (teclado PS/2 com fallback para UART COM1). Retorna `0` imediatamente se não houver tecla. | `SHELL.BIN`, `VIM.BIN` |
| `7` | `SYS_POLL_SCANCODE` | `src/sys/exec.c` | Retorna o próximo scancode PS/2 bruto (make/break, sem tradução ASCII) ou `-1` se vazio. Necessário para detectar teclas soltas, setas, Esc, etc. | `SIMSO.BIN`, `VIM.BIN`, `DOOM.BIN` |
| `8` | `SYS_TICKS_MS` | `src/sys/exec.c` | Retorna `g_timer_ticks * 10` (como o PIT roda a 100 Hz, cada tick vale 10 ms). | `SIMSO.BIN`, `DOOM.BIN`, apps |

### Grupo C — Sistema de Arquivos (FAT32)
| Nº | Nome | Arquivo | O que faz | Quem chama |
| :--- | :--- | :--- | :--- | :--- |
| `5` | `SYS_READ_FILE` | `src/sys/exec.c` | Converte nome para formato 8.3 (`to_fat83`) e lê do diretório raiz FAT32. Se `dst == NULL` ou `max_len == 0`, retorna apenas o tamanho do arquivo (modo *size query*). | `SHELL.BIN`, `SIMSO.BIN`, `VIM.BIN`, `DOOM.BIN` |
| `11` | `SYS_READDIR` | `src/sys/exec.c` | Retorna o `index`-ésimo arquivo válido do diretório raiz FAT32 (pulando deletados `0xE5`, LFN `0x0F`, volume labels e `.`/`..`), com nome formatado `"NOME.EXT"` e tamanho. | `SHELL.BIN` (`ls`), `VIM.BIN` (sidebar) |
| `18` | `SYS_WRITE_FILE` | `src/sys/exec.c` | Cria ou sobrescreve um arquivo no diretório raiz FAT32 chamando `fat32_write_file()` (módulo isolado em `src/fs/fat32_write.c`). | `VIM.BIN` (`:w`), `SIMSO.BIN` (`--log`, `--gantt`) |

### Grupo D — Vídeo, Simulador (SIMSO) e Mini-Janelas Ao Vivo
| Nº | Nome | Arquivo | O que faz | Quem chama |
| :--- | :--- | :--- | :--- | :--- |
| `6` | `SYS_FB_BLIT` | `src/sys/exec.c` | Copia um framebuffer `0x00RRGGBB` de Ring 3 (ex.: 640×400 do SIMSO ou 320×200 do DOOM) para a tela real do Limine, fazendo escala nearest-neighbor usando um buffer de linha em RAM (evita leituras lentas de VRAM). | `SIMSO.BIN`, `VIM.BIN`, `DOOM.BIN` |
| `12` | `SYS_SIM_START` | `src/sys/exec.c` | Arma o motor do kernel (`sim_engine_start(cfg, current_proc, flags)`): prepara os workers Ring 3, zera `sim_core` e ativa `SIM_STATE_RUNNING`. **Não bloqueia!** | `SIMSO.BIN` |
| `13` | `SYS_SIM_POLL` | `src/sys/exec.c` | Copia o snapshot atual de `struct sim` para Ring 3. Retorna `0` se ainda está rodando (permite desenhar o Gantt ao vivo), `1` se terminou, `-1` se erro. | `SIMSO.BIN` |
| `16` | `SYS_WIN_BLIT` | `src/sys/exec.c` | Permite que um worker Ring 3 (`SORT.BIN`, `LIFE.BIN`, `PLASMA.BIN`) copie seu mini-canvas (`144x72`) para o slot correspondente no kernel (`s_win_fb[slot]`). | `SORT.BIN`, `LIFE.BIN`, `PLASMA.BIN` |
| `17` | `SYS_WIN_READ` | `src/sys/exec.c` | Permite que o `SIMSO.BIN` leia o buffer `s_win_fb[slot]` de cada worker para compor as mini-janelas ao vivo acima do gráfico de Gantt. | `SIMSO.BIN` |

### Grupo E — Áudio (apenas para o port do DOOM)
| Nº | Nome | Arquivo | O que faz | Quem chama |
| :--- | :--- | :--- | :--- | :--- |
| `9` | `SYS_PCSPK` | `src/sys/exec.c` | Controla o PC Speaker (PIT canal 2 + porta `0x61`). | `DOOM.BIN` |
| `10` | `SYS_OPL_IO` | `src/sys/exec.c` | Escreve registrador/valor nas portas AdLib/OPL2 (`0x388`/`0x389`) para música FM. | `DOOM.BIN` |
| `14` | `SYS_AUDIO_WRITE` | `src/sys/exec.c` | Envia amostras PCM 8-bit 11025 Hz para o ring buffer DMA da Sound Blaster 16 (`sb16.c`). | `DOOM.BIN` |

---

## 3. Pontos-Chave para a Arguição
- **Se perguntarem "por que 19 syscalls?":** Só `0..8`, `11..13`, `15..18` são do sistema + SIMSO/Vim. As 3 de áudio (`9`, `10`, `14`) existem apenas como extra para o port do DOOM.
- **Se perguntarem "como o `SIMSO.BIN` passa dados para o kernel?":** Passa um ponteiro para `struct sim` (definido em `src/sched/contract/sim.h`) em `SYS_SIM_START` / `SYS_SIM_POLL`. Como o kernel está mapeado na metade superior do `CR3` do próprio processo chamador, o kernel consegue ler/copiar o ponteiro diretamente enquanto está naquele `CR3`.
- **Se perguntarem "por que `SYS_SIM_START` não bloqueia até a simulação acabar?":** Explicado em detalhes em [`02_motor_simso_e_processos.md`](02_motor_simso_e_processos.md) — bloquear com `sti; hlt` dentro de uma syscall em Ring 0 corromperia o `int_frame` de Ring 3 quando a `IRQ0` chegasse.
