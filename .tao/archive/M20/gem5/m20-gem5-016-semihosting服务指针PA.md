# m20-gem5-016: gem5 FS semihosting 服务指针当 VA 走页表翻译（ISS-m20-120）

**模块**：gem5
**项目里程碑**：M20
**依赖**：无（`components/gem5` 单写者；016 先行，017/018 串行 stacked）
**可并行分片**：否（`components/gem5` 单写者，与 `m20-gem5-017`/`m20-gem5-018` 串行）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min；组件 semihosting 改动 + 三路径回归）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + qemu/RTL 对照 oracle）

## 背景（ISS-m20-120，P2）

gem5 FS semihosting 把服务指针当 **VA** 走 `TranslatingPortProxy`，违反 `contract-semihosting §2`「指针一律为物理地址（PA）、实现不得经页表翻译」。

- 现码：`src/arch/dadao/semihosting.hh` `portProxyImpl` 固定 `new TranslatingPortProxy(tc)`；`semihosting.cc` `callConsoleWriteC` 等经 `portProxy(tc).read<...>(arg.addr)` 读参数块（issue 引 `semihosting.cc:106`）。
- 证据：guest `arch/dadao/kernel/early_console.c` 按契约传 `DADAO_SEMIHOST_PA`；faithful PA 镜像 + `--k0-bootinfo` 首条 `SYS_WRITEC` 即 `src/mem/port_proxy.hh` 报 `fatal readBlob(...) failed`、console 0 B；同 vmlinux+BootROM 在 qemu 跑到 shell（oracle）⇒ 偏差在 gem5 侧。

## 范围

1. FS workload（Kaiwu-Vast/Tiny）下 `portProxyImpl` 返回 `system->physProxy`（PA 直通、不经页表）；SE 保留 `TranslatingPortProxy`（guest 传 VA）。即 `portProxyImpl` 内先判 `dynamic_cast<FsWorkload *>(tc->getSystemPtr()->workload)`，命中则返回 `tc->getSystemPtr()->physProxy`，否则走现有 `TranslatingPortProxy`（需补 `sim/system.hh` include）。
2. `SYS_EXIT` 参数块、`SYS_WRITEC`/`SYS_WRITE0`/`SYS_WRITE` 等**全部**经 `portProxy` 的服务一并回归（均改走 PA）；`SYS_READC` 无内存访问（`std::cin`）。
3. 不改 `contract-semihosting`、不改 qemu/RTL；SE 语义不变。

## 验收

1. gem5 FS（vast/tiny）首条 `SYS_WRITEC` 不再 `fatal readBlob`，console 非 0 B；与 qemu 同镜像输出一致（oracle）。
2. SE 路径仍走 `TranslatingPortProxy`（不回归）。
3. `check-patch-tree`（私有树）gem5 段 0 problem；私有树 base+1、`make_patch` 导出（如需）；不提交 git；证据 `run.sh`；完成区 ≤30 行。
4. 注入：回退 `portProxyImpl` 到 VA 翻译（`TranslatingPortProxy`）⇒ FS 首条 `SYS_WRITEC` 复现 `fatal readBlob`（红）；`cp`+md5 还原 ⇒ 绿（贴真实 rc）。

## 约束

独立 worktree（分支 `m20-gem5-016`，从本批 master 起；与 017/018 串行 stacked）；私有 gem5 树（`tools/infra/private_source.sh gem5 <task-id>`）；`cp`+md5 还原；不写共享源树；不提交 git；证据脚本固定名 `run.sh` 于运行期证据目录；新 issue 号段 `ISS-m20-620`–`629`（派单口径）。

## 完成区

**测试结果**：`run.sh` rc=0（含两轮注入）。FS PA 探针 4/4（rc∈{0,125}、无 `readBlob`、console 479 B，与 qemu 同快照输出逐字节相同）；SE VA 探针 4/4（rc=0、console `53 45 0a`、`GEM5_EXIT_CAUSE=semi:ADP_Stopped_ApplicationExit`）；qemu oracle 2/2；门控 6/6（`check_decode` 263/391、`check-wuming-cycles`、`check-patch-tree` 12 组 475 patch 0 problem、`check-component-changelog`、`tiny-unit` 306 checks/64 records；`check-gem5-decode` 的 `cfx_alloc.inc` drift = master 既有 KNOWN-RED，与共享树逐行相同）；FS 代表集 3/3（`arch-ptw-001/009/013` gem5 rc=0）。注入 A（FS 回 VA 翻译）⇒ rc=1、`readBlob` fatal、console 0 B，`cp`+md5 还原 ⇒ 4/4 回绿；注入 B（SE 也用 `physProxy`）⇒ SE 不服务（console 空），还原回绿。
**修改文件**：`components/gem5/patches/src/arch/dadao/semihosting.hh.patch`（`make_patch.py` 重导出：1 written / 108 unchanged，`series` 109 不变）；`components/gem5/README.md`（semihosting 段 proxy 选择）；`components/gem5/changelog.md`；本任务书；运行期证据目录内 `run.sh` + `se/{se_semi.S,se.lds}` + `fs_k0probe.py`/`make_probe_kernel.py` + 内核快照（运行期，不入 git）。
**验收结果**：私有 gem5 源树 `git status` clean、base+1、`gem5.opt` 重建 rc=0；FS 首条 `SYS_WRITEC` 不再 `readBlob`，console 479 B 与 qemu 逐字节相同；SE 仍走 `TranslatingPortProxy`（注入 B 反证）。PA 直通实现点 = `Semihosting::portProxyImpl`：`dynamic_cast<FsWorkload *>(tc->getSystemPtr()->workload)` 命中 ⇒ `system->physProxy`，否则原 `TranslatingPortProxy`（服务侧仍统一经 `portProxy()`，`SYS_WRITEC`/`SYS_WRITE0`/参数块/`SYS_EXIT` 同路径）。
**新发现/坑**：① FS 的十个核内 SRAM 在 gem5 FS 是真实 `SimpleMemory` 区间（`fs.py::memory_regions`），故 `physProxy` 能读 mode-SRAM 指针——这是 PA 直通不破坏 `tests/arch` 载体的前提；② `gen_decode_table.py --check` 对工作树外私有源抛 `ValueError: relative_to`（与 ISS-m20-461 同类、另一脚本），证据脚本以主工作树副本绕行；③ `check-gem5-decode` 的 `cfx_alloc.inc` drift 在 master/私有树同样红（KNOWN-RED，非本件引入）；④ 010 的内核快照早于 0.8.2 cfx 重排，qemu/gem5 都停在 `K1 ptw pre`（与 semihosting 无关），且其旧 BootROM 与当前布局不兼容（旧 BootROM 无输出挂死）——绿判据用「与 qemu 逐字节相同 + 无 `readBlob`」；⑤ SE 的 `--semihost on` 只在 `--cpu-type timing` 生效（`se.py:292`），SE 探针必须带 `--cycle-table`。
**遗留问题**：① 建议登记 `ISS-m20-62x`：`gen_decode_table.py --check` 私有源 `relative_to` 崩溃；② 建议登记 `ISS-m20-62x`：`check-gem5-decode` 的 `cfx_alloc.inc` drift（master 既有红）；③ 真实 Linux K0→shell 端到端回绿仍依赖 `m20-gem5-017`（boot info）与更新的内核快照，本件只证到 early-printk 段与 qemu 一致；④ FS timing 档未单测 PA 直通（atomic 已证；`physProxy` 与 `mem_mode` 无关）。
**复核**：第 1 轮 Accepted（2026-12-03；54 PASS、FS/qemu 479 B 逐字节、独立注入 4 FAIL/还原绿）

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 PA 直通后 Vast mode-SRAM 指针（arch 载体 EXIT_BLOCK = hmon/umon base+0x30）可能读不到 | ✅不修（设计确认） | 无（确认 FS `memory_regions` 把十个 SRAM 注册为 SimpleMemory，`physProxy` 可达） | `arch-ptw-001/009/013` 私有构建 rc=0；`tiny-unit` 306/64 |
| F2 「SE 保留翻译」缺可证伪路径 | ✅已修（加注入 B） | `run.sh` 注入 B：条件改 `if (system != nullptr)` ⇒ SE 也用 physProxy | SE console 由 `53 45 0a` 变空；`cp`+md5 还原回绿 |
| F3 `gen_decode_table.py --check` 对私有源崩溃 | ✅已修（绕行 + 基线判据） | `run.sh` 改用主工作树副本；drift 与共享树逐行比对 | `check-gem5-decode-table` = KNOWN-RED identical（1 item） |
| F4 010 快照/旧 BootROM 与当前 0.8.2 布局不兼容 | ✅已修 | `run.sh` 用当前工具重建 BootROM；绿判据改「与 qemu console 逐字节相同」 | gem5 与 qemu 均 479 B 且 `cmp` 相同；旧 BootROM 无输出（已弃用） |
| F5 绿态 rc=125（max-insts）易被误读为失败 | ✅已修（判据显式） | `fs_check` 记 0\|125 为 ok，EXITS 保留原始 rc | `fs-pa-probe=125`，其余断言全绿 |
| F6 `portProxyImpl` 的静态 proxy 复用 | ✅不修（既有行为） | 无（FS 分支不建静态；SE 语义不变） | SE 探针 + 注入 B 双向 |
| F7 README 仍写「`TranslatingPortProxy` 取参数块」 | ✅已修 | `components/gem5/README.md` semihosting 段同步 proxy 选择 | 文档一致性；`check-knowledge-refs` 另跑 |

判决：F1–F7 全部处置并复验；`components/**` 仅 3 文件改动（补丁 + README + changelog），无 spec/契约/qemu/RTL 改动；状态 `待验收`。

### 第 1 轮 reviewer 验收

**重跑（reviewer 自己的命令与真实输出，17:38–18:02）**
1. 仓库根执行运行期证据目录内的 `run.sh`（含注入 A/B）⇒ `RUN_RC=0`、`54 [PASS] / 0 [FAIL]`、末行 `m20-gem5-016 evidence: PASS`；与 engineer 留档的 `run-full.log` 逐行 `diff` 仅差头尾时间戳与 `gem5.opt` md5（同 737617232 B，构建非确定性）。
2. FS：`fs-pa-probe=125`（rc∈{0,125}、无 `readBlob`、console **479 B**）；qemu `rc=124`（timeout 有界）console **479 B**；`[PASS] qemu-oracle -- gem5 console == qemu console (479 B)`，即 `cmp` 逐字节相同。
3. SE：`se-va-probe=0`、console `53450a`（`SE\n`）、`GEM5_EXIT_CAUSE=semi:ADP_Stopped_ApplicationExit`；`arch-ptw-001/009/013=0`；`tiny-unit=0`（306 checks / 64 records）。
4. 门控真实 rc：`check_decode` rc=0（`positive 263/263, negative 391/391, failures 0`）、`check-wuming-cycles=0`、`check-component-changelog=0`（PASS）、`check-patch-tree=0`（`12 patch set(s), 475 patches OK`）、`make check-knowledge-refs` rc=0。
5. `check-gem5-decode` KNOWN-RED 独立复核：主树脚本对私有源 / 共享源各跑 `gen_decode_table.py --check` ⇒ **两边 rc=1、唯一 stale 项同为 `src/arch/dadao/exec/cfx_alloc.inc`**，该文件两树 md5 同 `035fd3e4…`，共享树 clean 且同 base ⇒ master 既有红，非本件引入。
6. **reviewer 独立注入**（整块删掉 PA 分支，文本与脚本 A/B 均不同）：`md5 06098444… → d660f796…`，`run.sh --no-inject` ⇒ **rc=1、4 项 FAIL**（`fs-pa-probe-rc actual=bad rc=1`、`no-readblob actual=yes`、`console-bytes 0 B`、`check-patch-tree 2 problem(s)`）；`cp`+md5 还原 ⇒ `06098444…` 相等，再跑 ⇒ **rc=0、`evidence: PASS`**。
7. 仓库根判据：在主工作树执行同一脚本 ⇒ `run.sh: refusing to run in the main worktree`、**rc=2**。
8. 补丁一致性：`semihosting.hh.patch` 应用到空树后与私有源 md5 同 `06098444…`。

**约束核验**
- 范围：`master...HEAD` 恰 4 文件（本任务书 / README / changelog / `semihosting.hh.patch`），无 spec/契约/qemu/chipyard、无未跟踪残留；私有源 `git status` clean，`1520bf6` = base `c8222cc` + 1；改前/改后快照 4 文件 md5 逐一对账相等。
- 实现：FS（`DadaoFsWorkload`）→ `system->physProxy`，SE（`DadaoSEWorkload`）→ `TranslatingPortProxy`；`fs_machine.hh` 仅前向声明故 `fs_workload.hh` 必需、`sim/system.hh` 提供 `physProxy`，include 最小；WRITEC/WRITE0/ELAPSED 走 `portProxy(tc)`，共享层 13 处与 `StateBase::get`（rb16 参数块）同走该路径 ⇒ 各服务指针统一。
- 还原：全程 `cp`+md5；未用 `git checkout/restore/stash`、未用 `pkill -f`、未动 `m20-infra-024` 的 worktree。

**finding（非阻断，文档级）**：changelog 与本任务书沿用 ISS-m20-120 的「`SYS_READC` scratch 槽」措辞，但 `contract-semihosting §3` 定 `SYS_READC` **无参数**、共享层实现读 `std::cin` 不碰内存 ⇒ 无该槽可回归。建议 architect 收尾时删该短语或改为「`SYS_READC` 无内存访问」。

**并发**：17:32:15 architect 将本件提交为 `fab5763de`（较开工快照仅多一行 `**复核**：待第 1 轮 reviewer`，4 文件其余内容不变，md5 对账一致）。

**判决：Accepted**
