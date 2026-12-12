# musl 组件（musl）

DADAO 的 Linux 用户态 C 库底座（**M8**：无内核的 Linux 用户态栈，`ADR-0025 D2/D6`）。上游基线与补丁序列由 `一级 .manifests.toml 的 [[component]] 段` 锁定（`shallow_ref = "v1.2.6"`，精确 commit `9fa28ece…`）；工作树由 `make fetch` + `make apply-series` 在 `.work/source/musl` 建立（浅裸镜像 `.cache/musl.git`）。

## 补丁集

- 形态：**树形补丁集**（`patches/<上游相对路径>.patch`，一文件一补丁），清单见 `series`。
- 规范：`docs/Process-01-组件补丁组织与构建编排.md`；上位决策：`ADR-0005`（多源锁）、`ADR-0006`（浅裸镜像）、`ADR-0025`（M8 路线：`P1` 静态全在 musl 上）。
- 范围（`INFRA-082t` 阶段 A2/A3）：**静态最小集**——`arch/dadao/**`（12 文件）+ `src/setjmp/dadao/**` + `src/thread/dadao/__set_thread_area.s` + `configure`（唯一被改的上游文件：加 `dadao*) ARCH=dadao` 分支）。`INFRA-085t`（`P2`）追加 **`ldso/dlstart.c`**（`DL_DYNAMIC_FROM_LOAD_BASE`）与 **`src/thread/dadao/syscall_cp.s`**（可取消系统调用），并改 `crt_arch.h`/`reloc.h`/`arch.mak`/`bits/syscall.h.in`（共 19 补丁；`INFRA-089t` 再追加 `src/signal/dadao/sigsetjmp.s`）。

### 移植要点

- **平台事实**：64 位、**大端**（`contract-abi.md「基础数据布局」`；`bits/alltypes.h.in` 的 `__BYTE_ORDER 4321`）、`long double` = **IEEE binary128**（`ADR-0030 D1`；clang 预定义 `__SIZEOF_LONG_DOUBLE__=16` / `__LDBL_MANT_DIG__=113`，`bits/float.h` 与 musl 既有 ld128 架构逐字一致）、LP64。号表**沿用 RISC-V Linux 编号**（`contract-syscall.md「号表口径与来源锁定」`）：`bits/syscall.h.in` 与锁定的 RISC-V 号表**逐名同值**（314 个共同名 0 冲突，现场复算）。
- **syscall stub**（`arch/dadao/syscall_arch.h`，真源 = `contract-syscall.md`）：号在 **`rd15`**、发起 `trap cfx_umon, 0`（`immu18 = 0` = `SBI_UMON_SYSCALL`）、返回 **`rd8`**、**errno = `rd8` 负值** ⇒ musl `__syscall_ret()` **零改**。参数**按类型分 bank**：整数参数 `rd16+n`、指针参数 `rb16+n`（各自独立计数，`「参数与返回」` 的 `read` 例）。musl 交给 stub 的是 `long`，指针性只剩「号」可查 ⇒ 用 `__dadao_argmask()` 把「哪个槽位是指针」按号恢复；该表必须与**服务方**逐槽一致，**加服务即须同步加表项**（服务方 = **`P3`**：`qemu-user` 侧）。
- **TLS/TP**（`arch/dadao/pthread_arch.h` + `src/thread/dadao/__set_thread_area.s`）：**TP = `rb3`**（`contract-abi.md「RB 寄存器角色」`）；`__get_tp()` 用 `rb2rd` 读；`__set_thread_area` 是纯寄存器写（`rb2rb {rb3}, {rb16}`，返回 0）。模型取 `TLS_ABOVE_TP` + `GAP_ABOVE_TP 0` + `TP_OFFSET 0` + `DTP_OFFSET 0` + `TPOFF_K 0`（`contract-dynlink.md「TLS」` 把方向/偏置留给 arch 定值：此处取「无偏置」口径，与 `「DADAO 重定位类型总表」` 的 `DTPOFF(sym) + A` / `TPOFF(sym) + A` 公式一致）。
- **crt**（`arch/dadao/crt_arch.h`）：`crt1.c` 与 `ldso/dlstart.c` 共用同一份入口 asm（`START` / `SHARED` 分支）。**裸机没有内核造的初始栈**（`ADR-0004 D6.5`）⇒ 静态入口把 `argc/argv/envp/auxv` 帧**静态构造**在 `.data`，只放 `__init_libc` 真正会读的项（`AT_PAGESZ`/`AT_UID`·`EUID`·`GID`·`EGID`/`AT_HWCAP`/`AT_EXECFN`），不存在的项按 0 ⇒ `__init_libc` 在 poll/open 之前返回，启动期不需要任何服务。
- **setjmp/longjmp**（`src/setjmp/dadao/{setjmp.S,longjmp.S}`）：真实现——保存/恢复 `ra0–ra63`（RegRAS 可软件读写，`contract-isa.md「存取 RA 寄存器与 RA↔RD 块赋值」`）+ `rb1` + callee-saved `rd32–63`/`rb32–63`/`rf32–63`（`contract-abi.md「callee-saved / caller-saved 与 CSR」`，共 **161** octa，见 `bits/setjmp.h`）。限制与 picolibc 端口（`INFRA-068t`）相同：仅 `MRPTR == 0` 精确。
- **原子**（`arch/dadao/atomic_arch.h`）：**真原子**——`a_cas`（`lr.t.an`/`sc.t.ar` 重试环，返回**旧值** = musl 契约）、`a_cas_p`（`lr.o.an`/`sc.o.ar`，借寄存器约束做 bank 转换）、`a_barrier`（`fence cfx_umon, 0xFFF`，与后端发射的 acquire-release/seq-cst 屏障同一立即数）；其余原子（`a_swap`/`a_fetch_add`/…）由 `src/internal/atomic.h` 的通用回退从 `a_cas` 派生。`lr`/`sc`/`fence` 已由 `QEMU-067t` 实现、`LLVM-121t` 发射（`ADR-0034`，`scope: m9`，**不再是** `excluded`/ILLI 桩）。**已知边界**（文件头逐条披露）：保留粒度 = 自然对齐的 **8 B 字**（同字内两个 `int` 会互相打断 ⇒ 只多几次重试、不丢更新）；`lr`/`sc` 按访问宽度要求**自然对齐**（`.b`1/`.w`2/`.t`4/`.o`8），否则 `MALIGN`（**不**做掩码 8 B 合成）；**ABA 不可检**（`sc` 只把被保护字与 `lr` 观测值比对）。线程已可用（`__clone` = `src/thread/dadao/clone.s` 真实现），故这些原语在多线程路径可达。
- **`GETFUNCSYM`**（`arch/dadao/reloc.h`）：musl 默认实现用**内存操作数** inline asm，而 DADAO 后端对任何 `m` 操作数都在 ISel 崩（最小复现 `asm("" : "+m"(x))`），而 `ldso/dlstart.c` 是全树唯一一处 ⇒ 按 musl 给 arch 留的口子（12 个 arch 都这么干）改写成「算出符号地址、经输出寄存器交出」。`P2` 起该宏走 **PIC 形态**：`.got` 8 字节槽（数据形 `ABS48` ⇒ 装载期 `RELATIVE`）+ `aip.si`/`ld.o %pcrel_lo(<站点>)`，由 `_dlstart_c` 的 RELATIVE 循环先填槽、随后取 `__dls2`；静态档不引用该路径（`ldso/dlstart.c` 的 `DL_DYNAMIC_FROM_LOAD_BASE` 仅在共享入口定义）。
- **后端缺口过滤**（`arch/dadao/arch.mak`）：列表**当前为空**（`DADAO_BACKEND_BLOCKED_SRCS =`），即 `BASE_SRCS` 全部可编。历史：`bswap`（`LLVM-096t/097t`）、VLA/alloca（`LLVM-097t`）、`rotl`/`rotr`（`LLVM-099t`）依次补齐后端后，13 个曾受阻源逐条实测通过并移出（`INFRA-085t` 阶段 C + A1）。机制与 `$(info …)` 打印保留，供将来一次性登记新缺口，不静默排除。
- **inline asm 口径（重要）**：clang 的 DADAO target **不能**把 `%N` 操作数代进 inline asm 模板（代入结果是空串）⇒ 本端口所有 inline asm **只写字面寄存器名**，C 侧用 GCC/clang 的「局部寄存器变量」把同一个物理寄存器绑上（`register … __asm__("rd8")` + `"=r"(x)`），后端会正确打印该寄存器。

### 已知边界（`P1` 静态最小集之外；均显式失败或已登记）

动态链接 / `ldso`：`P2` 阶段 A1 已可编出 `libc.so`；**运行闭环（`P3`）已由 `m18-infra-002` 打通**——system Linux（QEMU `-M kaiwu-vast`）上 `PT_INTERP=/lib/ld-musl-dadao.so.1` → ldso 自举 → `libc.so` 重定位 → TLS/errno → 返回用户态全链实测，`printf`/`malloc`/`free`/`write`、`pthread_create/join`、`dlopen`（独立 DSO）均通过，`qemu-dadao` 上同一 ELF 输出与退出码一致；按契约「动态段与符号表」不发射符号版本段 / `DT_RELR` / `RPATH`·`RUNPATH`（`DT_NEEDED=libc.so` 经默认 `/lib` 解析）。`QEMU linux-user`（`P3`）已具备本闭环所需能力、边界逐项记录于 `kernel/tools/linux/make_ldso_image.py`；静态 `__thread`（未提供 `AT_PHDR/PHNUM/PHENT` ⇒ `tls_cnt = 0`；`errno`/TCB 正常）。**已实现、不再列为边界**：信号（`m14-infra-005`：`bits/signal.h` = 内核 uapi 的 2048 B 四组帧 + `SA_RESTORER`，`src/signal/dadao/restore.s` 提供 `__restore`/`__restore_rt`；K5 上 handler 往返已跑通）、`sigsetjmp`/`siglongjmp`（`INFRA-089t`：`src/signal/dadao/sigsetjmp.s` 按 `savemask` 存/恢复 `jb->__ss`；`siglongjmp` 仍是 musl 通用 C 文件）；线程 / `__clone`（`INFRA-095t`：`src/thread/dadao/clone.s` 真实现，经 `REPLACED_OBJS` 替换通用 `-ENOSYS` 桩）。

## 构建与验证

```
make fetch apply-series                 # 建工作树 + 应用补丁集
toolchain/tools/infra/build_musl.py               # configure + make（幂等）+ 链一个静态最小程序并核 ELF
make build-musl-shared                  # 共享/PIC libc.so + lib/libc_pic.a（静态 PIE 用），并安装到 sysroot lib/
kernel/tools/linux/make_ldso_image.py          # 动态运行闭环：镜像 + 内核切片 + QEMU system 启动判据（`--case probes` 跑能力探针）
make check-patch-tree                   # 补丁集机械校验（含 musl）
```

`tools/infra/build_musl.py` 用交叉工具链（`.dadao/cross-toolchain/bin`）配置 `--target=dadao-unknown-elf --disable-shared` 并 `make`，产出 `.work/source/musl/lib/{libc.a,crt1.o}`；随后用 lld 默认布局（musl 不提供目标 lds）把 `crt1.o` + 最小程序 + `libc.a` 链成静态 `ET_EXEC`，核对 `ELF64 / MSB / machine 0xDA0 / statically linked`。`--shared` 档改为不带 `--disable-shared` 的配置（`.lo` 走 `-fPIC`），并用 `-Wl,-shared -Wl,--hash-style=gnu -Wl,-soname,libc.so` 约束动态段；链接还经 musl 的 `LIBCC` 钩子取 compiler-rt builtins（`__muldc3`/`__mulsc3`）。动态运行（`P3`）由 `kernel/tools/linux/make_ldso_image.py` 承担：把动态 `/init`（`PT_INTERP` + `DT_NEEDED=libc.so`）与 `/lib/libc.so`、`/lib/ld-musl-dadao.so.1` 一起装进 initramfs，在 QEMU `-M kaiwu-vast` 上判定输出与退出码；`--inject interp|symbol` 提供两条真实失败路径（装不上解释器 / ldso 符号解析失败），`--qemu-user` 顺带跑 `qemu-dadao`。

### 静态 PIE 与 `libc_pic.a`（`INFRA-108t`，`ISS-303`）

- **两个静态归档、用途不同**：`lib/libc.a` 的成员是**非 PIC** `.o`，只服务普通 `-static`（保留非 PIE 静态产物，逐字节不变）；`lib/libc_pic.a` 的成员是**同一份成员清单**的 `-fPIC` `.lo`（清单取自 musl Makefile 的 `LOBJS`，不另写第二份），由 `make build-musl-shared` 每次重建，并安装到 sysroot 的 `lib/`（与构建树的 `lib/libc.a` 同级，供驱动按「显式 `libc.a` 的同目录兄弟」查找）。
- **驱动的自动选择**（`clang/lib/Driver/ToolChains/DADAO.cpp`）：`-static-pie`，或 `-pie` 且输入里显式给了 `libc.a`（= 静态 libc）时，把该输入替换为同目录的 `libc_pic.a`；普通 `-static` 不进这条分支。`-shared`（DSO 用 `libc.so`）与 `-r`（可重定位对象）不替换。
- **`-static-pie` 的链接形态**：驱动转成 `-static -pie --no-dynamic-linker`（与 GNU 驱动一致；lld 无 `-static-pie` 这个开关，此前被静默丢弃 ⇒ 产出 ET_EXEC）。
- **用法**（crt 必须是 PIC 的 `rcrt1.o`；`-fPIE` 只影响本编译单元，`-static-pie` 不会替你改编译选项）：

  ```
  clang --target=dadao-unknown-elf -O2 -fPIE -c foo.c -o foo.o
  clang --target=dadao-unknown-elf -static-pie foo.o <musl>/lib/rcrt1.o \
        <musl>/lib/libc.a -o foo          # 驱动自动改用同目录 libc_pic.a
  ```

- **边界**：只按**显式路径**替换（`-lc` 的隐式查找不参与，须显式给 `libc.a`）；同目录没有 `libc_pic.a` 时保持原输入 ⇒ 链接期以 `R_DADAO_ABS48 ... recompile with -fPIC` **显式失败**，不静默退回非 PIC；picolibc 的 `libc.a` 若与 musl 的 `libc_pic.a` 同目录，静态 PIE 口径按 musl 处理（picolibc 无 `rcrt1.o`，不在支持范围）。
