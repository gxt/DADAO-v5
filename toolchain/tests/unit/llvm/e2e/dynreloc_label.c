/* Block-address values in a position-independent object (m23-llvm-006).
 *
 * `&&label` used as data forces the address into a register, i.e. it is a
 * *code* operand and not a slot in a table.  Under -fPIC / -fPIE that value
 * must come from the label's `.got` slot (R_DADAO_ABS48 data form ->
 * R_DADAO_RELATIVE at load time): an inline absolute materialization in .text
 * is a link-time value that a PIE does not have, and the dynamic relocation set
 * cannot patch a 16-bit instruction field (contract-dynlink.md §2.3 / §4.3).
 * No libc is used, so the object links with or without a dynamic linker.
 */
void *sink;

long dynreloc_label(long i)
{
	void *p = i ? &&l0 : &&l1;

	sink = p;
	goto *p;
l0:
	return 7;
l1:
	return 9;
}
