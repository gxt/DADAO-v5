/* kaiwu-vast.lds — DADAO-v5 Kaiwu-Vast ELF link script (TESTCASES-091t).
 *
 * Geometry comes from contracts/machine.yaml + tests/ee-vast/runtime.yaml
 * (profile `vast`, m20-spec-003):
 *   RAM : 0x0000_0000_0000 .. 0x3fff_ffff  (1 GiB, rwx; VA=PA identity, PTW on)
 *   ROM : 0xffff_ffff_0000 .. 0xffff_ffff_ffff (64 KiB, rx)
 *
 * Layout:
 *   * .text.start (minimal_crt0 `_start`) is linked at the profile entry
 *     (RAM + 1 MiB); .text follows it.  Vast has no separate ROM stub.
 *   * common .rodata/.data/.bss + __bss_start/__bss_end symbols live in
 *     inlined common sections/symbols (below).
 */

ENTRY(_start)

MEMORY
{
  RAM (rwx) : ORIGIN = 0x000000000000, LENGTH = 0x40000000
  ROM (rx)  : ORIGIN = 0xffffffff0000, LENGTH = 0x10000
}

PHDRS
{
  start PT_LOAD;
  text  PT_LOAD;
  data  PT_LOAD;
  rom   PT_LOAD;
}

__stack_top = 0x3fff0000;
__exit_block = 0x3ffd0000;
__heap_end = 0x3ffef000;

SECTIONS
{
  .text.start ORIGIN(RAM) + 0x100000 : ALIGN(4) {
    *(.text.start .text.start.*)
  } > RAM :start

  .text : ALIGN(4) {
    *(.text .text.*)
  } > RAM :text

  .rodata : ALIGN(8) {
    *(.rodata .rodata.*)
    *(.srodata .srodata.*)
  } > RAM :data

  .data : ALIGN(8) {
    *(.data .data.*)
    *(.sdata .sdata.*)
  } > RAM :data

  .bss : ALIGN(8) {
    __bss_start = .;
    *(.bss .bss.*)
    *(.sbss .sbss.*)
    *(COMMON)
    __bss_end = .;
  } > RAM :data

  PROVIDE(__end = .);
  PROVIDE(__heap_start = __end);
  PROVIDE(__heap_size = __heap_end - __heap_start);

  /DISCARD/ : {
    *(.note.GNU-stack)
  }

  .rom : ALIGN(4) {
    *(.rom .rom.*)
  } > ROM :rom

  ASSERT(_start == ORIGIN(RAM) + 0x100000,
         "vast: _start must be the profile entry (RAM + 1 MiB)")
  ASSERT(SIZEOF(.text) + SIZEOF(.rodata) + SIZEOF(.data) + SIZEOF(.bss)
         <= LENGTH(RAM), "RAM sections exceed 1 GiB")
  ASSERT(SIZEOF(.rom) <= LENGTH(ROM), "ROM section exceeds 64 KiB")
}
