# m20-chipyard-012: canonical `build-bootrom` RTL 腿 strip/window（ISS-480）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m21-chipyard-009`（同组件单写者）；`m20-chipyard-011` 之前/之后均可，串行
**可并行分片**：否
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树）

## 问题（ISS-480，P3）

`make build-bootrom` 的 canonical RTL 腿在 `m20-gem5-013` 后仍红：未 strip 的 hmon ELF 为 7248 B，越过 `0x2800`–`0x4420` 的可用窗口。`m20-chipyard-010` 用入库的 `llvm-strip --strip-all` 后 hex 绕过，但 canonical 构建仍失败。

## 目标

- 让 `build-bootrom` 的 RTL 腿对 hmon ELF 统一 `llvm-strip --strip-all`（或等价）后再收进窗口；Tiny/Vast 两配置都按实际窗口。
- 不靠放宽/重排窗口掩盖；如果必须改窗口，给实际段大小依据并同步 tests。
- 验证：`make build-bootrom` rc=0；RTL hmon 可启动/探针过；`check-patch-tree` 私有树 chipyard 段 0。
- 注入：去掉 strip ⇒ 原 7248 B 超窗红；`cp`+md5 还原 ⇒ 绿。
- 不改 `WumingFP`；不综合；不改 spec/契约/版本。

## 验收

- `make build-bootrom` rc=0（两配置）；探针/注入红绿；私有树 base+1、`make_patch` 导出；不提交 git；证据 `run.sh`；完成区 ≤30 行。

## 约束

独立 worktree（分支 `m20-chipyard-012`）；等 018 释放后从 master 起；私有树；`cp`+md5；禁 `pkill -f`；号段 `ISS-m20-610`–`619`。

## 完成区

**测试结果**：运行期证据目录 `run.sh`：`SKIP_BUILD=1` 全量 A/B/C **25/25 PASS**、rc=0；`--inject` D **9/9 PASS**、rc=0；主工作树执行 ⇒ rc=2。
**修改文件**：`tools/testcases/arch/build_step5_bootrom.py`（新增 `--llvm-strip`，对 hmon 打包 `--strip-all` 副本）、`Makefile`（`LLVM_STRIP_BIN` + 存在性检查 + 4 处 build 调用传参）、`tests/ee-vast/README.md`（窗口=文件长说明）、本任务书。私有树/组件补丁 0 改动。
**验收结果**：
- `make build-bootrom` rc=0：hmon `tiny/hmon.elf` 7248 B（未 strip，> 窗口 7200 B）→ `llvm-strip --strip-all` 5656 B；RTL 腿表项 `type=1 off=0x2800 size=5656`（末址 `0x3E18` ≤ `0x4420`）。
- 产出的 `bootrom.vast.hex` 与 RTL 资源（组件补丁应用后）逐字节一致（md5 `92603236…`）；`bootrom.tiny.hex` 亦一致（md5 `24f814be…`；Tiny 平铺 hmon 段 1348 B ≤ `0xC00`）。
- RTL 探针：Vast `arch-ptw-015`（ILLI→hmon 分派）rc=0、`host exit status 0`（sim md5 `30ae8da4…`）；Tiny `tiny_hmon` 套件 guest rc=33 / `host exit status 33`（sim md5 `c69066d2…`）；elab/Verilator `%Error`=0。
- 注入：去掉 `strip-all` 调用 ⇒ `hmon ELF is 7248 bytes; it passes the smon offset 0x4420` 红（build rc≠0）；`cp`+md5 `8dc9acd0…` 还原 ⇒ rc=0、hex md5 回 `92603236…`。
- 门控：私有 `check-patch-tree` rc=0、0 problem、chipyard 35 patch(es)（=series 现场行数）；`check-knowledge-refs`/`check-index-blobs`/`py_compile` rc=0；`make_patch` 幂等（0 written，2 unchanged）。
**新发现/坑**：① RTL 腿窗口比较 ELF **文件长**（firmware 原样加载 ELF），symbol/string 表运行期无用但占窗口；strip 只删非装载段，语义不变。② `bootrom.vast.hex` 本是 010 手工 strip 产物，本件让 canonical 路径重现同字节（补丁无变更）。③ Tiny 用 `objcopy -O binary` 平铺段，文件长与其窗口无关。④ 010 的 `m20cfx65` 探针期望已被 spec-010 B（cg15 rc3/cg8 rc2 ⇒ CFXREG）淘汰；Vast 改用 `arch-ptw-015`、Tiny 用 `tiny_hmon`。
**遗留问题**：
- ① D 段 `inject: build tool changed` 用 `git diff --name-only` 判非空，任务改动未提交时恒非空、无可达 FAIL；建议改比注入前后 md5（本件不改脚本，留待后续加固 run.sh）。
- ② 失败时汇总行仍打印 `PASS (14 passed, 2 failed)`，以退出码为准；不改脚本。
- 基线观察：`check_comment_refs --check` 全仓红（1000+ 既有命中，与本次改动无关，归 m20-infra-022）。
**复核**：第 1 轮 Accepted（2026-12-03；25/25、9/9、独立反例全过）

## 审阅记录

#### 第 1 轮 reviewer 验收（2026-12-03）

**重跑（均本人执行于仓库根；`run.sh` = 运行期证据目录内的 `run.sh`）**
- `make build-bootrom` ⇒ rc=0；RTL 腿表项 `type=1 off=0x2800 size=5656`（末址 `0x3E18 ≤ 0x4420`）、smon `6456`；`tiny/hmon.elf` 7248 B 未 strip；`bootrom.vast.hex` md5 `92603236…`、`bootrom.tiny.hex` `24f814be…` 与私有树 RTL 资源逐字节同；Tiny `hmon@0x0800(1348) ≤ 0xC00`。
- `SKIP_BUILD=1 run.sh` ⇒ rc=0、**25/25 PASS**（check-patch-tree rc=0/0 problem/35 patch = series 行数、check-knowledge-refs rc=0、Vast `arch-ptw-015` host exit 0、Tiny `tiny_hmon` guest 33/host 33、hex == 资源、表项 size == strip 后字节数）。
- `run.sh --inject` ⇒ rc=0、**9/9 PASS**（注入 ⇒ build rc≠0 且命中 `hmon ELF is 7248 bytes; it passes the smon offset 0x4420`；`cp`+md5 还原 ⇒ rc=0、hex md5 回 `92603236…`）。
- 主工作树执行 ⇒ `refusing to run in the main worktree`、rc=2。
- **独立反例（reviewer 自选，注入点与 engineer 不同）**：删 Makefile RTL 腿的 `--llvm-strip` ⇒ `make build-bootrom` rc=2、同条 7248 B 窗口红；同状态下 `ONLY=A run.sh`（不带 SKIP_BUILD）⇒ rc=1、2 FAIL；`cp`+md5 还原（`3d5350de…`）⇒ `ONLY=A run.sh` rc=0 16/16、`make build-bootrom` rc=0、hex md5 回原值。

**约束核验**：改动仅 4 文件（builder / Makefile / `tests/ee-vast/README.md` / 本任务书），无未跟踪残留；无 `WumingFP`、无 `spec/`、`.tao/contracts/`、版本改动；私有树 `git status` 空且 base+1；`components/`+`manifests/` 0 改动；`run.sh` 无 `pkill`/`git checkout|restore|stash`；审查前后 4 文件 md5 与 `git status --porcelain -uall` 逐行一致（注入已按 `cp`+md5 还原）。根因属实：窗口比较 ELF 文件长（7248 > 7200），strip 仅删非装载段（PT_LOAD/`e_entry` 不变），4 处 build 调用均传 `--llvm-strip`。

**非阻塞 finding**：① D 段 `inject: build tool changed` 用 `git diff --name-only` 判非空，任务改动未提交时恒非空、无可达 FAIL（建议改比注入前后 md5）；② 汇总行失败时仍打印 `run.sh: PASS`（以退出码为准）。建议 architect 收尾顺手修。

**判决：Accepted** —— 验收命令块在本人重跑下全绿、约束无违反；完成区数字与实测逐条一致（模拟器二进制未由我重建，采信其存在/md5，两腿探针由我实跑）。

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| strip 是否改变装载语义（不能只断言体积） | ✅已修 | 由 builder 统一 strip，不改镜像布局 | 自建 Vast/Tiny sim 实跑：`arch-ptw-015` rc=0、`tiny_hmon` rc=33 |
| 直接在 Makefile 删 strip 行做注入会破坏续行语法 | ✅已修 | 注入点改到 `stripped_copy` 的 strip 调用 | 注入 ⇒ 7248 B 窗口错误；还原 md5 回绿 |
| 只 strip hmon、不 strip smon 是否遗漏 | ✅已修（口径） | smon 6456 B，距表 0xE000 有 33 KiB 余量；保持其字节不变以维持已入库 hex | 表项 smon=6456；`bootrom.vast.hex` md5 与资源一致 |
| `--llvm-strip` 可选 ⇒ 未来误删参数会静默回归 | ✅已修 | Makefile 4 处 build 调用均传参；缺参即被窗口检查抓红 | `--inject` 实测红 |
| 证据借用 011 私有树 sim 不可复现 | ✅已修 | 本任务私有树自建 Vast/Tiny sim | sim md5 `30ae8da4…`/`c69066d2…`；run.sh 内 `build_sim.sh` |
