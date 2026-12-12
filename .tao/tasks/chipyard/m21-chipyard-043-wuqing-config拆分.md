# m21-chipyard-043: 拆分 wuqing config 到独立文件（隔离 M22 Vast 改动）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-036`（`idSecondCycle = true` 的来源）、`m21-chipyard-039`（当前 master 上该行由 039 恢复）
**可并行分片**：否（`DadaoConfigs.scala` 单写者；须在 039 合入后开工）
**预估**：4–6 h（含 `make verilog` 两配置 + 275/40 回归）
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树）

## 背景

wuqing 只做 Kaiwu-Tiny，但它的三类 config（`WuqingTinyBaseConfig`/`WuqingTinyTraceConfig`/`WuqingTinyFPGAConfig`）和 wuqing 专用 fragment（如 `WithDadaoFPGA50MHz`）都挂在 `generators/chipyard/src/main/scala/config/DadaoConfigs.scala` 里，与 M22 的 Vast/LLC/PA-RAM 配置**共享同一个上游文件**。M22 的改动因此会整文件覆盖到 wuqing 的行（已发生两次：`idSecondCycle = true` 丢失、M21 changelog 段丢失）。

## 目标

把 **wuqing 专属**的 config/fragment 从 `DadaoConfigs.scala` 原样移到新文件：

```
generators/chipyard/src/main/scala/config/WuqingConfigs.scala
```

- 类名、参数、注释**逐字不变**（外部按类名引用，不能改名）；
- `DadaoConfigs.scala` 只留 wuming/Tiny/Vast 与公共 fragment；
- 新增补丁文件（`components/chipyard/patches/generators/chipyard/src/main/scala/config/WuqingConfigs.scala.patch`），`series` 登记，`changelog.md` 追加一条；
- **`WuqingTinyBaseConfig` 必须显式含 `idSecondCycle = true`**（以 `489535aa1` 的 036 原文为准；039 在 master 上恢复的同一行）。

## 验收

1. `make verilog CONFIG=WuqingTinyTraceConfig` 与 `CONFIG=WuqingTinyFPGAConfig` 均 rc=0（类名可解析、elaboration 参数打印 `idSecondCycle=true`）。
2. 275/275 签名槽 + trace 40/40；周期与 039 一致（同镜像，275/275 拍数相等）。
3. `DadaoConfigs.scala.patch` 不再含 `WuqingTiny*`；`WithDadaoFPGA50MHz` 等公共 fragment 保留在 `DadaoConfigs`（引用核对 `WumingTinyFPGAConfig`/`WumingVastFPGAConfig`）；新补丁含全部 4 个 `WuqingTiny*` 类。
4. `check-patch-tree`（私有树）0 problem、`--source-state` base+1 clean content=OK；`check-component-changelog`、`check-index-blobs`、`check-manifests-guard` 全 rc=0。
5. 注入：从新文件删一个 wuqing config ⇒ `make verilog` 解析失败（可达 FAIL）；`cp`+md5 还原回绿。
6. 只改 `components/chipyard/{patches/**,series,changelog.md}` + 任务书；不改 RTL 语义、不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
7. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 35/35 PASS、`--inject` 段 9/9 PASS；275/275 签名槽、trace 40/40、275/275 逐镜像拍数与 039 相等。
**修改文件**：`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`（79 行纯删除）、同目录 `WuqingConfigs.scala.patch`（新增 85 行）、`components/chipyard/series`、`components/chipyard/changelog.md`、本任务书。
**验收结果**：
1. `make verilog CONFIG=WuqingTinyTraceConfig` rc=0、`CONFIG=WuqingTinyFPGAConfig` rc=0；两日志各 1 处 `idSecondCycle=1`、`%Error` 0。
2. 签名 275/275（golden = wuming RTL）；trace `cases_total=40`、`cases_failed=0`、逐例 PASS 40 行；拍数 `total_ref=total_dut=2804278`、逐镜像 0 差异。
3. `DadaoConfigs.scala.patch` 的 `WuqingTiny` 计数 0；新补丁 4 个 wuqing 类各 1 次、`idSecondCycle = true` 1 次；series 1 条；`WumingTinyConfig`/`WumingVastConfig` 仍在原补丁。
4. 私有树 `check-patch-tree` rc=0（13 集 537 补丁 OK，chipyard 54 = series 54）/ `--source-state` chipyard base+1 clean content=OK；changelog/index-blobs/manifests/knowledge 均 rc=0。
5. 注入（删 `WuqingTinyTraceConfig`）`make verilog` rc=2、`ClassNotFoundException: chipyard.WuqingTinyTraceConfig`；`cp`+md5 还原（两行 md5 相同、私有树干净）后重建 rc=0 且 `idSecondCycle=1`。
6. 变更集仅上面 5 个文件；未改 `spec/`/`contracts/`/`.tao/contracts/`；未提交/未 push。
**新发现/坑**：
- `WithDadaoFPGA50MHz` 不是 wuqing 专用：`WumingTinyFPGAConfig`/`WumingVastFPGAConfig` 共用，按任务正文「先核引用」留在 `DadaoConfigs.scala`（见遗留）。
- chipyard 上游 `.gitignore` 的 `.conda-env/` 只匹配真目录；私有树的 `.conda-env` 软链须写 `.git/info/exclude`，`--source-state` 才 clean=True。
- 工作树内没有 `.cache`，`private_source.sh` 需先软链主仓 `.cache`（该路径已 gitignore）。
- 证据脚本中 `$(grep … | tr …)` 无输出时得空串，与 `empty` 字面比较恒 FAIL，须 `${VAR:-empty}`。
**遗留问题**：
- 验收第 3 条「`DadaoConfigs.scala.patch` 不再含 `WithDadaoFPGA50MHz`」与正文「先核引用」冲突：该 fragment 被两个 wuming FPGA 配置共用，移走会让公共 fragment 离开公共文件，故保留（1 个定义 + 2 处引用）；若确需移走请裁定后单开一件。
- 未跑 `make check-modules`（装共享安装根，并行窗口禁跑）；本件为纯配置搬运，L1 门控与 275/trace/拍数回归已覆盖。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行核对：`DadaoConfigs.scala` 相对基线为文件末尾纯删除（`diff --stat` 79 行、无其它 hunk）；新文件正文与基线被删块逐字节相同（脚本比对输出 `verbatim equal: True`）；新文件中**新增**文本只有文件头注释、`package chipyard` 与 `Config` 导入，无任务号/日期/辩解句；被搬运块保持原文（含历史 task 号注释，按「注释逐字不变」要求）。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 证据脚本用 `count 'problem'` 判 patch-tree，成功输出无该词 ⇒ 恒真 | ✅已修 | 改为「chipyard 段补丁数 == series 行数」现场派生 | 默认段 35/35，`expected=54 actual=54` |
| F2 `scope` 段空串与 `empty` 字面比较恒 FAIL（非实现缺陷，脚本缺陷） | ✅已修 | `${VAR:-empty}` | 默认段 35/35 PASS |
| F3 `--inject` 段读 `/tmp` 易失文件 | ✅已修 | 还原 md5/status 复制进证据目录后再断言 | `--inject` 9/9 PASS |
| F4 把 `WithDadaoFPGA50MHz` 移入新文件会违反「公共 fragment 留 `DadaoConfigs`」，且 wuming 引用仍留在原文件 ⇒ grep 口径仍命中 | ❌不修（保留原处） | 无 | 引用核对：`WumingTinyFPGAConfig`/`WumingVastFPGAConfig` 两处 |
| F5 新文件头注释是否辩解型 | ✅保留（只写身份，无理由/任务号） | 无 | — |

判决：无未修代码缺陷；F4 属验收口径冲突，已记入遗留交主会话裁定 ⇒ 状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录（全部由我方现场执行；命令在任务 worktree 内、相对路径）**

1. 证据脚本：仓库根执行运行期证据目录内的 `run.sh` ⇒ `=== summary: pass=35 fail=0 ===` rc=0（注入前、还原后各一次）；`run.sh --inject` ⇒ `pass=9 fail=0` rc=0、`INJECT rc=2 error_lines=7`。
2. 独立重建（不采信 engineer 日志）：运行期证据目录内 `build.sh verilog Trace|FPGA rev`、`build.sh sim Trace rev` ⇒ `RC_TRACE=0`、`RC_FPGA=0`、`RC_SIM=0`；两份 verilog 日志 `EXIT=0`、`idSecondCycle=1` 各 1 处、`%Error` 0。
3. 独立功能重跑 `run_func.sh` ⇒ `wuqing-275 / compare-275 / trace-wuqing / trace-report / calib / cycles-vs-039` 全 rc=0、`func summary FAIL=0`；现场读数 `images=275 failures=[]`、`cases_total=40 cases_failed=0`、`trace-report.log` PASS 行 40、`total_ref=total_dut=2804278 diffs=[]`。
4. 我方注入 A（改交付补丁：删 `class WuqingTinyFPGAConfig`）⇒ `run.sh` rc=1 `pass=30 fail=5`，首条 `FAIL: patch: new file defines WuqingTinyFPGAConfig (expected=1 actual=0)`；`cp`+md5 还原 ⇒ rc=0、35/35，5 个交付文件 md5 与注入前快照逐一相同。
5. 我方注入 B（改私有树 `WuqingConfigs.scala`，注入点与脚本内置注入不同）⇒ `BUILD_RC=2`、`java.lang.ClassNotFoundException: chipyard.WuqingTinyFPGAConfig`、`idSecondCycle=1` 计数 0；`cp`+md5 还原重建 ⇒ `RESTORE_BUILD_RC=0`、`idSecondCycle=1` 1 处、`%Error` 0、私有树 `git status --porcelain` 空。
6. 门控我方自跑：`check-component-changelog`、`check-index-blobs`、`check-manifests-guard`、`check-knowledge-refs` 均 rc=0；私有树 `check-patch-tree` rc=0（`13 patch set(s), 537 patches OK`、chipyard 54 = series 54 行）；`check-source-state` rc=0（`chipyard: OK … count=1 clean=True content=OK`）。
7. 搬运等价我方逐字节比对：`DadaoConfigs` 相对基线仅文件末尾删除（`diff` 只报 `570,648d569`，无其它 hunk）；被删 79 行与新文件正文 77 行逐字相同，唯一差异是块首尾各一空行的落位；两补丁 `index` 哈希与内容自洽（`6aed36d…`、`cc145a0…`）；`idSecondCycle = true` 恰 1 处。

**约束核验**

- 变更集 5 文件与完成区「修改文件」逐项一致；`$BASE..HEAD` 无提交（HEAD 仍 `e4ea46cb5`）、`git ls-remote --heads origin m21-chipyard-043` 空 ⇒ 未提交、未 push。
- `spec/`、`contracts/`、`.tao/contracts/` 0 改（`git diff --name-only $BASE HEAD` 空 + `run.sh` scope 断言 empty）。
- 完成区 20 行（≤30）；任务书 grep「运行期目录 / 临时目录 / 家目录 / 宿主绝对路径」四类形态无命中；`check-knowledge-refs` rc=0。
- 引用核对：`WithDadaoFPGA50MHz` 定义于 `DadaoConfigs`，被 `WumingTinyFPGAConfig`、`WumingVastFPGAConfig` 两处引用（全仓 grep 证实）⇒ 留原处正确，符合正文「`DadaoConfigs` 只留 wuming/Tiny/Vast 与公共 fragment」。
- 变更集任务号：新补丁 6 处、原补丁 1 处（基线合计 7 处，纯搬运、未新写）；`check_task_number_refs.py --root .` report-only rc=0。

**判决：Accepted**

- 验收 1、2、4、5、6、7 在我方重跑下全部通过；验收 3 的 `WuqingTiny*` 部分通过（原补丁 0、新补丁 4 类各 1、`idSecondCycle = true` 1、series 1 条、`WumingTiny*`/`WumingVast*` 仍在原补丁）。
- 验收 3 的 `WithDadaoFPGA50MHz` 子句按字面不可达（移走会把公共 fragment 放进 wuqing 文件），建议 architect 修订为：「`DadaoConfigs.scala.patch` 不再含 `WuqingTiny*`；`WithDadaoFPGA50MHz` 等公共 fragment 保留在 `DadaoConfigs`（引用核对：`WumingTinyFPGAConfig`/`WumingVastFPGAConfig`）；新补丁含全部 4 个 `WuqingTiny*` 类」。
- finding（不阻断）：`run.sh` 的 build/功能断言回放已记录日志，内容/门控/范围断言为现场执行；我方以独立重建 + 两次独立注入补足证据。
- finding（不阻断）：新补丁携带 6 处历史任务号注释（「逐字不变」要求所致），与任务号禁令存在张力，请 architect 裁定是否单开清理件。
- 证据留存：运行期证据目录内新增 reviewer 重跑日志（`build-*.rev.log`、`build-*.inj.log`、`build-*.restrev.log`、`rev-chain.log`）。
