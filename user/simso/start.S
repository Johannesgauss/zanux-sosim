/* AI-generated: Ring 3 CRT0 entry stub for SIMSO.BIN. */

.section .text.entry, "ax"
.global _start
.extern simso_main

/* Align stack to 16 bytes per SysV ABI, invoke simso_main, and pass its return value to SYS_EXIT (0). */
_start:
	and $-16, %rsp
	call simso_main
	mov %rax, %rdi
	xor %rax, %rax
	syscall
1:
	jmp 1b
