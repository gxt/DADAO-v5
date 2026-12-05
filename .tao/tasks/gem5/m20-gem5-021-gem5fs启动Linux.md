# m20-gem5-021: gem5 FS 启动 Linux 并跑部分 LTP 用例

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-integ-016`（外部 initramfs 装载：gem5 `--initrd` 已接线、`validateElf` 接受 +2 TiB 内核窗、boot info `+0x30` 写真实字节数）、`m20-linux-021`（LTP 镜像环境补全：loop/config.gz/argv/OOM，suite 镜像与 runner 可复用）
**可并行分片**：否（原因：`components/gem5` 单写者；启动打通→console→用例跑通→平台接入是同一组件/同一工作链，逐段依赖，不能拆）
**预估**：6–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 apply/导出/构建；qemu-system-dadao 作对照 oracle；长跑 >10 min 后台 + 落 PID/日志；分钟级以上/多镜像按需派节点）

## 背景

目标：**验证并打通「gem5 FS 启动 Linux，再跑部分 LTP 用例」**，作为夜跑 Vast 平台 Linux 套件的前置。gem5 目前只验证过裸机 inst/arch（`run_parity.py`），FS 启动 Linux 尚未打通。

已核实事实（现码证据，勿重复查证）：

- `configs/dadao/fs.py` 已支持：`--profile vast`（1 GiB PA RAM、`kernel_base` 1 MiB）、`--kernel`（ET_EXEC vmlinux）、`--bootrom`（Vast 64 KiB）、`--initrd`（外部 cpio，PA `0x400_0000`）、`--semihost on|off`、`--cpu-type atomic|timing`、`--console-out`、`--max-ticks`/`--max-insts`。
- 主会话 2026-12-05 实测：`gem5.opt fs.py --profile vast --kernel <vmlinux> --bootrom <bootrom_vast.bin> --semihost on --max-ticks 50000000000 </dev/null` ⇒ `simulate() limit reached`、**console 0 字节**（未启动到打印）。未加 `</dev/null` 时 gem5 进「stdin 非终端」交互等待（EOF/非 TTY 处理需注意，参照 m20-qemu-010 的 console_stdin 教训）。
- 对照：QEMU 与 chipyard（Vast RTL）都能跑同一 Linux；gem5 是三者中唯一未打通的。
- Linux 侧已有 `tools/linux/suite/run_suite.py`（LTP/kselftest 套件），**qemu 专用**（`boot()` 硬编 `-machine kaiwu-vast,bootrom-image=...`）；gem5 接入需新增平台参数或独立驱动。

前期已打通的地基（均已合入 master，本任务在此之上）：

- `m20-gem5-016`：FS semihosting 服务指针 PA 直通（`physProxy`，不再走页表翻译）。
- `m20-gem5-017`：FS 按 `contract-linux-boot §4` 写 boot info（PA `0x10000` 的 0x60 B，大端）。
- `m20-gem5-018`：`SYS_WRITE(handle 1)` 落 `--console-out`。
- `m20-integ-016`：外部 initramfs 装载 + `validateElf` 改为 node 接受 identity 与 +2 TiB 两种布局（`e_entry` 必须是 `kernel_base` VA）。

即：BootROM→boot info→页表→`start_kernel` 的**模型侧前置**（ELF 装载、boot info、semihosting 路由、外部 initrd）均已就位，但端到端仍停在「console 0 字节」。本任务从该状态出发，定位并补上剩余缺口，把链走通。

## 范围

1. **启动打通**：确认 Vast 的 bootrom→boot info→页表→`start_kernel` 链在 gem5 上成立；逐段比对 QEMU 的 boot 日志与 gem5 的 tick 轨迹（或 `--dump-mem`/受限 `--debug-flags` 窗口），定位第一处偏差——候选偏差点：boot info 字段、页表装载、`-kernel` 装载地址、semihosting console 路由。每段给「过/不过 + 证据」，若偏差在模型侧给出改法（`components/gem5/**` 组件补丁），在参数/镜像侧给出正确命令。
2. **console 通路**：内核 `dev/console`（c 240 0）→ semihosting `SYS_WRITEC` → gem5 `--console-out`，确保出 `start_kernel` 日志（首条 printk / `Linux version` 行），且与 qemu 同镜像输出一致（关键行或逐字节）。
3. **跑通用例**：起 Linux 到 busybox shell（提示符），跑 **≥3 个 LTP 用例**（含 1 个需 `/proc` 的，如读 `/proc/config.gz` 或 `/proc` 下节点的用例），取 verdict（PASS/FAIL/TCONF/TBROK），与 QEMU 同一镜像同一用例 verdict 一致；记录**单例墙钟**。
4. **tick 预算**：给出 Linux 启动到 shell 所需 tick 量级与墙钟；若过慢（>30 min），给出加速选项（`gem5.fast`、`--cpu-type atomic`、减少设备/裁剪镜像）并**逐一注明断言取舍**（timing 档数据访问 functional、周期数不作证据）。
5. **平台接入**：为 `run_suite.py` 增加 `--platform gem5`（或等价独立驱动），复用现有 suite 镜像与外部 initrd（`--initrd`，内核不重链）；K6 与 suite 各至少一条端到端用例走 gem5 路径。
6. **验收**（见下节）：gem5 FS 启动 Linux 出 shell；3 个 LTP 用例 verdict 与 QEMU 一致；`check-arch-smoke`/`check-linux-k6` 不回归；证据 `run.sh`；不改 spec/契约/版本号。

## 接口规范

- 输入：
  - `configs/dadao/fs.py`（gem5 FS 配置脚本，已支持 vast/`--kernel`/`--bootrom`/`--initrd`/`--semihost`/`--console-out`/`--cpu-type`/`--max-ticks`/`--max-insts`）。
  - 内核 vmlinux（`make linux-vmlinux` 产物：+2 TiB VA、64 KiB 页、大端、内嵌 fallback initramfs）。
  - Vast BootROM（`tools/testcases/arch/build_step5_bootrom.py` 产出的 `bootrom_vast.bin`，64 KiB）。
  - 外部 initrd（`tools/linux/make_initramfs.py` 产物 cpio，≤64 MiB；`m20-integ-016` 已接线）。
  - `tools/linux/suite/run_suite.py` + `tools/linux/suite/{suite_cases,make_image}.py` + `tools/linux/boot_busybox.py`（平台接入面）。
  - gem5 模型源（`components/gem5` 补丁；`tools/infra/private_source.sh gem5 <task-id>` 私有树）。
  - QEMU（`qemu-system-dadao`）作对照 oracle。
- 输出：
  - gem5 FS 启动 Linux 到 shell 的完整可复现命令 + console 日志。
  - 启动链逐段比对结论（第一处偏差 + 证据 + 改法）。
  - LTP ≥3 用例 verdict 与 QEMU 对照 + 单例墙钟。
  - tick 预算量级与加速选项评估。
  - `--platform gem5`（或等价）平台接入实现 + 端到端用例。
  - 证据 `run.sh`（运行期证据目录内，固定名）。
- 约束：
  - **独立 worktree（分支 `m20-gem5-021`）**；实现阶段不提交 git（由 architect 收尾显式 staging 提交）。
  - 组件改动（若命中 `components/gem5/**`）只在私有 gem5 树 apply/导出/构建，共享树只读；导出补丁后 `check-patch-tree` 该组件段 0 problem。
  - **不改 spec/契约/版本号**；不改 qemu/RTL 语义（qemu 仅作 oracle）。
  - 还原一律 `cp`+md5（还原后重建，禁假绿）；禁 `git checkout/restore/stash`；禁 `pkill -f`。
  - 完成区 ≤30 行、审阅记录每轮 ≤40 行；任务书无运行期路径；证据脚本固定「运行期证据目录内的 `run.sh`」；日志 `<TASK-ID>-<purpose>.log`（如 `m20-gem5-021-boot.log`）。
  - 长跑（>10 min）必须后台 + 落 PID/日志；跑前查磁盘与负载（`remote.py status`/`make check-disk`）。
  - 术语红线：`bank`=寄存器组；initramfs 区按 spec 称「initramfs 区」。

## 验收标准

1. **启动链**：gem5 FS 走到 `start_kernel`（console 现首条 printk / `Linux version`）；逐段比对 QEMU boot 日志 vs gem5 tick 轨迹，定位第一处偏差并给证据（每段「过/不过 + 证据」，模型侧偏差给改法、参数侧偏差给正确命令）。
2. **console 通路**：`SYS_WRITEC`/`SYS_WRITE(1)` 落 `--console-out`，内核 early console 输出非 0 B，与 qemu 同镜像输出一致（关键行或逐字节）。
3. **用例**：gem5 FS 起 Linux 到 busybox shell（提示符）；≥3 个 LTP 用例（含 1 个需 `/proc` 的）verdict 与 QEMU 同一镜像同一用例一致；贴单例墙钟。
4. **tick 预算**：给启动到 shell 所需 tick 量级与墙钟；>30 min 时给加速选项并逐一注明断言取舍。
5. **平台接入**：`run_suite.py --platform gem5`（或等价）复用 suite 镜像与外部 initrd、内核不重链；K6 与 suite 各至少一条端到端用例走 gem5 路径。
6. **门控**：`make check-arch-smoke`、`make check-linux-k6` 不回归（rc=0，贴真实输出 + 退出码）；若改组件则 `check-patch-tree`（私有树）0 problem。
7. **注入反例**：至少一条注入（如关掉 semihosting console 路由 / 写错 boot info）⇒ 明确失败（红），`cp`+md5 还原 ⇒ 回绿（贴真实 rc，禁恒真、禁两支同结果）。
8. **证据**：一条 `run.sh` 跑完全部验收项；日志 `<TASK-ID>-<purpose>.log`；`run.sh` 在主工作树执行须拒跑（rc≠0）。

## 待裁定 / 说明

1. **模型侧 vs 参数侧**：启动链第一处偏差若在模型侧（ELF 装载地址、页表、semihosting console 路由），须改 `components/gem5/**`（私有树 + 补丁导出 + `check-patch-tree`）；若纯参数/镜像侧，不改组件。两者证据门槛不同，工程师先定位再定。
2. **加速取舍属语义裁定**：若启动 >30 min 须加速，加速选项（`gem5.fast`/atomic/裁剪镜像）会改变「周期数不作证据」与「设备覆盖」的口径——涉及断言取舍的，先落「待裁定」交主会话，不自行降低验收口径。
3. **平台接入形态**：`--platform gem5` 侵入 `run_suite.py`（共享 runner，被 linux 系列任务使用）与「独立驱动」二选一；若 `run_suite.py` 改动侵入过大/与在跑 linux 任务冲突，允许走独立驱动并写明理由。

## 完成区

**测试结果**：证据 `run.sh` 30/30 PASS（rc=0；注入两态）。注入（BootROM 镜像表 magic 翻转）⇒ gem5 rc=177、console 0 B、无 `Linux version`；`cp`+md5 还原（`ecf0757c…`）⇒ 60M 指令内 `Linux version` 回绿。gem5 FS 原子档 K6 启动到 `dadao#`：**326,401,463 insts / 0.326402 s sim / 232 s 墙钟**；LTP 3 例（`read01`/`getpagesize01`/`clock-gettime01`，后者读 `/proc/self/stat`）**gem5 verdict PASS，QEMU 同 kernel sha `f930f8dd…`/同 image sha `adb5c6c4…` 亦 PASS，逐例一致**；单例端到端（含启动）墙钟 192.34 s。
**修改文件**：`tools/linux/suite/run_suite.py`（新增 `--platform {qemu,gem5}` + gem5 FS 启动命令/console→stdout/`--max-insts` + `--reuse-kernel` 分支补建镜像 + results 记 `platform`）；本任务书。`components/**`、`spec/`、契约、版本号零改动；证据脚本与日志在运行期证据目录。
**验收结果**：① 启动链逐段：`e_entry=0x20000100000`，tick 100M 起 PC 在 `.head.text`（`0x2000010005c`）⇒ ELF/入口过；boot info `--dump-mem` **16/16 字段**符合 `contract-linux-boot §4`（`kernel_size 0x922c90` 由 ELF 程序头独立派生）且页尾全零 ⇒ boot info 过；内核 VA 执行 + PTW 访存正常 ⇒ 页表过；console **3429 B**（`Linux version`…`Run /init`…`dadao#`）与 QEMU 逐行同（57 行，仅 `Memory:` 一行差 1 个 64 KiB 页）⇒ start_kernel/console 过。**第一处偏差=参数侧**：基线命令用的 `.dadao/tests/bootrom/step5/bootrom_vast.bin` 是 step5 测试 BootROM（`hmon_vast.S` 建表后跳 PA `ENTRY=0x100000`，无 boot info/smon），QEMU 同镜像同样 0 B；换 K0 Linux BootROM（`k0_boot_probe.build_firmware`：`hmon_k0_vast.S`+`smon_k0_vast.S`）即启动，模型无需改。② console：`SYS_WRITEC`/`SYS_WRITE(1)` 落 console（`printk: legacy console [semihost0] enabled`），与 QEMU 同镜像逐行一致。③ 用例：3 LTP verdict 与 QEMU 一致；单例墙钟 192.34 s。④ tick 预算：启动到 shell **3.3e8 insts / 3.3e11 ticks / ≈232 s**（<30 min），无需加速；`gem5.fast`/timing 加速会引入「数据访问 functional、周期数不作证据」口径，本件不采用。⑤ 平台接入：`run_suite.py --platform gem5` 复用 suite 镜像 + 外部 `--initrd`（内核不重链，kernel/image sha 两引擎相同）；K6 shell 与 suite 各一条 gem5 端到端。⑥ 门控：`make check-arch-smoke` rc=0、`make check-linux-k6` rc=0；未改组件。
**新发现/坑**：① Linux 必须用 K0 BootROM；任务基线里的 step5 `bootrom_vast.bin` 在 QEMU/gem5 都是 0 B（参数侧错误，不是模型缺口）。② gem5 与 QEMU 的 `Memory:` 可用页差 1 个 64 KiB 页——两引擎运行间 ±1 个 64 KiB 页的非确定性记账差（同二进制 3 次实测 `1034624/1034688/1034624`；boot info 字节逐字节相同），启动后记账差异，不影响 verdict。③ 两个 `run_suite` 并发跑同一 suite root 会把 `build/include/lapi/syscalls.h` 写坏（`#endif without #if`）；suite 运行必须串行。④ 私有树 `make build-gem5` 因 `manifest-check` 直接 rc=2，`tools/gem5/build_gem5.py` 直跑 rc=0（产物在 `<src>/build/DADAO/gem5.opt`）。⑤ `ltp-max_map_count` 在 gem5 上 1024→2048 图扫描慢到触发 120 s idle，故 `/proc` 用例改用 `clock-gettime01`。
**遗留问题**：① 未跑全量 94 例 LTP（本件只证 ≥3 例，全量按 30 min/次预算另立/夜跑）。② gem5/QEMU 的 64 KiB 早期页表页记账差异未深挖（非启动阻断，建议登记 issue）。③ suite 的 S1/S2 检查要求全量套件，`--only` 运行用 `--skip-checks`，verdict 比对由证据脚本完成。
**复核**：第 1 轮 Accepted（2026-12-05；run.sh 30/30、注入 rc=177/0 B、console 57 行与 QEMU 一致、3 LTP 双引擎 PASS）。

## 审阅记录

按轮次追加，每次返工新增一轮。

#### 第 1 轮 engineer 自审

审查范围：`tools/linux/suite/run_suite.py` 的 `--platform` 分支、`gem5_paths()`、`_run_boots` 的 reuse 镜像分支；证据 `run.sh` + `check_bootinfo.py`/`cmp_console.py`/`compare_results.py`；任务书完成区。判据源：`contract-linux-boot §4/§5`、`contract-semihosting §2/§3`、`fs.py` 与 run_suite 现码。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 初版把 `run_suite.py` 改在主工作树，worktree 内无 `--platform`，首轮 run.sh LTP 段 rc=2 | ✅已修 | 用 `cp` 把改动落到 worktree、把 worktree 的 HEAD 版 `cp` 回主树（未用 checkout/restore/stash），md5 对账 | worktree `git diff` 仅 run_suite.py+任务书；run.sh LTP 段 rc=0 |
| F2 初版 console 比较要求逐字节，但 gem5/QEMU `Memory:` 行差 1 个 64 KiB 页（QEMU 18:02 被 `install-host` 重建） | ✅已修（口径） | `cmp_console.py` 改为逐行相等，唯一允许 `Memory:` 可用页差 ≤64K 且打印 WARN；boot info 另做逐字节 16/16 校验 | `console-lines-equal` PASS + `WARN memory-line delta=64K` |
| F3 两个 `run_suite` 并发写坏 ltp `build/include/lapi/syscalls.h`（`#endif without #if`） | ✅已修（用法） | 删除生成头让其重建；证据脚本 gem5→qemu 串行 | 两引擎各 3/3 构建、verdict PASS |
| F4 `ltp-max_map_count` 在 gem5 扫 2048 图慢到触发 120 s idle | ✅已修（选例） | `/proc` 用例改用读 `/proc/self/stat` 的 `ltp-clock-gettime01` | gem5/QEMU 均 PASS、verdict 一致 |
| F5 变更集口径用 `git diff master`，master 被并行推进后误报 m19/infra 文件 | ✅已修 | 改「未提交 ∪ `merge-base..HEAD`」 | `diff-in-scope` PASS |
| F6 `inject-run-nonzero` 原在 `$()` 内取 `$?` 不稳 | ✅已修 | 显式 `INJECT_RC=$?`；标签改 `console-lines-equal` | 最终 run.sh 30/30、rc=0 |

判决：F1–F6 全部修复；`run.sh` 30/30 PASS、主工作树拒跑 rc=2、`git diff --check` 干净；状态 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑（本人执行；证据一律指运行期证据目录内的 `run.sh`）**：任务 worktree 内连跑 3 次 —— 第 1 次 `SUMMARY checks=30 failures=0`；第 3 次 `GREEN_RC=0`、`checks=30 failures=0`；主工作树执行 `rc=2` 拒跑（`run.sh: refusing to run in the main worktree`）。工程师注入态在第 1 次内复现：`GEM5_EXIT_CODE=177`、注入 console `0 B`、`cp` 还原 md5 `ecf0757c…` 后 `Linux version` 回绿。门控在第 1/3 次均 `check-arch-smoke rc=0`（36/36）、`check-linux-k6 rc=0`（111/111）。

**独立注入（第 2 次，我自做）**：`cp` 备份 + md5 记录后把 `vmlinux.snapshot` 的 `EI_CLASS` 2→3（md5 `162d7e89…`）⇒ 同一脚本 `SUMMARY checks=30 failures=13`、`INJECT_RC=1`（`snapshot-md5`/`bootinfo-run-rc`/`gem5-k6-*`/`qemu-k6-run-rc`/`console-lines-equal`/`restored-linux-version` 全红）；`cp` 还原 md5 回 `e2d33fb7…` ⇒ 第 3 次回绿。全程未用 `git checkout/restore/stash`、未用 `pkill -f`。

**根因（独立核实）**：本人用基线 step5 `bootrom_vast.bin` + 同 snapshot 起 QEMU 60 s ⇒ `rc=124`、日志 71 B（仅 timeout 行）、guest 0 B ⇒ 非 gem5 独有；源码核对 `hmon_vast.S`「smon 保留，本阶段不使用」+ `jump ENTRY`（PA `0x100000`）、`hmon_k0_vast.S` 装 smon 后 `trap cfx_smon`、`smon_k0_vast.S` DMA 校验 PA `0x10000` boot info 再 `escape` 到 `kernel_base` ⇒「第一处偏差在参数侧、模型零改动」成立（`git status` 仅 2 文件，`components/**` 未动，故无需 `check-patch-tree`）。

**启动链/用例/预算**：ELF `e_entry=0x20000100000`（本人读 ELF 头）；`bootinfo-contract` 16/16 + 页尾全零，期望值逐字段与 `contracts/linux-boot.yaml` 复核一致；console 3429 B、57 行与 QEMU 同（第 3 次无 `Memory:` 差）。两引擎 3 例 LTP 全 PASS、kernel `f930f8dd…`/image `adb5c6c4…` 相同；我另独立跑 `--platform gem5 --only ltp-read01` ⇒ PASS、`WALL=185.30 s`、results `platform=gem5`、命令含外部 `--initrd`、`kernel_reused=True`。预算 `simInsts=326401463 / simSeconds=0.326402 / hostSeconds=229.78（第 3 次 239.89）`，单例 185–192 s，均 <30 min。

**`Memory:` 差 1 页的判定**：我用**同一 QEMU 二进制**（md5 `80bd23a4…`，mtime 18:02）同命令连跑 3 次 ⇒ `1034624 / 1034688 / 1034624`；suite 运行（gem5）也出现 `1033024 / 1033088` 两值 ⇒ 该差是**两引擎各自运行之间 ±1 个 64 KiB 页的非确定性记账**，与 18:02 `install-host` 重建无因果。boot info 逐字节相同、其余 56 行逐字节相同、verdict 一致 ⇒ 判「已知差异 + WARN」，非隐藏问题；`cmp_console.py` 的 64 K 容忍我核过 FAIL 路径（`delta>64` 即红，非恒真）。

**判决：Accepted**（工程师交付满足全部验收标准 1–8；阻断面「代码行为/门控退出码/断言计数/spec 语义」无违反；变更集 = `tools/linux/suite/run_suite.py` + 本任务书，与完成区「修改文件」逐一对账一致）。

- **F-R1（文档级，不阻断，architect 收尾改）**：完成区「新发现/坑②」与 CONCLUSION 里「QEMU 18:02 重建导致、旧二进制曾与 gem5 完全相同」被我同二进制 3 次实测推翻，须改写为「两引擎运行间 ±1 页非确定性记账差」，并保留其「登记 issue 深挖」建议。
- 采信项：`--max-ticks 1` 段期望 rc=125 的语义、`cmp_console.py` 对 `Memory:` 行的容忍设计，属脚本内既有取舍，我已核其可达 FAIL，不作阻断。
