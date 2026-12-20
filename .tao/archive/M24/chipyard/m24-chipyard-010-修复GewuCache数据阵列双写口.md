# m24-chipyard-010: 修复 GewuCache 数据阵列双写口

**模块**：chipyard
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-chipyard-009`；同组件串行）
**可并行分片**：否（同组件 RTL 单写者）
**预估**：1–2 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

2026-12-19 第二轮复审 #54（仅修一部分）：功能已改，但 `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuCache.scala.patch` 的数据阵列仍有两处独立 `write`（patch 行 249、255），与同文件「只有一个写口」设计矛盾，可能无法映射到 BRAM。建议合并为一处写口，重跑综合看 BRAM 数（复审未做 RTL 仿真/综合，须本任务实测）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh chipyard m24-chipyard-010` 建私有源（不写共享源/构建），先核对 `GewuCache.scala` 两处写口与既定单写口设计/tag/valid 原子提交语义；合并为单写口（保持 `m24-chipyard-009` 整行原子提交、失败保留 victim 行语义不变）。
2. `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `hdl/chipyard/changelog.md`；补足/更新 GewuCache 单元 RTL 测试（覆盖 denied/corrupt 失败保留 victim、正常写回）与必要的 Wrapper/综合检查（重跑 testchipip/dadao-gewu 模块综合若能执行，记录 BRAM 数 vs 改前或说明工具链/时间限制并如实记录）。保持 `series` 不变。
3. 重建私有 WumingVastConfig 或用最小 Elaborate/Verilator 编译/GewuCache 单元仿真验证语义；跑 `arch-cache-001/002`、`arch-ptw` 回归代表（私有构建按证据脚本/任务流程）；注入红→`cp`+md5 还原重建回绿。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（基线红逐行归因；勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务；#24 CFXMEM 需用户裁定不在本任务。

## 验收标准

1. GewuCache 数据阵列只有一处写口，保持原子行提交/失败保留语义；私有 RTL 编译/单元仿真通过，BRAM/综合结果按实测记录；既有 cache/ptw 回归不回归。
2. 补丁非手改导出、`series` 不变、版本未升、无 spec/contracts 越界；注入红→还原回绿；证据脚本与门控合规。

## 约束

- 允许改：`hdl/chipyard/patches/**`（私有树导出）、`hdl/chipyard/changelog.md`、必要测试/任务书；不改 spec/contracts/其它组件；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 rc=0（pass=34 fail=0）；`--inject` rc=0（pass=16 fail=0）；主工作树直接运行 rc=2。单元 RTL 仿真三项均过：`denied`/`corrupt` 失败保留 victim 0 mismatch、正常写回 `put_beats=8 dirty_merge=1`。私有源树 `WumingVastConfig` 重建 rc=0；`arch-cache-001/002`、`arch-ptw-001/002/004/006/007` rc=0。独立注入「恢复两处独立 write」结构检查红、「store 写全 beat」单元台红，`cp`+md5 还原重建均回绿。
**修改文件**：
- `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuCache.scala.patch`
- `hdl/chipyard/changelog.md`
- `hdl/tools/chipyard/gewu_cache/GewuCacheUnitHarness.scala`
- `hdl/tools/chipyard/gewu_cache/tb_gewu_cache.cpp`
- `hdl/tools/chipyard/gewu_cache/check_single_write_port.py`
- 本任务书
**验收结果**：`GewuCacheArray` 单一数据写口（`beatMask` + `lines`），每 beat bank 仅一次 `dataArrays(b).write`；store hit 写单 beat、fill 成功提交写整行，`m24-chipyard-009` 整行原子提交/失败保留 victim 语义不变；`series` 未变、版本未升。结构检查：改动前共享 Vast 生成物 22 项失败（每 bank W0/W1、array `io_lineWrite`/`W1_*`），改动后单元与私有 Vast D/I 生成物 0 失败。Vivado 2025.1 模块级 `synth_design`（`GewuCacheArray`，`xc7k325tffg900-2`，runtimeoptimized）：改动前 128 条 `Unsupported RAM template`（汇总 65 errors）、rc=1；改动后 0 error、Block RAM Tile 72（RAMB36/FIFO 72）、LUT 5771/FF 5652、rc=0。门控 `check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0；`make -k check` rc=2：本任务相关红仅 `check-patch-tree` chipyard 2 problem（本任务补丁未重放进共享源树；按约束不写共享源树，合并后 replay 消除）；另有并行 qemu/musl 工具链红与 shared 安装根未重建红，非本任务 6 文件。
**新发现/坑**：① 双写口生成物在每个数据 bank 多出 `W1_*`，Vivado 报 `Unsupported RAM template` 无法推断 BRAM；合并为单写口后推断 72 个 RAMB36 且编译通过（单元台/结构检查均可复现 FAIL→PASS）。② 共享源树未重放本任务补丁时默认 `make check` 的 `check-patch-tree` 会报本文件 ⑥/⑨ 两条，需合并后 replay。③ 单元 harness 以模块定义数判 8 个 bank 不成立（Chisel 复用同一 bank 模块并实例化 8 次），按实例数判。
**遗留问题**：无功能遗留。`make check` 的 2 条 `check-patch-tree` 红属本任务补丁尚未 replay 入共享源树，待主会话合并后重放消除。模块综合为节点手工执行（日志在运行期日志目录），未纳入 `run.sh` 默认段。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`GewuCache.scala.patch` 单写口合并、`changelog.md` 条目、新增单元 harness/C++ bench/结构检查脚本、运行期证据脚本与注入逻辑；逐行自审。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 结构检查脚本初版按 8 个 bank 模块定义计数，单 harness SV 中 Chisel 复用 1 个 bank 模块并实例化 8 次 ⇒ 误报 FAIL | ✅已修 | 改为检查 bank 模块仅 W0，并在每个 `GewuCacheArray*` 内计 8 个 bank 实例 | 默认 `struct/unit` rc=0；注入 `merge-red` rc=1（4 项） |
| F2 注入 A 恢复两处独立 write 后功能单元台仍能过（两写口功能等价），仅结构检查可判红 | ❌不修（非缺陷） | 复审 #54 缺陷为多写口无法映射 BRAM；保留结构判据并另加功能注入（store beatMask 写全 beat）证明单元台可失败 | 默认 `struct/unit`/`struct/vast` PASS；旧 Vast 生成物 22 FAIL；`unit/mask-red` rc=1（`FAIL wb hit beat=0`） |
| F3 `run.sh` 注入还原须不依赖 git 还原且避免 `cp -p` 旧 mtime 影响增量编译 | ✅已修 | 备份 `cp` + md5 对账，还原后 `touch` 源文件再编译 | `inject-merge`/`inject-mask` 还原后 md5 相等、private tree clean、重建回绿 |
| F4 新文件/补丁注释是否含任务号、日期或辩解型措辞 | ✅已核对 | 补丁注释只述单写口契约与 `beatMask` 语义；测试脚本只述检查事实 | `check_task_number_refs --check` rc=0；`default/patch-static` rc=0 |
| F5 harness 的 store hit 未单独覆盖 beat0/7 边界 | ⏸延后（非阻断） | 已覆盖 beat2（整写）、beat5（部分掩码）与 fill 全 beat 写；`UIntToOH` 位选与全 1 掩码在编译与仿真中印证 | 单元台三项 RESULT 全过；`arch-cache`/`arch-ptw` 回归 rc=0 |

**判决**：F1/F3 已修并复验，F2/F4 已核对，F5 非阻断延后；无未修阻断 finding；状态置 `待验收`。

### 第 1 轮 architect 提交 + 文件集审核

**档位**：WIP（reviewer 尚未验收，状态 `待验收`；提交只落实现与自审，不含最终复核结论）。

**文件集对账**：变更集 = 未提交 ∪ `$BASE..HEAD`（`$BASE=9029972a`，分支基于旧 master、落后当前 master 若干提交，二者无文件交集，合并前主会话须 rebase）。工作树 6 文件与完成区「修改文件」逐项一致：3 改（patch / changelog / 本任务书）+ 3 新增（harness / tb / check 脚本）。补丁单文件（`GewuCache.scala`）、`index 0000000..dc1f6cb`/`+1,625` 自洽（`check-index-blobs` 403 new-file OK）；`series` 不变；无 spec/contracts/版本升/其它组件越界。

**受管清单**：`hdl/.manifests.toml` `recursive=false` 只约束 `hdl/` 直接子项，`hdl/tools/` 下无清单 ⇒ 新增 `hdl/tools/chipyard/gewu_cache/*` 无需登记；`check-manifests-guard` PASS。

**新脚本入库判定**：`GewuCacheUnitHarness.scala` / `tb_gewu_cache.cpp` / `check_single_write_port.py` 为可复用单元测试 + 结构检查资产（对齐 `hdl/tools/chipyard/gewu_entry/` 既有模式），非运行期日志，**入库**。

**门控复核**：`check-index-blobs` / `check-task-number-refs` / `check-milestone-residue` / `check-knowledge-refs` / `check-component-changelog` / `check-chipyard-decode` / `check-dirs` / `check-manifests-guard` 均 rc=0。

**finding 处置**：① 分支基线过期（落后 `m24-infra-032` 1 提交）——不阻塞本提交，合并前 rebase；② Vivado 综合证据为节点手工执行、未纳入 `run.sh` 默认段（已完成区「遗留问题」如实记录），BRAM 72 / 0 error 由 reviewer 后续独立复核；③ 新目录 `gewu_cache/` 无 `build.sh`（`gewu_entry/` 有），构建由运行期证据 `run.sh` 编排——非阻断，reviewer 可关注。

**提交**：`a4cc37d284254b4d48d0be6eb71b716f8afef9cd`（WIP: m24-chipyard-010 修复 GewuCache 数据阵列双写口，5 文件）。

### 第 1 轮 reviewer 验收

**范围**：独立核对任务书/完成区/审阅记录、6 文件变更集、补丁导出与单写口语义；重跑证据脚本默认/注入、结构检查、单元 RTL、cache/ptw 回归与 L1 门控；独立注入 fill 提交 `beatMask` 只写 beat0。

**输入绑定/文件集**：`$BASE=9029972a`；`git diff --name-only $BASE..HEAD` = 6 文件，与完成区「修改文件」逐项一致；`series` 无 diff；spec/contracts/版本文件 0 改动；`a4cc37d28`/`d08f5187` 提交存在。补丁 `git diff 0acc1e1` 与 `.patch` 逐行相同，`index 0000000..dc1f6cb`、`@@ -0,0 +1,625` 自洽；`make_patch` 实测 `0 written, 67 unchanged`；`check_patch_tree.py --source-state chipyard` `OK ... content=OK`。

**证据脚本**：运行期证据目录内 `run.sh` 默认段 rc=0（`SUMMARY phase=default pass=34 fail=0`）；`--inject` rc=0（`SUMMARY phase=inject pass=16 fail=0`）；主工作树直接运行 rc=2（`refusing ... main worktree`）。`changeset` 6 files（未提交 ∪ `$BASE..HEAD`），`patch-static`/`patch-source-state`/`make_patch`/`unit/default`/`struct/unit`/`rebuild/vast`/`struct/vast`/`reg-*`/各门控均 PASS。首次后台注入与独立注入并发出现干扰（pass=14/fail=2），已停并排除并发后重跑；以下结论取 clean 重跑。

**单写口/结构**：旧共享 Vast 生成物 `check_single_write_port.py` `RESULT ...=FAIL (22)` rc=1；新私有 Vast 与单元生成物 `PASS` rc=0。单元日志 `RESULT denied error_fill=1 victim_mismatches=0`、`RESULT corrupt ...=0`、`RESULT writeback put_beats=8 dirty_merge=1`；`arch-cache-001/002`、`arch-ptw-001/002/004/006/007` rc=0；独立抽样 `arch-cache-001`、`arch-ptw-002` rc=0。

**独立注入（非 engineer 两路）**：fill 提交 `beatMask` 由全 1 改为只写 beat0，`cp`+md5 备份还原；重建后 `VUnit` rc=1，`FAIL fill tag=0 beat=1 err=0 data=0000000000000000 expected=a5a5000000010001`；还原 md5 相等、私有树 clean，重建回绿 `VUnit` rc=0 且三项 RESULT 全过；红色结构检查仍 PASS（结构检查不能替代功能台）。

**综合采信**：节点手工 Vivado 日志旧 128 `Unsupported RAM template`/汇总65 errors/rc=1，新 0 errors/rc=0、`Block RAM Tile 72`/`RAMB36E1 72`、LUT 5771/FF 5652；日志 14 个 `synthesizing module` 行号与新生成物 14/14 对齐，旧日志与旧共享生成物 14/14 对齐，`SYNTH_DONE` 存在。本机 `command -v vivado` 无输出，未找到可用 Vivado，无法独立复跑模块综合；采信节点日志 + 生成物行号/模块结构绑定，风险：节点手工综合未纳入 `run.sh`，后续 RTL 变更需重新综合或补脚本，不伪称已独立复跑。

**门控**：`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0。`make -k check` rc=2：本任务相关仅 `check-patch-tree` chipyard 2 problems（共享源树未 replay 本补丁，按约束合并后 replay）；另 `check-patch-tree` qemu 4 + musl 8 problems 与 `check-musl-freshness` 4 checks，来自 master 后续工具链/QEMU 补丁与共享安装根未重建，非本任务 6 文件，逐行归因不阻断。

**finding（非阻断）**：① 完成区「`make -k check` 唯一红项 check-patch-tree 2 problem」在当前 master/共享工具链状态下不再成立（新增 qemu/musl/musl-freshness 并发红），建议收尾改为「本任务相关红仅 chipyard 2 项，另有并发工具链红」；② architect 记录写「落后 master 1 提交」，实测 master 已含 2 个后续提交，属文档计数小错；③ 节点综合未纳入 `run.sh`，后续 RTL 变更需补手工综合或脚本。以上均不涉及代码行为/门控硬断言，不阻断。

**快照对账**：验收前 `git status --porcelain -uall` 空；验收后仅本任务书 1 文件改动（本审阅记录），与完成区 6 文件（含本任务书）一致；未 commit/push。验收后输出：` M .tao/tasks/M24/m24-chipyard-010-修复GewuCache数据阵列双写口.md`。

**判决**：Accepted。单写口语义/结构/功能/回归/补丁导出/注入红→回绿均达标；综合采信理由与风险已列明；无阻断 finding。

### 第 2 轮交叉复核（architect 提交前审核）

**判决**：复核确认 reviewer Accepted 成立、提交前审核通过，无阻断问题。

**关键核验**（快核，未重跑 RTL/综合全量）：提交 `a4cc37d28`（5 文件实现）/`d08f5187`（审核记录）`git cat-file -t` 均 `commit` 真实存在；`git merge-base HEAD master=9029972a1`、`master` 非 `HEAD` 祖先（分支基于旧 master、落后当前 master 若干提交，合并前主会话须 rebase）。变更集 `git diff --name-only master...HEAD` = 6 文件，与完成区「修改文件」逐项一致；`hdl/chipyard/series` 无 diff、`sdd/`（spec/contracts）0 改动、版本未升。补丁 `dataArrays(b).write` 全文仅 1 处（`grep -c`=1），单 `write` bundle（`set`/`way`/`beatMask`/`lines`）：store hit `beatMask=UIntToOH(beat)` 写单 beat、fill 提交 `beatMask=Fill(p.beats,1)` 写整行，`m24-chipyard-009` 整行原子提交/失败保留 victim 语义不变。新增 3 文件（harness/tb/check 脚本）无任务号/日期命中；`hdl/.manifests.toml` `recursive=false` 仅约束 `hdl/` 直接子项、`hdl/tools/` 下无清单 ⇒ 新增无需登记。工作树 `git status --porcelain -uall` 提交前仅本任务书 1 文件未提交，无越界残留。

**finding 处置**：① 完成区「唯一红项」最小改为「本任务相关红仅 chipyard 2 项，另有并行 qemu/musl 工具链红与 shared 安装根未重建红非本任务」；② architect「落后 master 1 提交」最小改为「落后当前 master 若干提交」（不带绝对计数）；③ 节点综合未纳入 run.sh 的观察保留（后续 RTL 变更补综合/脚本）。均非阻断，不涉实现/门控硬断言。

**提交**：`m24-chipyard-010: 审阅记录（reviewer Accepted + 交叉复核）`（本次提交；hash 提交后由 `git rev-parse HEAD` 读取并回报主会话）。
