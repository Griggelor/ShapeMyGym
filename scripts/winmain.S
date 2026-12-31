/* Windows x64 CPython console host. Entry point uses stdcall x64, Unicode argv.
   GNU assembler x86_64, convert ELF to COFF with objcopy; see build_launcher.py. */
.text
.global start
start:
 subq $56,%rsp
 call GetCommandLineW
 movq %rax,%rcx
 leaq 32(%rsp),%rdx
 call CommandLineToArgvW
 testq %rax,%rax
 jz fail
 movq %rax,%rdx
 movl 32(%rsp),%ecx
 call Py_Main
 movl %eax,%ecx
 call ExitProcess
fail:
 movl $2,%ecx
 call ExitProcess
 int3
