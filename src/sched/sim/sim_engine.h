/* AI-generated: Kernel simulation engine interface for IRQ0 worker scheduling and Ring 3 mini-window blitting. */
/**
 * @file sim_engine.h
 * @brief Kernel-side simulation engine driving real Ring 3 worker processes on IRQ0.
 */

#ifndef SCHED_SIM_ENGINE_H
#define SCHED_SIM_ENGINE_H

#include "sched/proc.h"
#include "sched/contract/sim.h"
#include <stdbool.h>
#include <stdint.h>

#define SIM_WIN_SLOTS 4U
#define SIM_WIN_W     144U
#define SIM_WIN_H     72U

/* Flag for sim_engine_start(): pace each simulation tick (24 IRQ0) so the live Ring 3
 * windows can be watched. Without it the simulation runs at full speed (1 IRQ0 per tick).
 * Keep in sync with SIM_START_LIVE in user/lib/syscall.h. */
#define SIM_START_LIVE 1ULL

/**
 * @brief Start (or replace) a kernel-driven simulation without blocking (SYS_SIM_START).
 *
 * Ensures the Ring 3 worker pool exists, copies @p in_sim into kernel state, initializes
 * sim_core, configures IRQ0 pacing (24 IRQs/tick when SIM_START_LIVE is set, else 1),
 * clears live window buffers if live-paced, and transitions to SIM_STATE_RUNNING.
 *
 * @param in_sim Input simulation configuration and task list.
 * @param owner  Calling userspace process (SIMSO.BIN) that owns the run.
 * @param flags  Bitmask of SIM_START_* flags (e.g. SIM_START_LIVE).
 * @return 0 on success, or -1 on invalid arguments, ownership conflict, or init failure.
 */
int64_t sim_engine_start(const struct sim *in_sim, struct proc *owner, uint64_t flags);

/**
 * @brief Non-blocking poll for simulation progress or final results (SYS_SIM_POLL).
 *
 * While running, copies a live snapshot of the simulation state into @p out_sim so
 * SIMSO.BIN can render the Gantt chart and metrics. Once finished, copies the final
 * trace and resets the engine state from SIM_STATE_DONE back to SIM_STATE_IDLE.
 *
 * @param out_sim Destination buffer for the simulation snapshot.
 * @return 0 while still running, 1 when finished (final snapshot copied), or -1 if idle/invalid.
 */
int64_t sim_engine_poll(struct sim *out_sim);

/**
 * @brief Check whether a simulation run is currently active (SIM_STATE_RUNNING).
 *
 * Used by proc_sched() on IRQ0 to decide whether to delegate scheduling to
 * sim_engine_tick() or fall back to the kernel's default Round-Robin scheduler.
 *
 * @return true if a simulation is running, false otherwise.
 */
bool sim_engine_is_active(void);

/**
 * @brief Advance the simulation on each 100 Hz IRQ0 and select the next process to run.
 *
 * Steps sim_core every s_irq_pace IRQs. When finished, transitions to SIM_STATE_DONE,
 * parks pooled workers in PROC_BLOCK, and returns s_owner. During live-paced runs,
 * yields 1 IRQ0 every 40 ms to s_owner (~25 FPS UI refresh) and schedules the active
 * Ring 3 worker on the remaining IRQs.
 *
 * @return Pointer to the next struct proc to run (active worker or s_owner).
 */
struct proc *sim_engine_tick(void);

/**
 * @brief Process-exit hook called from proc_exit().
 *
 * If @p proc is s_owner (SIMSO.BIN exiting), aborts any active run and clears ownership
 * (returns false). If @p proc is a pooled Ring 3 worker, clears its slot, notifies
 * sim_core (for burst == 0 tasks), and returns true so proc_exit() does not wake the shell.
 *
 * @param proc Exiting process.
 * @return true if @p proc was a simulation worker handled by the engine, false otherwise.
 */
bool sim_engine_on_proc_exit(struct proc *proc);

/**
 * @brief Copy a Ring 3 worker's mini-window framebuffer into its kernel slot (SYS_WIN_BLIT).
 *
 * Finds the worker slot belonging to @p caller, copies up to SIM_WIN_W x SIM_WIN_H pixels
 * from @p buf into s_win_fb[slot], and marks the slot valid for compositing.
 *
 * @param caller Worker process invoking the blit.
 * @param buf    Source ARGB/XRGB pixel buffer in memory.
 * @param w      Width of @p buf in pixels.
 * @param h      Height of @p buf in pixels.
 * @return 0 on success, or -1 if @p caller is not a pooled worker or arguments are invalid.
 */
int64_t sim_engine_win_blit(struct proc *caller, const uint32_t *buf, uint32_t w, uint32_t h);

/**
 * @brief Read a worker slot's latest mini-window frame into SIMSO.BIN's buffer (SYS_WIN_READ).
 *
 * @param slot       Worker window slot index (0 .. SIM_WIN_SLOTS - 1).
 * @param dst        Destination pixel buffer.
 * @param max_pixels Maximum number of uint32_t pixels to copy into @p dst.
 * @return 1 if a valid frame was copied, 0 if the slot has no frame yet, or -1 on error.
 */
int64_t sim_engine_win_read(uint32_t slot, uint32_t *dst, uint32_t max_pixels);

#endif // SCHED_SIM_ENGINE_H
