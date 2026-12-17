# M23 里程碑回顾

> **达成日**：2026-12-17 ｜ **范围**：M23「userland（用户态软件包与镜像）」 ｜ **任务**：63 册全部「已验证」，`closed_in: M23` issue 0 条，open issue 0

## 1 目标与结果

M23 的定位（用户 2026-12-08 裁定）：**userland（用户态软件包与镜像）**。① 组装层 `userland/` 管「把一组组件组装成可启动镜像」；② 两个产物 **minifs**（ramfs/initramfs，常驻内存，验「核与 ISA 对不对」）与 **rootfs**（Buildroot 块设备镜像，验「真实程序能不能跑」，仅 Vast）；③ rootfs 用 Buildroot（external toolchain = 本仓 clang + musl sysroot，DADAO 大端 arch）；④ rootfs 形态 = 只读 erofs + tmpfs overlay（`/tmp`、`/var` 在 overlay 上）；⑤ 载体：QEMU/gem5 user 模式直挂宿主目录；Vast 走 SD + `cfx_blk`（cfxha 33），FPGA SD 物理通道后置。

- **目录与基础设施归位**：`sdd/`（spec / data / contracts / tools / process / flow）、`tdd/`（tests→tdd，testcases 并入 `tdd/tools`）、`hdl/`（components→hdl + chipyard 工具 + fpga→board-genesys2/fesvr）、`sim/`（QEMU/gem5）、`kernel/`（Linux/LTP + 内核测试/脚本）、`toolchain/`（LLVM/musl/picolibc）、`firmware/`、`userland/`；顶层 `tools/` 消除（按域迁 `tdd/tools` / `sdd/tools` / `sdd/flow`）；`.tao/tasks/` 按里程碑 M21–M24 分目录；spec/contracts/process 全部迁入 `sdd/`。
- **userland 产物**：minifs 迁移至 `userland/images/minifs` 并保持 4 MiB 上限；Buildroot 外部树（2025.02.20 LTS）接入，最小 rootfs → 工具集+基准（可复现）→ 镜像瘦身 71→30 MB；erofs 只读根 + 纯净 `/init`（纯脚本检查挂载后 `exec /bin/sh`）+ tmpfs overlay + SD 原始布局；镜像产物落 `.dadao/images`；user 模式（qemu-user / gem5-SE）与 QEMU/gem5 Vast（`cfx_blk` + SD）端到端验证同一产物。
- **内核与交互**：内核 `cfx_blk` 块设备驱动（INFO/READ/WRITE/FLUSH、DMA、cg16 中断、defconfig）；修 `switch_root` 后 PID1 exec 新镜像 PTWFAULT；semihost 控制台 `/dev/console`（240:0）重建为真 termios 状态机（非规范逐字节读、ECHO/ISIG 开关、TIOCSPGRP/GPGRP 前台 pgrp、SIGINT/SIGTSTP/SIGTTIN/SIGTTOU），并修内核 `will_become_orphaned_pgrp()` 在 PID1 即 shell 时的孤儿判定；busybox 开启 `FEATURE_EDITING`/`FEATURE_TAB_COMPLETION`/`ASH_JOB_CONTROL`/`HUSH_JOB`（显式关 `SAVEHISTORY`），交互式 shell 支持方向键历史、Tab 补全、`^C`、`^Z`+`jobs`/`bg`/`fg`/`kill %1`、`&`+`wait`，新增 pty 门控 `check-linux-k6-interactive`（28 项，L3）。
- **LLVM/QEMU/gem5/规范**：LLVM 修复 lld `scanTLSSlot` 并发堆损坏、DADAO `BlockAddress` PIC、多项 libcall 与 `llvm-readelf` 显示名；QEMU/gem5 实现 `cfx_blk`（同语义）；`DADAO-12`/`DADAO-22` 升 0.8.5-rc（cfx_blk 契约/寄存器表）；`tdd/arch/cfx-coverage` 刷新为 `implemented 67 / missing 3 / n-a 2`。
- **收尾修复**：`m23-kernel-002`/`m23-tdd-002` 修 `build_musl` 旧导入（3 处）；`m23-hdl-003`/`m23-hdl-004`/`m23-hdl-005` 修旧 `fpga/` 注释、`hdl/fesvr/apply.sh` manifest commit 解析（`[[submodules.submodule]]` 块）、chipyard 补丁 3 处 `tools/host` 注释；`m23-sdd-003`/`m23-sdd-004` 按域拆分 `tools/infra` 并迁 `sdd/flow`；`m23-sdd-005` 修 `check_contract_spec_facts` 自检 18/19（A9 补扫 `sim/`、清过期豁免、修 KeyError）；`m23-infra-006` 清理 `check_dead_refs` 9 处基线缺失与 M23 台账旧口径。

## 2 关键决策、缺陷与修复（代表性）

- **目录归位原则（用户 2026-12-13 / 12-17）**：按职责/资产归属分层；迁移一律 `git mv` + 内容逐字节不变、只改路径/导入；历史任务书/归档/ADR/补丁/changelog 不改写；待派任务书路径同批改指。
- **`tools/infra` 三分（用户 2026-12-17 裁定）**：测试域检查→`tdd/tools`（`check_case_ledger`/`check_test_reports`/`check_run_artifacts`）；规范/契约域→`sdd/tools`（8 个契约/规范检查 + 夹具）；其余→`sdd/flow`（补丁/源树/清单/台账/归档/治理门控、共享库 `paths`/`manifest_data`/`writer_guard`/`heartbeat`、节点同步、运维）；26 个消费者 `from tools.infra` → `from sdd.flow`。
- **交互式 shell 全链路**：内核控制台 termios/作业控制（`m23-kernel-003`）→ busybox 行编辑/补全/ash job control（`m23-userland-010`）；`VTIME` 因 `SYS_READC` 阻塞语义不可实现（已注释）；ash `/dev/tty` 打开失败回退 fd 2，无需新增节点。
- **`tools/host` 缺位修导入**：`m23-toolchain-001` 迁走 `build_musl.py` 后 3 处包导入失效（`make_ldso_image.py`、`m18_pthread_probe.py`、`ee-system/system_lib.py`）——由 `m23-kernel-002`/`m23-tdd-002` 修复并复跑入口冒烟。
- **门控自身修复**：`m23-sdd-005` 把 `sim/` 加入 A9 扫描根（组件树仅 `*.patch`）、删除过期 `CODE_EXEMPTIONS`（`b6.cc.patch` 已派生）、修豁免打印 `KeyError`；`m23-infra-006` 修 `Makefile` 归档台账死引用、`board_vast_smoke` 无默认 bit（缺 `--bit` rc=2）、`check_dead_refs` 区分组件源树相对 probe。

## 3 终局证据

- **收尾门控**：63 册 `已验证`；`make check`（L1）rc=0；`check-archive` rc=0；`check-patch-tree` 14 sets/550 patches OK（`replay_source.sh chipyard` 后 `--source-state` OK）；`check-tests-index` 517 条（tdd 328 / toolchain 188 / sim 1）；`check-config-pins` 92；`check-dead_refs` 0 missing；`check-temp-dirs`/`check-private-dirs` PASS；`issues-*.yaml` 无 M23 活册。
- **内核/交互**：`check-linux-k5` 133/133、`check-linux-k6` 90/90、`check-linux-k6-interactive` 28/28（合并后在 master 复跑）；`check-linux-k6-interactive` 注入两路红→绿。
- **目录/导入**：`m23-tdd-001` 707 rename、`m23-sdd-004` 59 rename + 248 文件引用更新、`m23-tdd-004`/`m23-sdd-003` 域迁移；`from sdd.flow import paths, manifest_data, writer_guard, heartbeat` 冒烟 rc=0；`check-dirs`/`check-root-entries`/`check-manifests-guard`/`check-knowledge-refs`/`check-comment-refs`/`check-task-number-refs`/`check-run-artifacts` 均 rc=0。
- **覆盖矩阵**：`tdd/arch/cfx-coverage` 72 格 `implemented 67 / missing 3 / n-a 2`，evidence `total=518 fail=0 absent-ok=10`，两路注入红→绿（仍 missing：Vast cfx5 board、cfx61 tests-arch、cfx61 board）。
- **L2/L3 全量**：归档前未重跑全量 L2/L3；各任务证据与合入时复跑的 K5/K6/交互门控为准（按 M21/M22 先例如实记录）。

## 4 遗留与待裁

- **`tdd/arch/cfx-coverage` 仍 missing 3 格**：Vast cfx5 cache board（仅历史一次性探针、未入库）、Vast cfx61 uart 的 tests-arch 与 board（无 `arch-uart` 用例、`board_cfx_run.py` 无注册项）——属后续任务。
- **`check_contract_spec_facts --strict-comments` 13 处注记性旧区间**：A9 扩到 `sim/` 后暴露的注释/文档旧值（默认不判红、非门控），可另立瘦身任务清理。
- **跨里程碑待裁**：见 `.tao/knowledge/discussing.md`（wuming 回正轨 1 拍范围、cfx_time 时间源、Wuqing 200 MHz MIG/AXI 时序闭合、cfx_blk SD 物理通道等方向）。
- **历史遗留（不阻断归档）**：`m23-sdd-001` 记录 `idl/SimRISC-04.idl`/`sdd/spec` 文内旧路径与 gem5 补丁内嵌 provenance 属锁定/补丁内容，彻底更新需重锁或同批重导出（建议另立任务）。

## 5 指针

- 归档目录：`.tao/archive/M23/`（`README.md` / `m23-retrospective.md` / `issues-closed.md` / 16 个模块子目录共 63 册）
- 关闭 issue 快照：`.tao/archive/M23/issues-closed.md`（0 条）
- 活台账：`.tao/knowledge/milestones-m24.md`
- 遗留/待裁：`.tao/knowledge/discussing.md`
- 归档规范与门控：`sdd/process/Process-04-里程碑归档规范.md`、`sdd/flow/check_archive.py`

## 附录 A 归档残留扫描（Process-04 §8，MUST）

- **扫描命令（非白名单文件；排除 `.tao/**`、`**/changelog.md`、根 `README.md`、`docs/TestReports/**`、`docs/DDLN/**`、`tdd/data/**`、`AGENTS.md`、`.opencode/**`、`sdd/process/**`、`*.patch`）**：
  - 文件名/目录名：`git ls-files | grep -E '(^|/)(M[0-9]{1,2}|m[0-9]{2}-|milestones-m[0-9]{2}|issues-m[0-9]{2})' | grep -vE '^(\.tao/|docs/TestReports/|docs/DDLN/|tdd/data/)'`
  - 内容（具体任务名/关闭 issue/里程碑号）：`git grep -n -I -P '\b(?:INFRA|SPEC|TESTCASES|LLVM|QEMU|INTEG|GEM5|USERLAND|LINUX|GOLDEN)-\d+[a-z]\b|\bm\d{2}-[a-z][a-z0-9]*-\d{3,4}\b|ISS-m\d{2}-\d+|(?<![\w-])M(?:[1-9]|1[0-9]|2[4])…'`（按分项统计见下）
- **失效引用检查（已删活册/任务目录）**：`git grep -n "milestones-m23\|\.tao/tasks/M23" -- ':!.tao/**'` ⇒ **0 命中**（无失效引用）。
- **文件名/目录名命中（10）**：`toolchain/tests/**/{codegen,lit/CodeGen/DADAO}/m10-*.{ll,mir}` 与 `m20-i128-pair.ll` —— 归类为 LLVM 代码生成测试向量名（M10/M20 测试套件命名），不是归档/台账引用，保留。
- **非白名单内容命中与处置**：
  - `m23-` 任务名：清理前 3 文件 5 处（`Makefile` 行 299/1304/1718–1729、`tdd/tools/check_tests_index.py:1123`、`sdd/contracts/contract-see.md:192`）；已清 `Makefile` 与 `check_tests_index.py` 注释（去任务号），`sdd/contracts/contract-see.md:192` 的 `[m23-spec-003]` 为已发布合约变更记录引用（改合约正文/追溯串须谨慎），**登记遗留**不改。
  - 非白名单内 `M23` 字样：清理前 11 文件（`kernel/linux/README.md`、`userland/{README,buildroot/README,images/rootfs/README,images/rootfs/build_rootfs.py,tests/README,tests/check_userland.py,.manifests.toml}`、buildroot 外部包 4 处、`tdd/ee-vast/hmon_k0_vast.S`、`Makefile` 台账注释）——全部改写为不含里程碑号的事实措辞；清理后非白名单仅剩合约引用 1 处（上条）。
  - 旧式大写任务号（`INFRA-*t` 等）与 `M<nn>` 历史提及：非白名单 **25 文件 / 372 行**（`Makefile`、`sdd/contracts/*`、`sdd/flow/*`、`sdd/tools/*`、`tdd/tools/*`，多为自检夹具样例、组件/合约历史说明；`M<nn>` 类 281 文件多为 M1–M6 指令/测试标签与历史说明），均为归档前既有、非 M23 归档引入；按「登记遗留」记录，不阻断本次归档（后续若做全仓残留清理再处置，不静默忽略）。
- **判定**：M23 归档自身无新增残留、无失效引用；上述登记项为既有历史口径，已随本附录留痕。
