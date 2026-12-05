/* AI-generated: Shared discrete-tick scheduling engine compiled identically in both the Zanux kernel and host test harnesses. */
#include "sched/contract/sim.h"
#include <stddef.h>

static bool policy_uses_deadline(uint8_t alg)
{
	return alg == ALG_EDF || alg == ALG_AUTORAL;
}

static int dispatch_policy(struct sim *s)
{
	switch (s->alg) {
	case ALG_FCFS:    return pick_fcfs   (s->tasks, s->n, s->cur, s->now, s->quantum);
	case ALG_SJF:     return pick_sjf    (s->tasks, s->n, s->cur, s->now, s->quantum);
	case ALG_RR:      return pick_rr     (s->tasks, s->n, s->cur, s->now, s->quantum);
	case ALG_PRIO:    return pick_prio   (s->tasks, s->n, s->cur, s->now, s->quantum);
	case ALG_EDF:     return pick_edf    (s->tasks, s->n, s->cur, s->now, s->quantum);
	case ALG_CFS:     return pick_cfs    (s->tasks, s->n, s->cur, s->now, s->quantum);
	case ALG_AUTORAL: return pick_autoral(s->tasks, s->n, s->cur, s->now, s->quantum);
	default:          return -1;
	}
}

/* Validate inputs and reset all runtime cursors, Gantt arrays, and per-task
 * metrics before starting a simulation run. */
bool sim_init(struct sim *s)
{
	if (!s || s->n == 0 || s->n > SIM_MAX_TASKS || s->alg >= ALG_COUNT)
		return false;

	s->total_ticks = 0;
	s->idle_ticks = 0;
	s->overhead_ticks = 0;
	s->ctx_switches = 0;
	s->total_preemptions = 0;
	s->now = 0;
	s->done_count = 0;
	s->overhead_left = 0;
	s->finished = 0;
	s->cur = -1;
	s->last = -1;
	s->pending_next = -1;

	for (uint32_t i = 0; i < SIM_MAX_TICKS; i++) {
		s->tl_kind[i] = TICK_IDLE;
		s->tl_task[i] = -1;
	}

	for (uint32_t i = 0; i < s->n; i++) {
		struct task *t = &s->tasks[i];
		t->remaining   = t->burst;
		t->vruntime    = 0;
		t->slice_used  = 0;
		t->state       = TASK_PENDING;
		t->user_data   = 0;
		t->start       = 0xFFFFFFFFU;
		t->finish      = 0;
		t->wait        = 0;
		t->turnaround  = 0;
		t->preemptions = 0;
		t->page_faults = 0;
		t->ok          = 0;
	}
	return true;
}

/* Record one tick in the Gantt timeline arrays (`tl_kind` = bar color/event,
 * `tl_task` = running task index 0..n-1, or -1 during idle/overhead). */
static void record_tick(struct sim *s, enum tick_kind kind, int idx)
{
	if (s->now < SIM_MAX_TICKS) {
		s->tl_kind[s->now] = (uint8_t)kind;
		s->tl_task[s->now] = (int8_t)idx;
	}
}

/* Advance the simulation by one discrete tick (`s->now`).
 * Runs: arrival admission -> pending context-switch overhead -> policy pick ->
 * preemption/switch accounting -> 1-tick execution & metric updates.
 * Sets `*active_task` to the executing task index (or -1 on idle/overhead).
 * Returns false once all tasks finish or SIM_MAX_TICKS is reached. */
bool sim_step(struct sim *s, int *active_task)
{
	if (active_task)
		*active_task = -1;
	if (!s || s->finished)
		return false;

	/* Stop immediately if every task has finished or the timeline buffer is full. */
	if (s->done_count >= s->n || s->now >= SIM_MAX_TICKS) {
		s->total_ticks = s->now;
		s->finished = 1;
		return false;
	}

	/* 1. Admit arriving tasks (`arrival <= now`).
	 * Newly arrived tasks enter TASK_READY and get initial CFS vruntime = now * CFS_SCALE
	 * so late arrivals do not unfairly starve tasks that have already been running. */
	for (uint32_t i = 0; i < s->n; i++) {
		if (s->tasks[i].state == TASK_PENDING && s->tasks[i].arrival <= s->now) {
			s->tasks[i].state = TASK_READY;
			s->tasks[i].vruntime = s->now * CFS_SCALE;
		}
	}

	/* 2. Consume remaining context-switch overhead ticks if a switch is in progress.
	 * During overhead, `s->cur == -1` and the incoming task waits in `s->pending_next`.
	 * Once `overhead_left` hits 0, promote `pending_next` into `s->cur` for the next tick. */
	// useless for overhead = 1 (which is the default)
	if (s->overhead_left > 0) {
		record_tick(s, TICK_OVERHEAD, -1);
		s->overhead_ticks++;
		s->overhead_left--;
		s->now++;
		if (s->overhead_left == 0) {
			/* Overhead finished: hand CPU over to the waiting task and reset its quantum slice. */
			s->cur = s->pending_next;
			s->pending_next = -1;
			if (s->cur >= 0) {
				s->tasks[s->cur].state = TASK_RUNNING;
				s->tasks[s->cur].slice_used = 0;
			}
		}
		return true;
	}

	/* 3. Ask the selected algorithm who runs on tick `s->now`.
	 * If the policy returns -1 (no ready tasks) or an invalid/non-runnable index
	 * (out of bounds, TASK_DONE, or not yet arrived TASK_PENDING), treat the CPU as idle. */
	uint32_t edf_q = s->quantum ? s->quantum : 2U;
	bool edf_quantum_expired = (s->alg == ALG_EDF && s->cur >= 0 &&
	                            s->tasks[s->cur].state == TASK_RUNNING &&
	                            s->tasks[s->cur].slice_used >= edf_q);

	int next = dispatch_policy(s);
	if (next < 0 || (uint32_t)next >= s->n ||
	    s->tasks[next].state == TASK_DONE || s->tasks[next].state == TASK_PENDING) {
		/* Defensive cleanup: if a task was still marked RUNNING, return it to READY. */
		// useless, just ignore this if by now
		if (s->cur >= 0 && s->tasks[s->cur].state == TASK_RUNNING) {
			s->tasks[s->cur].state = TASK_READY;
			s->tasks[s->cur].slice_used = 0;
		}
		s->cur = -1;
		record_tick(s, TICK_IDLE, -1);
		s->idle_ticks++;
		s->now++;
		return true;
	}

	/* 4. Context switch detection & overhead.
	 * A context switch (with overhead) occurs when preempting a task that is
	 * still actively running (`s->cur >= 0` and `TASK_RUNNING`) in favor of a
	 * different task (`next != s->cur`), or when an EDF quantum expires on a
	 * still-running task (even if the same task keeps the earliest deadline).
	 * When the previous task already finished (`TASK_DONE`, so `s->cur == -1`)
	 * or the CPU was idle, the next task starts directly with no overhead. */
	if (s->cur >= 0 && s->tasks[s->cur].state == TASK_RUNNING &&
	    (next != s->cur || edf_quantum_expired)) {
		s->ctx_switches++;
		s->tasks[s->cur].state = TASK_READY;
		s->tasks[s->cur].slice_used = 0;
		s->tasks[s->cur].preemptions++;
		s->total_preemptions++;
		s->last = next;

		if (s->overhead > 0) {
			/* Spend the 1st overhead tick now and park `next` in `pending_next`
			 * until the remaining (`overhead - 1`) overhead ticks finish. */
			s->cur = -1;
			s->pending_next = next;
			s->overhead_left = s->overhead - 1;
			record_tick(s, TICK_OVERHEAD, -1);
			s->overhead_ticks++;
			s->now++;
			if (s->overhead_left == 0) {
				/* Special case `overhead == 1`: overhead ends immediately after this tick,
				 * so promote `pending_next` into `cur` so it executes on the next tick. */
				s->cur = s->pending_next;
				s->pending_next = -1;
				s->tasks[s->cur].state = TASK_RUNNING;
				s->tasks[s->cur].slice_used = 0;
			}
			return true;
		}
		/* Zero overhead: switch directly into `next` and execute it in step 5 right away. */
		s->cur = next;
		s->tasks[next].slice_used = 0;
	} else if (s->cur != next) {
		/* No preemption/overhead: either the very first dispatch, resuming after
		 * an idle gap, or starting the next task after the previous one finished. */
		s->cur = next;
		s->last = next;
		s->tasks[next].slice_used = 0;
	}

	/* 5. Execute 1 tick of `s->cur`. */
	struct task *t = &s->tasks[s->cur];
	t->state = TASK_RUNNING;
	if (t->start == 0xFFFFFFFFU)
		t->start = s->now; /* Record first execution tick (inicio). */

	/* Record TICK_MISS (gray) when executing at or after the absolute deadline, else TICK_EXEC (green).
	 * FCFS and SJF ignore deadlines, so they always record TICK_EXEC. */
	bool miss = policy_uses_deadline(s->alg) && (s->now >= t->deadline);
	record_tick(s, miss ? TICK_MISS : TICK_EXEC, s->cur);
	if (active_task)
		*active_task = s->cur;

	/* Fixed-burst tasks (`burst > 0`) count down; `burst == 0` runs until sys_exit() calls sim_notify_exit(). */
	if (t->burst > 0)
		t->remaining--;

	/* Advance quantum counter (`slice_used`) and CFS fixed-point `vruntime` (integer weight, no FPU). */
	t->slice_used++;
	uint32_t prio = (t->priority > 0) ? t->priority : 1;
	t->vruntime += prio * CFS_SCALE;
	s->now++;

	/* Finalize fixed-burst task metrics (`ok` = completed on or before deadline). */
	if (t->burst > 0 && t->remaining == 0) {
		t->state = TASK_DONE;
		t->finish = s->now;
		t->turnaround = t->finish - t->arrival;
		t->wait = t->turnaround - t->burst;
		t->ok = (!policy_uses_deadline(s->alg) || t->finish <= t->deadline) ? 1U : 0U;
		s->done_count++;
		s->cur = -1;
	}

	/* Re-check termination right after finishing a tick so `total_ticks` is exact. */
	if (s->done_count >= s->n || s->now >= SIM_MAX_TICKS) {
		s->total_ticks = s->now;
		s->finished = 1;
		return false;
	}
	return true;
}

/* Complete a real Ring 3 task that exited via sys_exit() (used for burst == 0
 * tasks whose runtime is determined dynamically from their Gantt ticks). */
void sim_notify_exit(struct sim *s, uint32_t idx)
{
	if (!s || s->finished || idx >= s->n)
		return;
	struct task *t = &s->tasks[idx];
	if (t->state == TASK_DONE)
		return;
	t->state = TASK_DONE;
	t->remaining = 0;
	t->finish = s->now;
	if (t->start == 0xFFFFFFFFU)
		t->start = s->now;
	if (t->burst == 0) {
		uint32_t ran = 0;
		uint32_t lim = (s->now < SIM_MAX_TICKS) ? s->now : SIM_MAX_TICKS;
		for (uint32_t k = 0; k < lim; k++) {
			if (s->tl_task[k] == (int8_t)idx)
				ran++;
		}
		t->burst = ran;
	}
	t->turnaround = (t->finish >= t->arrival) ? (t->finish - t->arrival) : 0;
	t->wait = (t->turnaround >= t->burst) ? (t->turnaround - t->burst) : 0;
	t->ok = (!policy_uses_deadline(s->alg) || t->finish <= t->deadline) ? 1U : 0U;
	s->done_count++;
	if (s->cur == (int32_t)idx)
		s->cur = -1;
}
