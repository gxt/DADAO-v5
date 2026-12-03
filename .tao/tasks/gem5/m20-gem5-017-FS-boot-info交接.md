# m20-gem5-017: gem5 FS 无 boot info 交接（ISS-m20-121）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-gem5-016`（`components/gem5` 单写者；016 的 PA 直通是 K0 首条 `SYS_WRITEC`/`SYS_EXIT` 可观测的前提）
**可并行分片**：否（`components/gem5` 单写者，与 016/018 串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min；组件 fs_workload 改动 ~60 行 + K0 boot 验证）
**状态**：待验收
**执行环境**：本地（私有 gem5 树 + qemu 对照 oracle）

## 背景（ISS-m20-121，P2）

gem5 FS `FsWorkload::initState` 只写 BootROM + 内核镜像，`src/arch/dadao` 无任何 `boot_info` 写入（0 命中），Linux 期望的寄存器/hart id/启动参数无人设置。PA flat 镜像绕过 ELF 装载后，K0 固件跑到 smon 的 boot info 校验并以 semihosting 退出 `GEM5_EXIT_CODE=193`（0xC1）、console 0 B。qemu 对应实现在 `hw/dadao/dadao-machine.c` `dadao_k0_write_boot_info` 写 PA `0x10000` 的 0x60 B（`contract-linux-boot §4`）。

## 范围

1. `fs_workload.cc::initState`（或等价落点）按 `contract-linux-boot §4` 写 PA `0x10000` 的 0x60 B boot info，对齐 qemu `dadao_k0_write_boot_info`：`magic 0x4442494E` / `version 1` / `size 0x60` / `ram_base 0x020000000000` / `ram_size 0x40000000` / `kernel_base 0x020000100000` / `kernel_size`（运行期） / `initramfs_base 0x020004000000` / `initramfs_size 0` / `cmdline_base 0` / `cmdline_size 0` / `ptbr 0` / `page_size_log2 16` / `hart_id 0` / `flags 0x1`，多字节字段全部大端；`fs.py` 参数若需补（如 `--k0-bootinfo` 开关）。
2. 不改 `contract-linux-boot`、不改 qemu/RTL；boot info 由宿主 loader 写、固件只读的归属不变。

## 验收

1. K0 能过 smon 的 boot info 校验（不再 `GEM5_EXIT_CODE=193`）；console 非 0 B（配合 016 的 PA 直通）。
2. `check-patch-tree`（私有树）gem5 段 0 problem；私有树 base+1；不提交 git；证据 `run.sh`；完成区 ≤30 行。
3. 注入：不写 boot info（回退）⇒ `GEM5_EXIT_CODE=193` 复现（红）；`cp`+md5 还原 ⇒ K0 过校验（绿，贴真实 rc）。

## 约束

独立 worktree（分支 `m20-gem5-017`，从 016 起 stacked）；私有 gem5 树；`cp`+md5 还原；不写共享源树；不提交 git；证据脚本固定名 `run.sh`；新 issue 号段 `ISS-m20-630`–`639`（派单口径）。

## 完成区

**测试结果**：`run.sh` rc=0（33 top-level PASS / 0 FAIL，含注入两态）。FS 真跑（真实 `fs.py`，非探针）rc=125（max-insts）、console 479 B，与同快照 qemu 逐字节相同；`--dump-mem` 的 boot-info 页 15 字段 + 页尾全零（16 项）全 PASS，不再 `GEM5_EXIT_CODE=193`。注入（去掉 `writeBootInfo()` 调用）⇒ rc=193、console 0 B、boot-info 页全零；`cp`+md5 还原 ⇒ 479 B 回绿且与 qemu 相同。代表集 `arch-ptw-001/009/013` 3/3 rc=0；`check_tiny_hmon` 305/306 + KNOWN-RED（见遗留①）；门控 `check-patch-tree` 477 patches OK、`check-component-changelog`/`check-gem5-decode-harness`/`check-wuming-cycles` rc=0。
**修改文件**：`components/gem5/patches/src/arch/dadao/fs_workload.cc.patch`、`components/gem5/patches/src/arch/dadao/fs_workload.hh.patch`（`make_patch.py` 重导出：2 written / 107 unchanged，`series` 109 不变）；`components/gem5/README.md`；`components/gem5/changelog.md`；本任务书；运行期证据目录内 `run.sh` + `make_pa_image.py` + `check_bootinfo.py` + `vmlinux.snapshot`（运行期，不入 git）。
**验收结果**：写入点 = `FsWorkload::writeBootInfo()`（`initState()` 在 Node profile **装载了 `--kernel`** 后调用，无内核的 BootROM-only 运行不写，同 qemu），PA `p_ram_base + 0x1_0000`，0x60 B 全大端，字段与 qemu `dadao_k0_write_boot_info` 逐字节一致；`kernel_size` raw=镜像字节数 `0x651db0`、ELF=`max(p_vaddr+p_memsz)-kernel_base`；构造期 Node 几何（`ram_base=0`/`ram_size=1 GiB`/`kernel_base=0x100000`）不符即 fatal。私有源树 `git status` clean、base+1（`9cbdedd`）、`gem5.opt` 重建 rc=0。
**新发现/坑**：① `check_tiny_hmon` 在 master 已红：`m19-fpga-006`（12-03 18:00）改 `tests/ee-tiny/cfx_power_tiny.S` 未同步 `expected.yaml:shared_bootrom_md5`——用 MAIN 源重建 BootROM 得 `1802010e…`（=实际），断言 expected=`cabdd290…`，故按「当前失败集 == 基线」判 KNOWN-RED，非本件引入。② 私有源树在 `.work` 外路径时 `build_gem5.py`/`gen_decode_table.py` 的 `relative_to(ROOT)` 抛 `ValueError`（ISS-m20-461 同类），证据脚本用 MAIN 副本绕行。③ `fs.py --dump-mem` 在 max-insts 停止后仍落盘，可直接核对 PA `0x10000` 页，不必只靠 guest 输出。
**遗留问题**：① finding（归 m19-fpga/测试侧，**不改 m19 文件**）：`check_tiny_hmon` 在 master 既有红——`m19-fpga-006` 改 `tests/ee-tiny/cfx_power_tiny.S` 未同步 `expected.yaml:shared_bootrom_md5`，MAIN 源重建 BootROM 得 `1802010e…`（=actual）而 expected=`cabdd290…`，按「当前失败集 == 基线」判 KNOWN-RED，由 m19 侧另行处置；② gem5 Node ELF 装载未像 qemu 那样拒绝落在启动保留区 `[PA 0, 0x2_0000)` 的段；本件以「boot info 在镜像之后写」保证其不被覆盖，未新增校验。
**复核**：第 1 轮 Accepted（2026-12-03；33/0、FS 479 B 与 qemu 逐字节、注入 193/还原绿）

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 Node 几何漂移时若仍写固定 ABI boot info 会给出错误地址 | ✅已修（fail-closed） | 构造期校验 `p_ram_base`/`p_ram_size`/`p_kernel_base`，不符 fatal | 私有构建 rc=0；`fs-k0`/`restored` 均 479 B |
| F2 `kernel_size` 的 raw/ELF 两种口径 | ✅已修 | raw=`rawData.size()`；ELF 在 `validateElf` 累计 `max(paddr+memsz)-kernel_base` | 内核打印 `kernel_size=0x651db0` = raw 大小；boot-info dump 同值 |
| F3 页尾 0x60..页末必须为 0，避免只靠 guest 断言 | ✅已修（直接核对） | 证据 `check_bootinfo.py` 逐字段 + 页尾全零，输入为 `--dump-mem` 的整页 | 16 项全 PASS；注入页全零时该页 dump 亦全零 |
| F4 `cp` 还原后增量构建是否真的重编（mtime 陷阱） | ✅已修（验证） | 注入/还原各自重建后跑真实 FS | 还原后 `fs-k0-restored` 479 B、与 qemu 相同 |
| F5 `check_tiny_hmon` 基线红会被误判为本件回归 | ✅已修（基线判据） | 证据脚本用 MAIN 源重建 BootROM 对比实际 md5，仅当「唯一 FAIL 且 actual==基线且 expected!=基线」判 KNOWN-RED | `tiny-unit=KNOWN-RED`，305/306 |
| F6 注入改动的可达性（去掉调用必须红） | ✅已修 | 注入后 `if (false && isNode && kernelLoaded) writeBootInfo();` | rc=193、console 0 B、page 全零 |

判决：F1–F6 全部处置并复验；改动仅组件补丁 2 份 + README/changelog + 本任务书，无 spec/契约/qemu/BootROM/semihosting 语义改动；状态 `待验收`。

### 第 1 轮 reviewer 验收（2026-12-03）

**重跑（我的执行，非采信完成区）**：仓库根执行运行期证据目录内的 `run.sh` → `rc=0`、`m20-gem5-017 evidence: PASS`、`grep -c` 现场计数 **33 `[PASS]` / 0 `[FAIL]`**（与完成区「33 top-level PASS」一致）；干净复跑第 1 次同为 `rc=0`、33/0（第 1 次重跑期间我误启重复实例、覆盖了 §1–3 归档日志，属审查侧并发干扰、非交付物缺陷，据实记录重试 1 次；stdout 两次结果逐项相同）。主工作树执行 `run.sh` → `run.sh: refusing to run in the main worktree`、`rc=2`（仓库根判据实跑通过）。

**实测证据（我自己的输出）**
- FS 真跑 `fs.py`：`fs-k0` `rc=125`（max-insts）、console **479 B**、日志无 `GEM5_EXIT_CODE=193`；独立 `cmp` qemu console `rc=0`，两侧 md5 同为 `47755a7e8ab7fc7388fcbafbb92702f2`、各 479 B。
- `--dump-mem` boot-info 页独立解码（不依赖 `check_bootinfo.py`）：len 65536、`0x60` 后非零 0；magic `0x4442494e` / ver `1` / size `0x60` / ram_base `0x20000000000` / ram_size `0x40000000` / kernel_base `0x20000100000` / kernel_size `0x651db0` / initramfs `0x20004000000`+`0` / cmdline `0`+`0` / ptbr `0` / page_size_log2 `16` / hart_id `0` / flags `0x1` ⇒ 与 `contract-linux-boot §4` 及 qemu `dadao_k0_write_boot_info` 的偏移/宽度/大端逐项一致（15 字段 + 页尾全零）。
- 注入（去掉 `writeBootInfo()` 调用）：`rc=193`、`GEM5_EXIT_CODE=193`、console **0 B**、boot-info 页非零字节 **0**；`cp`+md5 还原（`9f6865f0…` 前后相等）+ 重建后回绿：479 B、16 项全 PASS、与 qemu 逐字节相同。红→绿两态均在本次重跑取得。

**代表集与基线红**：`arch-ptw-001/009/013` 3/3 `rc=0`；`check_tiny_hmon` 唯一 FAIL 行 `expected=cabdd2901de795e74df844e2c001a9a6 actual=1802010e6f6a5310fe62abea9e9b7280`（1/306）。我用 **MAIN 源**独立重建 shared BootROM 得 `1802010e6f6a5310fe62abea9e9b7280`（= actual、≠ expected），且 `2f2205f67 m19-fpga-006`（12-03 18:00）改 `tests/ee-tiny/cfx_power_tiny.S` 而 `git show --stat` 不含 `tests/unit/gem5/tiny_hmon/expected.yaml` ⇒ **master 既有红、非本件引入**（finding：建议另记 m19 测试侧）。

**门控（我重跑，rc 均 0）**：`check-patch-tree` = `12 patch set(s), 477 patches OK`、`check-component-changelog` PASS、`check-gem5-decode-harness` rc=0、`check-wuming-cycles` rc=0、`make check-knowledge-refs` rc=0（本记录写入后复跑 rc=0）。

**范围与约束**：`git status --porcelain -uall` 恰 5 文件（本任务书 / `components/gem5/README.md` / `changelog.md` / 2 份 `fs_workload.*.patch`），md5 与验收前快照逐项相同；`spec`/`contracts`/`tests` diff 为 0 行；私有源树 `git status` 0 行、HEAD `9cbdedd` parent `c8222cc`（base+1）；`series` 109 行不变；未提交 git。代码核：写入点在 `initState()` 镜像写入之后、受 `isNode && kernelLoaded` 门控（BootROM-only 不写），Node 几何不符构造期 fatal，注入锚点唯一、两支结果不同（非恒真）。

**判决：Accepted** —— 验收项在我自己的重跑下全部通过，硬约束无违反；`check_tiny_hmon` 既有红按 KNOWN-RED 记 finding，由 m19 侧另行处置。
