# 04 — Simulado de Arguição (Perguntas e Respostas Curtas)

Use este arquivo para treinar respostas de **15–30 segundos** para as perguntas mais prováveis da banca de Sistemas Operacionais.

---

## Bloco 1 — Arquitetura Geral e Processos Reais

**1. Os processos do simulador são processos reais ou apenas structs simuladas?**
> Dentro do Zanux são **processos reais em Ring 3**, criados com `proc_create()`, cada um com seu PID, pilha, estado FPU (`fxsave`) e `CR3` próprio. A cada `IRQ0` (PIT 100 Hz), o escalonador do kernel consulta a política selecionada e faz troca de contexto real de hardware. No binário de host (`tools/simso`), roda o mesmo `sim_core.c` em memória pura, garantindo métricas 100% idênticas.

**2. Se o sistema é single-core e o `SIMSO.BIN` desenha no framebuffer, ele não rouba CPU dos processos simulados?**
> Em tempo físico, sim: no modo animado (`live`, 1 tick simulado = 24 IRQs = 240 ms), o kernel alterna 30 ms para o worker e 10 ms para o `SIMSO.BIN` redesenhar a tela (~25 FPS). Mas isso **não afeta as métricas**: o relógio discreto (`s->now`) só avança 1 unidade a cada 24 IRQs, mantendo Gantt e métricas 100% determinísticos.

**3. Por que os processos de exemplo (`SORT`, `LIFE`, `PLASMA`) nunca chamam `sys_exit()`?**
> Porque nos casos de teste oficiais o tempo de execução (`burst`) precisa ser determinístico em unidades de tempo (ex.: 5, 4, 2 ticks) para bater com o cálculo teórico. Quando `remaining` chega a 0 no `sim_core.c`, o kernel para de escalonar aquele worker e o estaciona em `PROC_BLOCK`. (O motor também suporta término real via `sys_exit()` quando `execucao == 0`.)

**4. Como o kernel carrega um novo processo sem corromper o espaço virtual do pai?**
> Em `proc_create_sized()` (`src/sched/proc.c`), salvamos o `CR3` atual, trocamos para o `CR3` do processo filho, mapeamos o código em `0x400000` e a pilha do filho, e restauramos o `CR3` original antes de retornar. A metade superior do PML4 (kernel) é compartilhada entre todos os processos.

**5. Por que vocês salvaram/restauraram FPU/SSE (`fxsave`/`fxrstor`) na troca de contexto?**
> Porque o código de usuário (`SIMSO.BIN`, `libzanuxc`, apps) usa `float`/`double` (por exemplo para médias e `%.2f`). Sem `fxsave`/`fxrstor` por processo, um processo em Ring 3 corromperia os registradores XMM do outro a cada preempção.

---

## Bloco 2 — Syscalls e Fluxo Não-Bloqueante

**6. Como funciona o caminho de uma syscall do `SIMSO.BIN` até o kernel?**
> O wrapper em `user/lib/syscall.h` coloca o número em `%rax` e os argumentos em `%rdi, %rsi, %rdx, %r10, %r8, %r9` e executa `syscall`. No `src/arch/sys/syscall.S`, trocamos a pilha para `tss.rsp0`, salvamos registradores, fazemos `mov %r10, %rcx` (porque `syscall` sobrescreve `%rcx` com o `%rip` de retorno) e chamamos `syscall_table[%rax]`. No retorno, restauramos tudo e executamos `sysretq`.

**7. Por que `SYS_SIM_START` não bloqueia até a simulação acabar?**
> Porque bloquear com `sti; hlt` dentro de Ring 0 faria a `IRQ0` empilhar um frame de interrupção de Ring 0 em vez de Ring 3, quebrando o retorno da syscall e a troca de contexto. Por isso `SYS_SIM_START` apenas arma `s_state = SIM_STATE_RUNNING` e retorna; a `IRQ0` dirige a simulação enquanto o `SIMSO.BIN` consulta snapshots com `SYS_SIM_POLL`.

---

## Bloco 3 — Algoritmos de Escalonamento

**8. Qual a diferença entre troca de contexto (`ctx_switches`) e preempção (`total_preemptions`) no simulador?**
> Toda vez que o processo escolhido difere do anterior (`next != last`), conta uma **troca de contexto** (e paga `sobrecarga_contexto` ticks em vermelho). Só conta **preempção** se o processo anterior ainda estava `TASK_RUNNING` (não tinha terminado) — por isso FCFS e SJF têm trocas de contexto, mas **0 preempções**.

**9. Como funciona o CFS-Sim no código de vocês?**
> Quando uma tarefa chega em `now`, inicializamos `vruntime = now * 1024` (`CFS_SCALE`, inteiro para rodar sem FPU em Ring 0). A cada tick executado, `vruntime += priority * 1024` (prioridade 1 acumula menos `vruntime`, logo recebe mais CPU). A função `pick_cfs()` escolhe a tarefa pronta com **menor `vruntime`**. Como o `vruntime` muda a cada tick, processos intercalam fatias curtas e justas, mas com overhead de troca de contexto (`sobrecarga = 1`) esse excesso de preempções derruba o throughput e estoura deadlines no Caso Base.

**10. Por que o RR e o CFS tiveram pior turnaround que FCFS/EDF no Caso Base?**
> Porque o Caso Base tem `sobrecarga_contexto = 1`. Algoritmos muito preemptivos (RR teve 5 trocas; CFS teve 9) pagam 1 tick ocioso (vermelho) em cada troca, inflando o tempo total de 13 ticks (FCFS/EDF) para 16 (RR) e 20 (CFS) e causando estouros de deadline.

**11. Explique o algoritmo Autoral.**
> É um escalonador preemptivo por **score dinâmico inteiro** (`src/sched/policies/autoral.c`): `score = 4·urgencia + 3·prioridade + 1·idade + (32 se já está na CPU)`. A urgência mede a folga até o deadline (`deadline - now - remaining`; se já perdeu o deadline, urgência zera para não atrapalhar os outros). A idade evita *starvation*. O bônus `+32` (stickiness) evita pagar overhead de troca de contexto por pequenas diferenças de score.

**12. O que acontece se nenhuma tarefa estiver pronta?**
> A política retorna `-1`, o motor grava `TICK_IDLE`, incrementa `idle_ticks` e avança `now++` até o próximo processo chegar (validado no `Caso com Ociosidade`).

**13. Como o estouro de deadline é contabilizado e desenhado?**
> Durante a execução, qualquer tick em que `now >= deadline` é gravado como `TICK_MISS` (desenhado em **cinza** no Gantt). No término da tarefa, `ok = (finish <= deadline)`. A linha vertical amarela marca o deadline absoluto na linha de cada processo.

---

## Bloco 4 — Pendrive USB, RAM-Disk e FAT32

**14. Como o Zanux boota de um pendrive USB real se vocês não escreveram driver USB?**
> Durante o boot, o firmware (BIOS/UEFI) ainda tem driver USB e o Limine usa isso para ler `boot/disk.img` (32 MB) do pendrive para a RAM como módulo. Quando o kernel assume, `blk.c` monta GPT + FAT32 em cima desse RAM-disk (igual ao `initramfs` do Linux), com fallback para ATA PIO (`ata.rs`) quando não há RAM-disk.

**15. Se eu editar um JSON no `vim` dentro do Zanux no pendrive, ele persiste após reiniciar?**
> Durante toda a sessão sim — o `vim` escreve no FAT32 via `SYS_WRITE_FILE` (`fat32_write.c`) e o `simso --input` já lê o arquivo imediatamente. Mas no pendrive real a escrita vai para o RAM-disk em memória, então ao reiniciar volta ao `disk.img` original da ISO (só persiste em disco físico quando rodando sobre ATA PIO).
