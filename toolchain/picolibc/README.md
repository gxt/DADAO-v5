# Picolibc 组件（picolibc）

DADAO 的 C 库组件（**test 重心**：picolibc 自带 test 套件）。上游基线与补丁序列由 `一级 .manifests.toml 的 [[component]] 段` 锁定；工作树由 `make fetch` + `make apply-series` 在 `.work/source/picolibc` 建立（**浅裸镜像** `.cache/picolibc.git`）。

## 选版口径

- 上游身份、精确 commit 与 `shallow_ref` 以 `一级 .manifests.toml 的 [[component]] 段` 为唯一真源；基线变更只改清单 + 本组件 `changelog.md`。
- 选 1.8.12 release 而不取 `main`：`main` 为开发分支、无 release 保证（当时领先 156 个 commit，多为 math/stdlib/stdio 修复与脚本/CI 现代化）。
- 不取 lightweight tag `1.8.12-1`：其相对 1.8.12 的差异绝大多数为 Debian 打包内容与 2018 年老历史，非上游 release 语义。
- `shallow_ref` 取不可变 tag（分支名可被上游移动）；锁值仍是精确 commit。

## 补丁集

- 形态：**树形补丁集**（`patches/<上游相对路径>.patch`，一文件一补丁），清单见 `series`。
- 规范：`sdd/process/Process-01-组件补丁组织与构建编排.md`；上位决策：`ADR-0005`（多源锁）；浅镜像规则见 `.tao/knowledge/mirrors.md`。
- 现状：**真移植**——cross file（`scripts/cross-dadao.txt`）、machine/board 目录（`libc/machine/dadao/**`）、semihosting syscall stub（`libos/semihost/machine/dadao/semihost-dadao.S` + 复用 `libos/semihost/common/` 的 25 服务客户端）、大端/`jmp_buf`/位操作配置（`libc/include/machine/{ieeefp,setjmp,endian}.h`、`libc/include/sys/cdefs.h`、`libc/string/fls*.c`）。

### 移植要点

- **cross file**：`scripts/cross-dadao.txt`（meson `--cross-file`）。目标 `dadao-unknown-elf`，大端，`long double`=f64（clang 预定义 `__SIZEOF_LONG_DOUBLE__=8`）。
- **Tiny 地址图（新几何）**：BootROM `0xffff_ffff_0000`/8 KiB；主 SRAM `0xffff_ff00_0000`/256 KiB，应用窗口 `0x2000`–`0x3F000` ⇒ 安装版 lds 的 entry `0xffff_ff00_2000`、`__stack=0xffff_ff03_f000`、`__heap_end=0xffff_ff03_8000`（guard_lo 下界，堆不进入未映射 guard）、`__exit_block=0xffff_ff00_0030`；MemRAS `0x3F000`–`0x40000` 在应用窗口外。`__exit_block` 由 `picolibc.ld.in` 以绝对符号提供。
- **machine 目录**：`libc/machine/dadao/`（meson 以 `cpu_family` 选择；`machine/` 头目录；`setjmp.S`）。`setjmp/longjmp` 是**真实现**（返工 1 补 RF）：DADAO 可由软件读写返回地址栈（`ra0`–`ra63`，见 `contract-isa.md「ra0–ra63（返回地址栈）」`），故 `setjmp` 保存 `ra0..ra63` + `rsp` + callee-saved 三个块（`rd32–rd63`/`rb32–rb63`/`rf32–rf63`，后二者见 `contract-abi.md「callee-saved / caller-saved 与 CSR」` CSR），`longjmp` 反向恢复后执行 `ret` 完成 `setjmp` 返回。FP 块（`rf32–rf63`）用 `stm.o`/`ldm.o` 的 RF 形态一指令搬运。唯一限制：仅 `MRPTR == 0`（纯 RegRAS，≤63 深度）路径（`MRPTR != 0` 时 MemRAS 内容未随 `jmp_buf` 保存）。
- **syscall stub**：`libos/semihost/machine/dadao/semihost-dadao.S` 提供 `sys_semihost(op,param)`（`rd2rb` 把参数块指针送入 `rb16`，`trap cfx_hmon, 0x3FF00`，结果在 `rd8`）；picolibc 通用半托管客户端据此实现 `write`→`SYS_WRITE(0x05)`、`_exit`→`SYS_EXIT(0x18)`、`sbrk`→`__heap_*`（`libos/fallback/sbrk.c`）。服务号口径见 `sdd/contracts/contract-semihosting.md`。
- **大端**：clang 不为 `dadao` 预定义 `__FLOAT_WORD_ORDER__`，故在 `libc/include/machine/ieeefp.h` 显式 `__IEEE_BIG_ENDIAN`。
- **`libm.a` 是空壳，数学符号在 `libc.a`（上游设计）**：picolibc 自 1.7 起把 libc/libm **合并为单一库**（上游 README「Picolibc version 1.7」），`libm.a`/`libg.a`/`libnosys.a` 由 `empty-libs/meson.build` 生成**空库**以兼容 `-lm` 链接行。故**核对数学符号要查 `libc.a`**（`nm`），`libm.a` 只有 `empty.c.o` 的 876 B 空壳。
- **compiler-rt 复数乘辅助（`ISS-196`；2026-10-17 起由独立库提供）**：clang 对 C `_Complex` 乘法生成的 `__muldc3`/`__mulsc3` 是编译器辅助（缩放复乘，语义 ≠ 普通复乘）。原 vendored 副本已移除 —— 两符号改由**独立「DADAO compiler-rt builtins」库**（`libclang_rt.builtins.a`，`ADR-0027 D5`）提供，picolibc / musl 共用；`libc.a` 不再定义它们。链接方须带该库 —— 走 clang driver 时加 `-rtlib=compiler-rt`（driver 追加 archive），直接调 `ld.lld` 时显式给出该 `.a`（测试 harness 已如此）。

### 当前移植范围

`P0` / `P1` 收口后，**删除**了 `meson.build` 里的**整目录 `libm/` 排除**，并把后端受阻源过滤**最小化到 41 条**——该 41 条由「把本构建的**全部 1120 个编译项逐条重编**（全量、非抽样）」精确得出（条目 / 失败签名 / 根因见 `ISS-193`）。数学库主体（f64 三角 / 指数 / 对数 / 取整 / `fmin`-`fmax`）因此并入 `libc.a`，`nm` 复核 8 符号全命中。

**2026-10-20：过滤表已清零**（41 → … → **0** 条）。按同一口径现场重枚举（临时源副本、`_dadao_backend_blocked` 置空、**1120** 项逐条真实 `-c`）**0 条失败**；最后一条 `hash_page.c`（`ISS-193` (c) i64 `bswap` 已走 `Expand`）删除后，`__hash_open`/`__delpair`/`__addel`/`__get_page`/`__put_page`/`__ibitmap`/`__split_page`/`__add_ovflpage`/`__free_ovflpage` 在 `libc.a` 中为 `T`，`dbm_open` 可链接。过滤机制与「只删不增、每条须登记 `ISS-193`」的规则保留。

## 构建与验证

```
make fetch apply-series     # 建工作树 + 应用补丁集
make install-host           # 需要 install-root clang
make build-picolibc         # 编 picolibc 并装到 .dadao/dadao-unknown-elf（幂等）
make test-picolibc-smoke    # 最小 E2E：printf("hi") + libm 8 符号，编/链/跑，QEMU semihosting
make check                  # 含 check-patch-tree（9 断言）+ check-index-blobs
```

`test-picolibc-smoke` 用 picolibc 自己的 `lib/crt0-semihost.o` + `tdd/ee-tiny/crt0_tiny_picolibc.S` 栈桩 + 安装版 `lib/picolibc_noflash.ld` 链接（与 `run_picolibc_tests_tiny.py` 同一契约）；`picolibc_noflash.ld` 是单 RAM 目标的正解（`picolibc.ld` 的 flash/ram 段在本目标同址重叠、不可用）。
