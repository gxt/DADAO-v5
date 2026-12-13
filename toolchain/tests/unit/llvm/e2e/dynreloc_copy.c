/* Reference to a data object defined in a shared library, compiled non-PIC
 * (copy-relocation case).
 *
 * contract-elf.md §2.2 / §3.1: `R_DADAO_COPY` (9) is "运行期副本 -- 不发射
 * （linker 遇即报错）", and contract-dynlink.md §10② forbids silently emitting
 * an unsupported dynamic type.  Non-PIC code that names a DSO data object needs
 * a copy relocation (the object has no link-time address in the executable), so
 * such a link must fail with the contract diagnostic; the compliant alternative
 * is to compile the module PIC (`-fPIC`), where the reference goes through a
 * `.got` slot with an R_DADAO_ABS48 dynamic relocation.
 */
extern char **environ;

char **dynreloc_copy_get(void) { return environ; }
