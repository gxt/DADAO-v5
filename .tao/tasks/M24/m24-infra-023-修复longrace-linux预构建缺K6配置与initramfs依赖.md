# m24-infra-023: 修复 longrace Linux 预构建缺 K6 配置与 initramfs 依赖

**模块**：infra
**项目里程碑**：M24
**依赖**：无（独立修复；不依赖其它组件分支）
**可并行分片**：否（改 longrace 预构建命令与工具自检）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

2026-12-18 第二次 `make longrace`（报告目录 `2026-12-18-08`，rc=2，`BUDGET_OVER`，总墙钟 40097 s > 28800 s）出现 2 个红成员：

- `vast-qemu-system:kselftest`：10/10 例 `MISSING`；
- `vast-qemu-system:ltp`：30 例 `MISSING`，64 例 `NOT-APPLICABLE`（5 节点缺 ltp 树，合法 NA）。

抽查节点侧用例日志与结果 JSON：内核正常启动后打印 `K4 done: semihosting SYS_EXIT(0) at the K4 boundary ... (no initramfs)` 即退出，guest 未跑 `/init`/suite，因而每例 `status=missing`/`verdict=MISSING`；`run_suite.py --reuse-kernel --skip-checks` 仍返 PASS（未校验内核是否 K6 镜像）。根因是运行前刷新私有 Linux 构建时 `make_defconfig.py` 未施加 suite 需要的配置片（`CONFIG_DADAO_K6_SHELL=y`，及 `config_pins`/`CONFIG_TMPFS=y`），生成的是 K4 边界内核。另：`tdd/tools/longrace_matrix.py` 的 `linux-vmlinux` 预构建命令同样只调 `make_defconfig.py` 未带 K6 配置片，后续 `--prebuild` 会复现同一红；当时私有树 `make_initramfs.py` 因私有 musl 软链缺 `obj/include/bits/syscall.h` 返 rc=2，靠手工修软链/借用工作区头才通过，未固化进流程。

本红项属 2026-12-18 longrace 夜间红，按 `AGENTS.md` §4 当日立任务修复。

## 目标 / 范围

1. 先写/跑可失败复现：在隔离私有根（不复用当前手工修好的产物）按 `tdd/tools/longrace_matrix.py` 的 `linux-vmlinux` 预构建路径构建内核，断言产物 `.config`/运行结果为 K6 suite 镜像（`CONFIG_DADAO_K6_SHELL=y`、`CONFIG_TMPFS=y`、`config_pins` 关闭项、`CONFIG_INITRAMFS_SOURCE` 指向 initramfs cpio）；现状应因 `CONFIG_DADAO_K6_SHELL` 未设置而失败；同时验证 `make_initramfs.py` 在私有根不依赖手工软链。
2. 修复预构建/刷新路径：
   - `tdd/tools/longrace_matrix.py` `linux-vmlinux` 命令施加与 `kernel/tools/linux/suite/run_suite.py` 同一套 K6 suite 配置片（单一真源 `kernel/tools/linux/suite/suite_config.py` 的 `CONFIG_PINS` / `SUITE_SHELL_LINE` / `SUITE_TMPFS_LINE` / `suite_config_lines`；`make_defconfig --suite-k6` 复用同一真源，避免两处漂移）；
   - 修复私有根 initramfs 构建的 musl 头依赖：`make_initramfs.py` 在隔离根内按 musl 自身 Makefile 规则从 `.in` 生成 `bits/alltypes.h` 与 `bits/syscall.h` 到 initramfs 暂存目录的私有 `musl-include/`，不写 musl 源树、不手工补软链；仅有源树无库时只读复用已安装 sysroot 的 `crt1.o`/`libc.a`；
   - 在预构建/产物检查处对 vmlinux 增加 K6 能力校验（如检查配置或拒绝非 K6 镜像），使「K4 内核 + `--reuse-kernel`」不能再静默产出全 `MISSING` 并让 `run_suite` 误报 PASS。
3. 回归：在隔离根重建 linux-vmlinux + initramfs，确认配置与运行期（QEMU 启动到 suite/`/init`）正确；用 longrace 的 `--reuse-kernel` 单例路径跑至少 1 个 `kselftest` 与 1 个 `ltp` 用例（含节点共享树路径），结果为真实 PASS 而非 `MISSING`；若需同步节点产物，先核节点资源与 `sync_node_artifacts`，遵守写者互斥，不干扰其它任务。5 节点缺 ltp 树保持合法 `NOT-APPLICABLE`，不在本任务造树。
4. 测试与门控：为新增配置/自检补可达 FAIL 自测（注入缺 K6 配置片 ⇒ 失败；`cp`+md5 还原回绿）；跑 `tdd/tools/longrace.py --self-test`（或既有等价自测入口）、`check-manifests-guard`/`check-knowledge-refs`/`check-dirs`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集=未提交∪`$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」。

## 验收标准

1. `linux-vmlinux` 预构建/刷新在隔离私有根内一次产出 K6 suite 内核（含 `CONFIG_DADAO_K6_SHELL=y` 与 initramfs），不依赖手工补软链；非 K6 内核不再能被 `--reuse-kernel` 路径静默当成可用镜像。
2. 至少 1 个 kselftest + 1 个 ltp 单例经 longrace `--reuse-kernel` 路径真实 PASS（非 `MISSING`），与 root-cause 复现形成「修前 MISSING → 修后 PASS」。
3. 新增自测可失败可回绿；相关门控 rc=0；证据脚本符合可达 FAIL/主工作树拒绝/变更集口径。
4. 不修改其它组件实现与既有测试判据；不升 spec/contracts/组件版本号；不 commit/push；完成区符合格式。

## 约束

- 允许改：`tdd/tools/longrace_matrix.py`、`tdd/tools/longrace.py`（仅必要校验/自测）、`kernel/tools/linux/make_defconfig.py`、`kernel/tools/linux/make_vmlinux.py`、`kernel/tools/linux/suite/suite_config.py`（新增，配置片单一真源）、`kernel/tools/linux/suite/build_suite.py`、`kernel/tools/linux/suite/run_suite.py`、`kernel/tests/unit/linux/check_config_pins.py`（递归扫描与静态求值扩展，不改既有关卡语义）、`userland/images/minifs/make_initramfs.py`（musl 头自生成与库定位）、必要测试/清单/任务书；不改内核功能实现/RTL/组件补丁/测试用例语义；不改 longrace 超时/预算口径。
- 不写共享源树/构建树；需要重建产物时用隔离私有根并在任务结束清理自建私有根；临时目录按 `AGENTS.md` §8；注释遵循 `AGENTS.md` §9，不写任务号/日期。

## 完成区

**测试结果**：证据脚本（运行期证据目录内的 `run.sh`，默认+注入、主工作树拒绝 rc=2、变更集 10 文件）64/64 通过；`suite_config --self-test` 6/6；`longrace --self-test` 52/52；`check-config-pins` 124/124（23 切片脚本 / 23 符号 / 35 镜像）且 `--self-test` 6/6；`check-writer-guards` 35/35；`check-manifests-guard`/`check-dirs`/`check-task-number-refs`/`check-milestone-residue`/`check-knowledge-refs`/`check-run-artifacts` 均 rc=0；`make -k check` rc=2，红项均为非本任务改动范围：`check-isa-coverage` 2 项、`check-cfx-aliases` line 96（`DADAO-12:465/464`）、`check-temp-dirs` 5 项陈旧他任务临时目录、`check-patch-tree` 12 problem（qemu/gem5/musl 共享源树补丁漂移）、`check-milestones-fresh` 5 项他任务 worktree 在待开始（m24-chipyard-007/m24-gem5-010/m24-infra-021/m24-spec-008/m24-testcases-016）；其余 L1 目标全绿。
**修改文件**：`kernel/tests/unit/linux/check_config_pins.py`、`kernel/tools/linux/make_defconfig.py`、`kernel/tools/linux/make_vmlinux.py`、`kernel/tools/linux/suite/build_suite.py`、`kernel/tools/linux/suite/run_suite.py`、`kernel/tools/linux/suite/suite_config.py`（新增）、`tdd/tools/longrace.py`、`tdd/tools/longrace_matrix.py`、`userland/images/minifs/make_initramfs.py`、本任务书。
**验收结果**：R1：`private_source.sh musl` 干净私有源树（无预生成头/无软链/无 `obj`）上 initramfs rc=0，`make_initramfs.py` 按 musl 规则从 `.in` 生成 `bits/alltypes.h`、`bits/syscall.h` 到 initramfs 暂存目录 `musl-include/`，源树 `git status` 干净；删 `syscall.h.in` 红→`cp`+md5 还原自生成回绿；已安装 sysroot 副本删预生成 `bits/syscall.h` 仍由 `.in` 自生成绿。R2：`check-config-pins` 递归扫描 `suite_config`/`run_suite`/`build_suite`（suite_config 验 C2/C3/C4，run_suite 验委托 C2，build_suite 验 C4；错误 pin 值/漏 pin/非法手写 config 行三类独立注入均红→`cp`+md5 还原回绿）。R3：既有 WIP 提交 `d961805f2eb73d458b5077db395161d0bcb83197`（实现）、`b96a4f4cb6b0595bf1d7bdd75db5e51eeb5eb658`（第 1 轮审核记录）、`a858d6cdbe4d04e669a92b8ac5ed1360864fed09`（返工修复）、`05eca6af1ad6800ce22c54d189d41e5eb4ce6687`（第 2 轮审核记录）；当前 HEAD `05eca6af1ad6800ce22c54d189d41e5eb4ce6687`，仅第 2 轮 reviewer 验收记录在工作树未提交。隔离私有根 `--prebuild --only linux-vmlinux` 产出 K6 kernel/initramfs（配置 0 问题、日志序 initramfs→defconfig→K6 校验→vmlinux）；`--reuse-kernel --initrd-mode external` 单例 `mm-map-fixed-noreplace` 与 `ltp-fcntl01` 均 PASS；K4 路径 boot 到 K4 边界经 parser 判 MISSING，`run_suite` 拒绝 rc=2。
**新发现/坑**：① 配置片单一真源是 `suite_config`；`build_suite` 不再保留 `CONFIG_PINS` 导入别名；`check-config-pins` 跨文件识别“切片源模块由调用方 `apply_config_lines` 消费”的委托，调用方未声明 pin 且未委托仍红（未弱化）。② `make_initramfs.py` 只用 musl 源树 `.in` 生成头、写 initramfs 暂存目录（不改源树）；源树无库时只读复用已安装 sysroot 的 `crt1.o`/`libc.a`。③ 证据脚本临时软链仓库镜像目录 `.cache` 供 `private_source.sh` 使用，trap 退出时删除，工作树无残留。④ writer-guard 在私有内核构建根不注册组件写者，遇他任务写者 rc=75 时证据脚本以 `--allow-concurrent` 记录重试。
**遗留问题**：无本任务功能遗留（5 节点缺 ltp 树保持合法 NOT-APPLICABLE，未造树）；`make -k check` 红项均非本任务改动文件，已在测试结果逐行归因。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查改动（`suite_config.py` 切片/校验、`make_defconfig --suite-k6`、`make_vmlinux --require-k6-suite`、`run_suite.validate_kernel_image`、`make_initramfs` musl 头解析、矩阵命令与 longrace 自检），并跑可达 FAIL 注入与还原。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 私有根 musl 仅 install root 头，缺 `obj/include/bits/syscall.h` 且公开头产生 `__errno_location` 触发 imports 白名单失败 | ✅已修 | `make_initramfs.py` 接受两种头位置、改用公开头集合、白名单纳入 `__errno_location` | 证据 F5：缺 header rc=2、`cp`+md5 还原后 PASS；隔离预构建 make_initramfs PASS |
| F2 预构建先 defconfig 后 initramfs ⇒ `CONFIG_INITRAMFS_SOURCE` 为空且缺 K6 切片 | ✅已修 | 矩阵命令重排 initramfs→`make_defconfig --suite-k6`→`make_vmlinux --require-k6-suite`；新增共享 `suite_config` | 证据 B：config_problems=0、日志序通过；`longrace --self-test` 新检查 FAIL→还原回绿 |
| F3 `--reuse-kernel --skip-checks` 对 K4 内核静默 PASS+MISSING | ✅已修 | `run_suite.validate_kernel_image` 在复用入口与 boot 前校验 K6 配置，K4 拒绝 rc=2 | 证据 F3/F4：K4 配置注入红+还原绿；K4 内核 boot 到 K4 边界判 MISSING，run_suite rc=2 |
| F4 边界与注释 | ✅已修 | 自审校正 self-test 还原断言；注释只留契约/非显然事实，无任务号/日期/辩解句 | `suite_config --self-test` 6/6；`git diff --check` rc=0 |

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（reviewer 尚未验收，状态 `待验收`）
**提交**：engineer 文件 8 项 → `d961805f2eb73d458b5077db395161d0bcb83197`（`git rev-parse HEAD` 原样输出）
**文件集对账**：显式 staging 8 源文件（`kernel/tools/linux/make_defconfig.py`、`make_vmlinux.py`、`suite/build_suite.py`、`suite/run_suite.py`、`suite/suite_config.py`（新增）、`tdd/tools/longrace.py`、`tdd/tools/longrace_matrix.py`、`userland/images/minifs/make_initramfs.py`）与完成区「修改文件」8 源文件逐项一致，无漏提/多提/越界/删除/改名；受管目录 `kernel`/`tdd`/`userland` 均 component 型清单（files 登记 0），新增 `suite_config.py` 不在任何 patch_dir，`check_manifests_guard.py` PASS（exit 0），无需登记；finding F1–F4 均「✅已修」且有复验证据，无未处置 finding。

### 第 1 轮 reviewer 验收

**判决：Needs Revision**。证据脚本重跑 36/36 全绿，但有三处阻断 finding（R1–R3），与工程师 F1/F2/F3 的根因声明相反。R1、R2 是我自己复现或实测出来的；R3 来自 `git log`，是提交时序。范围核对、版本号、注释、清单均通过。

**重跑记录**（退出码为本次实测）
- `run.sh` 在任务树执行（22:57:10→23:00:19）：末行 `RESULT: PASS (36 checks / 0 skipped)`，EXIT 文件 = 0。我没跑 `--inject`，只跑了默认调用，它本身就含注入段。
- 同一脚本在主工作树执行：`refusing to run in the main worktree`，exit 2。
- `suite_config.py --self-test` 6/6 rc=0；`longrace.py --self-test` 52/52 rc=0。
- 门控：`check-config-pins` 96/96、`check-writer-guards` 35/35、`check-manifests-guard`、`check-dirs`、`check-task-number-refs --check`、`check-milestone-residue --check`、`check-knowledge-refs` 均 rc=0。
- 单例：`mm-map-fixed-noreplace` 与 `ltp-fcntl01` 经 `--reuse-kernel` 均 verdict=PASS、status=exit、rc=0、reused=true、stop=guest-done；console 有 SUITE START/CASE/DONE，无 K4 done。
- 隔离预构建：`linux-vmlinux` 行 rc=0、status=OK。配置由校验函数判 0 问题；日志序 initramfs→defconfig→K6 校验→vmlinux；`musl` 私有根无 `obj`。

**独立注入与修前复现**（均在独立根，未沿用脚本注入点）
- 删矩阵预构建行的 `--suite-k6`（cp+md5）：longrace self-test 红，rc=1，`[FAIL] linux-vmlinux prebuild applies+checks the K6 suite slice`；还原 md5 相等（f687201dbb30561af27e11e82b43a1bc），回绿。
- 把 `.config` 的 K6_SHELL 改 not set：`validate_kernel_image` 拒绝；还原 md5 相等，回绿。
- 删 musl 公开头 `bits/syscall.h`：initramfs rc≠0，报 `not found`；还原 md5 相等，回绿。
- 基线版（922718ea）的 initramfs 构建器，放进带 `obj/include/bits/alltypes.h`、不带 `syscall.h` 的 musl 树：rc≠0，报 `syscall.h not found`。基线红可复现。

**阻断 finding**
- R1 `make_initramfs.py` 改用公开头视图后，编译依赖生成的 `bits/alltypes.h`，只找得到 `obj/include/bits/syscall.h`，不再补缺生成头。从干净 fetch 的私有根跑该命令，在 `init.o` 编译处失败（8/8 个指向共享 musl 的树有该头，只有因之前有人建过才在）。修正需裁定：构建器从 `.in` 生成所需头，或把该依赖写进构建前置。
- R2 基线 `build_suite.CONFIG_PINS` 是字面量，`check-config-pins` 按静态求值（ISS-470），切片必须由 `config_lines` 派生。钉表移进 `suite_config` 后：它是手写字典，没有 `apply_config_lines` 调用，C3/C4/C5 对它不求值（ISS-470 的口径被绕开）。`build_suite.CONFIG_PINS` 改为 import 的值，静态求值失败。
- R3 工作树已被提交：WIP `d961805f2`、审核记录 `b96a4f4cb`。architect 第 1 轮文件集对账在 `d961805f2` 那行，但 architect 留痕本身未提交。

**文档级 finding（不阻断）**
- D1 完成区写「无手工软链」，未披露：在任务树跑脚本会软链 `.cache`，结束后删掉 `.longrace`，没有清该链；我重跑后任务树无 `.cache`。
- D2 完成区写「复用 `build_suite.CONFIG_PINS` / `SUITE_SHELL_LINE` / `SUITE_TMPFS_LINE`」，实际切片在 `suite_config`，`build_suite` 只 import 了 `CONFIG_PINS`，另两行已删。
- D3 `make_defconfig` 新增 `--suite-k6`，要求先有 cpio；这是 `suite_config` 为单一真源，和矩阵命令重排的同一根因。任务书约束只列了矩阵与 longrace 两个文件。
- D4 `build_suite` 不是 274 项之一，`check-config-pins` 的扫描面只读目录顶层。
- D5 证据脚本的注入段与默认段分开（`phase-inject`），没复用默认段的 tag/目录。

**约束核验**
- 变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=922718ea`）= 完成区「修改文件」，9 项，对得上。
- 版本号未升：`sdd/spec`、`sdd/contracts`、组件 manifest 均不在 diff 里。
- 注释：新增文件无任务号、日期、辩解句。`check_task_number_refs` 只扫白名单外根目录，本次变更集 0 命中。
- 清单：`check-manifests-guard` PASS。

**重跑后的工作树**
- 干净：`git status --porcelain -uall` 0 项；HEAD 仍 `b96a4f4cb`；写前任务书 md5 `90eab4b3778411ffa9c70af705d8d4f0`。
- 只改了任务书（末次编辑后 md5 `d84601ec30253a71e28212cb4eb8dac4`）。写后重跑 `check-knowledge-refs` rc=0。
- 我自建的根都清掉（重跑脚本自己清了 `.longrace`）。

### 第 2 轮 engineer 自审

按 reviewer 第 1 轮 Needs Revision 逐项返工并自主逐行复查；运行期证据目录内的 `run.sh` 默认+注入 64/64 rc=0。R3：既有 WIP 提交 `d961805f2eb73d458b5077db395161d0bcb83197`（实现）、`b96a4f4cb6b0595bf1d7bdd75db5e51eeb5eb658`（第 1 轮审核记录）；本轮改动工作树未提交（HEAD 仍 `b96a4f4cb6b0595bf1d7bdd75db5e51eeb5eb658`）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| R1 initramfs 依赖预生成 musl 头/手工补链 | ✅已修 | `make_initramfs.py` 新增 `_prepare_musl_headers`（mkalltypes.sed + syscall.h.in 规则生成到 initramfs 暂存 `musl-include/`）与 `_musl_lib_dir`（源树无库时只读复用已安装 sysroot） | 证据 F5：`private_source.sh musl` 干净源树无预生成头/软链→rc=0→生成两头、源树干净；删 `syscall.h.in` 红→还原自生成绿；删预生成 `bits/syscall.h` 仍绿 |
| R2 check-config-pins 未静态求值 suite_config/build_suite | ✅已修 | `check_config_pins.py` 递归扫描、支持 pin 源模块经调用方 `apply_config_lines` 消费的委托校验；`build_suite.py` 移除 `CONFIG_PINS` 别名；suite_config 自测改用常量 | 证据 F6：gate 124/124（23 脚本/23 符号/35 镜像）、`--self-test` 6/6；改错 pin/漏 pin/非法 config 行注入均红→`cp`+md5 还原绿 |
| R3 WIP 提交与完成区记录不符 | ✅已修 | 完成区/自审如实列明既有 WIP 提交 hash 与本轮未提交状态 | 任务书完成区与本节记录；`git rev-parse HEAD` 为 `b96a4f4cb6b0595bf1d7bdd75db5e51eeb5eb658` |
| D1 `.cache` 临时软链未披露 | ✅已修 | 完成区如实说明；`run.sh` 增加 `ensure_cache_link`/`cleanup_cache_link` + EXIT trap | 复跑后工作树无 `.cache`；`run.sh` 64/64 |
| D2 完成区复用 build_suite 三常量描述错误 | ✅已修 | 完成区改为单一真源 `suite_config` 描述；移除 `build_suite.CONFIG_PINS` 别名 | `check-config-pins` 124/124；证据 F6 |
| D3 约束未列 make_defconfig/新文件 | ✅已修 | 任务书约束逐项列出本任务改动文件（含 `check_config_pins.py`、`suite_config.py`、`make_defconfig.py` 等） | 任务书约束段与变更集 10 文件一致（证据 E） |
| D4 build_suite 非顶层扫描项/计数口径 | ✅已修 | 门控递归扫描 `kernel/tools/linux/suite`；完成区按现场统计写 124/23/35，不声称 build_suite 属 274 项 | `check-config-pins` 输出现场统计行 |
| D5 注入/默认 phase 目录说明不符 | ✅已修 | `run.sh` 头部如实写明 `phase-default` 与 `phase-inject` 两目录、注入段只读消费默认产物；`--inject` 缺前置时先跑默认段 | `run.sh` 头部/分派；默认+注入 64/64 |
| S1 self-test 旧注入点 `K2_TIME_CASE=0` 已不存在 | ✅已修 | 改为注入 `K2_TIME_STOP n→y` 使 int 依赖满足 | `check_config_pins.py --self-test` 6/6 rc=0 |
| S2 新 C4 抓到 suite_config 自测手写字面量 | ✅已修 | `suite_config._render_config` 用 `SUITE_SHELL_LINE`/`SUITE_TMPFS_LINE` | `suite_config --self-test` 6/6；gate 124/124 |
| S3 `_musl_lib_dir` 宽泛 `except Exception` | ✅已修 | 删除兜底捕获，manifest 路径错误 fail-closed | 证据 F5 复跑通过；`git diff --check` rc=0 |

逐行复看新增代码：无任务号/日期/辩解型注释；`make_initramfs` 只写 initramfs 暂存目录（私有构建根），不写共享 musl 源树/构建/安装根；未改函数签名、未引入外部依赖；无未处置 finding。

### 第 2 轮 architect 提交与文件集审核

**档位**：WIP（reviewer 第 1 轮 Needs Revision，第 2 轮尚未验收，状态 `待验收`）
**提交**：engineer 返工 4 源文件 → `a858d6cdbe4d04e669a92b8ac5ed1360864fed09`（`git rev-parse HEAD` 原样输出）
**文件集对账**：完整分支变更集（`$BASE=922718ea` 起）10 文件与完成区「修改文件」10 项逐项一致，无漏提/多提/越界/删除/改名；本轮返工未提交 5 文件 = 本任务书 + 4 源文件（`check_config_pins.py`、`build_suite.py`、`suite_config.py`、`make_initramfs.py`），均在本任务约束「允许改」清单内；运行期 `run.sh`/日志不入提交，工作树无未跟踪文件；`check_config_pins.py` 为修改（M，非新增），`suite_config.py` 第 1 轮已提交（A），本轮无新增/删除/改名文件。
**受管清单**：`kernel`/`tdd`/`userland` 均为 component 型清单（files 登记 0），4 源文件均不在任何 `patch_dir`；`check_manifests_guard.py` PASS（exit 0），无需登记。
**finding 处置**：R1–R3、D1–D5、S1–S3 均已在「第 2 轮 engineer 自审」表列明「✅已修」且有复验证据（`run.sh` 64/64、`check-config-pins` 124/124、`suite_config --self-test` 6/6），无未处置 finding。

### 第 2 轮 reviewer 验收

**判决：Accepted**。R1–R3 已修；运行期证据脚本默认+注入 64/64 rc=0（主工作树拒绝 rc=2）；独立注入（`SUITE_TMPFS_LINE` 改 `CONFIG_TMPFS=n`，非 engineer 注入点）红→`cp`+md5 还原回绿。非阻断 finding F-A/F-B/F-C 见末。
**工作区**：写前 `git status --porcelain -uall` 空；HEAD `05eca6af1ad6800ce22c54d189d41e5eb4ce6687`；变更集（`BASE=922718ea` ∪ 未提交）= 完成区 10 文件逐项一致；写前任务书 md5 `d9859b8e5b27c096a1dcfe1a9b48e7ea`。
**分析范围**：10 个变更文件逐行、运行期证据目录内 `run.sh`（64 条断言逐条核可达 FAIL、注入段独立 `phase-inject`）、任务书与台账行；以下数字/退出码均为本次实测，未采信完成区转述。
**重跑（真实 rc/输出）**
- 仓库根执行运行期证据目录内 `run.sh`（默认+注入）：`RESULT: PASS (64 checks / 0 skipped)`，EXIT=0；默认段 B `config_problems=0 artifacts=4 log_order=[2594,5079,63523,67646]`，C 两例 `verdict=PASS status=exit rc=0 reused=True stop=guest-done`，D 主工作树拒绝 rc=2（`refusing to run in the main worktree`），E `change set exact (declared files, 10 files)`。
- 同脚本在主工作树执行：rc=2 拒绝。`make check-config-pins` rc=0（124 项；切片脚本 23/符号 23/镜像 35），`--self-test` 6/6 rc=0；`suite_config --self-test` 6/6 rc=0；`longrace.py --self-test` 52/52 rc=0；`longrace_matrix.py --self-test` rc=0（该入口无 self-test 逻辑、无输出，空转，非本任务判据）。
- 门控：`check-writer-guards` 35/35、`check-manifests-guard`、`check-dirs`、`check-task-number-refs`、`check-milestone-residue`、`check-knowledge-refs`、`check-run-artifacts` 均 rc=0。
- `make -k check` rc=2；红项逐组归因（均在任务变更文件外）：`check-patch-tree` 14 problem（qemu/gem5/musl 共享源树补丁漂移，linux 段 0）、`check-isa-coverage` 2（LLVM 矩阵真源）、`check-cfx-aliases` line 96（DADAO-12:465/464）、`check-milestones-fresh` 5（他任务 m24-chipyard-007/m24-gem5-010/m24-infra-021/m24-spec-008/m24-testcases-016 待开始 worktree）、`check-temp-dirs` 5（他任务陈旧临时目录）；本任务自身行不在违规集。
- 输入绑定：`check-patch-tree --source-state` linux `OK HEAD=beef843a2e7a count=1 clean=True`；变更集无 `components/`、`sdd/spec|contracts`、`*.manifests.toml`。
**R1–R3 复核**
- R1：干净私有 musl 源树（无预生成头/软链/`obj`）initramfs rc=0，两生成头落暂存 `musl-include/`；删 `syscall.h.in` 红→`cp`+md5 还原回绿；安装根删预生成 `bits/syscall.h` 仍绿；`_musl_lib_dir` 只读复用已装 sysroot `crt1.o/libc.a`，源树 git clean。
- R2：`check_config_pins.py` 递归扫两目录；输出含 `suite_config.py` C2/C3（1 镜像×23 符号）/C4、`run_suite.py` C2 委托、`build_suite.py` C4；错 pin/漏 pin/非法手写行三类注入均红→`cp`+md5 还原回绿（还原 md5 `6b13ccfc95446500db5101dfd167ca8c`/`98c535bf2f1793645005e798bca8defb`）。
- R3：引用提交 `d961805f2…`/`b96a4f4cb…`/`a858d6cdb…`/`922718ea…` 均 `git cat-file -t`=commit；状态陈述见 F-B。
**独立注入（不复用 engineer 注入点）**
- `SUITE_TMPFS_LINE` 改 `CONFIG_TMPFS=n`（cp 备份 md5 `6b13ccfc95446500db5101dfd167ca8c`）：`suite_config --self-test` 4/6 rc=1；重跑同 `run.sh`：B `longrace --prebuild --only linux-vmlinux rc` expected=0 actual=1（日志 `CONFIG_TMPFS is None, want 'y'`），收尾 `RESULT: FAIL (11 failed / 53 passed / 0 skipped)`；`cp`+md5 还原相等；再跑 `run.sh` 64/64 rc=0。
**约束核验**：`sdd/spec`/`sdd/contracts`/组件版本号未升；组件补丁/共享源树未改；无 commit/push（提交由 architect）；注释无任务号/日期/辩解句（`check_task_number_refs` 0 命中）；`.cache` trap 清理、`.longrace` 收尾删除（复跑后两者均不存在）。
**非阻断 finding**
- F-A（文档计数）：完成区「check-milestones-fresh 4 项」实测 5 项（他任务新派单）；architect 收尾改数。
- F-B（文档状态）：完成区「本轮改动在工作树未提交（HEAD 仍 b96a4f4cb）」已过期，当前 HEAD `05eca6af1`（a858d6cdb 返工 + 审核记录）；提交号均有效。
- F-C（日志/描述）：prebuild 路径的 musl 是安装 sysroot（无 `tools/mkalltypes.sed`），`_prepare_musl_headers` 的 `bits/alltypes.h` 实际拷贝预生成头（直跑该函数：与预生成头 md5 相同、syscall 由 `.in` 生成 326 行 `SYS_`），而日志无条件打印「generated from source .in」；功能正确（头与已装 libc.a 匹配、init.o 链接/校验/启动全过）。建议日志按实际路径区分，或在安装 sysroot 交付 `tools/mkalltypes.sed`。
**写后快照**：仅本任务书 M（本记录），无其它未提交/未跟踪项；写后 `check-knowledge-refs` rc=0。

### 交叉复核（architect 收尾 / 步骤 2.5）

**判决：确认 Accepted**（与第 2 轮 reviewer 一致）。关键核验：
- R1–R3、D1–D5、S1–S3 在第 2 轮 engineer 自审表均「✅已修」且有复验证据；reviewer 独立注入（`SUITE_TMPFS_LINE`→`CONFIG_TMPFS=n`，非 engineer 注入点）红→`cp`+md5 还原回绿。
- 变更集（`BASE=922718ea1` ∪ 未提交）10 文件 = 完成区「修改文件」10 项，逐项一致，无越界/漏提/多提/删除/改名；`sdd/spec`/`sdd/contracts`/组件 manifest 均不在 diff（版本未升）；`check-manifests-guard` PASS。
- 引用提交 `d961805f2`/`b96a4f4cb`/`a858d6cdb`/`05eca6af1`/`922718ea1` 均 `git cat-file -t`=commit 真实；注释无任务号/日期/辩解句；完成区 ≤30 行、无运行期/宿主绝对路径。

**F-A/F-B 收尾修正**：完成区「check-milestones-fresh 4 项」→「5 项」并更新清单（m24-chipyard-007/m24-gem5-010/m24-infra-021/m24-spec-008/m24-testcases-016，经 `git worktree list` + `git branch --no-merged master` 复核属实）；完成区 R3「本轮改动在工作树未提交（HEAD 仍 b96a4f4cb）」→ 已提交（`a858d6cdb` 返工 + `05eca6af1` 审核记录），仅第 2 轮 reviewer 验收记录未提交。

**F-C（后续改进，不改代码）**：prebuild 路径 musl 为安装 sysroot（无 `tools/mkalltypes.sed`），`_prepare_musl_headers` 的 `bits/alltypes.h` 实际走预生成头拷贝分支、syscall 由 `.in` 生成，而日志无条件打印「generated from source .in」；功能正确。后续建议日志按实际路径区分，或安装 sysroot 交付 `mkalltypes.sed`。

**合并提示（主会话处置）**：master 已自分叉点推进至 `6c1cdad3b`（他任务合入）；`git merge-base --is-ancestor master m24-infra-023` 不成立，squash 前须先 rebase（过期基线必拒）。本任务改动文件与他任务合入文件不相交，无预期冲突。
