# m20-testcases-054: chipyard TLROM 一致性校验（ISS-429 选 A 收口）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无硬执行依赖（知识依赖：`m20-infra-016` 已建 `tools/testcases/lib/bootrom_guard.py` 并在 `tests/ee-tiny/run_inst_tiny.py`（Tiny）、`tools/testcases/lib/chipyard_engine.py` 接线，2026-12-01）
**可并行分片**：否（单点：`tests/arch/common/platform.py` 加一个前置校验 + `nodes.md` 一段 + 证据 `run.sh`；`platform.py` 为单写面）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min；一个前置函数 + 一段文档 + 证据脚本）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（第 1 轮 engineer 自审 / reviewer 验收待填）
