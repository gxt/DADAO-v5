# Picolibc 组件变更记录

> 粒度：**按任务一条**，追加式。**体例 = 列表式（不用表格）+ 按里程碑分节**：每条 = `- **<日期> <任务号或 —>**`，**摘要另起缩进行** `  - 摘要：<摘要正文，逐字保留>`；原表其余列各占一条缩进行（如 `  - 执行者：engineer`）。节 = `## M<k>`（节序 M1→M2→…），**节内按日期升序**；**新里程碑到来时在文末开新节**（不留空节）。补丁集的生成/应用/校验规范见 `docs/Process-01-组件补丁组织与构建编排.md §10`。

## M7

- **2026-10-11 `INFRA-055t`**
  - 摘要：**组件接入骨架**：`manifests/components.lock.toml` 追加 picolibc 条目（`enabled=true`、精确 commit `2ae376c6cdf4fef90ca2388ecf7a07457fa63cff`、`shallow=true`、`shallow_ref="release-1.8.12"`）；建 `components/picolibc/{README.md,patches,series,changelog}`；首个补丁 = 新增 `dadao/README.md`（占位，**声明无行为**；真移植归 M7）。浅裸镜像 `.cache/picolibc.git` + 工作树 `.work/source/picolibc`（`make fetch`）。

- **2026-10-11 `INFRA-057t`**
  - 摘要：**真移植补丁集 + 构建集成**：占位补丁由真补丁**替代**（删 `dadao/README.md`）。补丁 14 份（计数现场统计）：cross file `scripts/cross-dadao.txt`；machine dir `libc/machine/dadao/{meson.build,machine/meson.build,setjmp.S}`；semihost stub `libos/semihost/machine/dadao/{meson.build,semihost-dadao.S}`；配置 `libc/include/machine/{ieeefp.h,setjmp.h,endian.h}`、`libc/include/sys/cdefs.h`、`libc/string/{fls,flsl,flsll}.c`；`meson.build`（DADAO 源过滤）。构建集成 `make build-picolibc`（`tools/infra/build_picolibc.py`，meson+ninja，幂等，装 `.dadao/dadao-unknown-elf`）+ `make test-picolibc-smoke`（`printf("hi")` 编/链/跑，QEMU semihosting，EXIT=0）。**范围**：LLVM 后端缺口（bitcast/setcc/select_cc/ctlz/cttz/bswap）致 `libm/` 及 ~20 libc 浮点文件暂排除，待 `LLVM-079t`/`080t`。

- **2026-10-12 `INFRA-066t`**
  - 摘要：**恢复 `libm`：删源过滤表 + 最小化**：删 `meson.build` 的**整目录 `libm/` 排除**，把后端受阻源过滤**最小化到 41 条**（由本构建**全部 1120 个编译项逐条重编**得出的精确失败集，`ISS-193` 登记 6 类根因）。重建后 `libc.a` 1,241,616 → **1,686,214 B**，8 符号（`floor`/`ceil`/`trunc`/`round`/`rint`/`nearbyint`/`fmin`/`fmax`）`nm` 全命中（`libm.a` 为上游**空壳**，见 README「移植要点」）。`make test-picolibc-smoke` 增 **libm E2E 阶段**（8 符号真实调用 + C99 语义自检 + 退出码）。**仍不可链接**：`pow`/`hypot`/`j0`/`y0`/复数/`scanf` 族/`memset_s`（`ISS-193`）。

- **2026-10-12 `INFRA-067t`**
  - 摘要：**提供 `__muldc3`/`__mulsc3`（编译器复数乘辅助）**：移植 compiler-rt **单文件**入 `libm/common/`——`muldc3.c`/`mulsc3.c`（函数体逐字未改）取自 `compiler-rt/lib/builtins/`（llvm-project `6dfe1677`/`llvmorg-23.1.1`，**Apache-2.0 WITH LLVM-exception**，文件头标出处+版本+许可），另加支撑头 `compiler_rt_builtins.h`（compiler-rt 内部宏→compiler builtins）；`libm/common/meson.build` 纳入。补丁 **18 份**（现场统计）。`libc.a` 1,799,920 → 1,803,498 B，两符号 `nm` 为 **`T`**；`nm -u` 证明二者无其它 runtime 依赖。全量 test：**pass 197→203 / blocked 16→10 / fail 0 / excluded 22**；解锁 **6**（`test-cacos`/`test-cacosh`/`test-casin`/`test-casinh`/`test-catanh`/`test-complex-funcs`），第 7 条 `test-math-funcs` 现可链接、**移因** `ISS-195`（QEMU 软浮点 2-NaN，基线已有同类）。

- **2026-10-12 `INFRA-068t`**
  - 摘要：**`setjmp`/`longjmp` 真实现（用 RA 存取/块赋值）**：`libc/machine/dadao/setjmp.S` 由「显式失败桩」改为真实现——`setjmp` 用 `st.o ra0` + `stm.o {ra1:ra63}` 保存返回地址栈（`ra0` = RACNT/MRPTR）、`st.o rb1` 保存 SP、`stm.o {rd32:rd63}`/`{rb32:rb63}` 保存 callee-saved（`contract-abi.md §4.5`）；`longjmp` 反向 `ldm.o` 恢复 + `cs.z` 实现 `val==0⇒1`，最后 `ret` 完成 `setjmp` 返回。`machine/setjmp.h` `_JBLEN` 66→**129**。更正桩注释里「ISA 无指令可恢复 RegRAS」的错误陈述，改引 `contract-isa.md §1.3.4`/`SimRISC-01/02`。**限制登记**：仅 `MRPTR==0`（纯 RegRAS）路径；M7 环境实测 `MRPTR=0`。

- **2026-10-12 `INFRA-068t`（返工 1）**
  - 摘要：**补 FP callee-saved 银行 `rf32–rf63`**：`contract-abi.md §4.5` CSR = `rd32–rd63 ∪ rb32–rb63 ∪ rf32–rf63`（`spec/DADAO-21` rf32–rf63 callee saved），原实现漏存漏复 RF 银行 ⇒ C 级实证 FP 局部量跨 `setjmp`/`longjmp` 被中间帧同 bank 覆盖（`expect=4.75 got=3.25`）。`setjmp` 加 `stm.o {rf32:rf63}`、`longjmp` 加 `ldm.o {rf32:rf63}`（RF 形态，`scope:fp`；偏移 1032）；`machine/setjmp.h` `_JBLEN` 129→**161**（= 64(ra)+1(sp)+32(rd)+32(rb)+32(rf)）。全量 test 不回归（`pass 205/fail 0/excluded 22/blocked 8`）。

## M8

- **2026-10-17 `INFRA-079t`**
  - 摘要：**移除 compiler-rt builtins 的 vendored 副本**（`ADR-0027 Consequences 1` / `D5`）：删 `libm/common/{muldc3.c,mulsc3.c,compiler_rt_builtins.h}` 三件源及其 `.patch`，`libm/common/meson.build` 恢复上游 `srcs_common = ['signgam.c']`（该文件的唯一补丁 hunk 即两源插入，故整份 `meson.build.patch` 一并消失）；`series` 18→**14**。`__muldc3`/`__mulsc3` 改由独立 `libclang_rt.builtins.a` 提供；重建后全量四分类 **pass 213 / fail 0 / excluded 22 / blocked 0**（与改前逐项一致）。

- **2026-10-19 `LLVM-109t`（迁移漏项修复，`ISS-281`）**
  - 摘要：**汇编注释符 `;` → `@@`：`semihost-dadao.S` 尾注释收口**。`libos/semihost/machine/dadao/semihost-dadao.S` 的 3 行行尾注释由 `;` 改 `@@`（C 块注释与其它 DADAO `.S` 不动），E1 收敛后重导出该补丁（`series` 14 不变）。实测安装根 clang 汇编 rc=0；本次按派单未重跑 `make build-picolibc`（重建范围限于 musl）。
  - 执行者：engineer

- **2026-10-19 `LLVM-110t`**
  - 摘要：**`_JBLEN` 161→162：`jmp_buf` 增 1 个 octa 保存帧指针 `rb2`**（FP 由 `rb63` 迁回 `rb2` 后 `rb2` 不在 CSR；同 musl 端口）：`libc/include/machine/setjmp.h` `_JBLEN 162` + 布局注释；`libc/machine/dadao/setjmp.S` `setjmp`/`longjmp` 增 `st.o`/`ld.o rb2, [rb16, 1288]`（`rb32:rb63` 批量保存不变，`rb63` 现为普通 callee-saved）。`series` **14 不变**（2 份既有补丁改）。真值：`_Static_assert(_JBLEN==162 && sizeof(jmp_buf)==1296)` 通过；`setjmp.S` 汇编/反汇编含 `[rb16,1288]`；E2E：新编译器 + 旧端口 ⇒ exit 1，新端口 ⇒ exit 0。**注意**：`make build-picolibc` 全量重建在 `strtold.c` 撞既有后端缺口（`uint_to_fp i128→f128` 未注册 libcall，见 `ISS-193` 同类），与本笔无关，见 `LLVM-110t` 完成区。
  - 执行者：engineer

- **2026-10-19 `LLVM-115t`**
  - 摘要：**`ld128` 数学引擎 `__atold_engine` 接入**（`ISS-287`，`ISS-193` (f) 落点）：binary128 落地后 `atold_engine.c` 已可编译（单源 `-O2`/构建默认 flags 实测 rc=0），故只从 `meson.build` 的 `_dadao_backend_blocked` 删该 1 条（过滤表 2→**1**），并同步注释；picolibc 上游源零改动，`series` **14 不变**（`meson.build.patch` 一份既有补丁改）。`libc.a` 中 `__atold_engine` 由 `U` 转 `T`，`strtold`/`wcstold` 链接解阻。
  - 执行者：engineer

## M9

- **2026-10-20 `LLVM-118t`**
  - 摘要：**`_dadao_backend_blocked` 清零（1 → 0）**（`ISS-193` 收口；上游源零改动）：按「全量重编」口径现场重枚举 —— 在 `/tmp` 源副本把过滤表置空后 `meson setup` 得**全部 1120 个编译项**，逐条真实 `-c` 重编 **0 条失败**（`non_ok=0`），故删最后一条 `hash_page.c`（`ISS-193` (c) i64 `bswap`，早由 `LLVM-097t` 的 `Expand` 收口）并同步注释；过滤机制保留（`_dadao_backend_blocked = []`，供未来缺口按同一格式登记）。`series` **14 不变**（`meson.build.patch` 一份既有补丁改）。**真值**：`make build-picolibc` rc=0，`libc.a` 2,028,044 → **2,041,338 B**；`llvm-nm` 中 `__hash_open`/`__delpair`/`__addel`/`__get_page`/`__put_page`/`__ibitmap`/`__split_page`/`__add_ovflpage`/`__free_ovflpage` 等由 `U` 转 **`T`**（修前 `dbm_open` 链接失败于 `undefined symbol: __delpair` 等 9 条；修后链接 rc=0、运行 guest exit 0）。**未跑**：`install-host`/L2/L3（按派单；picolibc 定点测试 `--only` 7/7 pass）。
  - 执行者：engineer

## M10

- **2026-10-26 `TESTCASES-064t`**
  - 摘要：**`%p` 取参改按声明类型 `void *`（`ISS-304`）**：`libc/stdio/vfprintf_int.c` 原在 `%p` 分支置 `FL_LONG` 后走 `arg_to_unsigned`（⇒ `va_arg(ap, unsigned long)`，DADAO 读 **RD** 整数银行），而调用侧 `void*` 按 `CCIfPtr` 进 **RB** 银行 ⇒ 取错银行、`test 277/278` 得 `0x8`/`0x3`（应为 `0x39`）；改为 `x = (ultoa_unsigned_t)(uintptr_t)va_arg(ap, void *)`（`ptr_arg` 标记，其余整数路径不变）。`series` **14 → 15**（新增 `libc/stdio/vfprintf_int.c.patch`）。真值：`make build-picolibc` rc=0（`-Werror` 无告警）；`test-printf`/`test-printf-int` 及 4 个 `*-float`/`*-long`/`*-scanf*` 变体共 8 例全绿（full 档 pass 201→**209**，fail 9→**1**、blocked 3 不变；剩余 1 fail/3 blocked 为改前既有、与本笔无关）；撤补丁可复现 `0x8`/`0x3`。
  - 执行者：engineer

- **2026-10-26 `QEMU-076t`**
  - 摘要：**semihosting tag 迁移（ADR-0038 D4，architect 授权扩围）**：`libos/semihost/machine/dadao/semihost-dadao.S` 的 semihosting 调用点由旧 tag 迁至 `0x3FF00`，注释判据同步为 `immu18[17:8] == 0x3FF`；`README.md` 同步。**语义/服务号不变**，`series` 15 不变（同一补丁重写）。真值：`make check-picolibc-tests` total=20 pass=18 excluded=2 fail=0 blocked=0（改前 20 blocked / `CFXMEM 0x81`）。
  - 执行者：engineer

## M15

- **2026-11-21 `m15-infra-009`**
  - 摘要：**Tiny 地址图与栈段（删掉仓库里的 lds 副本）**：cross 文件默认值由移植期占位 `0xfc0000000000`/16 MiB 改为 Tiny（flash `0xffffffff0000`/64 KiB、ram `0xffffff010100`/`0x7dfe00` ⇒ `__stack = 0xffffff7eff00`）；`picolibc.ld.in` 的 `.stack` 由 `:ram` 改 `:NONE`，单个 `PT_LOAD` 的 `memsz` 从 `0x7dfe00`（整段 RAM）降到 `0xa70`；`series` **15 → 16**（新增 `picolibc.ld.in.patch`）。删 `tests/ee-tiny/tests_picolibc_tiny.lds`（491 行上游 + 22 行改动），`run_picolibc_tiny.py` 直接用安装版 `lib/picolibc_noflash.ld`。真值：`make build-picolibc` rc=0；安装版脚本直链 `_start=0xffffff010100`、`__stack_bottom=0xffffff7eef00`、QEMU rc=0；`check-picolibc-tests` fast `pass=6 fail=0 blocked=0`。
  - 执行者：主会话

- **2026-11-22 `m15-infra-010`**
  - 摘要：**`times()` 按 `SYS_TICKFREQ` 缩放到 `CLOCKS_PER_SEC`（`ISS-502`）**：`libos/semihost/common/times.c` 原把 `sys_semihost_elapsed()` 的 ticks 直接当 `clock_t` 返回，而 QEMU 的 tick 是宿主纳秒（`SYS_TICKFREQ=1e9`）与 `CLOCKS_PER_SEC=1e6` 不一致 ⇒ `clock()/CLOCKS_PER_SEC` 大 1000×。改为 `elapsed * CLOCKS_PER_SEC / freq`（`unsigned __int128` 中间量保证乘积不溢出），`freq` 取 `sys_semihost_tickfreq()`；`freq == 0`/`-1` 或换算结果超出 `clock_t` 时返回 `(clock_t)-1`；`tms_stime/cstime/cutime = 0`、`tms_utime = ticks` 的既有形状不变，`gettimeofday()` 与 `CLOCKS_PER_SEC` 不动。`series` **16 → 17**（新增 `libos/semihost/common/times.c.patch`）。同批补 `picolibc.ld.in` 的 `.text` 首段 `KEEP(*(.text.start))`（`m15-infra-009` 删仓库 lds 副本时漏带，`.text.unlikely.*` 抢到段首 ⇒ 固定入口 `e_entry` 偏移、`check-picolibc-tests` 18/20 在加载期报错；该修复恢复旧副本 lds 的等价布局，`e_entry` 回到 `0xffffff010100`）。真值：同一忙等探针修前 `clock()/CLOCKS_PER_SEC` = **1000.017×** `gettimeofday` 秒数（`clock_us=1073617554` vs `tod_us=1073599`），修后 **1.000×**（`clock_us=3565354` vs `tod_us=3564836`，差 518 µs / 3.565 s）。
  - 执行者：engineer

## M19

- **2026-11-27 `m19-infra-002`**
  - 摘要：**Tiny 新几何地址图迁移（内容改，版本号未升）**：`cross-dadao.txt` 默认值由旧 Tiny（flash `0xffffffff0000`/64 KiB、ram `0xffffff010100`/`0x7dfe00` ⇒ `__stack=0xffffff7eff00`）改为新几何——flash `0xffffffff0000`/8 KiB、ram `0xffffff002000`/`0x3d000`（应用窗口 = `MAIN_SRAM_BASE+0x2000` 至栈顶 `0x3F000`，MemRAS 4 KiB 在窗口外）⇒ `__stack=0xffffff03f000`、entry `0xffffff002000`；新增 `default_stack_size=0x7000`（guard_lo 4 KiB + STACK 24 KiB）⇒ `__heap_end=0xffffff038000`（堆不进入未映射 guard），`__stack_bottom=0xffffff038000`；`picolibc.ld.in` 增 `__exit_block=0xffffff000030` 绝对符号（EXIT 参数块，退出码 `+0x38`）。`series` **17 不变**（两份既有补丁改）。上游版本/组件锁未改（版本号升级待用户确认）。
  - 执行者：engineer

- **2026-12-05 `m19-integ-004`**
  - 摘要：**semihosting 桩收口为 `cfx_hmon`**。`libos/semihost/machine/dadao/semihost-dadao.S` 的 `sys_semihost()` 的 semihosting `trap` 目标 cfx 由 `cfx_umon` 改为 `cfx_hmon`（immu18 保持 `0x3FF00`），文件头注释同步为「`cfxha == 3` 且 `immu18[17:8] == 0x3FF`」口径（`contract-semihosting §1`）；`README.md` 的 syscall stub 描述同步。`series` 不变。
  - 执行者：engineer

## M20

- **2026-11-30 `m20-testcases-036`**
  - 摘要：**`sysconf(_SC_CLK_TCK)` 与 `times()` 单位对齐（`ISS-506`）**：`libos/semihost/common/sysconf.c` 的 `_SC_CLK_TCK` 原返回 `sys_semihost_tickfreq()`（qemu-dadao 上 1e9，即 `SYS_ELAPSED` 的宿主纳秒），而 `m15-infra-010` 起 `times()`/`clock()` 已按 `CLOCKS_PER_SEC`（1e6）缩放 ⇒ `times()` 除以 `sysconf(_SC_CLK_TCK)` 小 1000×。改为返回 `CLOCKS_PER_SEC`，与 `times()` 共用同一真源（不新增第二个硬编码）；补丁注释写明 `SYS_TICKFREQ` 的纳秒语义、`times()` 固定用 1e6 是本机约定（`ADR-0058 D2` 禁止改 `CLOCKS_PER_SEC`）以及 `sysconf` 必须跟随的依据。`series` **17 → 18**（新增 `libos/semihost/common/sysconf.c.patch`），上游版本/组件锁未改。
  - 执行者：engineer

- **2026-12-04 `m20-infra-026`**
  - 摘要：**`struct stat` 对齐 DADAO 内核 UAPI（144 B）**。新增 `libc/machine/dadao/machine/_types.h` 覆盖 generic `__blksize_t`（`__int32_t` → `__int64_t`；`__nlink_t`/`__blkcnt_t`/`__ino_t`/`__dev_t`/`__off_t` 已是 64 位），并在 `libc/machine/dadao/machine/meson.build` 的 `inc_machine_headers_machine` 中安装该头。`libc/include/sys/stat.h` 的 `struct stat` 补 `__pad`（Linux `__pad1`）、`__pad2` 与尾 `__unused4/__unused5`（避免与 `<sys/cdefs.h>` 的 `__unused` 宏冲突），使偏移与内核/musl 一致：144 B、`st_nlink`@24、`st_size`@56、`st_blksize`@64、`st_blocks`@80。补丁 +2 / 改 1（`series` 18→20）。
  - 执行者：engineer

- **2026-12-04 `m20-infra-028`**
  - 摘要：**`struct rusage` 32 → 144 B（D06）**。`libc/include/sys/resource.h` 在 `ru_utime/ru_stime` 后补内核 `struct rusage`（`include/uapi/linux/resource.h`）的 14 个 `long`（`ru_maxrss`…`ru_nivcsw`），2×16 + 14×8 = **144 B**（`ru_maxrss`@32、`ru_nivcsw`@136），`getrusage(2)` 写满 144 B 不再越界 112 B；新增补丁 1（`series` 20→21）。
  - 执行者：engineer
