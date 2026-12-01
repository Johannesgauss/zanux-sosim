#!/usr/bin/env bash
# Regenerates ai_src/*.diff from the CURRENT working tree against HEAD.
# Run this after you commit/merge (so the diffs always apply on top of your code)
# and after any new AI change to src/. Each patch group lists the files it owns.
set -euo pipefail
cd "$(dirname "$0")/.."

declare -A PATCH_FILES=(
  [01_limine_cmdline]="src/drivers/gfx/graphical_limine_util.h src/drivers/gfx/graphical_limine_util.c"
  [02_fs_gpt_fat32]="src/fs/gpt.h src/fs/gpt.c src/fs/fat32.h src/fs/fat32.c"
  [03_syscalls_arch]="src/arch/sys/syscall.S"
  [04_syscalls_io]="src/sys/io.c"
  [05_syscalls_exec_and_table]="src/sys/exec.c src/sys/syscall.c"
  [06_sched_and_proc]="src/arch/int/arch_proc.h src/sched/proc.c src/sched/sched.c"
  [07_mem_kmalloc]="src/mem/kmalloc.c"
  [08_kb_ctrl_l]="src/drivers/kb/kb.rs"
  [09_main_boot_shell]="src/main.c"
)

rm -f ai_src/[0-9][0-9]_*.diff
for name in $(printf '%s\n' "${!PATCH_FILES[@]}" | sort); do
  out="ai_src/${name}.diff"
  : > "$out"
  for f in ${PATCH_FILES[$name]}; do
    if git ls-files --error-unmatch "$f" >/dev/null 2>&1; then
      git diff HEAD -- "$f" >> "$out"
    elif [ -f "$f" ]; then
      git diff --no-index -- /dev/null "$f" >> "$out" || true
    fi
  done
  [ -s "$out" ] || rm -f "$out"
done
ls -1 ai_src/*.diff
