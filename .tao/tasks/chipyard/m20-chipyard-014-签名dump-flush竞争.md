# m20-chipyard-014: RTL 签名 dump 的 flush/竞争窗口修复

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-idl-003`（并发假红 3 次重试兜底，并行合入；二者共同关闭 `ISS-m20-005`，本件修 RTL 根因、收尾时置 closed）
**可并行分片**：否（同一 chipyard 补丁树单写者；定位/修复/注入/还原均在私有树，须一个写者串行）
**预估**：4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
