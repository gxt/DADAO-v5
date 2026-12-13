# m21-testcases-007: `signature.py` fault_name 全域收缩

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-005`（剩余 4 站 FAULT 收缩，验收后派）
**可并行分片**：否（`tests/shared/signature.py` 单写者）
**预估**：1 h（无同类、粗估）
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + 相关 suite 复跑）

## 背景

`m21-testcases-005` 收口后，reviewer 发现 `tests/shared/signature.py:78` 的 `fault_name` 仍对 0x80–0xBF 全域造 `CFX<..>`，活调用方 `run_ansibench_tiny.py:492`、`run_picolibc_clock_probe.py:246`。另记：三 e2e 的 `guest_signal_death` 证据源在 qemu 下恒无，靠 `128<rc<=192` 兜底，将来接 gem5 需改 sim log（本件不处理 gem5 接入，只登记）。

## 范围

1. `signature.py` 的 `fault_name` 收缩（与 003/004/005 同口径），修正 0x80–0xBF 全域 `CFX<..>`。
2. 覆盖两个活调用方（`run_ansibench_tiny.py`、`run_picolibc_clock_probe.py`）。
3. 不改 gem5 / `spec/` / `contracts/`；只改 `tests/shared/signature.py` + 本任务书。

## 接口规范

- 输入：`tests/shared/signature.py`、两个调用方、`m21-testcases-005` 的口径。
- 输出：修正后的 `fault_name` + 相关 suite 复跑证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `tests/shared/signature.py` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `fault_name` 对 0x80–0xBF 不再笼统造 `CFX<..>`；分类探针正确。
2. 现有 suite（ansibench tiny / picolibc clock probe）分类对照不变或按新口径正确记录。
3. **注入**：把 `fault_name` 改回全域 `CFX<..>` ⇒ 探针 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `tests/shared/signature.py`（+ 本任务书）；私有 gem5 树复跑，共享树只读；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若修正改变 existing known-fail 集合，需用户确认新口径；先验并登记，不改判据语义。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **11/11 PASS rc=0**（3 文件 `py_compile`；与分叉点基线快照逐文件 md5 均不同；分类探针 15/15；活跑 A/B：picolibc clock probe 两侧 PASS、ansibench tiny 两侧 4/4 PASS、逐例 class 零差异）；`--inject` 段 **9/9 PASS rc=0**（恢复全域后探针 15 项恰 8 项 FAIL、FAIL 集合与期望逐项相等；`cp`+md5 还原后 15/15 回绿）。
**修改文件**：`tests/shared/signature.py`、`tests/ee-tiny/run_ansibench_tiny.py`、`tests/ee-tiny/run_picolibc_clock_probe.py`；本任务书。
**验收结果**：`fault_name` 对 0x80–0xBF 只命名 `DADAO-12 §1` 实有 cfxHA（0-5/15/32/33/61-63，共 12 项），reserved 52 项全 None。141→`signal 13`（非 CFX13）；0x8F 有 signal15 日志→`signal 15`、无日志→`CFX15`；0x86→`signal 6`（非 CFX6）；0x81/0xC1/0xC8→`CFX1`/`CFXMEM`/`ILLI` 保持；0xC4→`unrecognised`；0xC0 仍归 monitor（`CFXTRAP`，不被当 signal 64）。两调用方 reason 串改走 `signature.classify_exit(rc, out)`，各 8 条字面量断言全中。门控 `check-knowledge-refs`/`check-tasks`/`check-tests-index`/`check-scope`/`check-interface` 均 rc=0；`git diff --check` rc=0；改动集合 = 3 源码 + 任务书，gem5/`spec/`/`contracts/` 0 改动。
**新发现/坑**：① 共享 `guest_signal_death`/`classify_exit` 与 005 的 4 个 driver 内嵌实现同口径但未合并（那 4 文件范围外），后续可收敛到 `tests/shared/signature.py`。② 两调用方只拿得到 console 流：qemu 恒无 SE signal 行，ansibench `--engine gem5` 的 SE 行在 gem5.log 而非 `judge` 收到的 console ⇒ gem5 下 0x8F 按「无证据⇒CFX15」，接 gem5 时须把 log 传进 `judge`（005 F-c 同条）。③ monitor 段未定义 cause 由 `MONITOR(n)` 改 None（0xC4→unrecognised），全仓仅这 2 个调用方。④ 新常量不能写成 `FAULT_NAMES = {0x8…}` 形式——`check-interface` 有「旧 0x80 码表」正则。
**遗留问题**：gem5 sim-log 证据源接入未做（任务书明确本件只登记不处理）；T1 未触发（suite 分类零差异，无既有 `CFX<..>` 归类项变化）。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：逐行审查 `signature.py` diff（fault_name 两段、信号窗边界、classify_exit 分支顺序）与两调用方单行替换；用 `spec/DADAO-12 §1` 字面量（非模块常量）核对 64 个 0x80–0xBF 码；活跑 A/B（同工具链同 qemu，固定侧 vs 分叉点 `27b4851ba` 快照）；注入旧函数体 → 期望 FAIL 集合 → `cp`+md5 还原。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 gem5 模式 SE 行在 gem5.log，调用方只传 console ⇒ 0x8F 无证据归 CFX15 | ❌不修（任务书：本件不处理 gem5 接入，只登记） | 无 | 完成区新发现② 已登记；qemu 两 suite 实测 PASS |
| F2 monitor 未定义 cause 由 `MONITOR(n)` 改 None（0xC4 要求 unrecognised） | ✅已修（验证） | `fault_name` 返回 `MONITOR_FAULT_NAMES.get(...)`；classify_exit 走 unrecognised | 探针 `classify-0xC4` PASS；注入后该检查 FAIL（可达） |
| F3 证据脚本曾以 `git diff` 判注入非空——本件改动未提交时恒真 | ✅已修 | 改为旧 docstring 标记命中 + 注入前后 md5 必变 | `inject-marker-present`、`inject-md5-changed` PASS；还原 md5 全等 |
| F4 基线稀疏树缺 `contracts`/`runtime.yaml`（machine_profile 用 abspath 推根） | ✅已修 | 基线树补 `tools`/`contracts`/各 `ee-*/runtime.yaml` 只读软链 | 基线侧两 suite PASS；对照 5/5 |
| F5 与 005 的 `guest_signal_death` 重复实现 | ⏸延后（范围外） | 无 | 完成区新发现①；两处口径逐条一致 |
| F6 192 边界若有 signal 64 日志会先判信号 | ❌不修（与 005 窗口 `128<rc<=192` 一致；signal 64 非实有） | 无 | 无日志时 0xC0→CFXTRAP 已断言 `monitor-precedence` PASS |
| F7 调用方 8 例字面量断言是否可达 FAIL | ✅已修（验证） | 无（注入验证可达性） | 注入后 `caller-ansibench`/`caller-picolibc` 均 FAIL，还原后 PASS |

**判决**：全部 finding 已修或附证据不修/延后，状态转「待验收」。

#### 第 1 轮 reviewer 验收

**方式**：独立重跑（不采信完成区转述）+ 独立注入一次反例；期望值用 `spec/DADAO-12 §1` 表字面量核对，不从被测常量反推。

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh` / `run.sh --inject`，均为我自己的终端输出）：
- `run.sh` → `EXIT=0`；`SUMMARY phase=default checks=11 failed=0` / `RESULT: PASS`；探针 `checks=15 failed=0`：`real-cfxha-named PASS 12 个实有`、`reserved-not-named PASS 52 个均 None`、`classify-0x8D→signal 13`、`classify-0x86→signal 6`、`classify-0x8F→CFX15`、`classify-0x8F-with-log→signal 15`、`classify-0x81/0xC1/0xC8 保持`、`classify-0xC4→unrecognised`、`last-signal-only`、`monitor-precedence 0xC0→CFXTRAP`、`caller-ansibench/caller-picolibc 各 8 例`、`baseline-differs`。
- `run.sh --inject` → `EXIT=0`；`phase=inject checks=9 failed=0`；`inject-md5-changed`（注入前后 md5 必变）、`inject-marker-present`、`injected-probe-fails probe rc=1`；探针 `failed=8`，`injected-fail-set PASS 8 FAIL` = `reserved-not-named / classify-0x8D / classify-0x86 / classify-0xC4 / last-signal-only / caller-ansibench / caller-picolibc / baseline-differs`（与期望逐项相等，多一少一即 diff 报错）；`restore-md5-equal`；还原后探针 `failed=0`。
- 活跑 A/B：`suite-class-zero-diff PASS`（ansibench 固定 4 例 / 基线 4 例、`4/4 PASS`；picolibc 两侧 `('PASS','0')`）。
- 主工作树执行同一脚本 → `run.sh: refusing to run in the main worktree`，`EXIT=2`。
- **独立注入（reviewer 自改被测产物，不经 `inject.py`）**：把 `fault_name` 的 0x80–0xBF 分支改回全域 ⇒ `run.sh` `EXIT=1`、`checks=11 failed=1`、探针 `failed=7`（上列 7 项；`classify-0xC4` 因 monitor 分支未注入仍 PASS，可达 FAIL 面与注入面一致）；`cp` 备份还原、md5 与注入前全等 ⇒ 重跑 `EXIT=0`、`checks=11 failed=0`。
- 门控：`git diff --check` `rc=0`；`make check-knowledge-refs`/`check-tasks`/`check-tests-index`/`check-scope`/`check-interface` 均 `rc=0`（`check-tasks` 的「完成区已填但状态待验收」为报告型提示）。

**约束核验**：改动 4 文件（3 源码 + 本任务书），`components/`/`spec/`/`contracts/`/`.tao/contracts/` 0 改动，前后 `git status -uall` 与目标文件 md5 逐项对账一致；`OTHER_CFX_HA` = 0-5/15/32/33/61-63 与 `spec/DADAO-12 §1` 表逐行一致（reserved 6-14/16-31/34-60）；全仓仅 2 处 `signature.fault_name` 活调用方，均已改走 `classify_exit`；`guest_signal_death` 取**最后一条** signal 行、窗 `128<rc<=192` 与 005 同口径；注入阶段用独立 phase 目录，不与默认段共用；完成区 7 行、自审 15 行，任务书无运行期路径。

**判决**：**Accepted**（验收命令块在本人重跑下全部通过、约束无违反；状态转「已验证」由主会话 `/complete` 执行）。

**非阻塞 finding（交 architect 收尾处置，不在本件修）**：① `ISS-m21-017` 关闭时标题内「将来接 gem5 需改 sim log」子项会随关闭丢失，宜另存 issue；② 共享 `guest_signal_death`/`classify_exit` 与 005 的 4 个 driver 内嵌实现同口径未合并（完成区新发现①），未见对应 issue，建议登记。
