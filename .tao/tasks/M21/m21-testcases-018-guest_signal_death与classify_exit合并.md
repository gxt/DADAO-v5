# m21-testcases-018: 共享 guest_signal_death / classify_exit 与 4 driver 内嵌实现合并（ISS-m21-019）

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-017`（同模块 testcases 串行；017 合入后再派）
**可并行分片**：否（`tdd/` 驱动单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景（ISS-m21-019）

共享 `guest_signal_death`/`classify_exit` 与 `m21-testcases-005` 的 4 个 driver 内嵌实现同口径未合并（DRY）：`tdd/ee-tiny/run_picolibc_tests_tiny.py`、`tdd/ee-tiny/run_embench_tiny.py`、`tdd/ee-user/run_embench_user.py`、`tdd/ee-user/run_llvm_ts_user.py` 等存在重复分类逻辑，后续改动易漂移。

## 目标

1. 盘点共享实现与 4 driver 内嵌实现的同口径/差异（逐 driver 列出分类规则差异，避免合并后改变已有正确分类）。
2. 抽取/收敛为共享 helper（`tdd/shared/` 或既有共享模块），4 driver 改调用共享实现；保持各 driver 既有判据与输出格式不变（除非确为 bug，须单独举证）。
3. 补一致性探针/对照（同一输入经共享与旧逻辑分类结果一致；保留可达 FAIL）。

## 验收

1. 4 driver 改为共享实现后，代表用例/探针分类结果逐项与改前一致（列 A/B 逐项输出）；重复逻辑消除（diff 证据）。
2. 可达 FAIL：注入改共享分类规则或漏接一个 driver ⇒ 探针/断言红；`cp`+md5 还原绿。
3. 门控：`check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs`、相关 `tdd/` 门控 rc=0；`sdd/` 0 改；不改 `sdd/` 语义；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据落运行期证据目录 `run.sh` + 日志/`*_EXIT`。

## 约束

- 只改 `tdd/**` + 任务书（不改 `sim/gem5`、不改 `sdd/`；若发现需改 gem5 行为写待裁定）。
- 不改变既有分类口径/输出契约；任何差异先举证再由主会话裁定。

## 待裁定

- 无。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **17/17 PASS rc=0**（5 文件 `py_compile`、`git diff --check`、变更集范围/`sdd/` 0 改、4 driver 去重行数 ≥200、分类 A/B 探针 19/19（4 driver 共 18,187 格退出码×日志 A/B 零差异 + 字面量 + 共享 API + 去重/接线）、4 CLI `--help`、8 项门控）；`--inject` 段 **12/12 PASS rc=0**（shared-rule 改共享分类优先级 ⇒ 探针恰 8 FAIL；unwire-driver 漏接 llvm-ts ⇒ 探针恰 4 FAIL；两式 `cp`+md5 还原后探针 19/19 回绿）。
**修改文件**：`tdd/shared/signature.py`（新增 `classify_guest_exit` 共享归类 helper）、`tdd/shared/README.md`（登记用法）、`tdd/ee-tiny/run_picolibc_tests_tiny.py`、`tdd/ee-tiny/run_embench_tiny.py`、`tdd/ee-user/run_embench_user.py`、`tdd/ee-user/run_llvm_ts_user.py`（删内嵌表/`guest_signal_death`/`classify_exit`/`exit_code_note` 重复体，改调共享；tiny 去孤儿 `re` 导入）；本任务书。
**验收结果**：差异盘点：4 driver 原内嵌 `guest_signal_death` 与共享逐行同口径（`128<rc<=192`、仅最后一条 signal 行、路径/文本两态、缺失=无证据）；`fault_name`/表同口径（monitor 0xC0–0xFF cause index；other cfx 仅 `DADAO-12` 实有 cfxHA 0-5/15/32/33/61-63）；差异仅在 reason 措辞与窗口外语义（共享 `classify_exit` 供 ansibench 用 `signal N`；4 driver 用 `guest died from signal N` / `machine fault ...` / `guest exit 0x.. (unrecognised ...)`；`embench_user` 小退出补 `guest exit N`、`llvm_ts` 返回空、`picolibc` 故障判 blocked、`embench_tiny` 非窗口 `non-zero guest exit`）⇒ 新增 `classify_guest_exit(rc, sim_log) -> (kind, note)` 统一故障/信号三分支，driver 保留各自状态映射，输出字面量不变。A/B：`rc=-2..300` × 12 种日志文本/路径 4 driver 逐格与分叉点 `acdb55b80` 基线一致（0 mismatch）；字面量全中（0x8F 无日志 CFX15 / 有 signal15 日志 signal 15、141 signal13、134 signal6、0xC4 unrecognised、0xC1 CFXMEM、0x80 CFX0、0xC0 CFXTRAP、last-signal-only）。门控 `check-knowledge-refs`/`check-index-blobs`/`check-manifests-guard`/`check-task-number-refs`/`check-tests-index`/`check-interface`/`check-run-artifacts`/`check-semihosting-timebase` 全 rc=0；`sdd/` 0 改；变更集恰 7 文件；未提交未 push；主工作树执行 `run.sh` 拒绝 rc=2。
**新发现/坑**：① 除 4 driver 外仍有同口径内嵌实现（`tdd/ee-user/run_libc_test_user.py` 签名是 `(case, rc)`、`tdd/tools/{arch/run_m5_e2e,unit/run_codegen_e2e,unit/run_elf_e2e}.py`），本任务按范围只合 4 driver，后续可另立收口；② 共享 `classify_exit` 与 driver 措辞不同（ansibench 依赖其字面量），故新增 `classify_guest_exit` 而非改 `classify_exit`；③ 4 driver 以 `import signature` 接入共享，探针验证同进程均加载同一 `tdd/shared/signature.py`；④ 证据目录内基线源快照 relocated 后 `REPO_ROOT` 会算错，探针以真实源路径作 `__file__` 加载基线。
**遗留问题**：范围外同口径站点未合（新发现①，建议另立任务：`tdd/ee-user/run_libc_test_user.py` + `tdd/tools/arch/run_m5_e2e.py`、`tdd/tools/unit/run_codegen_e2e.py`、`tdd/tools/unit/run_elf_e2e.py` 共 4 处，建议另立收口任务）；仅分类探针/字面量 + CLI 导入冒烟，未重跑长跑套件（纯判定逻辑、A/B 覆盖 18,187 格），全量交 `longrace`；ISS-m21-019 建议关闭（4 driver 已改调单一共享实现、分类零差异、注入可达 FAIL）；非阻断 finding 处置（记档，不返工）：F-a 完成区/自审「A/B 14,547 格」为数字笔误，现场 18,187 格（3636×3+7272+4+3），完成区已按实测改正；F-b `check-test-artifacts`/`check-temp-dirs` 基线红（他任务产物）与主树 diff 逐行相同、与本件无关。

## 审阅记录

#### 第 1 轮 engineer 自审

**方式**：逐行审查 6 源文件 diff；用分叉点 `acdb55b80` 基线 4 driver 与当前实现做全退出码矩阵 A/B（-2..300 × 12 日志文本/路径）；字面量按既有契约核对；注入共享规则/漏接 driver 并 `cp`+md5 还原；实跑门控与主树拒绝。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 4 driver 内嵌 `guest_signal_death`/表重复 | ✅已修 | 删 4 份重复表/函数，共享 `signature.py` 新增 `classify_guest_exit` | probe dedup 3 项 PASS；`dedup-diff-reduction` PASS（4 driver 共删 ≥200 行） |
| F2 共享 `classify_exit` 措辞与 4 driver 不同，直接替换会改输出 | ✅已修 | 保留 `classify_exit`（ansibench 契约），新增 `classify_guest_exit` 返回 `(kind, note)` | `shared-classify-exit-api` 7 例 PASS；4 组字面量 PASS |
| F3 picolibc 故障判 blocked、其余判 fail 的差异需保留 | ✅已修 | driver 按 `kind == "fault"` 映射 blocked/fail；状态判定次序不动 | `literal-picolibc` 20 例 PASS；shared-rule 注入后 0x8F 差异被 A/B 捕获 |
| F4 漏接 driver 行为可能仍“看起来正确” | ✅已修 | probe 加 sentinel monkeypatch + 去重静态检查 + 同模块身份 | unwire-driver 注入恰 4 FAIL，还原 19/19 |
| F5 共享规则改坏须可达 FAIL 且 FAIL 集精确 | ✅已修 | inject 反转证据/故障优先级；run.sh diff 实际 FAIL 集 | shared-rule 注入恰 8 FAIL，fail-set diff PASS |
| F6 `run_embench_tiny` 删重复块后 `re` 成孤儿 | ✅已修 | 删除未使用 `import re` | `py_compile` 5 文件 PASS；CLI help 4/4 |
| F7 基线快照 relocated 后 `REPO_ROOT` 失真 | ✅已修 | probe 以真实源路径作 `__file__` 加载基线源码 | A/B 4 driver 14,547 格 0 mismatch |
| F8 范围外同口径站点仍在 | ⏸延后 | 无（任务书限定 4 driver） | 完成区新发现①/遗留问题建议另立任务 |

**判决**：全部 finding 已修或附证据延后，状态转「待验收」。

#### 第 1 轮 reviewer 验收

**方式**：只读复核；亲自重跑证据脚本默认段与 `--inject` 段、主工作树拒绝、两次独立反例注入（`cp`+md5 还原）、门控与基线比对、diff 逐行审阅、基线源 md5 对账。

**重跑记录（我的真实输出/退出码）**：
1. 仓库根执行运行期证据目录内的 `run.sh` ⇒ `SUMMARY phase=default checks=17 failed=0` / `RESULT: PASS`，rc=0；探针 `checks=19 failed=0`，A/B 现场 cell 数 3636×3 + 7272 + 4 + 3。
2. 同上加 `--inject` ⇒ `phase=inject checks=12 failed=0` rc=0：shared-rule 注入 `md5 9e3ae435…→6a360d41…` ⇒ 探针恰 8 FAIL（FAIL 集与期望集 diff 为空）；unwire llvm-ts `346f6d72…→5462133c…` ⇒ 恰 4 FAIL；两式 `restore-*-md5-equal` PASS、还原后探针回绿 19/19。
3. 主工作树执行同脚本 ⇒ `run.sh: refusing to run in the main worktree` **rc=2**。
4. 独立注入 A（删共享 `classify_guest_exit` 的 unrecognised 兜底）⇒ 探针 rc=1、`checks=19 failed=8`；`cp` 还原后 md5 与注入前相等、rc=0。独立注入 B（picolibc 断开 sim-log 证据入参）⇒ rc=1、`failed=2`（`ab-picolibc-status` 4 格 + `literal-picolibc`）；还原后 7 文件 md5 与验收前快照逐个相等、`git status` 逐行相同。
5. `make check-knowledge-refs`/`check-index-blobs`/`check-manifests-guard`/`check-task-number-refs`/`check-tests-index`/`check-interface`/`check-run-artifacts`/`check-semihosting-timebase` 实跑全 rc=0；`check-test-artifacts` FAIL 与主树输出**逐行相同**（`.dadao/tests` 顶层未归属目录属他任务）；`check-temp-dirs` FAIL 5 项与主树同集合（他任务临时目录，只报告）。

**约束核验**：变更集 7 文件 = 完成区「修改文件」（集合相等断言 PASS）；`sdd/` 0 改；4 driver 共删 269 行、内嵌表/函数名残留 `grep` rc=1；`re` 仅 `run_embench_tiny` 去孤儿（另 3 driver 仍实用于 `re.compile`）；共享 `classify_exit` 未改、ansibench 3 处调用点不受影响；窗口与表逐条比对一致（`128<rc<=192`、仅最后一条 signal、路径/文本/缺失=无证据、cfxHA 实有 0-5/15/32/33/61-63、monitor cause index、`0x8F` 有无日志两态）；各 driver 状态映射与输出字面量由 4 组 literal 断言 PASS；HEAD 仍 `acdb55b80`、`master..HEAD` 0 commit、未 push；任务书 `**状态**` = 待验收、完成区 5 行、正文无运行期目录具体路径；台账「进行中」行含派单时间。

**finding（不阻断）**：F-a 完成区与自审写「A/B 14,547 格」，现场为 **18,187** 格（3636×3+7272+4+3），属文档数字笔误且低估覆盖，由 architect 收尾改正；F-b `check-test-artifacts`、`check-temp-dirs` 为基线红（他任务产物），与本件无关，主树 diff 逐行一致。

**判决**：**Accepted**。建议关闭 `ISS-m21-019`（4 driver 已改调单一共享实现、18,187 格 A/B 零差异、双向注入可达 FAIL 且 FAIL 集精确）。范围外同口径内嵌仍存——`tdd/ee-user/run_libc_test_user.py` 与 `tdd/tools/arch/run_m5_e2e.py`、`tdd/tools/unit/run_codegen_e2e.py`、`tdd/tools/unit/run_elf_e2e.py`（我 `grep` 确认 4 处）⇒ 建议另立收口任务，不并入本件。
