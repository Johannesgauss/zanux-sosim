/* AI-assisted: Author's PID hash table helpers; AI aligned with arch_proc.h and scheduler refactors. */
#include "mem/pmm.h"
#include "mem/kmalloc.h"
#include "util/alias.h"
#include "proc.h"
#include "util/memory.h"

// TODO: a better implementation
#define HASH_TABLE_LOG 8
#define PROC_HASH_TABLE_SIZE (1 << HASH_TABLE_LOG)
extern struct proc *proc_hash_table[PROC_HASH_TABLE_SIZE];
extern ushort id_count;
extern struct proc *current_proc;

/* Knuth 32-bit multiplicative hash (golden ratio) mapping PID -> 256-bucket table. */
#define GOLDEN_RATIO_32_SCALED 0x9E3779B9U
static inline uint hash_table_id_gen(uint id)
{
	return (id * GOLDEN_RATIO_32_SCALED) >> (32 - HASH_TABLE_LOG);
}

static inline struct proc *hash_table_id_search(uint id)
{
	uint htid = hash_table_id_gen(id);
	struct proc *current = proc_hash_table[htid];
	while (current && current->id != id) {
		current = current->next;
	}

	return current;
}

static inline void hash_table_id_insert(struct proc *proc)
{
	uint ht_id = hash_table_id_gen(proc->id);
	struct proc *bottom = proc_hash_table[ht_id];
	if (bottom) {
		bottom->prev = proc;
		proc->next = bottom;
	} else {
		proc->next = NULL;
	}
	proc->prev = NULL;
	proc_hash_table[ht_id] = proc;
}

static inline void hash_table_id_rm(uint id)
{
	uint ht_id = hash_table_id_gen(id);
	struct proc *current = hash_table_id_search(id);
	if (!current)
		return;

	if (current->prev)
		current->prev->next = current->next;
	else
		proc_hash_table[ht_id] = current->next;

	if (current->next)
		current->next->prev = current->prev;

	kfree(current);
}
