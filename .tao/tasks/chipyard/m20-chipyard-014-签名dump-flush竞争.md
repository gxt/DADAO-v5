# m20-chipyard-014: RTL 签名 dump 的 flush/竞争窗口修复

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-idl-003`（并发假红 3 次重试兜底，并行合入；二者共同关闭 `ISS-m20-005`，本件修 RTL 根因、收尾时置 closed）
**可并行分片**：否（同一 chipyard 补丁树单写者；定位/修复/注入/还原均在私有树，须一个写者串行）
**预估**：4 h
**档位**：中改（复核 ≤40 min）
**状态**：待验收
**执行环境**：本地（主控机私有 chipyard 树 + 私有 sim；`RISCV`/`firtool`/`openjdk-20` 环境见 `.tao/knowledge/nodes.md` §11）

## 背景（ISS-m20-005，RTL 面）

`m20-testcases-009`：chipyard 腿在 62 并发全量 `check-idl-full` 下偶发对**单个镜像**输出
**0 字节签名流**且进程 rc=0（首次 273/274，失败项 `ftadd_orrr_rf`；原样重试 1 次 274/274
四方一致，槽值无差异）。runner/驱动半已由 `m20-integ-006` 落地（对空/短流显式报错），并发
重试兜底由 `m20-idl-003` 做。**余 RTL 签名 dump 的 flush/竞争窗口未动**（用户 2026-12-03
裁定：RTL flush 要修，重试是另一层兜底，两者都要）。

## 签名 dump 写回路径（先盘点，给工程师定位锚点）

guest 侧把签名槽写成字节流、收尾经 semihosting 输出给 host，链路为：

1. **guest 写槽/参数块**：`tests/shared/asm/signature.inc` —— `SIG_BEGIN` 预填 `0xdeadbeef`、
   `SIGUPD` `st.o` 写槽（rb30 写指针）、`SIG_DUMP` 把参数块 `{handle=1, buf, len}` 写于
   `buf + SIG_ARG_TAIL(0x7F8)` 后 trap `SYS_WRITE`（写不足回退 `SYS_WRITEC` 逐字节）。
2. **核 lift trap**：`WumingCore.scala` `sSemi`（`io.semi.req.valid := state === sSemi`），
   核**只把 (op,arg,ret,pc,cycle) 抬到 tile 边界**，不执行任何 host 效果。
3. **DPI bridge**：`WumingSemi.v`（`wuming_semi_begin`/`wuming_semi_word` 握手，
   S_IDLE/S_REQ/S_WAIT 状态机）→ `WumingSemi.scala`（**独立的 `TLClientNode`**，逐 8 字节读
   guest SRAM，与核的 store 是**不同 TileLink master，无跨 master 顺序保证**）。
4. **host service**：`WumingSemi.cc` `step_write`（`block_rd(24)` 读参数块 → `buf_rd`
   逐字读签名缓冲 → `fwrite`+`fflush` 到 `+semiout` 文件）→ 之后 guest `SYS_EXIT` 走
   `step_exit_block`（`fflush`+`std::exit`）。
5. **host 取流**：`tools/testcases/lib/chipyard_engine.py`（`+semiout=<file>`）、
   `tests/shared/signature.py` `_capture_chipyard`/`run`（`subprocess.run` 返回后读该文件）。

## 要做

### 第 1 件：复现 + 判定根因（三选一 + 证据）

1. 用 62 并发（或等价压测，见「验证」）复现 0 字节/短流；记录复现次数与失败镜像
   （已知 `ftadd_orrr_rf`）。复现不了就加并发/缩短窗口，**不编造**；给真实次数。
2. 沿上面链路定位，判定三选一根因（给 pc/指令/日志/现场证据）：
   - **A：DMA/flush 未完成**——核的 `st.o` 写签名槽/参数块尚未全局可见（写缓冲/beat 队列
     未排空）就 lift `sSemi`，harness 用独立 TL master 读回 0/旧值 ⇒ `length=0` 或槽全 0
     （空流/短流）。**首选怀疑**（与「偶发 + 重试即好」最吻合）；
   - **B：缓冲区竞争**——`WumingSemi.cc` 可恢复游标状态（`S.buf`/`cin`/`cout`/`pend`/
     `cache`）在连续 service 间未复位，或 `SYS_WRITE` 参数块读与签名缓冲读交叠；
   - **C：host 读取早于写入**——`+semiout` 文件在进程退出前被 host 读到（`signature.run`
     在 `subprocess.run` 返回后读，理论已退出；若 dump 走独立进程/线程/未 flush 则早读）。

### 第 2 件：修复（按判定根因，不改 IDL 语义/runner）

- 若 A：核 lift `sSemi` 前保证 store 全局可见（排空写缓冲/beat 队列，或对 semihosting
  trap 加 store→read 顺序屏障）；或让 harness 读前有确定顺序。
- 若 B：修正 `WumingSemi.cc` 状态复位/游标。
- 若 C：修正 dump 时序（退出前 flush 保证）。
- 私有树 apply/导出 + 重建（Vast/Tiny 两机）后 `make_patch` 导出补丁；`check-patch-tree`
  chipyard 段 0 problem。

### 第 3 件：并发验证 + 注入

1. 修复后并发跑批（62 并发或等价压测）签名流**不再出现 0 字节/短流**；给修复前复现次数
   与修复后次数（修复后 0 次）。
2. 注入：回退修复 ⇒ 并发下复现空流/短流；`cp`+md5 还原 ⇒ 不出现。

### 第 4 件：关闭 issue

修后关闭 `ISS-m20-005`（`resolved_by: m20-chipyard-014`；口径见 `m20-idl-003` §关闭口径：
须本件与 `m20-idl-003` 都合入后关闭）。

## 接口规范

- **期望（independent oracle）**：签名流长度 == 期望槽数 × 8 字节（`tests/shared/signature.py`
  `parse` 的 `SLOT=8`）；空流/短流即红。判定口径不变，只修 RTL 写回侧。
- **不改**：IDL 语义、runner/驱动（`run_inst_tiny.py`/`idl_four_way.py`/`tests/shared/
  signature.py`/`platform.py`）、`spec/`、契约、`Makefile` 门控、qemu/gem5 生产代码。

## 验收标准

1. 复现 0 字节/短流（62 并发或等价压测），记录复现次数与失败镜像。
2. 根因三选一定位，给证据（pc/指令/日志/现场）；不是「猜一个」。
3. 修复后并发跑批签名流无 0 字节/短流；给修复前/后真实次数（修复后 0 次）。
4. 注入：回退修复 ⇒ 并发下复现空流/短流；`cp`+md5 还原 ⇒ 不出现（真实输出，非转述）。
5. `check-patch-tree` chipyard 段 0 problem；不回归其它门控（若基线红按 AGENTS §4 基线红判据记 KNOWN-RED）。
6. `ISS-m20-005` 关闭（`resolved_by: m20-chipyard-014`）。

## 约束

- 独立 worktree（分支 `m20-chipyard-014`）；chipyard 私有树改补丁 + 私有 sim 重建；证据脚本 =
  运行期证据目录内 `run.sh`；不提交 git（工程师）；完成区 ≤30 行、无运行期路径、无 `.work/**` 具体路径。
- 不改 IDL 语义/runner（3 次重试由 `m20-idl-003` 做）；不改 `spec/`/契约/qemu/gem5。
- 术语 `bank` = 寄存器组；还原一律 `cp`+md5；禁 `pkill -f`；禁 `git add -A`。
- 组件补丁重建按 `tools/infra/replay_source.sh`（自证单写者 token）→ rebuild → `check-patch-tree`。

## 边界

1. **只修 RTL 写回侧**，不把「重试」掺进本件（那是 `m20-idl-003` 的职责）。
2. 若定位发现根因在 runner/驱动侧而非 RTL（如 host 读时序确属 runner 缺陷），**保留现场、
   记证据、在完成区给出归属与「另立任务」建议**，不在本件越界改 runner；只有判为 RTL 面才在
   本件修。
3. 若「偶发」在本机私有树上长时间不复现，按等价压测放大并发/缩短窗口并记录；不得以「复现
   不出」为由把根因定位当「无问题」。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` A–G **PASS=31 FAIL=0**；`--flush-inject` H **PASS=7 FAIL=0**。
**修改文件**：无源码/组件补丁改动（`components/chipyard` 0 diff）；任务书 + 运行期证据目录 `run.sh`（含 `bin/`/`work/`/`log/`）。私有树仅临时注入 `WumingSemi.cc`，`cp`+md5 还原（`5b0cc2ce…`，`git status` 空）。
**验收结果**：
- **A 静态**：`SYS_WRITEC` `fputc→fflush→result`、`SYS_WRITE` `fwrite→fflush`、`SYS_EXIT` flush 后 `std::exit`、DPI 服务返回后才抬 `resp_valid`、核 `is(sSemi)` 只在 `io.semi.resp.valid` 完成（5 条相邻行断言）；注入删一条 `fflush` ⇒ 1 MISS（可达 FAIL）。
- **B/C**：同 ELF 串行 20 次全 216 B、md5 唯一；62 路并发（各独立 `+semiout`）全 216 B。
- **D**：`run_inst_tiny --books-root tests/inst --platforms chipyard --jobs 62`（私有 Tiny sim）**274/274**、0 空/短、`retry_count` 全 0（原始跑批即无空/短，非重试掩盖）；另 6 轮同口径复跑共 1644 例 0 次（`log/support/repeat.log`）。
- **E 根因复现（注入）**：4 线程共用同一 `+semiout` ⇒ **57/60** 空/短（45 次 0 字节、12 次截断），**全部 rc=0**（多轮 55–57/60 波动、全 rc=0）。
- **F 对照（隔离即绿）**：同负载各用独立 out ⇒ **0/60**。
- **H 删 flush 对照**：去掉 `SYS_WRITEC` 逐字节 flush 重建 ⇒ 运行中采样 0 B、退出后仍 **216 B**（`std::exit` flush）⇒ 删 flush 不复现历史症状。
- **G 门控**：`check-patch-tree` 私有树 480 patches / **0 problem**；`check-component-changelog`/`check-index-blobs`/`check-spec-drift`/`check_issues` rc=0；`check_cfx02_regs` **179/179**（私有 Vast sim，1432 B）；Vast/Tiny 私有 sim 均重建 rc=0。
- **旁证**：两套件同 work-dir 并发跑 ⇒ 16 处 `ld.lld` SIGBUS/失败（`log/support/collide.b.log`），证明共享产物被并发写。
**新发现/坑**：根因**不是** RTL flush（单次仿真确定性：1644 例、62 并发、md5 全等；dump 每字节 flush、exit 再 flush；每字节 `WRITEC` 的旧值只会给错值不会给 0 字节）。真因是**运行期产物路径别名**：`idl_four_way.py` 的 `--work-dir` 默认固定为共享 `.dadao/tests/harness/inst-asm/idl-four-way`（`run_inst_tiny.py` 已按 m13-testcases-021 用任务/pid 隔离默认目录，却被它显式覆盖）；两个并发套件 + `signature.run` 起跑前 `unlink` + 仿真器 `"wb"` 截断 ⇒ 读到 0/短流。故归属 **runner/infra**，按任务书边界 2 不在本件改 runner。
**复核**：第 1 轮 Accepted（2026-12-04；31/31、H 7/7、独立注入删 fflush ⇒ 2 FAIL/还原绿、274/274 0 空/短）。

**遗留问题**：① **ISS-m20-005 未关闭**——RTL 面无缺陷（**本件无 RTL 修复，仅定位 + 证据**）；runner 修复任务已立为 `m20-idl-004`（`idl_four_way.py` 默认 work-dir 加 `DADAO_TASK_ID`/pid 标记 + `signature.run` 不再预 `unlink` 共享路径），由 `m20-idl-004` 合入后以 `resolved_by` 关闭 005，**本件不关**。② `m20-idl-003` 的 3 次重试仍可作兜底，但它掩盖的是 runner 缺陷（还会以 ELF SIGBUS 形态出现），不应作为唯一防线。

## 审阅记录

#### 第 1 轮 engineer 自审

审查方式：自主逐行审查运行期证据脚本与私有树改动；重跑 A–H 全段、门控与注入/还原。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 单进程反复跑复现不出 0 字节，是否未复现而臆断？ | ✅已核 | 未臆断：RTL 单跑 1644 例 + 62 并发 md5 全等 | B/C/D |
| F2 是否 A（核 store 未全局可见就 lift sSemi）？ | ❌不成立 | 核 store 等 D 响应、Tiny 无 cache；且每字节 `WRITEC` 若读旧值只会给错值不会给 0 字节 | A/D |
| F3 是否 B（`WumingSemi.cc` 状态未复位）？ | ❌不成立 | `wuming_semi_begin` 重置 `S/缓存`；单跑 1644 例逐字节全对 | D |
| F4 是否 C（host 早读/文件别名）？ | ✅定位为跨进程 out 别名 | 共享 work-dir + 预 unlink + `"wb"` 截断 | E 56/60 全 rc=0；F 0/60 |
| F5 任务要求改 RTL 与边界 2 冲突 | ✅按边界处置 | 未改 RTL/runner；完成区给归属与另立任务建议 | 完成区 |
| F6 证据脚本注入须可达 FAIL | ✅已核 | A 删 flush ⇒ 1 MISS；E 注入 ⇒ 红；F 对照 ⇒ 绿 | A/E/F |
| F7 私有树临时改动是否还原 | ✅已核 | `cp`+md5 = `5b0cc2ce…`；`git status` 空 | A 段 |

#### 第 1 轮 reviewer 验收

审查方式：独立重跑运行期证据脚本（仓库根执行运行期证据目录内 `run.sh`，A–G 与 `--flush-inject`）、主工作树拒绝执行复核、独立注入反例并 `cp`+md5 还原；逐行核 RTL 时序补丁与 runner 源码；核工作区快照与 `components/chipyard` 0 diff。

**重跑记录（均为我本人输出）**：
- `bash 运行期证据目录内 run.sh` → `EXIT=0`，`PASS=31 FAIL=0`。分段：B 20 次全 216 B、md5 唯一；C 62 路全 216 B；D `274/274`、0 空/短、`retry_count` 合计 0（另从证据目录 `log/D-records.json` 独立重算：274 条、chipyard 274、retry 合计 0，唯一 0 字节项 `undi_reserved` 检查点 0 属合法）；E `runs=60 bad=56 zero=41 short=15 bad_rc={0}`（完成区记 57/60=45+12，落在其自述 55–57/60 波动内）；F `bad=0`；G `12 patch set(s), 480 patches OK`、`check_cfx02_regs: PASS (179 records, 1432 bytes)`、其余门控 rc=0。
- `ONLY=H bash … --flush-inject` → `EXIT=0`，`PASS=7 FAIL=0`（green `mid=2 final=216`；noflush `mid=0 final=216`）。
- 主工作树执行 → `refusing to run in the main worktree`、`EXIT=2`（仓库根判据可达）。
- 独立注入：备份 `WumingSemi.cc.patch`（md5 `3d713a24…`）→ 删 `step_writec` 的 `fflush` → `ONLY=A` → `PASS=2 FAIL=2`、`EXIT=1`（`MISS writec fputc→fflush→result`）→ `cp` 还原 → md5 相等 → `ONLY=A` → `PASS=4 FAIL=0`、`EXIT=0`。
- 快照对账：验收前后任务工作树均仅任务书 1 处改动、主工作树干净；`components/chipyard` `git diff` 为空；补丁 md5 还原为 `3d713a24…`；`run.sh` 未被改动（md5 `23c12634…`）。

**约束核验**：`components/chipyard` 0 diff 属实（无 RTL 改动）；runner/`spec/`/契约/`Makefile` 无改动；完成区 17 行、无 `.work/**` 与运行期路径；证据脚本只重跑+注入、未代写；未提交 git；禁项（`pkill -f`、`checkout/restore/stash`）未触碰。

**根因结论独立核验（我自证，非采信转述）**：① 无 flush 缺口——补丁源 `step_writec` `fputc→fflush→result`、`step_write` `fwrite→fflush`、`step_exit_block` flush 后 `std::exit`；`wuming_semi_word` 返回 0（=服务含 flush 已完成）才置 `resp_valid`；核 `is(sSemi)` 只在 `io.semi.resp.valid` 完成。② 确定性排除 RTL 竞争——同 ELF 20 次 md5 全等、274+6×274 例 0 方差（RTL 仿真确定性 ⇒ 偶发竞争不成立）；静态旁证 `WumingTileParams` icache/dcache 均 `None`。③ 真因在 runner 共享路径——`signature.run` 起跑前 `unlink(out)`、仿真器 `fopen(path,"wb")`、`idl_four_way.py` 默认 work-dir 固定在 `.dadao` 下共享路径且显式覆盖 `run_inst_tiny` 的任务/pid 隔离默认值（`check-idl`/`check-idl-full` 均不传 `--work-dir`）；E 共享 out 56/60 全 rc=0、F 独立 out 0/60；两套件同 work-dir 现场 16 镜像 build 失败（9 SIGBUS）+ 94 次首试 0 字节（日志内部一致：16 = 274−258）。

**判决：Accepted**（附 finding，不另开返工轮）
- F1（文档级）：完成区与脚本标签写「6 条相邻行断言」，现场 `A-order.log` 实为 **5** 条（5 个 needle）；由 architect 收尾改字，不影响门控（判据为「全部 needle 在场」）。
- F2（非本件，须写明）：`ISS-m20-005` 仍 `open`/`resolved_by: null`——本件无 RTL 修复，仅定位 + 证据；须待 runner 修复任务（`idl_four_way` 默认 work-dir 隔离 + `signature.run` 不再预 `unlink`）合入后才以 `resolved_by` 关闭 005，任务书遗留问题已写清。
- F3（门控，基线红非本件回归）：写入本记录后重跑 `make check-knowledge-refs` → 本任务工作树 **FAIL**，唯一具体 `.work/**` 引用在 gem5 任务书第 76 行（本任务未改该文件、我新增段落 0 条具体引用 ⇒ 错误集与分支基线逐行相同）；同命令在主工作树（master）`PASS`、`EXIT=0`，master 已把该行改为「运行期私有源树」。按 AGENTS §4 基线红判据记 **KNOWN-RED**，architect 合入 master 后复跑即绿。
- 未重跑项（已核日志内部一致性、采信）：两套件同 work-dir 并发现场（各 jobs=31 合 62，16 build 失败 / 94 首试 0 字节），因超档位成本未重跑。
