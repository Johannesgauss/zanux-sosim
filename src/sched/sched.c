/* AI-assisted: Round-robin scheduler over PIDs 0..63 skipping PROC_DEAD/PROC_BLOCK, plus sim_engine_is_active() hook for kernel-driven scheduling simulations. */
#include "sched/proc.h"
#include "sched/sim/sim_engine.h"
#include "proc_util.h"

#define SCHED_MAX_PROCS 64

// struct proc *current_proc = the current process
/* Select the next runnable process on IRQ0. When a SIMSO simulation is active,
 * control is delegated to sim_engine_tick() so the selected policy drives real
 * Ring 3 workers; otherwise, performs round-robin over PIDs 0..SCHED_MAX_PROCS-1. */
struct proc *proc_sched()
{
	if (sim_engine_is_active())
		return sim_engine_tick();

	/* First dispatch after boot starts at PID 0 (the Ring 3 shell). */
	if (!current_proc)
		return hash_table_id_search(0);

	/* Advance round-robin past dead and blocked processes. */
	for (int step = 1; step <= SCHED_MAX_PROCS; step++) {
		ushort id = (ushort)((current_proc->id + step) % SCHED_MAX_PROCS);
		struct proc *p = hash_table_id_search(id);
		if (p && p->state != PROC_DEAD && p->state != PROC_BLOCK)
			return p;
	}

	if (current_proc->state != PROC_DEAD && current_proc->state != PROC_BLOCK)
		return current_proc;
	return NULL;
}
