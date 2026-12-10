# m20-chipyard-007: Vast 固件与节点一致性（ROM 80B 漂移 + testchipip 子模块）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：无（本册为 `m20-chipyard-008`（power 超时判定）的前置）
**可并行分片**：否（chipyard 组件单写者）
**预估**：2–3 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（回灌 hex + 重建两个 sim；节点子模块镜像同步）

## 背景

chipyard Vast 仿真器内嵌 ROM 与 canonical bootrom 在有效窗口内差 80 B（影响 power/hmon 载体启动），且节点 testchipip 子模块缺补丁集记录的 commit，导致私有树 tree 差 1 个 gitlink。两者都是 Vast 固件/节点一致性阻断项。

## 范围（逐个失败例）

1. `ISS-m20-200`：chipyard Vast 仿真器内嵌 ROM 与 canonical `bootrom_vast.bin` 在有效窗口 `[0,0xE048)` 内差 80 B（hmon/smon ELF 元数据；两 ELF PT_LOAD 段逐字节相同 ⇒ 行为等价、字节不等）；窗口外 7105 B 为 firtool 稀疏填充、硬件不读、重建不消失，不处理。现码证据：`components/chipyard/patches/**` 内 hex 与 canonical 比对；`m20-infra-016` 的 TLROM 守卫已按有效窗口比较。
2. `ISS-m20-201`：节点 `.cache/submodules/generators__testchipip.git` 缺补丁集记录的 `ca4f585`（主控镜像也缺），`private_source.sh` 只能 checkout 旧提交 ⇒ 私有树 tree 差该 1 个 gitlink（其余 632 项相同）。现码证据：`tools/infra/sync_cache.py` 未把该子模块镜像补到 `ca4f585`。

## 验收

1. `ISS-m20-200`：把有效窗口 `[0,0xE048)` 内 80 B 漂移回灌到 `components/chipyard/patches/**` hex，重建两个 sim；重建后内嵌 ROM 与 canonical 在有效窗口内逐字节一致（贴真实比对 rc），窗口外只打统计、不处理。
2. `ISS-m20-201`：`sync_cache.py` 把 `generators__testchipip.git` 镜像补到 `ca4f585`；私有树 tree 与补丁集记录逐项一致（0 差 gitlink）。
3. 注入：回灌前旧 hex（或镜像退回旧 commit）⇒ 窗口内漂移/差 gitlink 复现；还原 ⇒ 回绿（贴真实 rc）。
4. 范围对账：改动仅限 `components/chipyard/patches/**`（hex）与 `tools/infra/sync_cache.py` 与本任务书；合入时按 Process-01 重放 chipyard 源树并重建。

## 约束

独立 worktree（分支 `m20-chipyard-007`）；不提交 git；不改 `spec/`/契约；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`。

## 待裁定 / 移交：ISS-m20-200（Vast 固件窗口 80 B 漂移）

**本件未做**：开工时 `m19-chipyard-006` 正在写 `components/chipyard`（未提交改动 + 活跃 WumingTiny 仿真进程），同组件双写者违规，按指令停手；解除后由接手者执行。

只读诊断（2026-12-01 实测，只解码入库 hex、未改建）：

- 入库 `bootrom.vast.hex.patch` 解码 57424 B（0xE050）；与 canonical `bootrom_vast.bin` 在窗口 `[0,0xE048)` 内恰 **80 B** 不等、窗口外 0 B；窗口内 md5：解码 `d57774a095a9c9047c0e9a2378edada1` vs canonical `384fe962bccbbb6580c47dc9fb8743ed`（整镜像 `a3efa02a…` vs `f70f1552…`）。
- 差异 = 两段各 40 B：`0x3DA8–0x3DCF`（hmon ELF 区）、`0x589C–0x58C3`（smon ELF 区）；与「ELF 元数据、两 ELF `PT_LOAD` 逐字节相同」吻合。
- 修法：重出 hex（canonical 侧 `build_step5_bootrom.py --hex-out`，或直接由 canonical bin 生成）→ `make_patch.py chipyard --source <私有树>` 重导 `bootrom.vast.hex.patch` → 删 `.classpath_cache/chipyard.jar` 与 `generated-src/<cfg>`（否则缓存假绿）→ Tiny/Vast 各 `make verilog` + `make` → `bootrom_guard`（Vast 窗口内 diff=0、ok=true；Tiny 仍 ok）。窗口外 7105 B 是 firtool 稀疏填充、硬件不读，不处理。

## 完成区

**测试结果**：证据 `run.sh` 本地段 23/23 PASS（A 静态、B 记录口径=共享树 gitlink 且≠lock pin、C 仅 pin 镜像判红 rc=1、D 导出+幂等+ref、E 注入→FAIL→`cp -a`+md5 对账还原→回绿、F 三门控）；`--node ics150` 追加 7/7（节点 verify-only rc=0、`cat-file -t d445193` = commit、`private_source.sh chipyard` rc=0、节点子模块 tree=`f25ad0b7…` 与记录一致）⇒ 30/30，rc=0。
**修改文件**：`tools/infra/sync_cache.py`（新增 `load_patchset_gitlinks`/`export_patchset_gitlinks`、`--verify-only`、verify 脚本加 patch-set 段）；`.tao/knowledge/issues-m20.yaml`（+ISS-m20-270/271）；`manifests/issues-counts.lock.toml`（`--update`）；本任务书。
**验收结果**：
- 根因更正：`ca4f585` **不是上游提交**——共享已应用源树的子模块 reflog 显示它是 `apply_series.py` 于 2026-11-30 19:46 生成的本地补丁提交（当前记录已换为 `d4451934…`，同一 tree `f25ad0b7…`）。故正确修法是「把记录 gitlink 从工作树导出进镜像并校验节点可取」，而非从 GitHub 补取。
- 真实节点：sync 前 `--verify-only` rc=1（`FAIL patch-set generators/testchipip d4451934…`）；`sync_cache.py --hosts ics150` rsync 3,648,757,039 B / 47 s rc=0 → PASS；注入（节点镜像删该对象）→ rc=1；重跑 sync（1,542,881 B）→ rc=0。
- 门控：`make check`（L1）rc=0（`repository checks (L1): PASS`，排在他人 `check-full` 的 gate.lock 之后才拿到锁）；另单独跑 `check_patch_tree.py` rc=0（12 set / 470 patch，chipyard 段 0 problem）、`check_index_blobs` rc=0（362 new-file OK）、`check_dirs`/`check_knowledge_refs`/`check_issues`/`check_tasks` rc=0。
**新发现/坑**：① `private_source.sh` 首建仍会生成**不同哈希**的同 tree 提交（身份/时间来自本机）⇒「0 差 gitlink」需 `apply_series.py` 固化身份与日期，已立 ISS-m20-270；② `docs/Process-01` §14「子模块补丁集本地 commit 不进镜像」与新口径冲突，已立 ISS-m20-271（合入时补 rev）；③ 收尾发现曾误改主工作树的同一文件，已用本件基线 `cp` 回写并 `md5` 核对（`e73d5719…`，主树 `git status` 干净）；④ 运行期 worktree 无 `.cache`，工具需 `$ROOT/.cache`；证据脚本按「主树 `.cache` 只读 + 临时副本」取用；⑤ `make check` 需排队在他人 `check-full` 的 gate.lock 之后（约 20 min 才拿到锁），L1 全绿后 rc=0。
**遗留问题**：ISS-m20-200 未做（等 `components/chipyard` 释放；诊断已上移「待裁定/移交」）；`check-modules`（L2）按 AGENTS §4「并行任务窗口内禁跑」未跑；节点仓库落后 master（`ics150` 停在 `3a546d05`，其私有树 2 个 chipyard 补丁文件与 master 不同），因该节点正跑他人 L3 worker，本轮未做 `sync-node-repo`（子模块 tree 比对不受影响，见「验收结果」）。
- F1（reviewer 记录）：ics150 上 `private_source.sh chipyard <任务号>-nodecheck` 的 362 MB 私有树已由主会话清理；另清 ics150 的 `m20-infra-016`（1.5 GB）。
- F2（reviewer 记录）：`export_patchset_gitlinks` 对未知 commit 的 `git push <sha>:<ref>` 实际 rc=0（`deleting a non-existent ref`）后才报错；仅手造 entry 可达、仍 fail-closed；建议下件加 `cat-file -e` 前置。
- `ISS-m20-200`（Vast 窗口内 80 B 漂移）**未做**：`m19-chipyard-006` 仍占用 chipyard；诊断与修法已写入「待裁定/移交」段，待其释放后另派。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 `sync_cache.py` 改动：`load_patchset_gitlinks` 只在共享树/子模块工作树存在时提要求（否则打印 note，不静默）；记录值必须 40 位 hex 且确为子模块内 commit，否则 `fail`；`export_patchset_gitlinks` 用 `refs/dadao/patched/<mirror>/<commit>`（每提交一 ref，避免 gc 剪掉可被节点索取的记录），重复执行输出 already-in、注入后 push 恢复；verify 脚本新增段与既有段同构（缺镜像/缺对象均 FAIL 并指路重同步）；`--verify-only` 只跳过 rsync 不改判据。自审发现并已修：① 初版把共享树写成 `<work_root>/<component>`（实为 `<work_root>/source/<component>`）⇒ 永远打印 skip，已改并用 B 段断言锁死；② 导出后对象缺失的报错原为「reported success」，改为指明镜像损坏与修复路径；③ 证据脚本初版对临时 cache 跑整套 verify（其余组件必然 FAIL）改用 `verify_gitlink.py` 只验 patch-set 段；④ 注入对象原按 loose 路径删除，push 后对象可能已打包 ⇒ 改为删 ref+`gc --prune=now`，还原用整目录 `cp -a`+md5 清单对账。判决：finding 全修，可交付。


#### 第 1 轮 reviewer 验收

**重跑（本人执行，均在 worktree 内）**：`check_patch_tree.py` rc=0（12 set/470 patch）、`check_index_blobs.py` rc=0（362 new-file OK）、`check_dirs.py` rc=0、`check_knowledge_refs.py` rc=0（0 具体 `.work/**`）、`check_issues.py` rc=0（86 open/70 closed，基线已 `--update`）；证据 `run.sh` 重跑 23/23 rc=0（自带 pin-only 判红→导出→回绿→删 ref+gc 注入→回绿）。
**独立注入（不只跑它的脚本，`rev_probe.py` 13 项全 PASS）**：① 记录 gitlink = 共享树 `HEAD:generators/testchipip` = `d44519349fc5…` ≠ lock pin `26f821be9425…`，且确为子模块内 commit；② 非 commit 的 gitlink（`160000` 指 blob）⇒ `fail` rc=2；③ 无应用树 ⇒ note + 零要求（不静默）；④ pin-only 镜像判红 → 导出 `refs/dadao/patched/<mirror>/<commit>` → rc=0 → 二次导出 no-op → `update-ref -d`+`gc --prune=now` 判红 → 再导出回绿。
**节点抽验（ics150，本人跑）**：`sync_cache.py --verify-only --hosts ics150` rc=0（含 `PASS patch-set generators/testchipip d4451934…`）；`cat-file -t` = `commit`、其 tree = `f25ad0b7…`、per-commit ref 在；`private_source.sh chipyard` rc=0 ⇒ 节点子模块 tree = `f25ad0b7…`（记录 tree），gitlink 哈希 `a02355ee…` ≠ 记录（第三次不同哈希）。
**过程偏差核验**：主工作树 `git status --porcelain` 空、`tools/infra/sync_cache.py` md5 `e73d5719…` == `HEAD`（`git show HEAD:…|md5sum` 同值）⇒ 误写已还原且无其它污染；worktree 侧仅 `.cache` 软链（被 `.git/info/exclude` 忽略）与本任务的临时校验件（`check_temp_dirs` rc=0、`check_dirs` rc=0）。
**新 issue 核验**：ISS-m20-270 属实（`apply_series.py` 文档明示「无 GIT_AUTHOR_DATE/COMMITTER_DATE、身份取本机」；同一 tree `f25ad0b7…` 已产生 `ca4f585`/`d445193`/`1bbb90d`/`fb1b875`/`a02355ee` 多个哈希）；ISS-m20-271 属实（`docs/Process-01` §14 第 242 行原文「子模块补丁集的本地 commit **不进**镜像……节点由 `make apply-series` 自行生成」与新口径直接冲突）⇒ 两条都该立。
**200 未做核验**：`git status -- components/` 空、`git diff --stat -- components/` 空 ⇒ `components/**` 一字未动；诊断（80 B = `0x3DA8–0x3DCF` hmon + `0x589C–0x58C3` smon、窗口内 md5 `d57774a0…` vs `384fe962…`、修法与 jar/`generated-src` 陷阱）已在任务书「待裁定 / 移交」段 ⇒ **201 可合入、200 待 `m19-chipyard-006` 释放 chipyard 后另行派单**。
**Finding（不阻断，随收尾/合入处理）**：F1 节点残留：`private_source.sh chipyard <任务号>-nodecheck` 在 ics150 建出的 362 MB 私有树 15:07 起未清理（该节点无本任务书 ⇒ >2 h 后会被 `check_private_dirs` 判陈旧）⇒ 合入收尾时 `ssh ics150 'rm -rf <该私有树>'` 并在完成区补记；F2 `export_patchset_gitlinks` 对「未知 commit」的 push 实际 rc=0（`git push <sha>:<ref>` 报 `deleting a non-existent ref`），随后误报「ref exists but object missing」——仅手造 entry 可达、且仍 fail-closed rc=2，建议下件顺手在 push 前加一行 `cat-file -e` 前置校验。
**约束逐条**：独立 worktree/未提交 git ✓；未改 `spec/`、契约 ✓；还原用 `cp -a`+26 文件 md5 清单对账 ✓；完成区 10 行、无 `.work/**` 具体路径 ✓；证据为运行期证据目录内 `run.sh` ✓；新 issue 用 270/271（按主会话指示，覆盖任务书里过期的 113–119）✓；`check-modules`(L2) 按 AGENTS §4 并行窗口规则未跑，已在遗留问题写明 ✓。
**判决：Accepted（仅对 ISS-m20-201）**——7 项核对全由我本人重跑取得，无一条采信完成区叙述；`ISS-m20-200` 不在本轮判决面。
