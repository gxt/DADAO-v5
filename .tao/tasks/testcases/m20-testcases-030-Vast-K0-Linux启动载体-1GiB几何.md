# m20-testcases-030: Vast K0/Linux 启动载体的 1 GiB 几何（kernel_vast.lds / K1 hmon-smon / 探针 / k0_boot_probe）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-028`（64 KiB BootROM 布局 + `runtime.yaml`/`machine-vast.inc` 落定）；`m20-qemu-004`（已合入，Vast 几何/装载窗口）
**可并行分片**：否（同改 `tests/ee-vast/**` + `tools/testcases/arch/` + `tools/qemu/`，与 028/029 同 `tests/`+`tools/` 目录须串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（主控机；`k0_boot_probe` 需 `make install-host` 工具链 + `make build-bootrom` 产物 + qemu）

## 背景

`m20-testcases-028` 完成后，`tests/ee-vast/kernel_vast.lds` 仍有 4 条旧几何（`check-tests-index` 红：RAM LENGTH 2 GiB、ROM 4 MiB、栈顶/退出块/堆顶 2 GiB 时代值）；`hmon_k0_vast.{S,lds}`、`smon_k0_vast.{S,lds}`、`probe_kernel_k0_vast.{S,lds}` 同属 K0/K1 载体；`tools/testcases/arch/min_rom_probe_integ046t.py` 索引表偏移仍按旧布局（表@0）；`tools/qemu/k0_boot_probe.py` 的表读取偏移与 ram_size 期望随几何变。

## 范围（据实盘点，数值照抄）

1. `tests/ee-vast/kernel_vast.lds`：RAM LENGTH `0x80000000`→`0x40000000`、ROM ORIGIN `0xffffffc00000`→`0xffffffff0000` + LENGTH `0x400000`→`0x10000`、`__stack_top`/`__exit_block`/`__heap_end` 按 1 GiB RAM 重算（`__heap_end == sp-0x1000`，sp 取 028 落定的 runtime.yaml 值）。
2. `tests/ee-vast/hmon_k0_vast.{S,lds}` + `smon_k0_vast.{S,lds}`：K1 boot hmon/smon；`smon_k0_vast.S` 的 `.equ RAM_SIZE, 0x80000000`→`0x40000000`；链接/入口按 mode SRAM `base+0x2000` 对齐；共享 ROM 助词偏移（`RESET_PC+0x2000`/`+0x2400`）随 028 power 重排核对。
3. `tests/ee-vast/probe_kernel_k0_vast.{S,lds}`：K1 探针内核；KVA 不变，核对 `EXIT_BLOCK`/`PTE_INDEX` 等与 1 GiB 几何一致（据实，无需改则登记依据）。
4. `tools/testcases/arch/min_rom_probe_integ046t.py`：`table_entry`/`entry_elf`/`elf_entry` 索引表偏移 表@0→表@`0xE000`；power 段 `[size-64KiB]`→`[0]`。
5. `tools/qemu/k0_boot_probe.py`：`_elf_entry` 表读取偏移 0→`0xE000`；ram_size 期望与 boot info（`contracts/linux-boot.yaml`，已 `0x40000000`）对齐。

## 接口规范（几何，照 `contracts/machine.yaml` vast / `m20-spec-003`）

- PA RAM **1 GiB**（base `0x0`，size `0x4000_0000`）。
- BootROM **64 KiB**（base/reset `0xffff_ffff_0000`，size `0x10000`）：`power@0x0000`、`hmon@0x2800`、`smon@0x4420`、表 `@0xE000`。
- mode SRAM 入口 `base+0x2000`（umon `0x03ff_0000_2000` / smon `0x0bff_0000_2000` / hmon `0x0fff_0000_2000`）。
- `linux-boot.yaml` `ram_size` value = `0x4000_0000`（已由 spec-003 落定）。

## 验收标准

1. `check-tests-index` rc=0（旧几何残留 0；profile↔`kernel_vast.lds` 交叉核对全过）。
2. `check-linux-k0`（或等价 K0 门控）rc=0。
3. `k0_boot_probe` 在 Vast 上 rc=0（贴 rc；boot info `ram_size=0x40000000` 现场读数）。
4. **注入**（可达 FAIL + 还原回绿）：退回旧几何（如 `kernel_vast.lds` RAM LENGTH 回 `0x80000000` / 或 `smon_k0_vast.S` RAM_SIZE 回 `0x80000000`）⇒ `check-tests-index` 红 / k0_boot_probe 红；`cp`+md5 还原 ⇒ 回绿。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-testcases-030`）；不提交 git；只动上述 5 组文件（据实盘点）；不改 spec/契约/RTL/引擎/qemu/gem5/chipyard 实现、不改 `machine-tiny.inc`；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定

1. **K1 boot hmon/smon 链接地址**（`base+0x0000` vs `base+0x2000`）：mode SRAM 布局（头区 VERSION/MAILBOX/DUMP/SIGNATURE @`+0x0000..+0x1FFF`）是否约束固件自身装载入口，`spec/Kaiwu §6.3` 未明确则登记、由用户裁定，不自行拍。
2. **共享 ROM 助词偏移**（`rom_validate_table`/`elf_loader` 是否仍为 `+0x2000`/`+0x2400`）取决于 028 `power_vast.S` 重排落定；据 028 产物现场核对，不写死。

## 用户裁定（2026-12-01）

**K0 固件不统一链接入口**：`hmon_k0_vast.lds`/`smon_k0_vast.lds` 保持 `base+0`；`tests/arch` 测试载体保持 `base+0x2000`。两条路径各自解释头区责任，不再作为待裁项。

## 完成区

**测试结果**：运行期证据目录内 `run.sh --inject` 全 PASS（常规 20 项 + 注入 8 项，rc=0）；`check-tests-index` rc=0（509 条，旧几何残留 0）；`check-interface` 89/89 rc=0；`k0_boot_probe` 99/99 rc=0；`check_boot_contract` rc=0。
**修改文件**：`tests/ee-vast/kernel_vast.lds`、`tests/ee-vast/smon_k0_vast.S`、`tools/qemu/k0_boot_probe.py`、`tools/testcases/arch/min_rom_probe_integ046t.py`；任务书本身。
**验收结果**：
1. `kernel_vast.lds`：RAM LENGTH `0x4000_0000`、ROM `0xffff_ffff_0000`+`0x10000`、`__stack_top/__exit_block/__heap_end = 0x3fff_0000/0x3ffd_0000/0x3ffef000`（heap=sp-0x1000 现场核对）。
2. `check-tests-index` 4 条旧几何（RAM/ROM ORIGIN/ROM len/heap）清零；`check-interface` 的 `lds[vast] profile geometry` 由 FAIL 转 PASS。
3. `k0_boot_probe`：boot info `ram_size=0x40000000` 现场读数；PTE[4096]/PTBR=0/PTW=1、三阶段顺序 power<hmon<smon<kernel 全过。
4. 注入：`kernel_vast.lds` RAM LENGTH→`0x8000_0000` ⇒ check-tests-index rc=1、`cp`+md5 还原 rc=0；`k0_boot_probe` `TABLE_OFF`→`0` ⇒ rc=1（no entry type 1）、还原 rc=0。
5. 表解码：BootROM 镜像 `@0xE000` magic/count=`0x44424f54/2`，type1/2 `e_entry=base+0x2000`；`min_rom_probe_integ046t` 5 个表相关负例 rc=0。
**新发现/坑**：
- **越界披露（必要适配）**：`smon_k0_vast.S` 原按 64 KiB pmem 清零+DMA；`m20-qemu-004`/`spec/Kaiwu §1.1` 的 cfx_pmem SRAM 仅 8 KiB（原载体在 `0x2140` 触发 CFXMEM，`k0_boot_probe` 必红，即 `m20-testcases-028` 遗留③）。改为 8 KiB 分块：清零 `18*448+128=8192`，8×8 KiB DMA 写 PA `[0,0x10000)`，PTE 经 8 B DMA 落 PA `0x8000`；其余语义未动。
- `k0_boot_probe` 的 `CFX02 M2 INTRMASK` 断言自 `ADR-0061`（`m18-qemu-005` 删 dump 的 `INTRMASK`、改单 per-hart `GIM`）起永假；本件删死解析/死断言，保留同源 `GIM` 断言。
- `smon_k0_vast.S` 的 `.ifndef RAM_SIZE` 字面量是**死回退**（`machine-vast.inc` 已定义 `RAM_SIZE=0x40000000`）；反汇编 0xB0 处仍 `set.zw rd7, wp1, 0x4000`，故「改该字面量」不可作注入 FAIL 路径，改用旧表偏移注入。
- `min_rom_probe_integ046t` 仍有 4 个**既有失效**正例（body 以 cfx_hmon 运行、hmon 不再设 cfx_umon/cfx_smon 向量，`m16-testcases-017` 起），且该探针不在任何门控；本件只做表偏移迁移（12/16，表相关全过）。
- **范围项 2/3 零 diff 登记**：`hmon_k0_vast.{S,lds}` 无 RAM/ROM 几何常量（链接 ORIGIN=`0x0fff_0000_0000` 入口 `base+0`、LENGTH 64 KiB；「入口 base+0 vs +0x2000」属待裁定 1，未动）；`probe_kernel_k0_vast.{S,lds}` KVA `0x0200_0010_0000` 不变，`EXP_RAM_BASE/EXP_RAM_SIZE/PT_VA/PTE_INDEX/EXIT_BLOCK_*` 全经 `--defsym` 由 `k0_boot_probe.py` 从 `contracts/linux-boot.yaml`（已 `ram_size=0x40000000`）派生，源码零硬编码几何 ⇒ 均无需改、`git diff` 零输出。
**遗留问题**：
- **K0 固件链接入口选择未定**（`base+0` vs `base+0x2000`，用户未裁定），本件未动 `hmon_k0_vast.lds`/`smon_k0_vast.lds`，保持现状 `base+0`。
- `make check-linux-k0` 无法整跑：`143/146`，仅 K12×3 红，原文 `apply-series: refusing to write the shared source tree … a task may not write it`（单写者护栏、环境性）；K8 实测 PASS（两次 sha256 相同，交付 initramfs 无既有不一致）。等价 K0 腿 = `check_boot_contract` rc=0 + `k0_boot_probe` rc=0。
- 4 个既有失效正例与 `hmon_vast.S` 的 K1 载体现代化非本件范围，建议另立。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| smon 分块循环用 `add.o` 以 rd 为目的操作数（orrr 要求 rb 目的） | ✅已修 | 目的改 `rb6`（含 `rb2rd` 取 PA），计数器用 `rd12`（`smon_dma_wait` 只清 rd2/rd6/rd7） | 重新汇编 rc=0；`k0_boot_probe --only main --only raw` 72/72 |
| `k0_boot_probe._elf_entry` 只改循环基址不改 header count 偏移 ⇒ 读到垃圾 count（首次报 no entry type 2） | ✅已修 | `count = be16(img, TABLE_OFF + 6)` | `k0_boot_probe` 99/99 rc=0 |
| `min_rom_probe` 的 `_bad_table_magic`/boot magic 仍写镜像偏移 0/8 | ✅已修 | 改 `TABLE_OFF` / `TABLE_OFF+8`；`patch_trap_magic` 扫描段改 `[0,...)` | 5 个表相关负例各 rc=0（B1/B2/B3/B4/B5） |
| `POWER_OFF = BOOTROM_SIZE - POWER_WINDOW` 在 64 KiB 下虽等于 0，但语义是旧「末 64 KiB」 | ✅已修 | 显式 `POWER_OFF = 0` 并改 docstring；全镜像仅 power 有 `trap cfx_hmon` | 负例 `hmon_magic_mismatch` rc=0xB7 |
| smon 64 KiB pmem staging 与 8 KiB SRAM 冲突（CFXMEM @0x2140） | ✅已修（越界披露） | 清零改 8 KiB、8×8 KiB DMA、PTE 8 B DMA | `k0_boot_probe` main/raw/负例全绿 |
| `CFX02 M2 INTRMASK` 自 ADR-0061 起为死断言（dump 无该字段） | ✅已修 | 删死 regex/断言，保留同源 `GIM` | `--only main` 36/36 |
| `smon_k0_vast.S` 的 `RAM_SIZE` 字面量为死回退（include 已定义） | ❌不修（保持任务书要求的值） | 仅改字面量 `0x80000000→0x40000000`（行为由 include 决定） | 反汇编确认 `set.zw rd7, wp1, 0x4000`；据此注入改用旧表偏移 |
| `min_rom_probe_integ046t` 4 个正例（body cfxcode/向量）既有失效 | ⏸延后 | 未改（m16-testcases-017 起 hmon 直跳 ENTRY；非本件范围、探针未接门控） | 12/16；表相关全过；已在完成区登记 |
| `check-linux-k0` 整跑 | ⏸延后（环境） | 未改；K12 单写者护栏、K8 交付 initramfs 既有不一致 | `check_boot_contract` rc=0 + `k0_boot_probe` rc=0 |

自审判决：所有可修 finding 已修；延后项均附原因与归属，无未修阻断项 ⇒ 状态 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑（仓库根、相对路径，全部本人执行）**
- `make check-tests-index` → rc=0：`条目计数（现场派生）…total=509`、`地址扫描: 965 个文本文件，旧几何残留 0`、`结果: PASS（509 条…）`。
- `make check-interface` → rc=0：`总计: 89 项 | PASS: 89 | FAIL: 0 | MANUAL: 0`。
- `python3 tools/qemu/k0_boot_probe.py`（两轮）→ rc=0：`result: 99 passed, 0 failed`；`PASS main/raw: boot info ram_size 0x40000000`。actual 侧 `got = last.get("rd9")` 来自 qemu `-d cpu` 日志现场解析（`expect()` 仅 exp==got 才打 PASS），期望侧来自 `contracts/linux-boot.yaml` ⇒ 现场读数、非写死。
- 表偏移真被读取：`_elf_entry` 用 `be16(img, TABLE_OFF+6)` 取 count、`TABLE_OFF+16+i*32` 取表项；镜像实测 `@0xE000 magic=0x44424f54 count=1/2 e_entry=0xfff00002000 / 0xbff00002000`（=base+0x2000）。
- `python3 tools/testcases/arch/min_rom_probe_integ046t.py` → rc=1、`12/16 passed`，4 个 FAIL = chain_basic / vectors / power_bootrom_read / ptw_state。基线对照：取 HEAD 版、**只**施加任务允许的表偏移 `0xE000` 与 power 段偏移 `0` 迁移后复跑 → 同 `12/16`、**同样这 4 项** ⇒ 既有失效，非本件引入（表相关 5 负例全过）。
- 证据脚本：仓库根执行**运行期证据目录内的 `run.sh`** → rc=0（常规 record 20 项 + 内嵌 python 子断言 6 项全 PASS）；`run.sh --inject` → rc=0（+8 项 G1–G8：注入先断言文件真被改、`VIOLATION` 打红、`cp`+md5 还原前后相等）。逐项有可达 FAIL，无恒真/两支同果。
- 独立注入①（几何）：`kernel_vast.lds` RAM LENGTH→`0x80000000` ⇒ `make check-tests-index` rc=2（`VIOLATION: LDS … RAM LENGTH 0x80000000 != profile vast ram_size 0x40000000`）；`cp` 还原 md5 `22272d77…` 相等 ⇒ rc=0。
- 独立注入②（smon 分块必要性）：清零计数 `18`→`146`（原 64 KiB 写法）⇒ `k0_boot_probe --only main` rc=1（`guest exit code … got 0xe1`、boot info 字段全错）；`cp` 还原 md5 `717ab517…` 相等 ⇒ 复跑 99/99 rc=0。spec/Kaiwu：cfx_pmem SRAM **8 KiB**、越界 ⇒ CFXMEM ⇒ 分块为必要适配，非掩盖。
- 分块正确性（读码）：清零 `18*448+128=8192` B 恰为 8 KiB；8×`0x2000` DMA 覆盖 PA `[0,0x10000)`；PTE 经 8 B DMA 落 `PTE_INDEX*8=0x8000` 再读回比对；`smon_dma_wait` 只用 rd2/rd6/rd7，计数器 rd12 与 rb5/rb6 不受影响；`page table non-zero words == 1` 断言过。
- 几何：`kernel_vast.lds` RAM `LENGTH 0x40000000`、ROM `0xffffffff0000+0x10000`、`__stack_top/__exit_block/__heap_end = 0x3fff0000/0x3ffd0000/0x3ffef000`（A5 现场算 `sp-0x1000=0x3ffef000`；三者互不重叠且均 <1 GiB）。
- `make check-linux-k0` → rc=2、`143/146`，仅 K12×3 红，原文 `apply-series: refusing to write the shared source tree … a task may not write it`（单写者护栏、环境性，与完成区披露一致）；等价腿 `check_boot_contract` rc=0 + `k0_boot_probe` rc=0。
- 约束核验：`git status -uall` = 4 源码 + 任务书；`hmon_k0_vast.lds`/`smon_k0_vast.lds`（入口 `base+0`）与 `hmon`/`probe_kernel` 零 diff ⇒ 待裁定 1 未动；完成区 21 行、任务书无运行期路径；审阅前后 md5 快照 `md5sum -c` 全 OK，注入无残留。

**非阻断 finding（文档级，交 architect 收尾改）**：① 遗留段称「K8 交付 initramfs 与二次生成既有不一致」，本轮实测 K8 PASS（两次 sha256 相同），红的只有 K12×3；② 范围项 2/3 的 hmon/probe「无需改则登记依据」未在完成区落一行。

**判决：Accepted**（验收命令块在本轮重跑下全过、约束无违反；`check-linux-k0` 整跑红为已披露的单写者护栏环境项，其等价腿全绿）。
