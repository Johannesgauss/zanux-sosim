# Uso do campo `user_data` no SIMSO

Na `struct task` ([`src/sched/contract/sim.h`](file:///home/paulo/Documents/UFBA/todo/kernel-simso/src/sched/contract/sim.h#L83)), o campo `uint32_t user_data` é um **rascunho privado da política** (*policy-private scratch field*).

## Onde ele aparece no código

1. **Inicialização ([`src/sched/sim/sim_core.c`](file:///home/paulo/Documents/UFBA/todo/kernel-simso/src/sched/sim/sim_core.c#L55)):**
   - `t->user_data = 0;` — zerado quando a simulação reseta/inicia cada task.

2. **Round-Robin ([`src/sched/policies/rr.c`](file:///home/paulo/Documents/UFBA/todo/kernel-simso/src/sched/policies/rr.c#L4-L35)):**
   - É a **única política** que usa `user_data` atualmente.
   - Funciona como um **ticket / timestamp lógico de fila FIFO**:
     - Quando uma task fica `TASK_READY` ou `TASK_RUNNING` com `user_data == 0`, recebe `++max_seq`.
     - Quando a task atual estoura o quantum (`slice_used >= quantum`), ela vai para o fim da fila recebendo `t[cur].user_data = ++max_seq`.
     - Na escolha da próxima task, o RR seleciona a que tem o **menor `user_data`** (quem entrou antes na fila).

3. **Outras políticas:**
   - Nenhuma outra política atual usa `user_data` (o comentário no `sim.h` cita um exemplo hipotético de score para a política autoral, mas ela não usa).
