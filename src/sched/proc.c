#include "mem/kmalloc.h"
#include "util/alias.h"
#include "proc.h"
#include "proc_util.h"
//#include "drivers/gfx/print_text.h"

struct proc *proc_hash_table[PROC_HASH_TABLE_SIZE] = {0};
ushort id_count = 0;
struct proc *current_proc = NULL;

struct proc proc_inst(state_t state, virt_t ptr, size_t stack_size)
{
	(void)ptr;
	(void)stack_size;

	struct proc proc;

	proc.id = id_count;
	id_count++;

	proc.state = state;

	arch_proc_zero_regs(&proc.ctx);
	arch_proc_init_fpu(&proc.ctx);

	return proc;
}

static void __proc_kill(struct proc *proc)
{
	proc->state = PROC_DEAD;
	vfree(proc->stack_base);
}

void proc_kill(ushort id)
{
	struct proc *proc = hash_table_id_search(id);
	__proc_kill(proc);
}

extern void kb_drain(void);
extern void sim_engine_on_proc_exit(struct proc *proc);

void proc_exit(int retvalue)
{
	current_proc->retvalue = retvalue;
	sim_engine_on_proc_exit(current_proc);
	__proc_kill(current_proc);
	struct proc *shell = hash_table_id_search(0);
	if (shell && shell != current_proc && shell->state == PROC_BLOCK) {
		// Drop keystrokes typed into the child (e.g. DOOM) so the shell
		// doesn't replay them as commands.
		kb_drain();
		shell->state = PROC_READY;
	}
}

void proc_suspend(ushort id)
{
	struct proc *proc = hash_table_id_search(id);
	proc->state = PROC_READY;
}

void proc_switch(struct int_frame *intf, ushort id_next)
{
	arch_proc_save_user_ctx(&current_proc->ctx, intf);

	current_proc->state = PROC_READY;

	current_proc = hash_table_id_search(id_next);
	current_proc->state = PROC_EXEC;
}

struct proc *proc_create_sized(virt_t ptr, size_t code_size, size_t bss_size, size_t stack_size)
{
	phy_t saved_as = arch_addr_space_save();

	struct proc *proc = kmalloc(sizeof(*proc));
	*proc = proc_inst(PROC_READY, ptr, stack_size);
	arch_proc_init_fpu(&proc->ctx);

	arch_proc_init(&proc->ctx);

	proc->stack_base = usr_kmalloc(stack_size);
	// Considering real programs, they will be loaded from storage, so this
	// is just a dummy implementation anyway, so
	// TODO! substitute this.
	// Map flat binary at fixed USER_CODE_BASE (0x400000) in this process's cr3,
	// plus `bss_size` bytes of zero-initialized pages for .bss.
	const uintptr_t user_code_base = 0x0000000000400000ULL;
	size_t map_size = code_size + bss_size;
	virt_array proc_pgd = phy_to_virt(proc->ctx.cr3 & GET_PHY_ADDR);
	for (size_t off = 0; off < map_size; off += PAGE_SIZE) {
		vmm_map(proc_pgd, (virt_t)(user_code_base + off), SET_US);
	}
	arch_proc_setup_frame(&proc->ctx, (virt_t)user_code_base, proc->stack_base, stack_size);
	memcpy((virt_t)user_code_base, ptr, code_size);

	arch_addr_space_restore(saved_as);

	// Add it into hash table
	hash_table_id_insert(proc);

	return proc;
}

struct proc *proc_create(virt_t ptr, size_t code_size, size_t stack_size)
{
	return proc_create_sized(ptr, code_size, 8 * 1024 * 1024, stack_size);
}

volatile uint64_t g_timer_ticks = 0;

extern struct proc *proc_sched();
struct proc *proc_int(struct int_frame *intf)
{
	g_timer_ticks++;
	struct proc *prev = current_proc;
	// TODO: I don't think this is the best solution!
	if (current_proc && arch_proc_save_user_ctx(&current_proc->ctx, intf)) {
		if (current_proc->state == PROC_EXEC)
			current_proc->state = PROC_READY;
	}

	struct proc *next = proc_sched();

	if (!next) {
		while (1) {
			arch_halt();
		}
	}
	if (prev != next) {
		if (prev)
			arch_proc_save_fpu(&prev->ctx);
		arch_proc_restore_fpu(&next->ctx);
	}
	next->state = PROC_EXEC;
	current_proc = next;

	return current_proc;
}
