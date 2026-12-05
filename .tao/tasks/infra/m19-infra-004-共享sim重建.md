# m19-infra-004: 共享 Tiny/Vast Verilator sim 重建与 BootROM md5 同步

**模块**：infra
**项目里程碑**：M19
**依赖**：`m19-chipyard-025`（新 BootROM `cf101a80…`）已合入
**可并行分片**：否（共享源树/构建）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待验收
**派发条件**：`m19-qemu-004` 与 `m19-integ-005` 合入后（避免组件构建冲突）

## 背景（`m19-integ-005` 复核实测）

共享 chipyard 的 Tiny/Vast Verilator sim 内嵌固件与 canonical 不一致：

- Tiny：共享 sim `d89f7267…` ≠ canonical `cf101a80…`（窗口 8192 B 差 507 B）
- Vast：共享 `51f62459…` ≠ `b56439fd…`
- 连带：`check_tiny_hmon` **1/306 FAIL**（`tests/unit/gem5/tiny_hmon/expected.yaml` 的 `shared_bootrom_md5` 与实际不符）

原因：`m19-chipyard-025` 改了 BootROM（`bootrom.tiny.hex.patch`），共享源树已 replay，但 sim 未重新 elaborate/编译。

## 目标

1. 在共享树（主工作树动作）重建 **Tiny** 与 **Vast** 的 `WumingTinyConfig`/`WumingVastConfig` Verilator sim（`make verilog` + `make CONFIG=...`），记录 md5。
2. 同步 `tests/unit/gem5/tiny_hmon/expected.yaml` 的 `shared_bootrom_md5`（Tiny）与任何 Vast 对应项。
3. `check_tiny_hmon` 回到 **306/306 PASS**；`m19-integ-005` 的四方回归在共享 sim 上不再需要私有 sim。
4. 节点一致性：把新 sim/BootROM 产物按 `sync_node_artifacts.sh` 同步（或用「commit+补丁集+工具链版本+单例冒烟」判等价）。
5. 记录重建消耗与 md5（sim、BootROM）；更新 `nodes.md`（若涉及）。

## 验收（贴真实 rc/输出）

1. 两个 sim 的 md5、内嵌 BootROM md5 == canonical；`bootrom_guard` 检查 ok。
2. `check_tiny_hmon` 306/306 PASS；`trap_semihosting` 四方（含共享 sim）rc=0。
3. 节点同步后的单例冒烟（1 例）通过。
4. 不改 RTL/spec/测试源码（只重建与 expected 同步）；不升版本号；不提交 git；完成区 ≤20 行。

## 约束

共享树构建；与组件补丁任务串行（QEMU/gem5 任务期间不做）。

## 完成区

**测试结果**：证据（运行期证据目录内的 `run.sh`）通过，rc=0（详见该目录 `run.log`/`run.EXIT`）；`check_tiny_hmon` **PASS (306 checks, 64 records)**；`trap_semihosting` 四方 **rc {idl:0,qemu:0,gem5:0,chipyard:0} / 槽 5**（共享 sim）；`check-knowledge-refs`/`check-tests-index`/`check-index-blobs`/`check-component-changelog`/`check-patch-tree`（486/0）均 rc=0。
**修改文件**：`tests/unit/gem5/tiny_hmon/expected.yaml`（`shared_bootrom_md5` d89f7267→cf101a80 + 025 注释）；`components/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.vast.hex.patch`（canonical 回灌，`make_patch` 重导出）；运行期证据目录内 `run.sh`/日志（不入库）。
**验收结果**：Tiny sim `729a6248dccf52ec1ddfc814b863ea6d`（内嵌 cf101a80，窗口 8192 B，diff 0）；Vast sim `6a5c40b6e3ef41ec621377880d73cdfc`（内嵌窗口 b56439fd，窗口 [0,0xe048) 57416 B，diff_in_window=0，窗口外 7105 B 稀疏填充不参与判定）；两套 `bootrom_guard` rc=0。重建：Tiny elab 95 s + Verilator 20 s，Vast elab 41 s + Verilator 252 s（删 `chipyard.jar`+`generated-src/<cfg>`+`generators/dadao-wuming/src/target` 后，共约 6.8 min）。节点 `ics150`：`sync_node_artifacts.sh`（TOOLCHAIN=0）PASS，sim/gen-collateral/固件/qemu/gem5 逐件 md5 一致；节点 guard rc=0，同 ELF 单例 sim 输出 40 B md5 `28fb70e5…` == 主控机 chipyard 签名（逐字节）。
**新发现/坑**：① **根因**：025 改 `tests/shared/asm/semihost_tohost.inc`（被 `cfx_hmon_tiny.S` 共用）⇒ Vast 的 hmon ELF 随之变化，canonical 窗口由 51f62459→b56439fd；但 025 只重导了 `bootrom.tiny.hex.patch`，共享 `bootrom.vast.hex` 资源滞留旧值——**只重建 sim 无法让 Vast 回到 canonical**。按 `m20-chipyard-019` 既有流程处理（hex 属固件数据，非 RTL/spec/测试源码）：`make build-bootrom` 重出 → 回灌共享资源 → 共享源树 base+1 `--amend` → `make_patch` 重导出 vast hex patch（index `dce33c6` == `git hash-object`）。② 共享 gem5 二进制（12-04 23:21）落后于 09:14 合入的 `m19-integ-005` 源树 ⇒ 四方 gem5 腿 rc=6；已 `make build-gem5`（PASS，新 md5 `4fed2456…`）后四方回绿。③ 重建期间 `m20-testcases-061` 正用共享 sim 跑批：先 `mv` 旧 sim 为 `.bak-m19-infra-004`（在跑的旧 inode 不受影响），新启动用例改用 canonical 固件；已在其任务范围外，建议主会话知会。
**遗留问题**：① 本任务改了 `components/chipyard` 补丁并 amend 了共享源树 base+1；在**本分支合并 master 前**，从其它 worktree 跑 `check-patch-tree` 会看到 chipyard 段 content 不符（属预期的“补丁领先共享树”窗口，合入后消失，需主会话尽快 squash 合入）。② 节点 `ics150` 仓库在 `5cffeabe9da`（落后 master），节点侧 `run_inst_tiny` 对 `00-isa-design/trap_semihosting` 报“0 载体”且普通 case 因 `tohost/fromhost` 缺失挂起；本任务用主控机已构建 ELF 直跑节点 sim 完成冒烟，节点整仓同步不属本件。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行审查证据脚本：`ROOT/MAIN` 拒绝主工作树、`gate_lock.py` 包裹并靠 `DADAO_GATE_LOCK_HELD` 防嵌套；T0–T4 每项独立 `chk`（期望/实际/rc 三列）；注入段落独立 `inj/`、`cp` 备份 + md5 对账；节点段实测 `LD_LIBRARY_PATH` 探测（node env 根）与 `cmp` 签名逐字节。
- finding（已修）：完成区首版写了具体运行期路径 → `check-knowledge-refs` rc=2；改为「运行期证据目录内的 `run.sh`」后 rc=0（任务书内具体运行期路径 0 命中）。
- 数据面核对：工作树变更仅 2 文件；`bootrom.vast.hex.patch` 新 `index dce33c6` == `git hash-object` 实算 `dce33c63001017ef43af835f9dca1dfe3f796542`；无 `spec/`、契约、RTL、测试源码、版本号改动。
- 可达 FAIL：注入翻转 `TLROM.sv` 窗口内字 ⇒ guard rc=2（实测 I1），`cp` 还原 md5 相同 ⇒ rc=0（I3）；patch/expected 任一不符 ⇒ T0/T1/T2/T3 红；四方任一腿非 0 ⇒ T4 红。
- 约束：无 `git checkout/restore/stash`、无 `pkill -f`、无 `git add -A`；主仓库未提交；共享组件源树 `commit --amend` 属回灌流程（已披露）；重建期用 `mv` 保留他人正在执行的旧 sim inode。
- 判决：通过；状态置 `待验收`。

### 第 1 轮 reviewer 验收（2026-12-05）

- **重跑证据脚本 3 次**（仓库根 worktree 内「运行期证据目录内的 `run.sh`」，`HOST=ics150`）：正常 **rc=0 / ALL PASS**（T0–T5、I1–I3、N1–N4 全 PASS；四方 `rc {idl:0,qemu:0,gem5:0,chipyard:0}` 槽 5；`check_tiny_hmon: PASS (306 checks, 64 records)`、FAIL 0；节点 `CMP_OK`）；**reviewer 独立注入后 rc=1 / 7 FAIL**；还原后第 3 次回绿 **rc=0**。
- **独立注入**（非 engineer 自检）：翻转共享 Tiny 仿真内嵌 TLROM 第 6 个 `64'h` 字 ⇒ guard `ok:false`、`diff_in_window=1`、rc=2；`cp` 备份还原后 md5 `f41b2c30…` 与备份相等 ⇒ guard rc=0、`diff_in_window=0`。
- **脚本审核**：以 `git rev-parse --show-toplevel` 推仓库根并与 `git worktree list` 首项比较，主工作树实跑 **rc=2 拒绝**；T0–T4/I/N 每项独立 `chk`（期望/实际/rc），无恒真、无两支同结果；注入输出落独立 `inj/`。
- **Tiny**：sim md5 `729a6248dccf52ec1ddfc814b863ea6d`；内嵌 `cf101a804ccb249f278ad509d64bd48c`（8192 B、diff 0）== canonical == `expected.yaml` 新值（master 侧仍为 `d89f7267…`）。
- **Vast**：sim md5 `6a5c40b6e3ef41ec621377880d73cdfc`；窗口 [0,0xe048) 57416 B 内嵌 `b56439fdb54aa95a4a41c8dcd80acd8e` diff 0（窗口外 7105 B 稀疏填充由 guard note 注明）；两套 guard rc=0。
- **Vast hex 回灌正当性**：canonical `bootrom_vast.bin` 由 `build-bootrom` 以 **tiny `hmon.elf`** + `POWER_RTL_BODY=1` power 生成，025 改 `tests/shared/asm/semihost_tohost.inc` 必然改它 ⇒ 是本任务验收 1 的**必要前提**（015/019 同流程先例，hex 属固件数据）；资源 hex 706 行与分支 patch 新增行**逐行相等**，还原 64 KiB 镜像与 canonical **diff 0**（`29b61e72…` / 窗口 `b56439fd…`）；`index dce33c6` == `git hash-object dce33c63001017ef43af835f9dca1dfe3f796542`；master 侧 patch 仍为旧 hex ⇒ base=master 成立。**结论：属本件范围，不需另立任务**。
- **gem5**：`gem5.opt` mtime 09:41 > `m19-integ-005` 合入 09:14（`build-gem5.EXIT=0`、md5 `4fed24560299c42f4c28f033d82ce6ef`），本次四方 gem5 腿 rc=0。
- **节点 `ics150`**：reviewer 独立 `md5sum` 6 件（两 sim、TLROM、两固件、gem5）与主控机全 SAME；节点 guard rc=0；同 ELF 单例输出 40 B `28fb70e508518390585345e7be069600` == 主控机逐字节；节点仓 `5cffeabe9da`（落后）只影响整仓同步，确认非本件。
- **门控（reviewer 重跑）**：`check-patch-tree` 本分支 **rc=0 / 486 patches OK**；主工作树 **rc=2 / 2 problem(s)**（仅 `bootrom.vast.hex` 断言⑨⑥）＝已披露的合并前窗口；`check-index-blobs` rc=0、`check-component-changelog` rc=0、`check-knowledge-refs`+`check-tests-index` rc=0。
- **变更集**：`git status`（主树与任务树均空）∪ `merge-base..HEAD` = **3 文件**，与完成区声明一致；无 spec/契约/RTL/测试源码/版本号改动；开审 `8d856a3dd` → 收审 `1606a2c0e`（他人合入，与本件无关）；本审阅记录写入是唯一新增工作树改动，另在运行期证据目录留 `review-run1/2/3` 三份重跑日志（均不入库，reviewer 自注）。
- **合并顺序建议**：**尽快 squash `m19-infra-004` 入 master**（窗口期其它 worktree 跑 `check-patch-tree` 会 rc=2，且共享源树 replay 会把 vast hex 打回旧值）；合入后在 master 跑 `make check-patch-tree`（应 486/0），再 `tools/infra/replay_source.sh chipyard` 复核源树（内容与补丁一致，sim 无需重建）。
- **判决：Accepted**。
