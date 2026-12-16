# m21-testcases-015: 随机差分——RTL 腿

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-011` + RTL trace producer（`m21-chipyard-025`）
**可并行分片**：是（`legs/rtl.py` 与 014 文件不交）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（小批 RTL 仿真）

## 背景

RTL 侧已有逐指令 trace producer（`m21-chipyard-025`）。本件把 fuzz 镜像接进去，做 IDL↔RTL 差分（小规模、节点批、进程复用、`+verbose` 流解析）。

## 范围

1. `tests/fuzz/legs/rtl.py`：镜像 → chipyard Verilator 运行 + trace/签名/退出码（复用 025 与 `tools/chipyard/inst_sweep.py` 的装载）。
2. `run.py` 支持 `--engine rtl`；失败定位 `seq`+字段；批跑控制（进程复用、超时、日志）。

## 验收

1. 30 例 IDL↔RTL 逐字段一致；差异按 `known-diff` 显式登记。
2. 注入：改 RTL 侧一条 trace ⇒ FAIL 且定位；`cp`+md5 还原回绿。
3. 只改 `tests/fuzz/`；不改 RTL 语义、不改 `spec/`/`contracts/`；不提交/不 push；完成区 ≤30、无运行期路径。

## 完成区

**测试结果**：30/30 例 IDL↔RTL 逐字段一致（每例 316 条记录、`--repeat 2` 两次 trace/签名逐字节一致）；known-diff 90 处 = 30 例 × 3（`semihost-syswrite-rd8` 的 `dst`/`val` + `semihost-syswrite-cfxtrap` 的 `exc`），无未登记差异；`test_rtl_leg.py` 17 例 OK（真实 RTL 例在 `DADAO_RTL_SIM` 下 1/1 PASS）。
**修改文件**：`tests/fuzz/legs/rtl.py`（新）、`tests/fuzz/run.py`、`tests/fuzz/test_rtl_leg.py`（新）、本任务书。
**验收结果**：
- 运行期证据目录内的 `run.sh`：**pass=22 fail=0、rc=0**（构建/批跑/check-trace/注入/还原/守卫/改动范围逐项打印期望·实际·rc）。
- 入口态：RTL 探针两次扫描（rb63/rb62）合并 **254 槽**、公共槽逐槽相等；IDL 以它为初态（Tiny power stub 在应用入口留残余值，不能假定复位全零）。
- 批跑：`engine=rtl records=316/例 failures=0 known-diff=90`；报告 `known_diff_kinds` 恰为两条窄登记；每例 `diff=None`、`repeat` 确定性与签名一致。
- 注入（独立 phase 目录）：改 RTL 侧 `seq=1 field=val` ⇒ 比对 **rc=1** 并打印 `seq=1 field=val`；`cp` 回写后 **md5 复归**（与原始一致）⇒ rc=0；把登记记录的 `exc.cause` 改错 ⇒ 仍判未登记 FAIL（登记不可当垃圾桶）。
- 主工作树守卫 **rc=2**；`git status` 改动仅 `tests/fuzz/` 3 文件 + 本任务书；`check-dirs`/`check-tests-index`/`check-knowledge-refs`/`check-manifests-guard`/`check-scope`/`check-comment-refs` 均 rc=0。
**新发现/坑**：① chipyard 的 `PRINTF_COND_` 由 `+verbose` 打开，025 的 `trace-wr/trace-retire` 也受它门控（缺 `+verbose` 时 0 行，本腿按「无 `trace-retire`」显式失败）；② Tiny `semiHostDirect=false` ⇒ RTL 把 `trap cfx_hmon,0x3FFxx` 当 **CFXTRAP 异常**交 hmon 固件，IDL/QEMU 直接应答 ⇒ 同一条 semihosting 调用记录只差 `exc`，已窄登记（要求 `{cfx:3,cause:1,ip:pc,info:insn}` 精确相等）；③ IDL 的 `SYS_WRITE` 返回请求长度且 `rd8` 被 taint 不列，RTL 无 rd8 写回 ⇒ 复用 QEMU/gem5 的 `semihost-syswrite-rd8` 窄条目；④ 私有 chipyard 树需把 `.conda-env` 软链到共享树，否则系统 java 21 跑 sbt 报 `bad constant pool index`；⑤ trace 走 stderr、日志按例落盘（单例约 1 万行）；⑥ 运行期 `run.sh` 的 `known-diff per example` 期望值用字面 `30` 而非 `$COUNT`（`COUNT≠30` 会假红、不假绿；运行期文件不入库，登记即可）。
**遗留问题**：无（`--shrink` 与 gem5 腿同口径不接收缩判据，属设计边界，非缺口）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `run.py` 的 `--compare-trace` 默认路径调用 `engine.compare_traces`，RTL 腿未导出 ⇒ AttributeError | ✅已修 | rtl.py 只读绑定 `idl_leg.compare_traces` | 证据 run.sh 的注入段 rc=1/rc=0 双向可达 |
| `exc` 登记要求 `info == insn` 字符串，实际是 64 位补齐（`0x000000007f0fff05`）⇒ 登记不可达 | ✅已修 | 期望改 `hex64(int(insn,16))`；单测 `_exc()` 同步 | `KnownDiffTest` 正/负分支全 PASS；批跑 known=3/例 |
| 缺 `+verbose` ⇒ trace 0 行（但半主机仍跑完，易被误判「仿真器没问题」） | ✅已修 | `observe` 加 `+verbose` 并在 `parse_log` 无 `trace-retire` 时硬失败 | 单例 316 条记录；反例失败信息明确 |
| 相对 `--rtl-sim` 配 `cwd=outdir` ⇒ FileNotFoundError | ✅已修 | `run_case`/`build_entry_state` 对 sim `resolve()` | 单例与批跑均通过 |
| BootROM power stub 在入口留残余寄存器（探针实测 rd25 等非零）⇒ IDL 若按复位全零起跑会整片误判 | ✅已修 | 新增 RTL 入口态探针（两基址转储、合并 254 槽、公共槽互核），IDL 以它为初态 | 30/30 逐字段一致；`entry probe slots=254` |
| 单测把 known-diff 数写死为 1（实际 3：dst/val/exc） | ✅已修 | 断言改为 `(name, field)` 三元组集合 | `RealRTLTest` 在 `DADAO_RTL_SIM` 下 PASS |

**判决**：以上 finding 全部已修并复验；证据脚本 22 项全 PASS（含注入 FAIL→`cp`+md5 还原回绿、登记反例仍 FAIL），可交独立复核。

#### 第 1 轮 reviewer 验收

**重跑（全部由我在任务 worktree 仓库根亲自执行，以下 rc 为真实退出码）**
- 仓库根执行运行期证据目录内的 `run.sh`：`summary: pass=22 fail=0`，**rc=0**（batch 30/30、316 条/例、entry probe 254 槽、known kinds 恰两条、30×3=90、注入 `seq=1 field=val` rc=1、`cp` 回写 md5 复归 rc=0、`exc.cause` 改错仍 rc=1、主工作树守卫 rc=2、越界改动 0）。
- `python3 tests/fuzz/test_rtl_leg.py`（设 `DADAO_RTL_SIM`）：`Ran 17 tests ... OK`，**rc=0**；不设该变量：`OK (skipped=1)`（16+1 跳过）。
- `run.py --engine rtl --seed 21015 --count 30 --repeat 2`（我另起 workdir）：`30/30 例通过（known-diff=90 耗时 8.1s）`，**rc=0**；报表 failures=0、records 集合 `{316}`、`diff` 非空 0 例、repeat 的 trace/签名 sha256 不一致 0 例、每例 known 恰 `{rd8·dst, rd8·val, cfxtrap·exc}`、30 个互不相同的退出码。
- `tests/fuzz/test_*.py` 全套（coverage/gem5/idl/layout/qemu/rtl/rules/shrink/trap）**rc=0**（`test_rules`/`test_shrink` 单独取退出码，非管道）。
- `make check-knowledge-refs check-comment-refs check-tests-index check-dirs check-manifests-guard check-scope` 逐条 **rc=0**。

**known-diff 窄口径（最大风险项）**：我基于真实批跑产物自建 14 项负分支，`fails=0`——错 `seq`（同服务）、非 rd8 的 `dst`/`val`、`rd8+rd9` 混合、`rd9`、`exc.cause`/`cfx`/`ip`/`info` 各改错、方向反转（left 带 exc）、服务号改 `SYS_EXIT`、非 `trap_ciii_cfx` 记录、`field=pc`、`seq` 越界，**一律不命中**；正分支恰 3 处（seq=307 的 dst/val→`semihost-syswrite-rd8`、exc→`semihost-syswrite-cfxtrap`），无第 4 处。

**复用/解析**：`WUMING_WR`/`WUMING_RET` 正则与 `WumingCore.scala.patch` 的 printf 逐字段对齐；真实日志全量解析 1821 条；错配挂起写 / 无 `trace-retire` / 尾部悬空写三种注入均抛 `TraceFormatError` 硬失败（非静默跳过）；`inst_sweep.assemble`、`+loadmem=`、`+trace-field=1`、`+verbose` 均在用；入口态 `entry-rtl.json` 254 槽、`rd0`/`rb0`=0、实测 14 个非零残余槽（佐证「不能假定复位全零」）。

**窗口过滤**：抽 ex000——全量 1821 条 → 窗内 316 条，`seq` 连续 1..316；RTL/IDL 两侧首记录（`pc=…2000`）与末记录（`pc=…24ec`）逐字段相同，`window_records` 结果与落盘 trace 一致。

**独立注入（改被测产物 → FAIL → 还原 → 回绿）**：把 `rtl.py` 的 exc 登记判据改 `if False`（垃圾桶）⇒ `run.sh` **rc=1**、`pass=20 fail=2`（`perturbed exc rc 期望=1 实际=0`）；改 `classify_known_diff` 恒返回 `None`（过窄）⇒ **rc=1**、`pass=14 fail=8`；`cp`+md5 还原后 `run.sh` **rc=0**、`pass=22 fail=0`、md5 复归 `1c64b712…`。

**约束核验**：改动集 = `tests/fuzz/legs/rtl.py`、`tests/fuzz/run.py`、`tests/fuzz/test_rtl_leg.py` + 本任务书共 4 个，`components/`/`spec/`/`contracts/` 改动 0；`HEAD==484285942==基线`、0 提交、无 upstream（未 push）；审查前后 `git status --porcelain -uall` 快照逐行相同、4 文件 md5 与注入前一致；完成区 12 行 ≤30 且无运行期路径；`run.py` 改动经 `git diff` 核对为纯增量（gem5/qemu/idl 分支行为不变）。

**发现（不阻断，交 architect 收尾改）**：① 任务书**范围 2** 写 `driver.py`，实际驱动是既有 `run.py`（014 同款笔误，014 已在完成区注明、本件未注）；② `legs/__init__.py` 仍写「后续 RTL」未同步；③ `run.sh` 的 `known-diff per example` 期望值用字面 `30` 而非 `$COUNT`（`COUNT≠30` 会假红、不假绿）；④ `_arch_writes` 文档称「两侧投影为空」但代码只投影 RTL 侧（本批 ldm/stm 故障记录 0 条、未触发；该不对称只可能假红、不假绿）；⑤ 本机未装 `pyflakes`（**未**换命令冒充，以全套用例实际导入运行为替代证据）。

**判决**：**Accepted**——验收命令块在我的重跑下全部通过、known-diff 两条窄登记的正/负分支双向可达、注入→FAIL→还原→回绿独立复现、约束无违反。
