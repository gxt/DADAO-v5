# m24-infra-023: 修复 longrace Linux 预构建缺 K6 配置与 initramfs 依赖

**模块**：infra
**项目里程碑**：M24
**依赖**：无（独立修复；不依赖其它组件分支）
**可并行分片**：否（改 longrace 预构建命令与工具自检）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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
   - `tdd/tools/longrace_matrix.py` `linux-vmlinux` 命令施加与 `kernel/tools/linux/suite/run_suite.py` 同一套 K6 suite 配置片（复用既有 `build_suite.CONFIG_PINS` / `SUITE_SHELL_LINE` / `SUITE_TMPFS_LINE` 口径或等价 `--extra-config`，避免两处漂移）；
   - 修复私有根 initramfs 构建的 musl 头依赖（`musl/obj/include/bits/syscall.h` 等），使预构建命令在隔离根内自洽，不手工补软链；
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

- 允许改：`tdd/tools/longrace_matrix.py`、`tdd/tools/longrace.py`（仅必要校验/自测）、`kernel/tools/linux/` 下与预构建/initramfs 相关的工具（最小改动）、必要测试/清单/任务书；不改内核功能实现/RTL/组件补丁/测试用例语义；不改 longrace 超时/预算口径。
- 不写共享源树/构建树；需要重建产物时用隔离私有根并在任务结束清理自建私有根；临时目录按 `AGENTS.md` §8；注释遵循 `AGENTS.md` §9，不写任务号/日期。

## 完成区

（待填写）

## 审阅记录

（待填写）
