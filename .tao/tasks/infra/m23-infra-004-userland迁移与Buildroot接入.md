# m23-infra-004: userland 迁移与 Buildroot 接入（锁/补丁树/fetch）

**模块**：infra
**项目里程碑**：M23
**依赖**：`ADR-0071`（Accepted）、`m23-userland-001`（userland 骨架）
**可并行分片**：否（共享 manifest/tools，串行）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 背景

`ADR-0071` 定：Buildroot 上游（2025.02.20 LTS，GitLab，commit `3eae9c69…`）只进 `.cache`；Buildroot 与 busybox 的补丁树放 `userland/`，沿用 components 同一套管理。本任务只做「迁移 + 接入」，不做 rootfs 配方。

## 目标

1. `git mv components/busybox userland/busybox`（`patches/`、`series`、`config.min`、README、changelog 原样迁移）；更新所有**活文件**引用（`tools/linux/build_busybox.py`、`tests/unit/linux/check_k6.py`、`tests/ee-system/**`、Makefile 帮助、`manifests/components.lock.toml` 的 `patch_dir/patch_series`）；历史任务书/归档不改写。
2. 在 `manifests/components.lock.toml` 增 `buildroot` 条目：`repository = https://gitlab.com/buildroot.org/buildroot.git`、`commit = 3eae9c69c08fe743b695566ef4813472d2e40631`、`shallow = true`、`shallow_ref = "2025.02.20"`、`patch_dir = "userland/buildroot/patches"`、`patch_series = "userland/buildroot/series"`、`role`；**不建 `components/buildroot`**。
3. 建 `userland/buildroot/{patches,series,README.md}`（series 可先空；README 写「补丁树与 components 同规、上游只在 .cache/.work/source」）；确认 `manifest_check`/`check_patch_tree`/`apply_series` 接受 `userland/` 路径（若逻辑硬编码 `components/`，按最小改动参数化并补门控）。
4. 跑 `fetch.py buildroot`（GitLab 浅取 tag；下载源已由用户 2026-12-10 认可）；记录 `.cache/buildroot.git` 的 commit/tag；`apply_series buildroot` 到共享源树（`owner=main-session`），`check-patch-tree --source-state buildroot` OK（0 patch 时也应通过或明确 N/A）。
5. 不改 spec/契约/内核/模拟器；不改 QEMU/gem5 实现。

## 验收标准（逐条贴真实 rc/输出）

1. 全仓活文件 `components/busybox` 0 命中（历史归档/任务书豁免）；`userland/busybox` 的 `patches/series/config.min` 与迁移前逐字节一致（md5 对账）。
2. `make build-busybox` rc=0，产物与迁移前 md5 相同（同一工具链）；`make check-linux-k6` rc=0（111/111，与基线同）。
3. `fetch.py buildroot` rc=0，`.cache/buildroot.git` 的 tag/commit 与锁一致；`apply_series buildroot` rc=0。
4. `make check-patch-tree`（含 buildroot 段）0 problem；`make check-manifests-guard`/`check-dirs`/`check-tasks`/`check-knowledge-refs` rc=0。
5. **可达 FAIL ≥2 路**：① 把 busybox 补丁路径改回 `components/` ⇒ 门控/构建红；② 把 Buildroot commit 改错 ⇒ `fetch`/`check-patch-tree` 红；均 `cp`+md5 还原后回绿。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 共享源树写者只由本任务/主会话持有；组件补丁导出用私有树 + `make_patch`，禁手改 `.patch`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-infra-004/`。

## 待裁定

（无，按 ADR-0071；若工具改造超出「路径参数化」，停下报告）

## 完成区

**测试结果**：通过 63/63（运行期证据目录内 `run.sh`，含 5 路注入「先红→还原→回绿」）；`make build-busybox` rc=0，产物 md5 与迁移前相同（2098880 B）；`make check-linux-k6` rc=0（111/111，= 迁移前基线）；`fetch.py buildroot` rc=0；`apply_series.py --component buildroot` rc=0（空补丁集首态）；`check_patch_tree --source-state buildroot` rc=0（HEAD=2f9129e7 / 0 提交 / clean / 内容一致）。
**修改文件**：
- 迁移：`components/busybox/*` → `userland/busybox/*`（README/changelog/config.min/series/patches 逐字节不变，md5 对账）
- `manifests/components.lock.toml`（busybox `patch_dir`/`patch_series`/`role` 改指 userland；新增 `buildroot` 条目）、`components/.manifests.toml`（删 busybox 子目录）
- `tools/linux/build_busybox.py`、`tools/infra/fetch.py`（加组件过滤位置参数）、`tools/infra/check_component_changelog.py`（扫描面加 userland + 自测注入）
- `tests/unit/linux/check_k6.py`、`tests/ee-system/run_system_probe.py`、`tests/ee-system/system_lib.py`、`userland/images/minifs/make_initramfs.py`、`Makefile`
- `userland/README.md`、`userland/busybox/changelog.md`（追加 M23 条目）、新增 `userland/buildroot/{README.md,changelog.md,series,patches/.gitkeep}`
- `docs/Process-01`、`docs/Process-07`、`docs/repository-layout.md`；`.tao/knowledge/discussing.md`、`.tao/knowledge/milestones-m23.md`
**验收结果**：rc=0：`manifest-check` / `check-manifests-guard` / `check-dirs` / `check-tasks` / `check-knowledge-refs` / `check-component-changelog` / `check-index-blobs` / `check-root-entries`。`make check-patch-tree` **rc=2，2 problem 全为 gem5**（`DadaoCPU.py` 断言⑥⑨）：m21-gem5-015 于 09:59 合入 master 后共享源树前进、本分支基线未跟 ⇒ 基线漂移；**基线核**：分叉点 `de2f96bda` 只读导出树跑同命令 → rc=1、同一 2 行、`diff` 逐行相同 ⇒ 非本任务引入（rebase 后预期回绿）；busybox(3 补丁)/buildroot(空集) 段 0 problem。可达 FAIL：① busybox 路径改回 `components/` ⇒ manifest-check + patch-tree 红（明细数 > 基线，点名缺 `components/busybox/series`）；② buildroot commit 改错 ⇒ `fetch` / `--source-state` 红；③ pin 记 tag object ⇒ `apply_series` 红（neither base nor base+1）；④ fetch 未知组件名 ⇒ rc=1；⑤ buildroot 多一个未登记补丁 ⇒ C9 红（新增明细 `patch not listed in series`，该行不含 assertion/missing/differs/absent）；均 `cp`/`rm` + md5 还原后回绿。
**新发现/坑**：ADR-0071 D1 的 `3eae9c69…` 是**注解 tag object**（`ls-remote` 的 tag 行），不是 commit；仓规（qemu/linux/ltp 同例）须记 peeled commit `2f9129e7…`——照抄 tag object 会被 `apply_series` 的 `head == base` 字符串比较拒绝（注入③复现），而 `fetch` 静默不报「已有一切正常」。`check_k6`/`system_lib` 的引用是 `_REPO/"components"/"busybox"` 分片写法，字面 grep 抓不到、只有跑门控才暴露。**证据断言口径**：problem 明细一律按 `check_patch_tree` 的 **stderr 输出契约**派生（stderr = 明细 + `N problem(s)` 汇总），禁按关键词猜——关键词法会漏 `patch not listed in series` 这类行；基线必须取**分叉点**（merge-base），取主工作树 HEAD 会随他会话合入而假红/假绿（ISS-458）。`check-milestones-fresh` 报 2 条（m20-llvm-012 / m20-chipyard-021 台账行，本分支基线旧于 master 所致）；`check-temp-dirs` 5 条均属他任务过期临时目录（master 同 5 条）。
**遗留问题**：① ADR-0071 D1 的 pin 写法建议勘误为 peeled commit（ADR 属决策记录，未改）；② 共享源树 buildroot 的 apply 由主会话合并后重放（空 series ⇒ no-op）；③ gem5 既有红（m21-gem5-015 合入后共享源树领先）随 rebase 复跑；④ `fetch.py` 遇不存在的 pin 抛未捕获 traceback（既有行为）。**给 architect 的更正（未改他人段落）**：第 1 轮「提交审计」的 `check-patch-tree rc=0` 应为 **rc=2（2 problem gem5）**；文件计数「20+4+1」应改为 `git show --name-status HEAD` 的 **29 项**。

## 审阅记录

#### 第 1 轮 engineer 自审

自主逐行审查（深度 1，无嵌套子代理）：复核 `git diff` 全文、迁移后补丁/config 的 md5、manifest 条目语义、fetch/apply/check 三工具的路径来源（全部取自 manifest，无 `components/` 硬编码）、证据脚本每条断言的可达 FAIL 与还原纪律。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 字面 grep 只抓连写形式；`check_k6`/`system_lib` 用 `_REPO/"components"/"busybox"` 分片写法，首跑 K6 直接红（fragment missing） | ✅已修 | 两处分片路径改 userland（+docstring 对齐） | `make check-linux-k6` 111/111 rc=0（run.sh C6） |
| F2 ADR 给的 pin `3eae9c69…` 实为 tag object（`cat-file -t`=tag） | ✅已修（记 peeled commit `2f9129e7…`，manifest 注释说明）；ADR 勘误留主会话 | manifest 注释 + `commit` 字段 | 注入③：tag-object pin ⇒ apply 红「neither base」；C7 `cat-file -t`=tag、`^{}`=2f9129e7 |
| F3 `fetch.py` 无组件过滤，验收要求的 `fetch.py buildroot` 会 argparse 失败 | ✅已修 | 加 `components` 位置参数（默认全量；未知名 rc=**1**，同 `apply_series --component` 契约） | C7 rc=0；I4 未知名 rc=1 |
| F4 busybox changelog 迁出 `components/` 后 changelog 形态门控扫描面缩小（覆盖缺口） | ✅已修 | `SURFACES` 加 `userland`；self-test 加 userland 注入 | `check-component-changelog` 12 文件 PASS；`--self-test` PASS（含 ①c） |
| F5 空补丁集首态合法形态（`patches/.gitkeep` 唯一、`series` 零非注释条目） | ✅已核 | `.gitkeep` + 注释-only series | check-patch-tree「empty patch set」；`--source-state` OK |
| F6 `components/.manifests.toml` 双向子目录集合会因 busybox 迁出而红 | ✅已修 | 删 `busybox` 子目录与 owner | `check-manifests-guard` rc=0 |
| F7 `check-patch-tree` 既有红是否本任务引入（首轮 chipyard 10 problem；返工后环境前进为 gem5 2 problem） | ✅已核（非本任务） | 无 | 首轮：master 同命令错误集相同；返工：分叉点 `de2f96bda` 导出树同命令错误集逐行相同 |
| F8 `fetch.py` 坏 pin 抛 `CalledProcessError` traceback（无友好报错） | ⏸延后 | 无 | 既有行为、非本任务范围；已记遗留 |

判决：无未修 finding ⇒ 状态改「待验收」。

#### 第 2 轮 engineer 自审（返工 B1–B3）

| 返工项 | 处置 | 改了什么 | 复验 |
|--------|------|---------|------|
| B1 C9「非 chipyard problem 行数」按字面 `problem` 匹配 ⇒ 明细行（`gem5: assertion ⑨…`、`buildroot: patch not listed in series…`）不命中，断言恒真 | ✅已修（删该断言，改以「与基线错误集逐行 `diff`」为唯一判据） | 新增 `pt_details`：按 `check_patch_tree` 的 stderr 契约派生明细（stderr 去 `N problem(s)` 汇总行）；busybox/buildroot 明细单独断言为 0 | 默认 C9：当前 2 行 == 基线 2 行 PASS；I5 注入新增 `buildroot: patch not listed in series` ⇒ C9 红（`[RED]` 诊断两行），`rm`+md5 还原后回绿 |
| B2 C9 以主工作树当前 HEAD 作基线（违 ISS-458） | ✅已修 | 基线 = `git merge-base HEAD master`（现 `de2f96bda`）的 `git archive` 只读树，`.work` 软链同一共享源树；并断言 `FORK != HEAD`（否则 rc=2 拒跑） | `[INFO] 分叉点 de2f96bda…：基线 rc=1、明细 2 行`；错误集逐行相同 ⇒ PASS；rebase 后 merge-base 自动前移 |
| B3a 完成区 KNOWN-RED「10 problem 全 chipyard」陈旧 | ✅已修 | 改为「rc=2、2 problem 全 gem5 + 分叉点基线逐行相同 + rebase 后预期回绿」 | 完成区「验收结果」 |
| B3b 提交审计写 `check-patch-tree rc=0` | ⏸非本人段落（architect 审计），已在完成区「遗留问题」给出更正行 | 无（未改他人段落） | 更正值：rc=2 / 2 problem gem5 |
| B3c 自审 F3「未知名 rc=2」 | ✅已修 | 改 rc=**1**（实测 `fetch.py` 与 `apply_series.py` 均 1） | `fetch.py definitely-not-a-component` rc=1 |
| B3d 提交审计文件计数 20+4+1 vs 29 | ⏸同上，完成区给出更正 | 无 | `git show --name-status HEAD` = 29 行 |

判决：B1 / B2 / B3a / B3c 已修并复验；B3b / B3d 属 architect 段落（已在完成区标注更正值）⇒ 状态改「待验收」。

#### 第 1 轮 reviewer 验收

**判决：Needs Revision**（仅证据脚本 2 条断言 + 完成区 1 条记录；其余验收项我本人重跑全绿）

**我执行的重跑（任务 worktree、相对路径，逐条真实 rc）**
1. `git show --name-status HEAD` = **29 项**（M18 / A4 / R7；busybox 6 项 R100 + changelog R089）；`git status -uall` = 0；`spec/`+`.tao/contracts/` 改动 0。
2. 迁移 md5 独立对账（对照分叉点 blob）：README / config.min / series / 3 个补丁 **逐字节 SAME**；changelog 前 25 行 SAME、其后纯追加 `## M23` 条目。
3. rc=0：`manifest-check`（14 enabled 含 buildroot）、`check-manifests-guard`、`check-dirs`、`check-tasks`、`check-knowledge-refs`、`check-component-changelog`（12 文件 × 4 = 48 项）、`check-index-blobs`、`check-root-entries`。
4. `make build-busybox` rc=0 → 产物 **2098880 B、md5 `811a2e88c0bd18cd86c39b36b238e169`**；`make check-linux-k6` rc=0 → **111/111**。
5. `fetch.py buildroot` rc=0「already at 2f9129e7…」；`ls-remote` tag 行 `3eae9c69…`、`^{}` 行 `2f9129e7…` ⇒ ADR D1 勘误属实、manifest 记 peeled commit；`apply_series --component buildroot`（owner=main-session）rc=0「empty series」，共享源树 HEAD/clean 前后不变；`--source-state buildroot` rc=0 `OK HEAD=2f9129e7909b count=0 clean=True content=OK`。
6. `make check-patch-tree` **rc=2 / 2 problem，全为 gem5**（busybox 3 补丁 0 problem、buildroot 0 补丁空集）。**基线核**：在**分叉点 `de2f96bda`** 的临时 detached worktree 跑同命令 → 同 rc=2、错误集 `diff` **逐行相同**；时间线：master 09:59:23 合入 m21-gem5-015、共享源树 09:59:25 重放，均晚于工程师末次跑（09:55–09:56）与本任务分叉（09:25）⇒ 分支旧基线 vs 已前进的共享源树，**非本任务引入**（合并前 rebase 预期回绿）。
7. 证据脚本（仓库根执行运行期证据目录内的 `run.sh`）：在主工作树执行**实测 rc=2 拒绝**（根判据有效）；注入 phase 用独立 `inj-*` 目录、未复用默认段 ✓；**重跑 rc=1，PASS=59 FAIL=1**，唯一 FAIL 即 C9 基线比对（根因同第 6 条）。
8. **我独立注入 2 路（`cp`+md5 还原，未用 git checkout/restore/stash）**：① busybox `patch_dir/patch_series` 改回 `components/` ⇒ `manifest-check` rc=2（missing patch directory/series）+ `check-patch-tree` rc=2（problem 2→3，点名缺 series）；② buildroot `commit` 改错 ⇒ `fetch` rc=1、`--source-state` rc=1、`check-patch-tree` rc=2（base+-1）。还原后均回绿，manifest md5 `9a43a069…` 前后一致，`git status -uall` = 0。
9. 活文件 `components/busybox`：代码 / 配置 / 门控 **0 命中**（余下仅 ADR 决策正文与 changelog 叙述，属历史豁免）；完成区 15 行、新增行 0 处运行期路径；`userland/buildroot` 三件齐全、`components/buildroot` 不存在。

**约束核验**：未 commit / 未 push ✓；manifest 与迁移内容未改（md5 对账）✓；spec/契约 0 改动 ✓；临时目录只用允许的系统临时目录下本任务专属目录（记录不落具体路径）✓。

**返工项**
- **B1（阻断·断言恒真）**：`run.sh` C9「非 chipyard 的 problem 行数」只匹配含字面 `problem` 的行，而 problem 明细行形如 `gem5: assertion ⑨…` 不含该词 ⇒ 现场 2 个 gem5 problem 仍判 PASS，**无可达 FAIL**。改为按明细行关键字（`assertion|missing|differs|absent`）现场派生计数，或删该断言、以与基线错误集逐行 `diff` 为唯一判据。
- **B2（阻断·基线口径）**：C9 以主工作树**当前 HEAD** 作基线，违 AGENTS 判据口径 A（ISS-458：基线取分叉点或固定 commit，禁当前 HEAD），环境一动即假红/假绿。改基线为分叉点 `de2f96bda`、现场跑出该 commit 的错误集再 `diff`；修后重跑 `run.sh` 应 rc=0。
- **B3（文档·随改）**：完成区 KNOWN-RED 写「10 problem 全 chipyard」、提交审计写「rc=0」，与现场「2 problem 全 gem5」不符；自审表 F3 写「未知名 rc=2」，实测 `fetch`/`apply_series` 均 rc=1；提交审计文件计数（20+4+1）与实际 29 项不符。收尾提交一并改。

#### 第 2 轮 reviewer 验收

**判决：Accepted**

**1. C9 脚本审读（逐行）**
- `pt_details` 按 `check_patch_tree` 的 **stderr 契约**派生明细（`^check-patch-tree: ` 去掉 `N problem(s)` 汇总），**无关键词猜测**；旧「非 chipyard problem 行数」断言已删除。
- 基线 = `git merge-base HEAD master`（现 `de2f96bda`）的 `git archive` 只读树（`.work` 软链同一共享源树），并断言 **FORK != HEAD**（否则 rc=2 拒跑）⇒ 符合判据口径 A / ISS-458。
- `c9_judge` 四条独立条件：① rc↔明细行数同号；② make 入口与脚本 rc 同号；③ **busybox/buildroot 明细 0 行**（独立 `[RED]` 诊断，基线若脏也能拦）；④ 当前明细集与基线**逐行 `diff`**。全部可达 FAIL、计数现场派生、无写死、无按组件名通配豁免。

**2. 我的独立重跑（真实输出）**
- 证据脚本（仓库根执行运行期证据目录内的 `run.sh`）：**rc=0、PASS=63 FAIL=0**；C9 行 `分叉点 de2f96bda…基线 rc=1、明细 2 行` / `make rc=2 script rc=1 明细 2 行（busybox+buildroot 0 行）` / `错误集与分叉点基线逐行相同`；I5 注入期 `明细 3 行（busybox+buildroot 1 行）` + 两行 `[RED]` ⇒ `I5 注入后 C9 期望红 实际=1`、还原 `回绿 实际=0`。
- **我自己的注入**（不依赖脚本内 I5）：新建未登记补丁 `userland/buildroot/patches/zz_reviewer_inject.patch` ⇒ 脚本 rc=1、明细 3 行、与基线 `diff` 非空（新增 `buildroot: patch not listed in series: …`）、`make check-patch-tree` rc=2（3 problem）；`rm` 后明细集与基线**逐行相同**、`git status` 干净。
- **我自己的基线核**（临时 detached worktree @ `de2f96bda`，用后已 `git worktree remove`）：基线明细 2 行 = gem5 `DadaoCPU.py` 断言⑥⑨；当前明细 2 行，`diff` 空 ⇒ 与分叉点逐行相同。

**3. B3 更正核对（均与现场一致）**：完成区 `63/63`、5 路注入 ✓；known-red = `rc=2 / 2 problem 全 gem5（DadaoCPU.py 断言⑥⑨）` ✓；自审 F3「未知名 rc=1」✓（我实测 `fetch`/`apply_series` 均 1）；文件 **29 项 = 18 M + 4 A + 7 R** ✓（与 `git diff de2f96bda..HEAD` 同集）；提交审计已改 `rc=2`、`29 项` 并加「返工复核」行 ✓。

**4. 回归**：busybox 6 文件 md5 与分叉点 **SAME**；产物 `2098880 B / 811a2e88c0bd18cd86c39b36b238e169`；`check-linux-k6` **111/111 rc=0**；`manifest-check`/`check-manifests-guard`/`check-dirs`/`check-tasks`/`check-knowledge-refs`/`check-component-changelog`/`check-index-blobs`/`check-root-entries` 全 rc=0；`manifests/components.lock.toml` md5 `9a43a069…` 未变；HEAD 仍 `828e25aae`、未 push。

**约束核验**：未 commit / 未 push ✓；未改迁移与 manifest（md5 对账）✓；spec/契约 0 改动 ✓；临时目录只用允许的系统临时目录下本任务专属目录（记录不落具体路径）✓。

**Finding（不阻断，architect 收尾顺手改）**：完成区「给 architect 的更正」与自审表 B3b/B3d 仍写「提交审计 rc=0 / 20+4+1 待更正」，而提交审计本轮已由 architect 改为 `rc=2` / `29 项`——记录滞后，文档级。

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 尚未验收，按规 WIP 提交）。
- 文件集对账：`git show --name-status HEAD` = **29 项**（18 M + 4 A + 7 R：含 7 条 busybox rename、4 处 `userland/buildroot/{README,changelog,series,patches/.gitkeep}`、ADR 勘误 1 处）；与完成区「修改文件」逐项一致，无漏提/多提/越界（`spec/`、`.tao/contracts/`、kernel/模拟器 0 改动）。
- busybox 迁移 = rename 历史保留：`README.md`/`config.min`/`series`/`patches/*` 逐字节 md5 与迁移前一致；`changelog.md` 为纯追加（前 25 行逐字节一致 + 追加 `## M23` 条目），非内容改动。
- ADR-0071 D1 勘误已加（tag object `3eae9c69…` vs peeled commit `2f9129e7…`，`apply_series` 按 peeled commit），其余决策未改。
- 抽核 rc=0：`manifest-check` / `check-manifests-guard` / `check-dirs` / `check-tasks` / `check-knowledge-refs` / `check-component-changelog`；`check-patch-tree` **rc=2（2 problem 全 gem5：`DadaoCPU.py` 断言⑥⑨）**，busybox 3 补丁、buildroot 0 补丁（空补丁集）均 0 problem——分叉点 `de2f96bda` 基线同 rc、明细逐行相同 ⇒ 非本任务引入。
- 既有红漂移：首轮审计时 chipyard 10 problem 已被他会话重同步消除（现 chipyard `OK`）；随后 m21-gem5-015 合入 master（09:59）重放共享源树 ⇒ 既有红转为 gem5 2 problem，分叉点基线逐行相同，非本任务引入。
- 提交号见本次 `git log` 最新一条（`WIP: m23-infra-004 …`）。
- 返工复核（B1–B3）：`git status -uall` 仅任务书 1 项；C9 改为「当前 `check_patch_tree` 明细集 == 分叉点基线明细集（逐行 diff）」、基线 = `git merge-base`（`FORK != HEAD` 断言）、无关键词猜法（`pt_details` 按 stderr 契约派生）——独立抽跑：分叉点 `de2f96bda` 树 rc=1 与工作树 rc=1 均 2 行 gem5 明细、逐行相同、busybox/buildroot 段 0 行 ⇒ C9 正确；本提交只改任务书审计段。
- 验收后提交：reviewer 第 2 轮 **Accepted**，记录提交号 `960d04234`（`m23-infra-004: 第 2 轮验收记录（reviewer Accepted）`）；F1（完成区「给 architect 的更正」与 B3b/B3d 记录滞后）已由本审计段 `rc=2`/`29 项` 更正覆盖，文档级、不阻断。
