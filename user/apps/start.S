/* AI-generated: Ring 3 ELF entry stub for user-space demo apps. */
.section .text.entry, "ax"
.global _start
.extern app_main

/* Align stack to 16 bytes per SysV AMD64 ABI, call app_main, then invoke sys_exit (nr 0). */
_start:
	and $-16, %rsp
	call app_main
	mov %rax, %rdi
	xor %rax, %rax
	syscall
1:
	jmp 1b
