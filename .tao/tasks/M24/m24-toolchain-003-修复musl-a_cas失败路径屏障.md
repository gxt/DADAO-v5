# m24-toolchain-003: 修复 musl a_cas 比较失败路径屏障

**模块**：toolchain
**项目里程碑**：M24
**依赖**：`m24-toolchain-002`（同组件串行；基于其合入后）
**可并行分片**：否（musl 补丁单组件）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #30（核对）：`toolchain/musl/patches/arch/dadao/atomic_arch.h.patch:125` 的 `a_cas` 比较失败时没有屏障，可能违反原子/CAS 失败路径内存序；修复：比较失败返回前加 `a_barrier()`（按 musl 现有 `atomic_arch.h` 风格与内存序约定）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh musl m24-toolchain-003` 建私有源树（基于含 `m24-toolchain-002` 后的 musl 分支/源码），先构造可失败测试/探针（可用原子 CAS 失败后的可见性检查或汇编/单测确认缺少屏障；若现有单线程测试无法触发，记录代码级证据与最小 QEMU user 复现），修改 `arch/dadao/atomic_arch.h`；用 `make_patch.py` 重导出补丁（禁手改 `.patch`），必要时更新 `series`/`changelog.md`。
2. 私有构建 musl（静态/共享按需，不写共享源/构建树），跑原子/线程探针与代表回归；验证失败路径新增 `a_barrier()` 且成功路径不变。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：撤掉新增屏障使测试/证据红，还原重建后回绿。
4. 门控：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `toolchain/musl/patches/arch/dadao/atomic_arch.h.patch`（及必要同组件补丁/series/changelog/测试/本任务书）；不改 spec/contracts/其它组件；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源/构建树；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：通过 29/29（默认段）+ 23/23（注入段）+ 1/1（主工作树拒绝 rc=2）；失败原因：无。
**修改文件**：`toolchain/musl/patches/arch/dadao/atomic_arch.h.patch`、`toolchain/musl/changelog.md`、`.tao/tasks/M24/m24-toolchain-003-修复musl-a_cas失败路径屏障.md`（`series` 32 不变，未改 `series`/其它补丁/共享源/构建/安装根）。
**验收结果**：
- 私有源树：`private_source.sh musl m24-toolchain-003` 建树并 `make_patch.py` 重导出（1 written/31 unchanged）；私有静态/共享 musl 构建 rc=0；`check-patch-tree`（私有源根）rc=0（musl 32 patches、0 problem）；`--source-state musl` rc=0（content=OK count=1 clean=True）。
- 原子/线程探针：QEMU user O0/O2 rc=0（`sem fails=0`、`spin count=200000 want=200000 lock=0`、`DONE fails=0`）；libc-test `functional/pthread*` 静态 7/7 pass（fail=0 blocked=0）。
- 汇编探针：O0/O2 `check_cas_asm.py` 12/12 PASS（比较失败分支有 `a_barrier`、成功段无 fence 且与撤屏障基线逐指令相同），`SUMMARY fails=0`。
- 注入（独立 phase，`cp`+md5 还原）：撤掉失败分支 `a_barrier()` 后汇编探针红（`SUMMARY fails=8`，rc=1），`cp` 还原 md5 一致、重建后回绿；注入相位未改私有源。
- 门控：`check-index-blobs`/`check-component-changelog`/`check-musl-freshness`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check` rc=0；主工作树运行运行期证据目录内的 `run.sh` 拒绝 rc=2。
- `make -k check`（私有源根）既有基线红逐行归因（均非本任务）：`check-isa-coverage` 2 项（`toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}` 行号 203→205 漂移）；`check-cfx-aliases` 1 项（`sdd/spec/DADAO-12` 行号 465 vs 464）；`check-milestones-fresh` R1 1 项（`m24-gem5-010` 有 worktree 但台账待开始）；`check-run-artifacts` 4 项（并发任务 `m24-qemu-005` 的非法 `.time` 日志名）；`check-temp-dirs` 5 项（其它任务陈旧临时目录）；其余 L1 全 PASS（含 `check-patch-tree` 553 patches OK、`check-builtins-freshness`）。
**新发现/坑**：`a_cas` 失败返回来自普通 `load`（无 acquire），`a_cas_word`/`a_cas_p` 的失败分支经 `lr.*.an`；`make check` 需 `-k` 才能收集全部既有基线红；`check-run-artifacts`/`check-temp-dirs` 会把并发任务产物计入本任务门控，归因需按文件归属。
**遗留问题**：无（`make check` 基线红均为既有/并发、非本任务；未 commit/push）。

## 审阅记录

### 第 1 轮 engineer 自审

- 审查范围：`toolchain/musl/patches/arch/dadao/atomic_arch.h.patch`、`toolchain/musl/changelog.md`、本任务书、运行期证据目录内 `run.sh` 与其探针/检查脚本。
- 逻辑正确性：`a_cas` 仅在 `cur != t` 比较失败分支加 `a_barrier()` 后返回；成功路径 `lr.o.an`/`sc.o.ar` 重试环源码与汇编逐指令不变（相对撤屏障基线）；`a_barrier` 定义前移到调用点之前（`fence cfx_umon, 4095` + `"memory"` 不变）；`a_cas_word`/`a_cas_p` 未改（失败返回经 `lr.*.an` acquire）。无未测边界：失败/成功各覆盖高低半字与邻半字保留、派生 `a_fetch_add`、4 线程自旋锁。
- 注释/出处：新增注释只述普通 load vs `lr` acquire 的硬件事实与非显然约束；无任务号/人名/日期/辩解型注释；任务书无运行期/宿主路径（`check-knowledge-refs` rc=0）。
- 防造假：汇编检查 O0 控制流断言失败分支目标与成功块分离、O2 断言 fence 在成功段之后且成功段逐指令等于基线；注入真实删源行并 `cp`+md5 对账还原、重建回绿；探针 O0/O2 真编译/QEMU 运行；证据脚本默认/注入独立 phase 目录、变更集现场派生、主工作树拒绝 rc=2。
- 自审发现：无未修 finding（仅清理证据脚本未用变量 `arg3`，已改并 `bash -n` 通过）。
- 审判：未发现未修 finding；实现与证据可验收（状态 `待验收`）。

### 第 1 轮 architect 提交记录

- 档位：`WIP:`（reviewer 尚未验收，状态 `待验收`）。
- 文件集对账：变更集 3 文件（`toolchain/musl/patches/arch/dadao/atomic_arch.h.patch`、`toolchain/musl/changelog.md`、本任务书）与完成区「修改文件」声明逐项一致；无漏提/多提/越界；`series` 32 不变（`git diff -- toolchain/musl/series` 空）；补丁 hunk 自洽（`@@ -0,0 +1,161 @@` → `+1,167`，= +6）；`check_manifests_guard.py` rc=0（PASS，10 清单全符）；运行期 `run.sh`/私有源未入提交（`git status --porcelain -uall` 无未跟踪文件）。
- worktree 重建核对：分支 `m24-toolchain-003`、分支基点 `83e8bb923`（派单提交）、审阅时 HEAD `976ecb225`（engineer 实现提交）、`.work`/`.dadao` 软链指向主工作树、3 文件齐全且 diff 自洽。
- 提交（engineer 文件）：`976ecb225e5c3b9db755ae980f715851e9464dca`（`WIP: m24-toolchain-003 修复 musl a_cas 比较失败路径屏障`，仅 commit 未 push）。

### 第 1 轮 reviewer 验收

- 变更集/提交核对：`git diff $(git merge-base HEAD master)..HEAD --name-only` = 3 文件（与完成区「修改文件」逐项一致）；`git status --porcelain -uall` 空；`git cat-file -t` 对 513997441/976ecb225/83e8bb923 均为 commit；`series` 32（32 patches、双向 diff 0、排序一致）；`make_patch.py musl --source <私有源>` rc=0（0 written/32 unchanged，patch md5 `22d4d14de73cde5ec2dbd2abd9662ffd` 前后不变、工作区干净）⇒ 补丁非手改。
- 证据重跑（仓库根执行运行期证据目录内的 `run.sh`）：`--default` rc=0（`SUMMARY pass=30 fail=0`，含 private-source 建树 +1，其余断言集与完成区一致）；`--inject` rc=0（`pass=23 fail=0`；撤屏障注入 `SUMMARY fails=8 rc=1` → cp+md5 还原 → 12/12 回绿）；主工作树 `--default` rc=2（拒绝）。
- 快门控独立重跑（均 rc=0）：`check-patch-tree`（私有源根，musl 32 patches、553 patches OK、0 problem）、`--source-state musl`（content=OK count=1 clean=True）、`check-index-blobs`、`check-component-changelog`、`check-musl-freshness`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`。
- L1 `make -k check`（私有源根）rc=2：`check-patch-tree` 0 problem；基线红均非本任务文件——`check-isa-coverage` 2 项（`toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}` 行号漂移）、`check-cfx-aliases` 1 项（`sdd/spec/DADAO-12` 465 vs 464）、`check-milestones-fresh` R1 2 项（m24-gem5-010、m24-testcases-016 台账）、`check-run-artifacts` 3 项（并发 m24-infra-020 非法日志名）、`check-temp-dirs` 5 项（其它任务陈旧临时目录）；与完成区 1/4 项计数差源于并发任务新 worktree/日志/临时目录，已逐项核归属。
- 默认共享根 `make -k check` 的 `check-patch-tree` 2 项（musl assertion ⑥/⑨）为未合入时「分支新补丁 vs 共享旧源树」预期错配；任务口径为私有源根，该项 0 problem。
- 独立注入（不沿用删除点）：在临时副本把失败路径 `a_barrier()` 移到 load 之前（错误位置）重建私有 musl → 汇编探针 `SUMMARY fails=3 rc=1`（`O0/failure-branch-targets-barrier`、`O2/fence-after-success-seq`、`O2/fence-before-return`）；QEMU 并发探针 200000 计数仍绿（该脚本设计上屏障缺陷仅由汇编探针红）；cp+md5 还原 md5=`7c567ddf07e818241362a3abc982508c` 相等、重建后 12/12 回绿；私有源 md5 前后不变。
- 技术核对：`a_cas` 失败分支 `cur != t` 返回前有 `a_barrier()`（O0 `call a_barrier`、O2 `fence cfx_umon, 4095` 在失败块）；成功路径 `lr.o.an`/`sc.o.ar` 重试环与撤屏障基线逐指令相同（`O2/success-seq-unchanged` PASS）；`a_barrier` 定义前移到使用前；`a_cas_word`/`a_cas_p` 未改；与 musl aarch64 `a_cas` 失败路径加 `a_barrier` 的先例一致。
- 约束核验：仅 3 文件、`series` 32 不变、无版本号升级、新增注释无任务号/日期/辩解句（既有日期注释行未改）、任务书无运行期/宿主路径、共享源树 clean、reviewer 未 commit/push。
- Finding（文档级，不阻断）：architect 提交记录「HEAD 83e8bb923（派单提交）」与审阅时 HEAD=976ecb225 措辞不一致（83e8bb923 为派单提交且存在；建议收尾提交改准）。
- 判决：**Accepted**（待 architect 终审）。

### 交叉复核（architect 终审 /complete 2.5）

- 关键核验：补丁 `@@ -0,0 +1,167 @@` 与 `+` 号内容 167 行自洽；`a_barrier` 定义前移（第 92–97 行，在 `a_cas_word`/`a_cas` 使用前），失败路径 `if (cur != t) { a_barrier(); return cur; }` 新增 barrier、成功路径 `lr.o.an`/`sc.o.ar` 重试环与 `a_cas_word`/`a_cas_p` 逐指令未变；`series` 32 不变（atomic_arch 第 2 行）；`make_patch.py` 0 written/32 unchanged + patch md5 前后不变 ⇒ 非手改；无版本号升级、无运行期/宿主路径、完成区 13 行 ≤30、审阅记录各轮 ≤40、新增注释为 plain load vs lr acquire 硬件事实（无任务号/日期/辩解句）；三提交号 `git cat-file -t` 均 commit。
- doc finding 处置：修正 architect 提交记录「HEAD 83e8bb923（派单提交）」为「分支基点 83e8bb923（派单提交）、审阅时 HEAD 976ecb225（engineer 实现提交）」，仅措辞、不改事实/实现。
- 判决：**Accepted**（交叉复核通过）。
