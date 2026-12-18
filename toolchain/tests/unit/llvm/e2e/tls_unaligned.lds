/* Place the 64-byte-aligned .tdata at an address whose low six bits are 8,
 * making PT_TLS p_vaddr mod p_align = 8. */
ENTRY(read_le)
SECTIONS {
  .tdata 0x10008 : { *(.tdata*) }
  .text : { *(.text*) }
  .got : { *(.got*) *(.got.plt*) }
}
