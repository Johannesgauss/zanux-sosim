# 03 — Drivers de IA, RAM-Disk, FAT32 Write e Ecossistema Ring 3

Resumo direto do que a IA criou fora do núcleo do escalonador — só o que você precisa entender conceitualmente caso alguém pergunte na arguição.

---

## 1. Camada de Bloco e Pendrive USB (`src/drivers/disk/blk.c`)

- **Problema:** Quando o PC boota de um pendrive USB real, a BIOS/UEFI lê o disco durante o boot, mas **desliga seus drivers** assim que o Limine entrega o controle ao kernel 64-bit. Ler diretamente do pendrive exigiria um driver completo **PCIe → xHCI → USB Mass Storage → SCSI**.
- **Solução (`blk.c`):**
  - No boot (`src/main.c`), o kernel procura o módulo Limine `boot/disk.img` (32 MB) já carregado em RAM pelo bootloader e chama `blk_init_ramdisk(base, size)`.
  - `blk_read_sectors()` e `blk_write_sectors()` simplesmente fazem `memcpy` (com checagem de limites contra overflow) nesse buffer em RAM.
  - Se não houver RAM-disk (ex.: rodando disco ATA no QEMU), faz fallback automático para `ata_read_sectors()` / `ata_write_sectors()` (`src/drivers/disk/ata.rs`, ATA PIO 28-bit LBA com `rep insw`/`outsw`).
- **Consequência prática:** No pendrive real, edições no `vim` e saídas `--log`/`--gantt` funcionam durante toda a sessão (em RAM), mas ao reiniciar o pendrive volta ao `disk.img` original gravado na ISO.

---

## 2. Escrita FAT32 Isolada (`src/fs/fat32_write.c` + `fat32_internal.h`)

Seu leitor FAT32 (`src/fs/fat32.c`) e parser GPT (`src/fs/gpt.c`) ficaram intactos. Para permitir salvar JSONs pelo `vim` e logs/PPMs pelo `simso`, a escrita foi isolada em `fat32_write.c`:
1. **`fat32_set_fat_entry(cluster, val)`:** lê o setor da FAT, preserva os 4 bits mais altos (reservados na spec FAT32), grava os 28 bits novos em **todas as cópias da FAT** (`num_fats`) e invalida o cache de 1 setor do `fat32.c`.
2. **`fat32_alloc_cluster()` / `fat32_free_chain()`:** varre a FAT procurando entradas livres (`0`), marca `EOC` (`0x0FFFFFFF`) ou libera a cadeia antiga ao sobrescrever um arquivo.
3. **`fat32_write_file(name83, data, len)`:** procura o arquivo no diretório raiz; se já existe, libera a cadeia antiga e reaproveita a entrada de diretório; se não existe, usa um slot livre (`0x00` ou `0xE5`), aloca os clusters necessários, grava os dados e atualiza `first_cluster_hi/lo` e `size`.

---

## 3. Outros Drivers de IA (`src/drivers/`)

| Arquivo | O que faz (resumo de 1 linha) |
| :--- | :--- |
| `src/drivers/disk/ata.rs` | Driver ATA PIO primário (`0x1F0..0x1F7`), 28-bit LBA, polling `BSY`/`DRQ`, leitura/escrita por `rep insw`/`outsw` e `CACHE FLUSH`. |
| `src/drivers/serial/uart.rs` | Saída serial COM1 (`0x3F8`) para debug no terminal do QEMU (`-serial stdio`). |
| `src/drivers/gfx/console.rs` | Console de texto em cima do framebuffer Limine (scroll, cores, fonte 8×8). |
| `src/drivers/kb/kb.rs` *(AI-assisted)* | Base sua; IA adicionou rastreamento de `CTRL` (`0x1D`/`0x9D`), `Ctrl+L` (`0x0C`), `kb_drain()` (limpa FIFO 8042 no boot/exit) e ring buffer de scancodes brutos. |
| `src/drivers/audio/sb16.c` | Sound Blaster 16 (PCM 8-bit 11025 Hz via ISA DMA canal 1, IRQ 5) — apenas para efeitos sonoros do DOOM. |

---

## 4. Ecossistema Ring 3 (`user/` e `tools/`)

Você **não** precisa decorar nada daqui — basta saber o papel de cada pasta:
- **`user/lib/syscall.h`:** Wrappers inline em assembly (`syscall`) que os programas Ring 3 usam para chamar as syscalls `0..18`.
- **`user/libc/` (`libzanuxc.a` + `zgfx.h`):** Mini-libc freestanding (`string`, `stdlib`, `stdio` com `snprintf` + `%.2f`) e biblioteca gráfica 2D `zgfx` (janelas, barras, texto 8×8).
- **`user/shell/` (`SHELL.BIN`):** Mini-shell interativa (PID 0): `help`, `ls`, `cat`, `clear`, `simso [args]`, `vim [file]`, `doom`, `run`.
- **`user/simso/` (`SIMSO.BIN`):**
  - `simso.c`: lê argumentos via `sys_get_args`, carrega JSON (`--input`), dispara `sys_sim_start`/`sys_sim_poll`, compõe as mini-janelas ao vivo, salva `--log`/`--gantt` no FAT32 e trata teclas (`1..7`, `A`, `Space`, `Enter`, `Esc`/`Q`).
  - `simso_json.c`: parser JSON recursivo freestanding (sem `malloc`), aceita chaves em PT e EN.
  - `simso_render.c` *(polido pelo Dante)*: desenha Gantt, linhas de deadline, legenda, tabela final e resumo quantitativo.
- **`user/apps/` (`SORT.BIN`, `LIFE.BIN`, `PLASMA.BIN`) e `user/worker/` (`WORKER.BIN`):** Processos Ring 3 reais usados como carga de trabalho visual nas mini-janelas do SIMSO.
- **`user/vim/` (`VIM.BIN`):** Editor estilo Vim com sidebar de arquivos para criar/editar casos JSON dentro do próprio Zanux.
- **`tools/` (`sched_host_test`, `ui_host_test`, `simso`):** Harnesses compilados no Linux com o **mesmo** `sim_core.c`, `policies/*.c`, `simso_json.c` e `simso_render.c` para desenvolvimento rápido e geração de prints/logs fora do QEMU.
