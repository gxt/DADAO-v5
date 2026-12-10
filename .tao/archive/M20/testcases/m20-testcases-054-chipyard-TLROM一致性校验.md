# m20-testcases-054: chipyard TLROM 一致性校验（ISS-429 选 A 收口）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无硬执行依赖（知识依赖：`m20-infra-016` 已建 `tools/testcases/lib/bootrom_guard.py` 并在 `tests/ee-tiny/run_inst_tiny.py`（Tiny）、`tools/testcases/lib/chipyard_engine.py` 接线，2026-12-01）
**可并行分片**：否（单点：`tests/arch/common/platform.py` 加一个前置校验 + `nodes.md` 一段 + 证据 `run.sh`；`platform.py` 为单写面）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min；一个前置函数 + 一段文档 + 证据脚本）
**状态**：已验证
**执行环境**：本地（跑批入口代码 + 文档 + 证据脚本；Tiny/Vast 两套 chipyard 配置的 PASS/注入/还原验证需主控机已就绪的 sim + `generated-src/.../gen-collateral/` + canonical bootrom）

## 背景（ISS-429，用户 2026-12-03 选 A）

chipyard 的 BootROM 在 **elaboration** 时被解码成常量数组写进 `gen-collateral/TLROM.sv`（Tiny）/`SparseTLROM.sv`（Vast），再由 Verilator 编进仿真器。固件（`bootrom_*.bin`）变更后若只重建 bootrom、不重跑 elab/Verilator，仿真器仍内嵌旧固件 ⇒ chipyard 用旧固件、QEMU/gem5 用新固件 ⇒ 三平台假红（`server207` 实测 `01-load-store` 37/235：chipyard 报点号、qemu/gem5 报 `0xF1`）。

**用户裁定（2026-12-03，ISS-429 选 A）**：节点**只同步主控机已验证的 chipyard Verilator 二进制**；在跑批入口加「TLROM 镜像 md5 == bootrom_<profile>.bin md5」校验，不一致直接报错（不装 JDK、节点不自建 sim）。

**现状（2026-12-01 `m20-infra-016` 已落地一半）**：
- `tools/testcases/lib/bootrom_guard.py`：`verify(sim, bootrom)` 解析内嵌镜像有效窗口、与 canonical 固件逐字节比 md5；自带缓存（解析一次）；三态 `ok` / 仅窗口外填充 note / `GuardError`（fail-closed）。
- `tests/ee-tiny/run_inst_tiny.py`（Tiny 跑批入口）：已接 guard（开跑前 `verify()`，`ok=False` ⇒ rc=2）。
- `tools/testcases/lib/chipyard_engine.py`：`evaluate()` 已接 guard。
- **缺**：`tests/arch/common/platform.py` 的 **chipyard 路径（Vast arch 载体）无 guard**；`nodes.md` 无「节点只同步主控机 sim + 跑批前校验 TLROM」口径。

## 范围

1. **`tests/arch/common/platform.py` chipyard 路径加前置校验**：仿 `_ensure_gem5_ready` 新增 `_ensure_chipyard_ready(ctx)`，在 `run()` 的 chipyard 分支（`ensure_implemented` 后、逐 case 循环前）调一次 `bootrom_guard.verify(ctx.chipyard_sim)`；`ok=False` ⇒ `raise PlatformError`（fail-closed，rc≠0），报错含 guard 的 `message`（两侧 md5、窗口、路径）+ 提示「重新 `tools/infra/sync_node_artifacts.sh` 同步主控机已验证仿真器」。**只跑一次、不逐 case**（`bootrom_guard` 自带缓存，廉价）。
   - **canonical 固件必须用 `bootrom_guard.default_bootrom`（Vast → `bootrom/step5/bootrom_vast.bin`），不得用 `ctx.bootrom`**（`run_arch.py` 默认 `bootrom_step5.bin`，md5 不同，是 QEMU/gem5 侧镜像，不是 chipyard RTL 内嵌镜像）。
   - 需 `sys.path` 引入 `tools/testcases/lib`（或等价）以 import `bootrom_guard`。
   - qemu/gem5 分支不触发（只在 chipyard 分支加）。
2. **`tests/arch/run_arch.py` 核对**：确认无需改动——它经 `platform.run("chipyard", …)` 委托，guard 在 `run()` 内覆盖；`--self-test` 不经 `run()`，不触发 guard。若发现 run_arch 另有 chipyard 直跑路径（非 `platform.run`），一并加 guard 并在完成区说明。
3. **`nodes.md` 补口径**（§11 RTL/综合环境或 §1 清单附近）：节点**只同步主控机已验证的 chipyard Verilator 二进制**（含成对的 `generated-src/.../gen-collateral/`），**不装 JDK、不自建/不 elab sim**；跑批入口启动前校验「TLROM/SparseTLROM 镜像 md5 == `bootrom_tiny.bin`/`bootrom_vast.bin` md5」，不一致直接报错并提示重新 `sync_node_artifacts.sh`；qemu/gem5 不受此约束。
4. **验证（证据 `run.sh`，运行期证据目录内固定名）**：
   - **PASS（主控机应绿）**：Tiny 跑 `tests/ee-tiny/run_inst_tiny.py --platforms chipyard`（guard 已接线）；Vast 跑 `tests/arch/run_arch.py --platforms chipyard`（最小 cfx，如 `--cfx 4`）⇒ guard PASS。
   - **注入 ⇒ 红 + 点名 profile/文件**：分别对 Tiny 与 Vast 注入——(a) 改 canonical bootrom 一个字节（`cp` 备份 + 改写）或 (b) 截断 `TLROM.sv`/`SparseTLROM.sv`（使 `_GEN` 解析失败或窗口内不等）⇒ 报错信息含 profile（`WumingTinyConfig`/`WumingVastConfig`）与被改文件路径；rc≠0。
   - **`cp`+md5 还原 ⇒ 绿**：还原后 md5 与备份一致、guard 复绿。
   - **两套配置都覆盖**：Tiny + Vast 各一轮注入/还原。
5. **不改 RTL/spec**；不提交 git；完成区 ≤30 行。
6. **关 issue**：`ISS-429` 关闭（`status: closed`、`closed_in: M20`、`resolved_by: m20-testcases-054`；`milestone: null` 的条目按 `ISS-451` 先例关在 `issues-left.yaml`）→ `python3 tools/infra/check_issues.py --update` 同步计数 → `python3 tools/infra/check_issues.py` rc=0。

## 验收

1. `grep -n '_ensure_chipyard_ready\|bootrom_guard' tests/arch/common/platform.py` 命中新增 guard；chipyard 分支 `run()` 先过 `verify()` 再逐 case；qemu/gem5 分支无 guard 调用（`grep` 佐证）。
2. canonical 口径正确：Vast 用 `bootrom_guard.default_bootrom`（`bootrom_vast.bin`），**非** `ctx.bootrom`（`bootrom_step5.bin`）；完成区说明两者 md5 不同、为何不可混用。
3. 证据 `run.sh`：主控机 Tiny + Vast 两套 PASS（贴真实 rc/md5）；注入（改 bootrom 或截断 TLROM）⇒ 红且报错点名 profile+文件；`cp`+md5 还原 ⇒ 绿；两套配置各一轮。断言有可达 FAIL，无恒真/同源自比。
4. `nodes.md` 新增「节点只同步主控机 sim + 跑批前校验 TLROM」口径（`grep` 命中）；不装 JDK/不自建 sim 明确。
5. 门控：`make check-run-artifacts`、`make check-knowledge-refs`、`git diff --check`、`python3 tools/infra/check_issues.py` rc=0。
6. 体例：不提交 git；`git status --porcelain -uall` 仅 `tests/arch/common/platform.py`（必要时 `run_arch.py`）+ `nodes.md` + `issues-left.yaml` + `manifests/issues-counts.lock.toml` + 本任务书；无越界。

## 约束

- 独立 worktree（分支 `m20-testcases-054`）；不提交 git；还原一律 `cp`+md5；证据脚本固定名 `run.sh` 在运行期证据目录内。
- **不改 RTL/`spec/`/契约/`components/**`**；不改 `bootrom_guard.py` 的判据口径（只复用，不做第二份解析）。
- `platform.py` 是共享写面，与任何在跑的同文件写者串行。
- 注入/还原对 `TLROM.sv`/`SparseTLROM.sv` 或 canonical bootrom 的操作**只在自己的证据脚本内做**（`cp` 备份 + md5 对账），不碰仓库外的真实 sim/固件；做完必须还原并对账。
- 校验要廉价：guard 只跑一次（`run()` 层）、不在逐 case 循环里重复解析。

## 完成区

**测试结果**：证据 `run.sh` 38/38 PASS、rc=0：Tiny/Vast guard PASS；两套注入（改 `_GEN` 窗口内字）⇒ 红并点名 profile+文件；`cp`+md5 还原 ⇒ 绿；qemu/gem5 不触发；缺 sim fail-closed。**主控机 shared Vast 当前为红**（见「新发现/坑」①），PASS 用私有树按 canonical hex 重建的一致 sim（窗口内 md5 `fd44fbfdcc292a9470131262a9043717` == `bootrom_vast.bin`）。
**修改文件**：`tests/arch/common/platform.py`（新增 `_ensure_chipyard_ready`，`run()` chipyard 分支逐 case 前调用一次）、`.tao/knowledge/nodes.md`（§11.8 节点口径）、`.tao/knowledge/issues-left.yaml`（ISS-429 → closed/M20）、`manifests/issues-counts.lock.toml`、本任务书。
**验收结果**：
1. `grep -n '_ensure_chipyard_ready\|bootrom_guard' tests/arch/common/platform.py` 命中；`run_arch.py` 唯一 `platform.run("chipyard",…)` 委托（grep 佐证），无直跑路径，无需改。
2. canonical 口径：Vast 走 `bootrom_guard.default_bootrom` → `bootrom_vast.bin`；`ctx.bootrom`（`bootrom_step5.bin`）被忽略（证据 C：两者 md5 不同，伪造 step5 仍 PASS）。
3. 证据 `run.sh` 默认段 PASS；注入 tiny rc=2 / vast rc=1（报错含 `WumingTiny/VastConfig` + `TLROM/SparseTLROM.sv` + 两侧 md5）；还原后均 rc=0。注入只改证据目录内副本（`cp` 备份 + md5 对账），不碰真实 sim/固件。
4. 门控：`make check-run-artifacts` rc=0；`make check-knowledge-refs` rc=0；`git diff --check` rc=0；`python3 tools/infra/check_issues.py` rc=0（60 open / 126 closed）。
5. 体例：未提交 git；`git status -uall` 仅上述 5 项，无越界。
**新发现/坑**：① shared Vast sim 与 canonical **当前不一致**：窗口内 39 B（smon 的 LLVM `.comment` 路径串），内嵌 md5 `70aa1568…` ≠ canonical `fd44fbfd…`；新 guard 正确报红（证据目录 `shared_vast_known_red.log`）。根因：shared `generated-src`/sim 未随 15:55 重建的 `bootrom_vast.bin` 与 chipyard hex 重放；证据用私有树按 canonical hex 重建一致对（elab 172 s + verilator 234 s，rc=0）。② `bootrom_guard` 窗口含 smon ELF 非加载段（`.comment`），跨工具链构建会因字符串不同而红而语义无差；建议后续统一 hex/固件生成工具链或 strip smon。
**遗留问题**：shared Vast sim **未**在共享树重放/重建（`AGENTS §3` 共享树单写者；不在本任务文件集）。需先由 chipyard 组件任务（**`m20-chipyard-013/014`** RTL 变更落定后）用 canonical `bootrom_vast.bin` 重出 `bootrom.vast.hex.patch`（当前 master patch 解出 md5 `08c2010b…` ≠ canonical `17cb8673…`）再重放/重建 shared sim，否则 shared `run_arch` 会按新 guard 持续报红。**重建**（chipyard 源树内）：`rm -rf generated-src/chipyard.harness.TestHarness.WumingVastConfig .classpath_cache/chipyard.jar` → `make verilog CONFIG=WumingVastConfig -j32` → `make CONFIG=WumingVastConfig -j32`（Tiny 同理 `WumingTinyConfig`）；**验证判据**：`python3 tools/testcases/lib/bootrom_guard.py --sim <simulator-chipyard.harness-WumingVastConfig>` rc=0 且窗口内 md5 == `bootrom/step5/bootrom_vast.bin` 窗口内 md5（canonical 当前 `fd44fbfdcc292a9470131262a9043717`）；随后节点重跑 `tools/infra/sync_node_artifacts.sh <host>`。
**复核**：第 1 轮 Accepted（2026-12-04；38/38、独立注入 early-return ⇒ 6 FAIL/还原绿、shared Vast 39 B 红被正确点名）

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `_ensure_chipyard_ready` 在 `ctx.chipyard_sim=None` 时 `Path(None)` 抛 TypeError（非 fail-closed） | ✅已修 | 加显式 `sim is None or not Path(sim).is_file()` → `PlatformError` | 证据 C「缺 chipyard_sim ⇒ fail-closed」PASS |
| 注入脚本按全文件最后一个 `64'h` 改，Vast 命中 `assign ... : 64'h0` 的尾部字面量，注入不生效（rc=0 假绿） | ✅已修 | 正则锚定 `_GEN` 数组体，改数组末尾（地址 0，窗口内）；注入/还原用独立 `*-inj` fixture 目录 | 证据 F「Vast 注入 ⇒ rc≠0」「还原 ⇒ 回绿」PASS |
| 证据的 Vast PASS 需一致 sim；shared 树已漂移 | ✅已处置 | 私有树按 canonical hex 重建（不写 shared），fixture 使用该对；shared 红判词单独留存 | `run.sh` 38/38、rc=0；`shared_vast_known_red.log` rc=1 |

#### 第 1 轮 reviewer 验收

**重跑（仓库根执行运行期证据目录内的 `run.sh`）**：#1 35/3 FAIL rc=1、#2 36/2 FAIL rc=1、#5 37/1 FAIL rc=1——9 条 FAIL 全为并发 `writer-guard: REFUSED` rc=75（`m20-llvm-010` 的 build-mc/build-lld 写者，非交付物缺陷，重试 3 次记录在案）；无写者窗口 #3、#6 均 **38/38 PASS、rc=0**。门控：`make check-run-artifacts` rc=0、`make check-knowledge-refs` rc=0、`git diff --check` rc=0、`python3 tools/infra/check_issues.py` rc=0（60 open/126 closed）。`git status --porcelain -uall` 仅 5 项预期，5 文件 md5 与开工快照逐一对账一致；HEAD 仍 `07644075d`，未提交 git。

**独立反例注入（非 engineer 自检）**：`cp` 备份 `platform.py`（md5 `0fccc678…`）→ 在 `_ensure_chipyard_ready` 的 `verify()` 前注入 early-return → 重跑同一 `run.sh` ⇒ **32 PASS / 6 FAIL、rc=1**（`Vast 注入 ⇒ rc≠0 期望非[0] 实际[0]`、点名配置/文件/两侧 md5 全缺）→ `cp` 还原、md5 相等且无注入残留 → 重跑 ⇒ 38/38 rc=0。

**逐项核验**：① 接点：`run()` chipyard 分支在逐 case 循环前**只调一次** `_ensure_chipyard_ready`；`ok=False` 抛 `PlatformError`，判词含配置/仿真器/窗口内两侧 md5/SV 路径/`sync_node_artifacts.sh` 提示；qemu/gem5 不调（代码 grep + 证据 monkeypatch 实测 `calls == ['chipyard']`）。② 口径：`verify(sim)` 不传 `bootrom` ⇒ `default_bootrom`（Vast→`bootrom_vast.bin`，窗口内 md5 `fd44fbfd…`）；`ctx.bootrom`（`bootrom_step5.bin`）被忽略且「两者 md5 不同」有断言；`run_arch.py` 唯一 chipyard 路径是 `arch_platform.run`（`--self-test` 走 `self_test_fail_closed` 不经 `run()`），确认无需改。③ 自跑：Tiny 用 shared sim 真实 PASS；Vast 用一致 sim PASS；**shared Vast sim 当前红**——reviewer 独立跑 guard rc=2、`ok=False`、窗口内 39 B 差、内嵌 `70aa1568…` ≠ canonical `fd44fbfd…`，点名 `WumingVastConfig`+`SparseTLROM.sv`；`shared_vast_known_red.log` 真实存在（含 FAIL/`RC=1`）；shared sim mtime 仍 15:01/15:06、canonical 固件 15:55 未变 ⇒ §3 单写者未破。④ 注入：Tiny rc=2 / Vast rc=1，均点名配置+文件+两侧 md5，`cp`+md5 还原后 rc=0；注入只写证据目录 `*-inj` 副本（fixtures 与 assets md5 复核一致）。⑤ `run.sh` 仓库根判据：在主工作树执行实测**拒绝 rc=2**（ISS-left-019）。⑥ `ISS-429` closed/`closed_in: M20`/`resolved_by: m20-testcases-054`，counts 同步（issues-left 27 open/6 closed）。⑦ 约束：不改 RTL/spec/契约/components、不重建 shared sim、无 `git checkout/restore/stash`、无 `pkill -f`、未提交 git。

**部署影响（合入后，architect 收尾须带上）**：shared Vast sim 将被新 guard fail-closed 拦下（shared Tiny 当前绿、shared Vast 红）。必须在 chipyard RTL 变更（`m20-chipyard-013/014`）落定后**重建一次** shared Vast（Tiny 若固件/hex 变则同）再跑 Vast 用例。重建（chipyard 源树内）：`rm -rf generated-src/chipyard.harness.TestHarness.WumingVastConfig .classpath_cache/chipyard.jar` → `make verilog CONFIG=WumingVastConfig -j32` → `make CONFIG=WumingVastConfig -j32`（Tiny 同理 `WumingTinyConfig`）；验证判据：`python3 tools/testcases/lib/bootrom_guard.py --sim <simulator-chipyard.harness-WumingVastConfig>` rc=0 且窗口内 md5 == `bootrom/step5/bootrom_vast.bin` 窗口内 md5（canonical 当前 `fd44fbfdcc292a9470131262a9043717`），随后节点重跑 `tools/infra/sync_node_artifacts.sh <host>`。

**Finding（非阻断，文档级）**：任务书「遗留问题」已写明 shared Vast sim 未重建、不重建则新 guard 持续报红、需 chipyard 组件任务重出 hex patch 后重放/重建，但**未点名 `m20-chipyard-013/014`、未写上述重建命令与 md5 判据**（正文见上段）——按 §6.5 记 finding，由 architect 收尾补一句，不返工。

**判决：Accepted**（验收命令块在 reviewer 重跑下全部通过、约束无违反）。
