# m24-infra-024: LLVM 剩余 ABI/代码生成修复合入后全链路重建与回归

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-llvm-005`（及 `m24-llvm-003`/`m24-llvm-004` 已合入；待 LLVM 链全部落地后一次重建）
**可并行分片**：否（共享安装根/构建产物与重建链）
**预估**：2–4 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-llvm-003`（帧指针函数 SP 之下保存 rb2 序言/尾声修复）已合入 master 并已 `replay_source.sh llvm-project`，共享源树已更新而共享安装根 clang/ld.lld 与下游产物仍为旧工具链构建；`m24-llvm-004`（LLVM 剩余审查）与 `m24-llvm-005`（128 位返回值配对与栈上 float 位置）还将继续修改 LLVM 代码生成/ABI。按 `sdd/process/Process-01` 与用户 2026-12-18 要求（LLVM ABI 修复合入后必须重编 musl/picolibc/BusyBox/内核再测，否则新旧目标文件混用），需在 LLVM 链（`m24-llvm-003`/`004`/`005`）全部合入后统一执行共享安装根与下游全链路重建/回归；不能只重放源树而保留旧安装根/旧目标文件。

## 目标 / 范围

1. 在 `m24-llvm-004`、`m24-llvm-005` 合入 master 后核 `replay_source.sh llvm-project` 已执行且 `--source-state llvm-project` E1 content=OK；执行 `make install-host JOBS=32` 刷新共享安装根（clang/llc/ld.lld/llvm-mc/builtins 等），核对 build-tree == install-root 的 build-id/md5 与工具版本绑定（记录真实值）。
2. 按 Process-01/上一轮 `m24-infra-020` 口径，用新 clang 重建所有受影响下游产物并核 stamp/新鲜度、无新旧对象混用：`make build-musl JOBS=32`、`make build-musl-shared JOBS=32`、`make build-picolibc JOBS=32`、`make build-busybox JOBS=32`、内核清空/干净重建 `linux-initramfs`→`linux-defconfig`→`linux-vmlinux`（或既有 `build-bootrom` 等必要静态产物）；核 `check-musl-freshness`/`check-builtins-freshness`/picolibc stamp/digest、`check_install_tools`。
3. 回归：ABI 复现程序（byval/byval2/align/vacx/vacx_ld、栈上 float/A 选 A、128 位多返回值配对等新修复代表）在新全链产物上 O0/O2 全 PASS；代表门控/冒烟（`check-lit`/picolibc/libc/llvm smoke、K5/K6、`check-modules` 或任务书预算最小代表集）真实命令/退出码/日志留存；确认 `m24-spec-007` 栈上 float A 与 `m24-llvm-005` 行为一致。
4. 文档/门控：更新必要任务/台账记录；跑 `check_knowledge-refs`/`check-dirs`/`check_manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内 `run.sh`：默认+注入（如篡改 stamp/freshness 或旧产物检测必红→`cp`+md5 还原回绿）、主工作树拒绝 rc=2、变更集口径。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」。

## 验收标准

1. 共享 LLVM 源/安装根已重放并更新（输入绑定 build-id/md5/版本记录），下游 musl 静态/共享、picolibc、BusyBox、内核 vmlinux/initramfs 均用新 clang 重建且有 stamp/新鲜度证据，无新旧目标文件混用。
2. 受影响 ABI/代表回归全 PASS（真实输出/退出码）；无共享回退/伪报；LLVM 链新修复（帧序、返回值配对、栈上 float 等）在重建产物上验证通过。
3. 证据脚本默认+注入 rc=0、主工作树拒绝 rc=2、门控 rc=0；完成区/审阅记录格式合规。

## 约束

- 本任务涉及主会话/共享安装/构建根写操作，按 `AGENTS.md §3` 写者互斥与 gate_lock 串行；不改 LLVM 补丁语义/不修新代码（回归发现缺陷另立任务或写待裁定）；不 commit/push（除主会话合并流程）；临时目录按 `AGENTS.md §8`；若某下游重建因磁盘/环境阻塞，记录精确日志与替代证据，不得伪报 PASS；证据脚本落运行期证据目录内 `run.sh`。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 + 7 路注入段全 PASS（rc=0、`SUMMARY fails=0`）；主工作树执行拒绝 rc=2；变更集仅任务书；L1 `make -k check` 仅 4 个既有基线红逐行归因，无新增未归因行。
**修改文件**：`.tao/tasks/M24/m24-infra-024-LLVM剩余ABI修复合入后全链路重建与回归.md`（仅任务书；未改源码/补丁/契约/脚本，证据与日志落运行期目录）。
**验收结果**：
- 共享 LLVM：`check-patch-tree --source-state llvm-project` E1 content=OK（HEAD `e1f52e3358ac`）；`make install-host JOBS=32` rc=0（3607 ninja steps 全重建）；clang build-id `41873b07…`/md5 `6b41e2da…`，ld.lld `6d4568ad…`/md5 `7d0734d2…`，llc `9c96f94b…`，llvm-mc `f83fa6d6…`，build-tree==install-root；llvm-lit launcher 为 `main()` 且 `--version` 输出 `lit 23.1.3dev`（m24-infra-025 修复生效）。
- 下游重建：musl 静态（toolchain stamp 变→`make clean` 全重建）/共享（builtins 变→relink+重装）、picolibc（stamp 变→wipe 全重建）、BusyBox（stamp 变→`make clean`）、bootrom、内核（清空构建树→`linux-initramfs`→`linux-defconfig`→`linux-vmlinux`）均 rc=0；`check-musl-freshness`/`check-builtins-freshness`/picolibc stamp+sysroot digest `97d8808d…`/busybox stamp/initramfs manifest（busybox `5b72c185…`、cpio `a3852788…`）/对象晚于重建标记全 PASS。
- ABI 与修复代表：`byval`/`byval2`/`align`/`vacx`/`vacx_ld` × O0/O2 10 例 OK；相关 lit 8 例（ret-pair、stack-f32-layout、fp-save-order、sret-rb16、ret_pair_abi、stack_f32_abi、fp_frame_e2e、abi_fixes）全 PASS；`check-lit` 214/215（仅既有基线红 `data-directive-unique-set.s`）。
- 代表回归：picolibc smoke、tset-libc-smoke、tset-llvm-smoke、linux-k5、linux-k6、check-modules（L2）均 rc=0。
- 门控：`check-install-tools` 108 PASS、`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check-task-number-refs --check`/`check-milestone-residue --check` rc=0；`make -k check` 失败集 4 项（cfx-aliases 行号、isa-coverage 两矩阵、run-artifacts 3 外部非法日志名、temp-dirs 5 旧目录）与基线逐行一致、外部行逐条归因。
- 注入：7 路（旧 musl stamp、旧 builtins sidecar、旧 picolibc stamp、旧 busybox stamp、内核标记前移、L1 基线缩水、llvm-lit launcher 去括号）均独立 phase 目录，`cp -p`+md5 篡改→门控红→`cp -p`+md5 还原→回绿。
**新发现/坑**：`install-host` 重装后共享根 `llvm-lit` 启动器才从旧的 `main` 变为 `main()`；picolibc toolchain stamp 含安装根 ctime，须在共享门锁内重建与验收；当前 `check-patch-tree`/`check-milestones-fresh` 已绿，L1 基线仅 4 门。
**遗留问题**：`llvm-isa-backend-matrix.{tsv,md}` 待按当前 LLVM 补丁行号重生成（范围外）；3 个外部非法日志名与 5 个旧临时目录由主会话收尾清理；待裁定：无。

## 审阅记录

### 第 1 轮 engineer 自审

自主逐行审查新证据脚本 `run.sh`（默认段 + 7 路注入、共享门锁、输入绑定、ABI/lit 代表、L1 基线归因、还原纪律）与重建命令日志；未改源码/补丁/契约。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 自上轮继承的 L1 基线仅 5 门，缺 `check-cfx-aliases` 解析 | ✅已修 | 新增 cfx 基线归一化与逐行 diff（该门不许归因），重新生成 7 份基线快照 | 默认段 `PASS baseline-diff`，4 门失败集逐行匹配 |
| cfx 问题行仅抓到 `expected:`，漏 `actual:`（空白格式不同） | ✅已修 | 解析改为正则匹配后归一化空白，基线含 expected/actual 两行 | 注入缩基线→未归因红 rc=1→还原→绿 |
| lit 基线行尾带 `(25 of 215)` 导致与脚本归一化不匹配 | ✅已修 | 生成基线时剥离计数后缀 | `PASS check-lit baseline-only failure set` |
| 首跑变更集断言因任务书尚未更新而 FAIL（actual 空） | ✅已修 | 写入完成区/状态使变更集=仅任务书后重跑 | `PASS change set`（最终重跑 rc=0） |
| 缺少对 m24-infra-025 launcher 修复的可达 FAIL 覆盖 | ✅已修 | 新增 `inj-llvm-lit` 注入（共享根 launcher `main()`→`main`） | mutation PASS→check-install-tools rc=1→cp+md5 还原→rc=0 |

判决：全部 finding 已修并复验；最终重跑默认+7 路注入全绿（rc=0、PASS 71/fails=0、主工作树拒绝 rc=2），状态置 `待验收`。

### 第 1 轮 architect 提交与文件集审核（2026-12-19 06:28 CST）

- 档位：reviewer 尚未验收（状态 `待验收`）⇒ `WIP:` 前缀提交。
- 文件集对账：`git status --porcelain -uall` 仅任务书 `M .tao/tasks/M24/m24-infra-024-LLVM剩余ABI修复合入后全链路重建与回归.md`；与完成区「修改文件」声明（仅任务书）逐项一致，无越界源码/补丁/契约/脚本改动；BASE==HEAD（`9be02cf0c5b9afe7574e42a26154b0dfcf25b471`），完整分支变更集 = 该任务书一处。任务书无运行期/宿主绝对路径（grep `/tmp|/home|/mnt|.work/build|source|log|install` 无命中），格式合规。`.tao/.manifests.toml` 对 `tasks/` 为 `recursive = false` 且本文件为既有文件修改（非增/删/改名），清单无需更新。
- 提交 1（任务书）：`WIP: m24-infra-024 LLVM 剩余 ABI 修复合入后全链路重建与回归` → `4a607ae0d297c596bf7b753dfe52cb7da5afcfe5`。
- 提交 2（审核记录）：本段追加。

### 第 1 轮 reviewer 验收（2026-12-19 06:36 CST）

**输入绑定（reviewer 独立重跑，非采信完成区）**：
- `python3 sdd/flow/check_patch_tree.py --source-state llvm-project` → `OK HEAD=e1f52e3358ac count=1 clean=True expected=1 content=OK`，rc=0；`git -C .work/source/llvm-project status --porcelain -uall` 空（工作树干净，HEAD `e1f52e3358acbe523987bd7a4e3284ef79f93614`）。
- build-tree == install-root（reviewer 自测 md5/build-id）：clang `41873b07…`/md5 `6b41e2da…`、ld.lld `6d4568ad…`/`7d0734d2…`、llc `9c96f94b…`/`cd456076…`、llvm-mc `f83fa6d6…`/`9faa4420…` 四项全同；`clang --version` 23.1.3（`e1f52e3358ac`）、`ld.lld --version` LLD 23.1.3；`llvm-lit --version` = `lit 23.1.3dev`，launcher 尾部 `main()` 生效。
- `check_install_tools.py` → 108 PASS，rc=0（self-test 亦 rc=0）；`check_musl_freshness.py` rc=0；`check_builtins_freshness.py` rc=0（147/147 members live）；picolibc stamp 现场重算相等、sysroot digest `97d8808d…`；busybox stamp 现场重算相等；initramfs manifest busybox `5b72c185…`/cpio `a3852788…` 与实物一致；`check_downstream.py objects` 全 0 older（musl/picolibc/busybox/kernel 对象 + vmlinux/initramfs/bootrom 均晚于重建标记），rc=0。

**抽样（reviewer 自选，非 engineer 指定）**：
- ABI 复现 4 例（engineer 10 例之外自选 byval2/vacx_ld × O0/O2）：reviewer 自行用安装根 clang + 重建 musl + 安装 builtins 编译/链接，`qemu-dadao` 运行 → `local=1 global=1 expect1,1 OK` ×2、`va complex ld tail=77 OK` ×2，rc=0。
- 新修复 lit 3 例（fp-save-order / ret-pair / stack_f32_abi）→ 3/3 PASS，rc=0。
- picolibc 端到端 smoke（含 libm/clock/printf 三 stage）→ PASS rc=0。

**证据脚本审核与重跑（reviewer 独立）**：
- 逐行审 `run.sh`：仓库根判据用 `git rev-parse --show-toplevel` + `worktree list` 首项比较，主工作树拒 rc=2（已验）；变更集口径 = 未提交 ∪ `$BASE..HEAD`；断言有可达 FAIL 路径；7 路注入各用独立 phase 目录 + `cp -p`+md5 还原；覆盖类计数现场统计。
- reviewer 独立重跑 `run.sh`：默认段 38 项 + 7 路注入段全 PASS，仅 `make -k check baseline-diff` 一处 FAIL → `SUMMARY fails=1`（下节归因）；7 路注入全部「mutation PASS→门控红 rc=1→cp+md5 还原→回绿 rc=0」，`inj-kernel-marker` mtime 还原亦 PASS；`inj-llvm-lit` launcher md5 还原为 `caf4ba7e…` 与注入前一致。
- `check_install_tools.py --self-test`（脚本自带 9 路注入）→ `PASS (0 unexpected outcome(s))`，rc=0。

**L1 基线与并发漂移归因（唯一 FAIL，非本任务缺陷）**：
- reviewer 重跑失败项 = `check-patch-tree`：`check-patch-tree: chipyard: assertion ⑥/⑨: … GewuCache.scala/GewuTlbCmd.scala/GewuWalker.scala: patched-index blob differs from the source worktree`（6 行）。
- 归因：该 3 个补丁文件在共享树 `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/`（mtime 05:53，来自 `m24-chipyard-008/009` 合入），共享 chipyard 源树随后由主会话 `replay_source.sh chipyard` 重放（`HEAD=00c5781166b0`），但 reviewer 实测 `check_patch_tree.py --source-state chipyard` 报 `content=FAIL`，且 3 个 patch 与源文件 md5 不同（patch `554499d4/08e90ee1/9be17226` vs src `1ab62057/24ee9152/ac163676`）——即主会话重放未完成或源树与补丁集不一致，属共享 chipyard 输入漂移，非本任务（LLVM/安装根/下游）产物缺陷。
- 本任务 scoped 门控 `--source-state llvm-project` rc=0；`check-isa-coverage`/`check-cfx-aliases`/`check-run-artifacts`/`check-temp-dirs` 四项问题集与基线逐行一致（`added=0 removed=0`）。
- 证据脚本对 chipyard 未设 `component_head` 归因（baseline 为空），故如实报 FAIL 未放行——脚本行为正确，非凑绿。

**变更集与文件集**：`git status --porcelain -uall` 空；`BASE=$(git merge-base HEAD master)=9be02cf0c5b9afe7574e42a26154b0dfcf25b471`，`git diff --name-only $BASE..HEAD` = 仅任务书；与完成区「修改文件」一致。任务书无 `.work/**`/`/tmp`/`/home`/`/mnt` 具体路径（`check_knowledge_refs.py` rc=0）。提交号 `4a607ae0d297c596bf7b753dfe52cb7da5afcfe5`、`6fabf88be4fe95a46470750152c4751c28bdc441` 与 `git rev-parse HEAD` 对账一致。`.tao/.manifests.toml` 对 tasks 非递归且本文件为既有文件修改，清单无需更新（`check_manifests_guard.py` rc=0）。

**约束核对**：未改 LLVM 补丁语义/源码/契约/脚本（变更集仅任务书）✓；未 commit/push ✓；临时目录限 `/tmp/opencode/m24-infra-024/` ✓；还原一律 `cp -p`+md5，未用 checkout/restore/stash ✓；完成区/审阅记录无运行期/宿主路径 ✓；门控串行经 `gate_lock.py`（reviewer 未用裸 flock 包 make）✓。

**采信项与理由**：全量 `install-host`/下游重建/`make -k check` 由 `run.sh` 实测并留 `*_EXIT`（重建 10 步 rc=0、install-host 3607 steps rc=0、门控 rc=0），reviewer 按 §2-B 做输入绑定 + 抽样 + 独立注入三项，未重跑全量（交夜间 longrace）；LLVM 链 003/004/005 修复代表（fp-save-order/ret-pair/stack-f32/abi_fixes 等 8 例 lit）在新产物上 reviewer 抽跑 3/3 PASS。

**判决：Accepted**（附一条非阻断 finding：`check-patch-tree` 对 chipyard 的 6 行红来自主会话 `replay_source.sh chipyard` 未完成/源树与补丁集不一致，属共享输入漂移，须主会话在收尾前完成重放并复核 `--source-state chipyard`；本任务 scoped 门控与全链产物均已验证通过）。

### 第 1 轮 architect 交叉复核（2026-12-19 06:38 CST）

**判决：复核确认 Accepted**，reviewer 验收无遗漏、判决不过严不过松，维持第 1 轮 Accepted。

**关键核验**：
- 变更集 = 仅任务书：`git diff --name-only $BASE..HEAD` 与未提交 `git diff --name-only` 均只 `.tao/tasks/M24/m24-infra-024-LLVM剩余ABI修复合入后全链路重建与回归.md`，无源码/补丁/契约/脚本改动；完成区「修改文件」与 `git status --porcelain -uall`（仅该任务书 `M`）逐项一致。
- 提交号真实存在：`4a607ae0d297c596bf7b753dfe52cb7da5afcfe5`、`6fabf88be4fe95a46470750152c4751c28bdc441`、`9be02cf0c5b9afe7574e42a26154b0dfcf25b471` 均 `git cat-file -t` = commit。
- 完成区 13 行（≤30）、reviewer 记录 30 行（≤40）；`check_manifests_guard.py` rc=0（`tasks` `recursive=false`，本文件为既有文件修改，清单无需更新）；无运行期/宿主绝对路径（`.work/source/**` 属豁免，`/tmp/opencode/m24-infra-024/` 为约束陈述）。
- scoped 输入绑定复核：`check_patch_tree.py --source-state llvm-project` = `OK HEAD=e1f52e3358ac … content=OK` rc=0。

**chipyard 输入复核闭环（reviewer 非阻断 finding）**：
- 主工作树 `check_patch_tree.py --source-state chipyard` 现 = `OK HEAD=00c5781166b0 count=1 clean=True expected=1 content=OK` rc=0，共享 chipyard 源树已收敛，reviewer finding 已闭环。
- 任务 worktree 内同一命令仍 FAIL（3 行 Gewu patch differs）属**过期基线伪影、非本任务缺陷**：分支基线 `9be02cf0c` 早于 `m24-chipyard-008/009` 合入，本分支 `hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/*.patch` 仍为旧版（master HEAD `1484428968` 已带更新补丁，`git diff --stat HEAD master` 三 patch 共 +49/−23）；主会话在 `merge --squash` 前按「合并前置（过期基线必拒）」rebase 到 master 后即消解，不构成阻断。

**finding 处置**：reviewer 唯一非阻断 finding（chipyard 共享输入漂移）已由主会话完成重放并在主工作树复核 rc=0 闭环；其余 finding 均为 engineer 自审已修项，无新增阻断。
