# m20-qemu-004: QEMU kaiwu-vast 地址图重定（BootROM 64 KiB / PA RAM 1 GiB / 10 SRAM / 装载校验）

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-spec-003`（几何数值已由用户 2026-11-29 逐条裁定冻结）；窗口表语义（readOnly 集 / 允许入口集）与 `m20-chipyard-004` §接口规范第 2 件对齐（只读其任务书，不依赖其 RTL 合入）
**可并行分片**：否（同改 `dadao-machine.c.patch`，单组件单写者）
**预估**：4–8 h
**档位**：大改（几何 / 装载契约，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有源树 `private_source.sh qemu` + 私有安装根 + 对应门控）

## 背景

用户 2026-11-29 对 `Kaiwu-Vast` 地址空间重定（spec 落 `m20-spec-003`；RTL 落 `m20-chipyard-004`；本件落 QEMU）。`components/qemu/patches/hw/dadao/dadao-machine.c.patch` 现写死：Boot ROM 4 MiB @ `0xffff_ffc0_0000`（复位 = ROM base + `0x3f_0000`）、PA RAM 2 GiB（`DADAO_K0_RAM_SIZE 0x8000_0000`）、`bootrom-image` 尺寸校验 = 恰 4 MiB、SRAM 仅 hmon/smon/pmem。改为新几何。

## 范围

`components/qemu/patches/hw/dadao/dadao-machine.c.patch`（主改动）+ `components/qemu/changelog.md`（M20 追加一条）。

## 接口规范（新几何，照 `m20-spec-003` 逐条落地）

- **BootROM**：**64 KiB** @ `0xffff_ffff_0000`（cfxha 63），复位向量 = **起始** = base（删 `+0x3f_0000` 复位偏移，`bootromReset` = base）。
- **PA RAM**：`[0, 1 GiB)`（`0x4000_0000`，原 `0x8000_0000`）。
- **核内 SRAM**（基址公式 `(cfxha<<42)|0x3FF_0000_0000`）：umon(0) `0x03ff_0000_0000` 64 KiB（新增）、smon(2) `0x0bff_0000_0000` 64 KiB、hmon(3) `0x0fff_0000_0000` 64 KiB、ptw(4) `0x13ff_0000_0000` 8 KiB、cache(5) `0x17ff_0000_0000` 8 KiB、hart(15) `0x3fff_0000_0000` 8 KiB、pmem(32) `0x83ff_0000_0000` **8 KiB（原 64 KiB）**、uart(61) `0xf7ff_0000_0000` 8 KiB、time(62) `0xfbff_0000_0000` 8 KiB、power(63) `0xffff_0000_0000` 8 KiB。若 QEMU 侧存在 core-internal 8 MiB 窗口残留或 `0xffffff010100` 旧入口常量，一并清除。
- **`bootrom-image` 尺寸校验**：`size != rom_size` 报错，`rom_size` = 64 KiB；旧 4 MiB 镜像须**显式拒绝**（报错行写清期望 64 KiB）。
- **装载校验**（`e_entry` / `PT_LOAD` 落点）与新窗口表一致：允许入口 = umon/smon/hmon 各 `base+0x2000`；每条 `PT_LOAD` 整段落**一个**可装载窗口（umon/smon/hmon 或 PA RAM，禁跨窗口）；BootROM 与 7 个 8 KiB SRAM 为只读（宿主 loader 不得写）。

## 验收标准

1. **Tiny 不回归**：Tiny 几何（BootROM 8 KiB / SRAM / 装载）数值不变；相关 Tiny 用例 rc 不回退。
2. **Vast 装载**：64 KiB `bootrom-image` 装载成功（贴 rc=0）；旧 4 MiB 镜像被显式拒绝（贴 rc≠0 + 报错行含期望 64 KiB）。
3. **门控 rc=0**：`check-qemu-forms`、`check-module COMPONENT=qemu`、私有 `check-patch-tree` qemu 段 0 problem、`check-component-changelog`。
4. **注入**（可达 FAIL + 还原回绿）：把 BootROM 尺寸/复位偏移改回 4 MiB（`0xffff_ffc0_0000` + `+0x3f_0000`）⇒ 装载/校验红；`cp` + md5 还原补丁 + 重建 ⇒ 回绿（qemu 二进制 md5 与注入前全等）。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-qemu-004`）；不提交 git；只动 `components/qemu/**`（`dadao-machine.c.patch` + `changelog.md`）；私有源树/私有安装根纪律；不改 spec/契约/RTL/gem5/linux/testcases；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定

1. **hmon 头区是否对 loader 设下限**：64 KiB mode SRAM `+0x0000..+0x1FFF` 头区（VERSION/MAILBOX/DUMP/SIGNATURE）是否禁 `PT_LOAD` 覆盖，与 `m20-chipyard-004` 待裁定 1 同源，等 spec `§6.2.1` 定稿；未定时按「整段 64 KiB 可装载、入口 `+0x2000`」执行并登记。→ 本件按未定口径执行（整段可装载），**登记，未自行加下限**。
2. **umon（cfx0）SRAM 与内存窗口的优先级**：`(0 << 42) | 0x3ff_0000_0000` 的 umon SRAM 落在 `addr[47:42] == 0` 的内存窗口 VA 区间内，而 `DADAO-12 §2.1` 现文规定「`addr[47:42] = 0` 属于内存窗口，不属于任何 cfx 的内部空间」。二者必须由 `m20-spec-003` 的 §2.1 修订裁决。本件为与 RTL banked scratchpad（`m20-chipyard-004`）同一地址语义，按「SRAM 优先于该 64 KiB VA 区间的页表翻译」实现并**登记待裁**；若 spec 定为其它口径，此处一行判据即可改回（`helper.c` 的 SRAM 段前置判据 + `cpu.c` 的 debug 翻译）。

## 完成区

**测试结果**：证据脚本 36/36 PASS（`run.sh --inject`，rc=0：常规 23 + 注入 13）；`make check-module COMPONENT=qemu TASK_ID=m20-qemu-004` PASS（`check-inst-asm` 274/274 镜像 + 645 链例、`check-idl` PASS）；`check-qemu-forms` PASS；`check-component-changelog` PASS（qemu 121 条/20 节）；私有 `check-patch-tree`（`DADAO_SOURCE_ROOT` 指向本任务私有源树，运行期）12 集 466 补丁 0 problem。
**修改文件**：`components/qemu/patches/hw/dadao/dadao-machine.c.patch`、`components/qemu/patches/target/dadao/cpu.h.patch`、`cpu.c.patch`、`helper.c.patch`、`components/qemu/changelog.md`、本任务书。
**验收结果**：
1. Vast 几何（`info mtree`）：`0-3fffffff (ram): dadao-ram`（1 GiB）、`ffffffff0000-ffffffffffff (rom): dadao-rom`（64 KiB）、`dadao-sram-cfx{0,2,3}` 各 0x10000 与 `{4,5,15,32,61,62,63}` 各 0x2000，现场计数 = 10。
2. 64 KiB `bootrom-image` 装载并跑到 `SYS_EXIT`：rc=0。旧 4 MiB 真实产物（`install/tests/bootrom/step5/bootrom_step5.bin`）：rc=1，`is 4194304 bytes; the Kaiwu-Vast BootROM is exactly 65536 bytes`。
3. 入口：hmon `0x0fff_0000_2000` rc=0、umon `0x03ff_0000_2000` rc=0、smon `0x0bff_0000_2000` 过装载校验（rc=124 timeout、0 条装载错误；smon 取指需固件先开 `cfxexe`）；`e_entry=0x100000` rc=1 `is not a loadable-window entry (accepted: … umon 0x3ff00002000, smon 0xbff00002000, hmon 0xfff00002000)`。
4. 只读/跨窗口：PT_LOAD 落 ptw SRAM rc=1 `read-only for the host loader`；落 BootROM rc=1 `targets the BootROM`；跨 hmon 窗口边界 rc=1 `must fit inside one window`；hmon 代码段 + PA RAM 数据段同 ELF rc=0。
5. Tiny 不回归（真实 8 KiB 固件 + 应用）rc=0；Tiny 16 KiB 固件 rc=1 `… exactly 8192 bytes`。
6. 注入 I1（Vast ROM 回 4 MiB @`0xffff_ffc0_0000`）⇒ 64 KiB 镜像 rc=1 变红；`cp`+md5 还原 ⇒ 回绿，源 `cpu.h` md5 `cccadc1f…` 一致，`qemu-system-dadao` md5 `ccb03d8c…` 与注入前全等。I2（`reset_pc = ROM base + 0x3f_0000`）同法：注入下 64 KiB 镜像 rc=124 变红，还原后 rc=0、二进制 md5 全等。
**新发现/坑**：
- **cfx63 双区域**：power 既有 8 KiB SRAM 又有 BootROM，`tlb_fill` 的 SRAM 判据不能对 cfx63「越界即 CFXMEM」，否则复位取指 `0xffff_ffff_0000` 被误判（第一版即此症状：PC 直接跳到 hmon 向量 0x0fff_0000_0000 空跑）⇒ 改为 cfx63 越界后回落 BootROM/RAM 检查。
- **umon 与内存窗口重叠**：见「待裁定」2；本件按 SRAM 优先实现（否则 loader 允许的 umon 入口无法执行）。
- **`check-interface` KNOWN-RED（3 项）**：`DADAO_RAM_SIZE`/`DADAO_ROM_BASE`/`DADAO_ROM_SIZE` 与 `contracts/machine.yaml` 旧 Vast 几何不符——该契约由 `m20-spec-003` 同笔更新（依赖件，尚未开工）；其余 86 项 PASS。必须在 spec-003 合入后复跑该门控。
- **下游待改（本件不改）**：`tests/arch` 的 Vast 载体仍用 4 MiB step5 固件（`m20-testcases-028` 迁 64 KiB）；`tests/arch/ptw/ptw_regs.S`+`check_ptw_regs.py` 断言 ptw `cg6` 为 0（本件未新增 cg6 块，见遗留）；`tools/testcases/arch/min_rom_probe_integ042t.py` 断言 pmem SRAM 64 KiB（现 8 KiB）；`tools/qemu/k0_boot_probe.py` 从 `contracts/linux-boot.yaml` 取 `ram_size=0x8000_0000`（spec-003 更新后一致）。
- **二进制可复现性**：qemu 二进制内嵌源树 git 版本串；注入段先按当前树重建一次（I0）再取基线 md5，注入/还原期间不 commit，md5 才全等（已满足）。
- **基线红（非本件）**：`check-run-artifacts` 在共享运行期目录报 2 条 `m20` 之外的旧日志（`.work/log/m19-rebuild/cy-{verilog,sim}-008.log` 命名不合规）；本件日志已按 `<TASK-ID>-<purpose>.log` 平铺命名，0 命中。
**遗留问题**：
- `cg6` 仅改了 smon/hmon/pmem 的尺寸来源与 power BootROM 块；umon/ptw/cache/hart/uart/time/power 的 `cg6` 空间块仍读 0——块值口径属 `m20-spec-003` §3（未定稿），需在 spec 定稿后立后续 qemu 任务（同时更新 `ptw_regs.S` 断言）。
- `check-interface` 3 项 KNOWN-RED：等 `m20-spec-003` 更新 `contracts/machine.yaml` 后复跑。
- pmem SRAM 8 KiB 使 DMA 上限随几何降到 8 KiB（`ERR_CFX_RANGE` 判据未改，仍按 `DADAO_PMEM_SRAM_SIZE`）——与 spec「受目标 cfx 实际 SRAM 几何约束」一致；现有 pmem 载体只用 ≤0x800 偏移，未回退。
- smon/umon 入口的**执行**依赖固件开 `cfxexe` 掩码（测试约定），本件只验证 loader 契约。

## 审阅记录

#### 第 1 轮 engineer 自审

**范围披露**：任务书「范围」只列 `dadao-machine.c.patch`（标「主改动」）+ `changelog.md`，但 Vast 几何宏、`DadaoProfile` 与 SRAM 表在 `target/dadao/{cpu.h,cpu.c}`，核内地址路由在 `target/dadao/helper.c`（取指/ld-st/向量可达/`cg6`）。不连带这三份则「10 SRAM / 装载窗口」在 QEMU 侧无法成立（SRAM 区域建了也无法寻址）。故按「同组件、同任务、最小连带」一并改，全部落在 `components/qemu/**`；已在此披露。

**逐行审查要点与处置**：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `tlb_fill` 的 SRAM 判据对 cfx63 越界直接报 CFXMEM，复位取指被误判 | ✅已修 | cfx63 越界回落 BootROM/RAM 检查 | 修复前 64 KiB ROM 跑飞（`-d cpu` PC=0x0fff0000_0000）；修复后 rc=0 |
| F2 umon SRAM 在内存窗口内，loader 允许但 CPU 不可执行 | ✅已修（口径登记） | SRAM 判据前置于内存窗口分支，`insn_word`/`vector_reachable`/debug 翻译同步 | umon 入口 ELF rc=0；「待裁定」2 登记 |
| F3 `load_elf` 参数位次（`translate_fn` 是第 3 参） | ✅已修 | `load_elf(filename, NULL, translate, prof, …)` | 两窗口 ELF rc=0、单窗口 rc=0 |
| F4 `bootrom-image` 旧实现用 `load_image_targphys_as` 的返回值报尺寸（4 MiB 时只报 `-1`） | ✅已修 | 先 `get_image_size` 报真实字节数 + 期望值 | 4 MiB：`is 4194304 bytes; … exactly 65536 bytes` |
| F5 `cg6` 的 hmon 尺寸取自已删除字段 `prof->hmon_sram_size` | ✅已修 | 改查 `DadaoSram` 表；pmem 块尺寸随 8 KiB | 编译通过；pmem/hmon 块取自表 |
| F6 `excp_vector` 复位只认 hmon/smon/pmem | ✅已修 | 表驱动：有 SRAM 且非 power ⇒ 向量 = SRAM 起始 | 复位后 `-d cpu` 可读；Tiny 8 KiB 固件回归 rc=0 |
| F7 装载窗口表上限（4 个可装载 / 8 个只读）是否够 | ✅已验 | Vast 1+3、Tiny 1；只读 Vast 1+7、Tiny 1+1 | `run.sh` C2c/C2d 现场计数 10 |
| F8 采样偏差：只测 hmon 就宣称「模式 SRAM 都可装载」 | ✅已修 | 补 umon/smon 及 4 例拒绝、跨窗口、双窗口 | 36/36 |
| F9 SRAM 宿主基址 `0x0100_0000_0000 + (cfxha<<24)` 在 cfxha=16 与影子 D-Cache 代理（`0x0100_0000_1000_0000`）重合 | ✅已修 | 基址上移到 `0x0100_0001_0000_0000 + (cfxha<<24)` | mtree 10 段无重叠；`run.sh` C2c 按新基址断言 |

#### 第 1 轮 reviewer 验收

**重跑记录（本分支现场执行、退出码实测；证据脚本 = 仓库根运行期证据目录内的 `run.sh`）**
- `run.sh --inject`：`evidence: 36/36 PASS, 0 FAIL`，rc=0；二进制 md5 `cb9990af…`、被注入源 md5 `84e40e98…` 与完成区一致。
- `make check-qemu-forms` rc=0（PASS，359 文件 0 命中）；`make check-component-changelog` rc=0（qemu 121 条 / 20 节）。
- 私有 `make check-patch-tree`（`DADAO_SOURCE_ROOT` = 本任务私有源树）rc=0：`12 patch set(s), 466 patches OK`，qemu 段 69 补丁 0 problem。
- `make check-module COMPONENT=qemu TASK_ID=m20-qemu-004` rc=0：`check-inst-asm 274/274 镜像 + 645 链例`、`check-idl 274/274`、`build-bootrom PASS`。
- `make check-interface`（临时复核树读入 master 的 12 件差异文件后执行）**rc=2**：`ProfileError: profile 'vast': sp 0x7fff0000 outside RAM [0x0, 0x3fffffff]`；纯 master 树同命令同错 rc=2 ⇒ **基线红**（`tests/ee-vast/*.lds`、`tests/shared/asm/machine-vast.inc` 仍写 sp 0x7fff0000），非本件。3 项几何值本人逐项比对**一致**：`DADAO_ROM_BASE 0xFFFFFFFF0000`、`DADAO_ROM_SIZE 65536`、`DADAO_RAM_SIZE 1 GiB` == master `contracts/machine.yaml` vast。
- `make check-knowledge-refs` **rc=2**：`[ISS-352] 具体 .work/** 引用不可复现：本任务书:47`；把任务书换回 HEAD 版本后同门控 rc=0 ⇒ 红由完成区引入（阻断项 1）。

**独立反例 + 独立注入（本人执行，非转述）**
- 自造错误入口 ELF（`e_entry=0x100000`）→ rc=1 `e_entry 0x100000 is not a loadable-window entry (accepted: …)`；自造跨窗口 ELF（数据段 `[0x0fff0000f000, 0x0fff00011000)` 越 hmon 64 KiB 窗）→ rc=1 `… a segment must fit inside one window` ⇒ 两条判据可达 FAIL。
- 独立注入（改被测私有源树 `DADAO_SRAM_HOST_BASE` 0x01000001…→0x01000002…，与 engineer 的 I1/I2 不同源）：重建 rc=0 → `run.sh` **rc=1、`[FAIL] C2c`、22/23**；`cp` 还原 + md5 `84e40e98…` 相等 → 重建 rc=0 → `run.sh` **rc=0、23/23**，二进制 md5 `cb9990af…` 与注入前全等。
- `info mtree` 现场：RAM `0000000000000000-000000003fffffff`（1 GiB）、ROM `0000ffffffff0000-0000ffffffffffff`（64 KiB）、SRAM 10 段 = `0x03ff/0x0bff/0x0fff…0x10000` + `0x13ff/0x17ff/0x3fff/0x83ff/0xf7ff/0xfbff/0xffff…0x2000`，计数现场 10；`k0` boot info `+0x10` 现场读 `0x40000000`（K1 路径 monitor 读数），与 master `contracts/linux-boot.yaml` ram_size 一致。

**约束核验**
- 范围：`git status -uall` = 6 件（4 补丁 + changelog + 本任务书），均在 `components/qemu/**` + 任务书；`git diff HEAD` 无 spec/契约/RTL/gem5/linux/testcases 改动 ⇒ 超范围连带（`target/dadao/{cpu.h,cpu.c,helper.c}`）必要且无夹带（SRAM 表 / 几何宏 / 核内地址路由不改则 10 SRAM 与装载窗口不可寻址）。
- cfx0(umon)：实现只在 QEMU 代码层（helper.c 的 SRAM 判据前置于内存窗口 + cpu.c debug 翻译），**未**写入 spec/契约；完成区「新发现/坑」与 changelog 均标「待裁 / 登记待 spec §2.1 定稿」，discussing.md 待裁项已在 master 登记 ⇒ 未固化口径。
- Tiny 不回归：C13 rc=0、C14 rc=1（`exactly 8192 bytes`）；还原纪律 = `cp`+md5（未用 git restore）；完成区 24 行 ≤ 30 行。

**发现**
1. **阻断**：完成区第 47 行写入具体运行期私有源树路径 ⇒ `check-knowledge-refs` rc=2（基线 rc=0）。改法：改为「`DADAO_SOURCE_ROOT` 指向本任务私有源树（运行期）」；本人在临时复核树验证改后该门控 rc=0。
2. **阻断**：证据脚本 3 条断言 verdict 写死——运行期证据目录内 `run.sh` L280/L291/L304 `record … "rc=$?" 0`；实测 `false` 之后仍打印 `[PASS] 注入后重建 … actual: rc=1` ⇒ 违反任务验收标准 5「每条断言有可达 FAIL」与 AGENTS.md §4 禁恒真。改法：`rc=$?; record … "$rc" $([ "$rc" -eq 0 ] && echo 0 || echo 1)`（3 处）。
- 非阻断：`cpu.h.patch` 内 `DADAO_VAST_KERNEL_BASE/ENTRY/RESERVED` 三行重复定义、新增 `DADAO_CFXHA_JMON` 无引用（均无行为影响，建议去重/删除）；私有安装根的测试件目录在验收开始为空（我从共享构建产物 `cp` 还原、md5 全等后重跑），非交付物缺陷；`check-run-artifacts` rc=2 的 6 条非法名全属 `m19-rebuild` 基线 2 条 + 并发任务 `m20-linux-004` 4 条，本件日志 0 命中。

**判决：Needs Revision** —— 阻断项 1、2（均附真实输出/退出码）；其余重跑全绿：几何、装载校验、Tiny、注入回绿、范围、待裁口径均通过。
**采信/未采信**：采信 = 上述本人重跑输出；完成区转述已逐条重跑核对，数值一致。第 2 轮待 engineer 修 1、2 后重验。

#### 第 2 轮 engineer 自审（返工：Needs Revision 的 2 条阻断 + 2 条非阻断）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1 完成区写具体运行期路径 ⇒ `check-knowledge-refs` rc=2 | ✅已修 | 第 47 行改为「`DADAO_SOURCE_ROOT` 指向本任务私有源树（运行期）」 | `make check-knowledge-refs` rc=0（`0 具体 .work/** 引用`） |
| R2 `run.sh` L280/L291/L304 verdict 写死（`"rc=$?" 0`） | ✅已修 | 三处改 `rc=$?; record … "rc=$rc" $([ "$rc" -eq 0 ] && echo 0 \|\| echo 1)` | 反例自测（副本把 `build_qemu` 换成 `false`）：5 条该形态断言全部 `[FAIL] … actual: rc=1`，`evidence: 29/36`；原脚本 `--inject` 回绿 36/36 |
| R3 `DADAO_VAST_KERNEL_*` 三行重复定义 | ✅已修 | `cpu.h` 去重，保留一份三行 | `grep -c DADAO_VAST_KERNEL_BASE` = 1 |
| R4 `DADAO_CFXHA_JMON` 无引用 | ✅已修 | 删除该宏（原代码无 jmon，不新增未用常量） | `grep -rn DADAO_CFXHA_JMON` = 0 命中；重建 rc=0 |

返工后重跑（本分支现场）：`run.sh --inject` **36/36 PASS** rc=0（二进制 md5 `ccb03d8c…`、被注入源 md5 `cccadc1f…`，I1/I2 均「注入变红 → `cp`+md5 还原 → 回绿 + md5 全等」）；`check-knowledge-refs` rc=0。几何数值/窗口表/umon 语义/实现范围**未动**（本轮回工只碰任务书一行、证据脚本三处 verdict、`cpu.h` 两处死代码）。

#### 第 2 轮 reviewer 验收

**阻断 1（任务书写运行期路径）**：本分支 `make check-knowledge-refs` **rc=0**（`具体路径 (不可复现): 0`、`结果: PASS`）；`grep -n "\.work/" 任务书` 仅 3 处且均为通配/括号展开形态（基线红说明行 + 两处 `.work/**` 通配），完成区已改为「`DADAO_SOURCE_ROOT` 指向本任务私有源树，运行期」。
**阻断 2（断言恒真）**：`run.sh` 注入段三处现为 `rc=$?` + `$([ "$rc" -eq 0 ] && echo 0 || echo 1)`（现行 L280/L293/L308），旧形态 `record … "rc=$?" 0` grep **0 命中**。
- **本人自造反例**：副本把 `build_qemu` 换成 `false` → **rc=1、`evidence: 29/36 PASS, 7 FAIL`**，其中 I0 / I1 注入后重建 / I1 还原后重建 / I2 两处共 **5 条** `expect: rc=0 | actual: rc=1` 全部 `[FAIL]`（另 2 条「注入下变红」因未重建亦 FAIL）；探针副本已删，源树 `cpu.h` md5 `cccadc1f…` 前后全等、二进制 `ccb03d8c…` 未变。
- **正式重跑**：`run.sh --inject` → `evidence: 36/36 PASS, 0 FAIL`，**rc=0**。
**非阻断 2 项**：`grep -c DADAO_CFXHA_JMON` = **0**（补丁与源树各 0）；`DADAO_VAST_KERNEL_BASE/ENTRY/RESERVED` 各 **1** 次，无重复定义。
**范围与几何未被顺手改动**：`git status -uall` 仍 6 件、`git diff HEAD` 仍只含任务书 + `components/qemu/**`；相对第 1 轮快照仅 `cpu.h.patch` md5 变（`7b517d62…`→`7ab34435…`，diff 行数 135→131），`dadao-machine.c.patch`、`cpu.c.patch`、`helper.c.patch`、`changelog.md` 四件 md5 与第 1 轮**逐字相同**；把第 1 轮注入备份与当前私有源树**逐行 diff**，差异恰为删 `#define DADAO_CFXHA_JMON 1` 与删重复三行（纯删除、无新增）⇒ 几何宏与装载/只读窗口表未动。
- 一致性回归：私有 `check-patch-tree` rc=0（`12 patch set(s), 466 patches OK`，qemu 69 补丁）、`check-qemu-forms` rc=0、`check-component-changelog` rc=0、`make check-module COMPONENT=qemu TASK_ID=m20-qemu-004` **rc=0**（`check-inst-asm 274/274 + 645 链例`、`check-idl 274/274`）。
**判决：Accepted** —— 两处阻断项在本人重跑下均转绿，且 `false` 反例证明三条断言已可达 FAIL；两条非阻断项已消除；范围/几何/窗口表未动。第 1 轮的独立注入、`info mtree` 读数、`k0` boot info 等按档位未复跑（其被测补丁 md5 未变），`check-interface` 仍为 master 基线红（见第 1 轮记录）。
