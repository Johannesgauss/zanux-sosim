/* AI-generated: Ring 3 ELF entry stub for the user-space DOOM port. */
.section .text.entry, "ax"
.global _start
.extern doom_user_main

/* Align stack to 16 bytes per SysV AMD64 ABI, call doom_user_main, then invoke sys_exit (nr 0). */
_start:
	and $-16, %rsp
	call doom_user_main
	mov %rax, %rdi
	xor %rax, %rax
	syscall
1:
	jmp 1b
