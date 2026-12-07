# m19-gem5-007: `swym` 2+N 收口（compare_chipyard 代码 + b6 注释）

**模块**：gem5
**项目里程碑**：M19
**依赖**：`m19-gem5-006`
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：已验证

## 背景

`m19-gem5-005/006` 把行为层与工具链对齐到契约 `swym` = **2+N**。复核又发现两处仍写 1+N：

1. `tools/gem5/compare_chipyard.py` 的 `model_total_cycles` 对 `swym` 仍 `return 1 + …` —— 这是**代码行为**（不是注释），会让「chipyard 实测 vs 模型」的对比对 swym 例恒差 1 拍，可能把真实差异判成模型错。
2. `components/gem5/patches/src/arch/dadao/exec/b6.{hh,cc}.patch` 的 swym 注释仍写 `total 1 + N cycles`（注释，非行为）。

## 目标

1. `tools/gem5/compare_chipyard.py::model_total_cycles` 的 swym 分支改为 `2 + N`（与 `wuming_latency.hh` 的 `extra = 1 + N`、gem5 `execute()` 已花 1 拍的口径一致）。
2. `b6.{hh,cc}.patch` 的注释改 `2 + N`；若这两份是生成/导出物，按仓库既有方式重导出（`make_patch.py`），index 一致。
3. 检查是否还有其它 `1 + N`/`1+N` 的 swym 口径（全仓 grep，列出命中并逐条判定：行为/注释/历史记录；历史记录不改）。

## 验收（逐条贴真实 rc/输出）

1. `grep -rn "swym" tools/gem5/*.py components/gem5/patches/src/arch/dadao/ | grep -n "1 *+ *N\|1+N"` 只剩历史/changelog 类命中，其余为 0；给最终 grep 输出。
2. `compare_chipyard.py` 对 swym 例的模型周期 = 2+N（给 N=0/1/3 三点的函数输出，或对一条真实 swym 例跑一次对比并贴差值）。
3. 可达 FAIL：把 `model_total_cycles` 改回 `1 +` ⇒ 断言红；`cp`+md5 还原回绿。
4. 门控：`check-wuming-cycles`、`check-patch-tree`（gem5 段）、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs` 真实 rc=0。
5. 证据脚本按 `docs/Process-07 §5a'` 用 cwd 推根（主工作树 cwd ⇒ rc=2）。
6. 不改 RTL/spec/契约、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有 gem5 树（`tools/infra/private_source.sh gem5 m19-gem5-007`），共享树只读。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` **21/21 PASS（rc=0）**，复跑同。S1 `model_total_cycles` 对 swym 例 N=0/1/3/4095/无立即数 ⇒ **2/3/5/4097/2**；S2 扫描面含 `components/gem5/README.md`，swym+`1+N` 仅剩 3 条（extra、isa 说明、001 历史）stale=0；S4 注入 compare `1 +` ⇒ rc=1、S4b 向 README 追加 stale `1 + N` ⇒ rc=1，均 `cp`+md5 还原回绿。
**修改文件**：`tools/gem5/compare_chipyard.py`（swym total `1 +`→`2 +`，注释改 m19-gem5-005）、`tools/gem5/gen_wuming_cycles.py`（swym 行注释 "contract's 1 + N"→`2 + N`）、`components/gem5/patches/src/arch/dadao/exec/b6.{hh,cc}.patch`（`total 1 + N cycles`→`2 + N`；`make_patch.py` 重导出 **2 written / 107 unchanged**，index/hunk 同步，`series` 109 不变）、`components/gem5/README.md`（L49 总时延/L108 策略/L109 中断窗口三处 `1 + N`→`2 + N`）、`components/gem5/changelog.md`；本任务书。
**验收结果**：门控真实 rc=0——`check-wuming-cycles`（`GEM5_SRC`=私有树；15 PASS/0 FAIL，3 个 artifact-up-to-date）、`check-patch-tree`（`DADAO_SOURCE_ROOT`=farm；gem5 段 109 patch **实检非 skip**，`12 patch set(s), 474 patches OK`）、`check-component-changelog`（11 文件×4 断言）、`check-index-blobs`（362 new-file OK）、`check-knowledge-refs`（悬空 0）。§5a' 两态：任务 worktree cwd `run.sh` rc=0；主工作树 cwd 打印 `refusing to run in the main worktree (/mnt/tao/DADAO-v5)` 且 **rc=2**。`git status` 仅 7 个受控改动（6 文件 + 任务书），`spec/contracts/idl/fpga/chipyard` 零触碰。
**新发现/坑**：① `b6.cc` 的 `total 1 + N` 注释与 `swym` 不在同一行，"按 swym 行 grep" 会漏，须按文件扫；② `components/gem5/README.md`（L49/L108-109）三处 `1 + N` 已按主会话裁定并入本任务改 `2 + N`（见下）；`tools/chipyard/*`、`tests/inst/12-misc/swym_oiii_imm.S`、`spec/SimRISC-12` 的 `1+N` 属 chipyard/spec（M19 译码 +1 后由契约 2+N 覆盖），不改；③ 任务 worktree 未预置运行期软链（已按 006 经验补建，gitignore 覆盖）。
**遗留问题**：无（未跑全量 gem5 构建：改动只涉 Python 模型函数、注释、README 与收口脚本，门控与探针覆盖）。

**主会话裁定并入（2026-12-03）**：`components/gem5/README.md` 三处 `1 + N` 一并收口——L49 `总时延 1 + N`→`2 + N`、L108 `1 + N 策略`→`2 + N`、L109 `「1+N 期间不取中断」`→`「2 + N 期间不取中断」`（口径：total = 2 + N、extra = 1 + N）。S2 扫描面加入 README 且新增 S4b 注入（追加 stale `1 + N` ⇒ 红，cp+md5 还原 ⇒ 回绿）；`run.sh` 复跑 **21/21 rc=0**、主工作树 cwd **rc=2**，五门控 rc=0；仍不提交 git。

## 审阅记录

### 第 1 轮 engineer 自审

运行期证据目录内的 `run.sh` 检查项：S1 model 周期、S2 静态扫描（含 README）、S3 b6 补丁/series、S4/S4b 注入（compare / README）、S5 五门控、S6 变更范围；本次 21/21 PASS。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `b6.cc` 也有 `total 1 + N` 注释（与 swym 不同行，按助记符 grep 漏检） | ✅已修 | 私有树 `b6.cc` 同改 `2 + N` 并重导出 | S3：两 patch 均含 `total 2 + N`、无 `total 1 + N` |
| `gen_wuming_cycles.py` 注释称契约是 `1 + N`（已过时） | ✅已修 | 注释改 `2 + N`（不参与生成物） | `check-wuming-cycles` rc=0；S2 stale=0 |
| 完成区写入具体 `.work/…` 路径 ⇒ `check-knowledge-refs` rc=2 | ✅已修 | 改为"运行期证据目录内的 `run.sh`"、软链去具体路径 | 复跑 `check-knowledge-refs` rc=0（"0 具体 `.work/**` 引用"）、`run.sh` 17/17 |
| `components/gem5/README.md`（L49/L108-109）仍写 `1 + N` | ✅已修 | 主会话裁定并入：三处均按 total/窗口口径改 `2 + N` | S2 README 三条 required 命中；S4b 注入 stale ⇒ 红、还原回绿；`run.sh` 21/21 |

逐行审查确认（无 finding）：① `model_total_cycles` 返回 total，`model_extra` 与 C++ `extraFromTotal(total)` 各减 1 ⇒ swym total 2+N / extra 1+N，无双重扣减（S1 得 2/3/5/4097）；② `make_patch.py` 只重写 b6.{cc,hh} 两份（107 unchanged）、`series` 109 行无 diff（S3）；③ 注入前后 md5 不同（非空注入）、还原 md5 与注入前相同（S4/S4b）；④ 主工作树 cwd rc=2、任务 worktree cwd rc=0（§5a' 两态实跑）；⑤ README 三处均指 total/中断窗口（非 extra），改 `2 + N` 无语义错位，S4b 证明 README 纳入后扫描可达 FAIL。

### 第 1 轮 reviewer 验收

**重跑记录**（reviewer 独立执行，命令均在任务 worktree 仓库根；证据 = 运行期证据目录内的 `run.sh`）：
- 证据脚本：`summary: PASS=21 FAIL=0`、`EXIT=0`；主工作树 cwd ⇒ `refusing to run in the main worktree (/mnt/tao/DADAO-v5)`、`EXIT=2`（§5a' 两态均实跑）。
- 五门控直跑各取被检命令自身退出码：`check-wuming-cycles` rc=0（15 PASS / 0 FAIL、3 artifact-up-to-date）；`check-patch-tree` rc=0（`gem5: 109 patch(es)` 实检非 skip、`12 patch set(s), 474 patches OK`）；`check-component-changelog` rc=0（11 文件×4 断言=44 项）；`check-index-blobs` rc=0（362 new-file OK）；`check-knowledge-refs` rc=0（悬空 0、0 具体 `.work/**` 引用）。
- 独立注入（非脚本内置项）：README L49 `总时延 2 + N 拍`→`1 + N 拍`（md5 `9b804da9…`→`ce1b5f47…`）⇒ 复跑同一脚本 `summary: PASS=19 FAIL=2`、`EXIT=1`（S2 `STALE components/gem5/README.md:49`、S4b 还原后扫描仍红）；`cp`+md5 还原（`9b804da9…` 相等）⇒ 复跑 `PASS=21 FAIL=0`、`EXIT=0`。
- 代码语义：`model_total_cycles` swym 分支实读为 `return 2 + ((ctx.get("immu18") or 0) & 0xFFF)`；自调 N=0/1/3 ⇒ total `2/3/5`，`model_extra` ⇒ `1/2/4`；total→extra 只减 1 一次，与 C++ `extraFromTotal` 各自 -1（两条独立路径），无双重扣减。
- 补丁导出：两 patch 头 `index 0000000..721a7f7 / e06f54e` 与私有树 `git hash-object` 完全一致；按 patch 重建文件与私有树 `diff -q` 无差异；`components/gem5/series` 109 行、`git diff master...HEAD -- components/gem5/series` 空。
- 静态扫描：`grep -rn "swym" tools/gem5/*.py components/gem5/patches/src/arch/dadao/ | grep "1 *+ *N\|1+N"` 仅 2 条历史/说明命中（`isa.cc` 的 SimRISC-12 §2 口径说明、`wuming_latency.hh` 的 m19-gem5-001 里程碑注记），行为类 0；README `1+N` 命中 0。
- 范围：`git diff master...HEAD` 恰 7 文件；无 `wuming_cycles.{hh,cc}`/`contracts/`/`spec/`/RTL；diff 内无 version/版本行（grep rc=1）；审查前后 `git status` 均空、6 个产物文件 md5 逐文件与快照相同。

**约束核验**：独立 worktree ✓；本 reviewer 未提交 git ✓；共享源树只读（只经私有树/farm 读）✓；完成区 ≤30 行 ✓；本记录无运行期路径 ✓。

**判决**：**Accepted**——验收命令块在 reviewer 自己的重跑下全部通过、可达 FAIL 与还原回绿均为独立注入实证、约束无违反。
