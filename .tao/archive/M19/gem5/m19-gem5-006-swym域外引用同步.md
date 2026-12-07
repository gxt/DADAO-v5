# m19-gem5-006: 同步 `swym` 1+N → 2+N 的域外引用（isa.cc 注释 + 三个工具）

**模块**：gem5
**项目里程碑**：M19
**依赖**：`m19-gem5-005`（行为层已改 2+N）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：已验证
**派发条件**：`m19-gem5-005` 合入后（同一 gem5 补丁集，写者互斥）

## 背景

`m19-gem5-005` 把行为层 `swymCycles` 改成 `2u + N`（契约 `swym` = 2+N）。但同一语义在别处还留 `1 + N`：

- `components/gem5/patches/src/arch/dadao/isa.cc.patch`：swym 分支注释仍写 `total = 1 + N`
- `tools/gem5/check_swym.py`、`tools/gem5/swym_policy_test.cc`、`tools/gem5/check_swym_atomic.py`：仍断言 1+N（不是 make 目标，但运行时**会显式红**）

`m19-gem5-005` 的验收限定「只改该 patch」，因此这三处未动；现在必须收口，否则任何人跑这些工具都会得到与契约矛盾的结论。

## 目标

1. 把 `isa.cc.patch` 里 swym 分支的注释改为 `total = 2 + N`（只改注释，不改行为代码——行为由 `wuming_latency.hh` 提供）。
2. 三个工具的 `1 + N` 断言/期望改成 `2 + N`，并保证它们的输入（生成表）取自**当前**契约定稿。
3. 三个工具若可脱离 gem5 全量构建运行，就跑一遍贴真实输出；若必须构建，说明并按静态/探针层验证。

## 验收（逐条贴真实 rc/输出）

1. `git diff` 只涉及上述 4 个文件（+ changelog/任务书）；`wuming_cycles.{hh,cc}`、`contracts/`、`docs/` 未动。
2. 三个工具运行结果与 2+N 一致（N=0/1/3 至少三点），给输出。
3. **可达 FAIL**：把某一处改回 `1 + N` ⇒ 该工具/断言红；`cp`+md5 还原后回绿。
4. 门控：`check-wuming-cycles`、`check-patch-tree`（gem5 段）、`check-component-changelog`、`check-knowledge-refs` 真实 rc=0。
5. 不改 RTL/spec/契约、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有 gem5 树（`tools/infra/private_source.sh gem5 m19-gem5-006`），共享树只读。

## 完成区

**测试结果**：运行期证据 `run.sh` **45/45 PASS（rc=0）**，复跑第 2 次同（`summary: PASS=45 FAIL=0`）。`check_swym.py`（g++ 编译真实 `wuming_latency.hh` + 生成表）N=0/1/3/2047/4095 ⇒ total **2/3/5/2049/4097**、extra=`1+N`，rc=0。`check_swym_atomic` rc=0（共享 `gem5.opt` 冒烟）。
**修改文件**：`components/gem5/patches/src/arch/dadao/isa.cc.patch`（注释 `1+N`→`2+N`，`make_patch.py` 重导出 **1 written / 108 unchanged**，index/hunk 同步；行为代码未动）、`tools/gem5/check_swym.py`、`tools/gem5/swym_policy_test.cc`（加 N=3 样本）、`tools/gem5/check_swym_atomic.py`（窗口下界 `t0+2+N`=4097）、`components/gem5/changelog.md`；本任务书。
**验收结果**：`check-wuming-cycles`（私有树）rc=0（15 PASS/0 FAIL，3 个 artifact-up-to-date）；`check-patch-tree`（私有 gem5）rc=0（12 patch set(s)/474 patches OK、`gem5: assertion` 0 条）；`check-component-changelog` rc=0；`check-knowledge-refs` rc=0；旁证 `check-index-blobs` rc=0（362 new-file OK）。可达 FAIL：isa 注释改回 `1+N` ⇒ 静态检查红；策略期望改回 `1+N` ⇒ `check_swym.py` rc≠0 且有 `[FAIL]` 行；原子探针 `--mutate window` ⇒ guest 0xD5；均 `cp`+md5 还原后回绿（md5 `e52376a4…`/`c5bed38b…` 一致）。改回后未跑全量 gem5 重建（不涉及行为代码）。
**新发现/坑**：① 任务 worktree 未预置 `.work`/`.dadao` 软链（已在 `.git/info/exclude`），本次补建；② `check_swym_atomic` 的 cycle 断言是 `d(1)-d(0)=1`/`d(4095)-d(0)=4095` 的 **N 差分**，1+N 与 2+N 同绿 ⇒ 不能作 2+N 判据，2+N 判据只用 build-free 策略探针；③ 共享 `gem5.opt` 构建于 01:29、005 合入于 07:27 ⇒ 该二进制是 1+N，其跑通仅作 ROM/窗口下界冒烟。
**遗留问题**：无（未做全量 gem5 构建：`check_swym_atomic` 仅需既有二进制冒烟，2+N 由 build-free 策略探针判定）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `check_swym_atomic` 的 `--skip-cycles` PASS 文案仍写 `t0+N` | ✅已修 | 改 `t0+2+N` | `run.sh` 复跑 45/45，rc=0 |
| 窗口下界仍按旧总数（`t0+4095`） | ✅已修 | guest 立即数 4095→4097、文档/RC_EARLY 文案同步 | 正常跑 rc=0；`--mutate window` 得 0xD5 |
| 共享 `gem5.opt` 早于 005 合入，跑通不能证明 2+N | ⏸说明 | 不改代码，完成区披露 | 源码 07:27 合入 vs 二进制 01:29；2+N 仅由策略探针证明 |
| worktree 缺 `.work`/`.dadao` 软链会挡住证据脚本 | ✅已处理 | 补建软链（ignored） | `git status` 仅 5 个受控改动 |

### 第 1 轮 reviewer 验收（2026-12-03，独立重跑）

**重跑记录**（均在任务 worktree 仓库根执行）：
1. 运行期证据目录内的 `run.sh`：`summary: PASS=45 FAIL=0`、rc=0（我共跑 3 次：2 次绿 + 1 次注入红，见 6）。
2. 主工作树 cwd 跑同一脚本：`run.sh: refusing to run in the main worktree (/mnt/tao/DADAO-v5)`、**rc=2**（§5a' 判据）。
3. 策略探针日志：`swym 0/1/3/2047/4095: total 2/3/5/2049/4097 == 2 + N`、`extra 1/2/4/2048/4096 == 1 + N`、`summary: 0 failure(s)`、`check-swym-policy: rc=0`。
4. 门控（我自己单独跑，不采信脚本转述）：`check-wuming-cycles GEM5_SRC=<私有 gem5 树>` rc=0；`check_patch_tree.py`（`DADAO_SOURCE_ROOT` 指向含私有 gem5 的 farm）rc=0、`12 patch set(s), 474 patches OK`、gem5 assertion 0；`check-component-changelog` rc=0；`check-knowledge-refs` rc=0；`check-index-blobs` rc=0（`362 new-file patch(es) OK`）。
5. 补丁重导出：`make_patch.py gem5 --source <私有树>` ⇒ `0 written, 109 unchanged (skipped)`、`git status` 空；补丁剥壳体与私有树 `isa.cc` `diff` rc=0、`git hash-object` = `e1c8589a…` 与 index 行一致；`components/gem5/series` 109 行且对 master 无 diff、无手改痕迹。
6. 我的注入（脚本未内置）：A 把 `check_swym_atomic.py` 窗口界 `4097→4096` ⇒ `run.sh` **rc=1**、`[FAIL] S1m … expected=1 actual=0`、`[FAIL] S3b …`（43/45）；**同一注入下工具本体 rc=0 仍绿**——该界是运行期松下界（swym 前另有 17 条 setup 指令，实测 entry 远晚于 t0+4097），4096/4097 运行期不可分辨，故此值只由 S1m/S3b 静态断言看住（与完成区「原子探针不作 2+N 判据」披露一致）；B 把期望差分 `add_si(11,1)→(11,2)` ⇒ **工具本体 rc=1**、`[FAIL] swym 1 is not exactly one cycle more than swym 0 (guest exit 0xd1)`。两次均 `cp`+`md5` 还原：`5b149e1c…` 与注入前相等，回跑 `run.sh` rc=0（45/45）、`git status` 空。

**约束核验**：
- 四处同步到位：`isa.cc.patch` 注释 `total = 2 + N`（`1 + N` 只作 SimRISC-12 §2 历史口径）、`check_swym.py` 文档、`swym_policy_test.cc`（`total == 2 + N`，**`extra == 1 + N` 口径保留**，两处 `4096→4097`）、`check_swym_atomic.py`（文档 / `4097` / PASS / FAIL 文案）；`run.sh` S1a–S1m 全绿。
- 行为代码未动：补丁对 master 的 diff 只有注释 5 行→6 行 + index/hunk 头（549→550），`total = wuming::swymCycles(*row, immu18);` 逐字节相同。
- 变更集 = merge-base..HEAD ∪ 未提交 = 6 文件（4 目标 + changelog + 本任务书），`wuming_cycles.*` / `contracts/` / `spec/` / `docs/` 未动（`run.sh` S5a=5、S5b=0）；审查前后 `git status` 均空；未升版本号、未提交 git。
- 完成区披露属实：共享 gem5 二进制 mtime `01:29` < 005 合入 `07:27`（`stat` + `git log` 亲核）⇒ 只作冒烟，2+N 判据来自 build-free 策略探针。

**范围外新发现（交 architect 定夺，不计本轮阻断）**：① `tools/gem5/compare_chipyard.py` 的 `model_total_cycles` 对 `swym` 仍 `return 1 + …`（**代码行为**，与契约 `2+N` 矛盾，非注释）；② `components/gem5/patches/src/arch/dadao/exec/b6.{hh,cc}.patch` 的 swym 注释仍写 `total 1 + N cycles`。两者均不在任务书列的 4 文件内、且验收第 1 条限定改动范围 ⇒ 本轮不改，建议补任务或收尾修。

**判决：Accepted** —— 验收命令在我自己的重跑下全过（`run.sh` 45/45 rc=0、主树 rc=2、五门控 rc=0、注入红→还原绿），约束无违反；上列①②为范围外遗留，由 architect 终审定夺。
