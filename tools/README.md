# Teammate Quickstart — Zanux Scheduling Simulator (`feat/simso`)

You **do not** need QEMU, x86_64 assembly, or a cross-compiler to develop and test your part.
The exact same `.c` files compile on your laptop with `gcc` **and** inside the real Zanux kernel!

---

## 1. Scheduling Engine & Policies (C / C++ Teammates)

- **Frozen single-header contract (do not edit without team agreement):** `src/sched/contract/sim.h`
- **Engine (already wired):** `src/sched/sim/sim_core.c` handles ticks, arrivals, context-switch overhead, `vruntime`, deadlines, and metrics.
- **Ready-to-fill policy files:** `src/sched/policies/fcfs.c`, `sjf.c`, `prio.c`, `edf.c`, `cfs.c`, `autoral.c` (plus `rr.c` as a working reference).
- **Rule:** Keep `src/sched/policies/*.c` pure freestanding C11 (no `<stdio.h>`, no `malloc`, no floats — use integers / `CFS_SCALE`).

**Compile & test locally in 1 second (from repo root):**
```bash
make test-sched
```

---

## 2. Native Framebuffer Gantt & Metrics UI (Web / Game Dev Teammate)

- **File you own:** `user/simso/simso_render.c` (prototype `render_gantt()` in `src/sched/contract/sim.h`)
- **2D graphics library (`user/libc/include/zgfx.h`):** `zgfx_clear`, `zgfx_rect`, `zgfx_vline`, `zgfx_panel`, `zgfx_window`, `zgfx_progress`, `zgfx_text`, `zgfx_printf` (supports `%.2f`).
- **Colors defined in `sim.h`:** `COL_EXEC` (green), `COL_OVERHEAD` (red), `COL_MISS` (gray), `COL_DEADLINE` (yellow vertical line), `COL_IO` (cyan).
- **Rule:** Keep `simso_render.c` freestanding C11 + `zgfx.h` (`float`/`double` work in Ring 3!).

**Compile, render & auto-open locally (`tools/out_gantt.ppm`):**
```bash
make test-ui

# Full JSON run (generates tools/out_gantt.ppm + tools/out_simso.log and opens the image):
make run-simso
make run-simso ALG=CFS INPUT=../casos/caso2.json

# Run and open tools/out_simso.log in $EDITOR or less:
make view-log
```

*(Use `make -C tools test-ui-headless` in CI/headless environments without `xdg-open`.)*

---

## 3. Running on Real Zanux (QEMU or USB Pendrive)

```bash
make run          # Builds kernel, disk.img, template.iso and boots QEMU
make template.iso # Only builds the hybrid BIOS/UEFI bootable ISO
```
Write `template.iso` to a USB pendrive with `sudo dd if=template.iso of=/dev/sdX bs=4M status=progress conv=fsync` — Limine loads `disk.img` as a RAM-disk module automatically, so it boots on bare metal with zero USB driver needed.
