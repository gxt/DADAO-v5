# m24-toolchain-005: 线程栈最小尺寸 MemRAS 与可用栈口径

**模块**：toolchain
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-toolchain-004`；同组件串行）
**可并行分片**：否（musl 补丁与 ABI 规范联动）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-19 裁定（线程栈最小尺寸）：**musl 中的线程栈应保证 MemRAS 的 64 KiB 和正常需要的栈，且可用栈不应低于 64 KiB（即普通页大小）**。

当前 `m24-toolchain-004` 的实现问题：
- `include/limits.h`: `PTHREAD_MEMRAS_SIZE=0x10000`，`PTHREAD_STACK_MIN = PTHREAD_MEMRAS_SIZE + 2048 = 67584`；把「自定义栈总区域（含 MemRAS）」的下限当成了 `PTHREAD_STACK_MIN`。
- `pthread_create` 默认/带 guard 分配路径在 `attr._a_stacksize` 之外另加 `meta+guard+stacksize+memras`，因此要求 `attr._a_stacksize >= PTHREAD_STACK_MIN` 会把最小**可用栈**抬成 67584；而 `pthread_attr_setstack` 自定义区域（含 MemRAS）要求 67584 只剩 2048 可用栈；语义混乱且可用栈偏小。
- 用户要求明确拆分并上调最小可用栈：`PTHREAD_MEMRAS_SIZE = 0x10000`（顶部 MemRAS 固定 64 KiB，不属可用栈）；`PTHREAD_STACK_MIN = 0x10000`（最小**可用**栈 = 64 KiB，普通页大小）；`pthread_attr_setstack(addr,size)` 自定义整块区域（含 MemRAS）下限 = `PTHREAD_MEMRAS_SIZE + PTHREAD_STACK_MIN = 0x20000`（128 KiB）且 16B 对齐；`sysconf(_SC_THREAD_STACK_MIN)` 返回 64 KiB；默认线程栈分配仍为 `attr._a_stacksize` 可用栈 + 64 KiB MemRAS（默认值不变）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh musl m24-toolchain-005` 私有源/构建（不写共享源/构建/安装根），先复现当前语义混乱（setstack/stacksize 最小值与 67584 一致导致语义不分裂）。
2. 修改 musl 补丁（同一批补丁内编辑，`series` 保持 34）：
   - `toolchain/musl/patches/include/limits.h.patch`：`PTHREAD_MEMRAS_SIZE 0x10000`，`PTHREAD_STACK_MIN 0x10000`（分开注释/语义，不写成 MEMRAS+2048）；
   - `toolchain/musl/patches/src/conf/sysconf.c.patch`：返回值/分支随 `PTHREAD_STACK_MIN=65536` 保持正确（无 short 截断）；
   - `toolchain/musl/patches/src/thread/pthread_create.c.patch`：自定义栈路径检查 `attr._a_stacksize >= PTHREAD_MEMRAS_SIZE + PTHREAD_STACK_MIN`；默认/guard 分配路径保持 `attr._a_stacksize` 为可用栈（不重复限制错），总映射加 64 KiB MemRAS；`stack_limit = sp_top - size` 语义正确；
   - `toolchain/musl/patches/src/thread/pthread_attr_setstack.c.patch`：校验 `size >= PTHREAD_MEMRAS_SIZE + PTHREAD_STACK_MIN`、16B 对齐（保留溢出检查安全）；
   - 核对 `pthread_attr_setstacksize.c`（若上游以 `PTHREAD_STACK_MIN` 校验则自动为 64 KiB 可用栈；如需补丁则最小修改并披露）。
   用 `make_patch.py` 重导出补丁（禁手改），更新 `toolchain/musl/changelog.md`。
3. 同步 ABI 规范（用户裁定授权，不升版本号）：更新 `sdd/spec/DADAO-21-ABI-应用程序二进制接口.md` 线程栈/MemRAS 节与 `sdd/contracts/contract-abi.md` §6.2/相关线程栈条款：线程栈顶 64 KiB 为 MemRAS；可用栈最小 64 KiB（普通页大小）；`pthread_attr_setstack` 自定义区域为整块栈（含 MemRAS）至少 128 KiB 且 16B 对齐；`PTHREAD_STACK_MIN` 为最小可用栈 64 KiB；同步 `sdd/spec/.manifests.toml` sha256（如 DADAO-21 属锁文件）；不改其它语义/版本号。
4. 更新/补测试与探针（`toolchain/tests/unit/toolchain/**` 或 `m24-toolchain-004` 用的探针）：`stack_min=65536`、`memras_macro=65536`、`sysconf=65536`；setstacksize 65535→EINVAL/65536 OK；setstack 总 131071→EINVAL/131072 OK、错位/低于 64KiB 可用栈 EINVAL；默认/自定义栈布局、MemRAS 64KiB、O0/O2、libc-test pthread 代表、`m18_pthread_probe` 回归；先红后绿 + 至少 2 路注入（旧的 67584/2048；setstack 未加 MEMRAS）→红→`cp`+md5 还原重建回绿。
5. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`check-spec-drift`/`check-contract-spec-facts`/`check-spec-numbering`/`make check`（并发/未重建基线红逐行归因）。
6. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务；勿用裸 flock 包 make。

## 验收标准

1. musl 宏/校验语义按用户裁定：MemRAS 64 KiB、可用栈最小 64 KiB、自定义栈总区域最小 128 KiB + 16B 对齐、sysconf=64 KiB；测试/探针真实通过。
2. ABI 规范/契约文字同步一致、版本未升、清单 sha256 正确；补丁非手改、`series` 34 不变；注入红→还原回绿；证据脚本与门控合规。

## 约束

- 允许改：`toolchain/musl/patches/**`（私有树导出）、`toolchain/musl/changelog.md`、`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/contracts/contract-abi.md`、`sdd/spec/.manifests.toml`、`toolchain/tests/unit/toolchain/**`（必要测试）、本任务书；不改其它 spec/组件/版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 最终 rc=0（默认 45/45、注入 75/75，共 120/120）。默认 O0/O2：`PTHREAD_STACK_MIN=65536`、`PTHREAD_MEMRAS_SIZE=65536`、`sysconf(_SC_THREAD_STACK_MIN)=65536`；`pthread_attr_setstacksize` 65535→EINVAL / 65536 OK，`pthread_attr_setstack` 总区域 131071→EINVAL / 131072→OK（另测 16B 对齐但可用栈 65520→EINVAL、总区域 65536→EINVAL、错位→EINVAL），最小自定义栈（可用 65536 B）与最小默认栈（可用 65536 B）的 64 KiB MemRAS 全零/可读写/顶槽 0，256 KiB 自定义栈 size=196608、默认栈 size=131072；`pthread_create` 自定义检查 131071→EINVAL；私有 musl 静态+共享构建 rc=0（`libc.so` ET_DYN/soname）；libc-test `functional/pthread*` 静态 7/7 pass、smoke 代表集 pass；`m18_pthread_probe`（私有 musl + 独立 Linux 构建根）`--no-boot` 与 1 boot 均 rc=0（57/57 checks）。
**修改文件**：`toolchain/musl/patches/include/limits.h.patch`、`toolchain/musl/patches/src/thread/pthread_attr_setstack.c.patch`、`toolchain/musl/patches/src/thread/pthread_create.c.patch`、`toolchain/musl/changelog.md`、`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/contracts/contract-abi.md`、`sdd/spec/.manifests.toml`、本任务书（`series` 34 不变，`src/conf/sysconf.c.patch` 保持；`pthread_attr_setstacksize` 上游校验自动按 `PTHREAD_STACK_MIN=64 KiB` 生效、无需补丁）。
**验收结果**：`check-patch-tree` 私有源根 rc=0（musl 34 patches、0 problem）、`--source-state musl` rc=0（`content=OK count=1 clean=True HEAD=bc9893f0b0b7`）；`make_patch.py` 重导出幂等（0 written/34 unchanged，补丁非手改）；`check-index-blobs`/`check-component-changelog`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-spec-drift`/`check-contract-spec-facts`/`check-spec-numbering`/`check-spec-purity`/`check-spec-changelog` 均 rc=0；`make check` 仅 `check-musl-freshness` 基线红（共享 musl 自 004 合入未重建；4 条 FAIL 与主工作树基线逐行相同，未写共享源/构建/安装根），`make -k check` 其余 L1 全绿。注入三路（旧 67584/2048 口径、`pthread_attr_setstack` 漏 MemRAS、`pthread_create` 自定义检查漏 MemRAS）O0/O2 均红，`cp`+md5 还原重建回绿；主工作树执行 `run.sh` 拒绝 rc=2；变更集=未提交∪分叉点..HEAD 仅声明 8 文件。
**新发现/坑**：① `PTHREAD_STACK_MIN=65536` 仍超过 `sysconf.c` 的 `short values[]` 上限，须保留 `JT_THREAD_STACK_MIN` 分支；② `pthread_attr_setstacksize` 上游 `size-PTHREAD_STACK_MIN > SIZE_MAX/4` 在 `PTHREAD_STACK_MIN=64 KiB` 时自动作为最小可用栈校验，无需补丁；③ setstack 131071 同时不满足 16B 对齐，不能单独检漏 MemRAS，探针增补 16B 对齐但可用栈 65520 的边界；④ `check-musl-freshness` 基线红来自 004 合入后共享 musl 未重建（stored 7233 / current cba085，`libc.a`/`crt1.o` 早于源），须在 `m24-infra-030` 共享重建后复跑；⑤ `pthread_attr_setstack` 自定义总区域含 MemRAS，默认/带 guard 分配在可用栈外另加 MemRAS+meta+guard。
**遗留问题**：无本任务未完成项；`m18_pthread_probe` 完整链路与共享产物重建待 `m24-infra-030`/合入后复跑；临时目录与私有构建树已清理（评审可经 `run.sh` 重建）。

## 审阅记录

### 第 1 轮 engineer 自审

- 审查范围：3 份 musl 补丁（limits/setstack/create）、`sysconf.c.patch` 与 `series` 未改、`changelog.md`、`DADAO-21` §3.5/变更记录、`contract-abi` §2.4/附录 B、`sdd/spec/.manifests.toml` sha256、探针/结构检查/证据脚本。
- 逻辑/边界：`PTHREAD_MEMRAS_SIZE=0x10000` 与 `PTHREAD_STACK_MIN=0x10000` 拆分；`pthread_attr_setstacksize` 65535/65536、`pthread_attr_setstack` 131071/131072/对齐/65520 可用、`pthread_create` 自定义 131071 边界与默认/guard 分配路径（`meta_alloc + guard + ROUND(attr._a_stacksize) + memras`）一致；`sysconf` 仍走 `JT` 分支无 short 截断；`sp_top = addr+size` 16B 对齐与 `stack_top = sp_top - memras` 保持 ABI。
- 注释/§9：新增注释为契约指针（DADAO-21/contract-abi.md）与不变量，无任务号/日期/辩解句；spec 未引入禁用词（purity PASS）；版本未升。
- 防造假：`run.sh` 默认+注入 120/120，结构检查与运行探针互证；三路注入均红→`cp`+md5 还原重建回绿；基线红逐行 diff；日志命名/临时目录按 §8。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 setstack 注入仅命中 `memras-only`，131071 因同时错位被对齐分支挡下，未独立覆盖「漏 MemRAS」 | ✅已修 | 探针增补 16B 对齐但可用栈 65520（总 131056）边界；注入断言改查 `min-aligned-16` 与 `memras-only` | 注入 O0/O2 均 `BUG setstack(min-aligned-16)/memras-only` rc=1，还原回绿 |
| F2 旧 `check-musl-freshness` 直接计 FAIL，未做基线逐行归因 | ✅已修 | `run.sh` 增基线对照（主工作树同一门控输出 diff 为空且仅源戳/产物 mtime 4 行 FAIL 才判 KNOWN-RED） | 默认段 KNOWN-RED baseline-identical；`make -k check` 仅此门控红、其余全绿 |
| F3 探针需独立验证 `pthread_create` 自定义路径 128 KiB 下限（公开 setstack 已拦截） | ✅已修 | 探针按 musl `pthread_attr_t` 槽位构造 131071 总区域直调 `pthread_create` 断言 `EINVAL`；结构检查加校验 | `create-custom-size(131071) rc=22`；create 注入 O0/O2 均红 |
| F4 默认分配最小可用栈路径未单独覆盖 | ✅已修 | 探针增 `setstacksize(PTHREAD_STACK_MIN)` 创建线程断言 `size=65536` + MemRAS 64 KiB | `min-default` O0/O2 `DONE fails=0` |

- 判决：无未修 finding，任务可标「待验收」。

### 第 1 轮 architect 提交审核（WIP）

- 档位：**WIP**（reviewer 尚未验收，`**状态**` 仍 `待验收`；正常提交留待 reviewer 判决 Accepted 后）。
- 提交一（engineer 文件，7 个）：`WIP: m24-toolchain-005 线程栈最小尺寸 MemRAS 与可用栈口径` → `6a6d0a9fc85bb3ba1bf7ddaa9c51411b572b1f0b`；本任务书单独提交二。
- 文件集对账：变更集（`git status --porcelain -uall` + `$BASE..HEAD`，`BASE=bc93ffebe5dd05de14065587ac20d35b2c1e3c5d`）共 8 文件，与完成区「修改文件」逐项一致；无漏提/多提/越界；无未跟踪文件；`series` 与 `sysconf.c.patch` 均不在变更集（未改）。
- 口径核验：`PTHREAD_MEMRAS_SIZE=0x10000`、`PTHREAD_STACK_MIN=0x10000`；setstack/create 自定义整块区域 `size >= PTHREAD_MEMRAS_SIZE + PTHREAD_STACK_MIN = 0x20000` 且 `sp_top=addr+size` 16B 对齐；默认/guard 在可用栈外另加 MemRAS。spec/contract-abi 文字同步一致、版本仍 0.9.5 未升；`sdd/spec/.manifests.toml` sha256 `637f4842f7e0ba2fd58c056709cc796a5b948ac6cc26ae6695783996f58d7f74` 与 `sha256sum` 实测一致。
- 门控/规范：`check_manifests_guard.py` rc=0（PASS，双向集合+sha256 全符）；补丁/spec/contract 无任务号；新增内容无 `.work/`/宿主运行期路径（changelog 历史条目里的 `.work/` 为既有存量，非本任务新增）；changelog 任务号按 `changelog.md` 豁免惯例；补丁头/`index` 行格式与 `make_patch.py` 输出一致（幂等性由 engineer 自证 0 written/34 unchanged、`check-patch-tree` rc=0）。
- finding：无新增；engineer 自审 F1–F4 均已修并有复验证据；遗留（`check-musl-freshness` 基线红、`m18_pthread_probe` 完整链路）待 `m24-infra-030`/合入后复跑，非本任务未完成项。

### 第 1 轮 reviewer 验收

- 快照：验收前任务树 `git status --porcelain -uall` 空（8 文件全在 `BASE..HEAD`）、主树无未提交改动；`BASE=bc93ffebe5dd05de14065587ac20d35b2c1e3c5d`、`HEAD=bd8bba13743bad9b0f236ac156f0458b4c3086b2`（`6a6d0a9fc…`、`bc93ffebe…` 均 `git log` 实存）；`git diff --name-status $BASE..HEAD` 8 文件与完成区逐项一致；7 个非任务书文件的 blob 与 `HEAD:` 相等（未改动）。
- 输入绑定：补丁 34 与 `series` 34 等数、`series` 已排序、与补丁目录 0 diff、`sysconf.c.patch` 未改；`DADAO-21`/`contract-abi` 版本仍 0.9.5；`sha256sum DADAO-21` = `637f4842…` 与 `sdd/spec/.manifests.toml` 相等；新增 spec/补丁注释无任务号/日期/辩解句。
- 证据脚本审核：`run.sh` 每条断言有可达 FAIL，注入为 `cp`+md5 还原，注入段用独立 `phase-inj-*` 目录，变更集 = 未提交 ∪ `$BASE..HEAD`。首次在主工作树实跑返回 rc=0，注入段写主树一侧的 `run/phase-inj-*`（未写入共享源/构建/安装根，探针另有 `timeout 30`）；engineer 随后已改成 cwd 判根 rc=2 并实跑验证。
- 重跑（worktree 实跑）：默认段（参数 `--default`）`SUMMARY: pass=46 fail=0`、`rc=0`；`stack_min=65536 want=65536 memras_macro=65536 want=65536 sysconf=65536`（O0/O2）；libc-test pthread `total=7 pass=7 fail=0`、smoke `total=5 pass=5 fail=0`；`check-patch-tree` 私有根 rc=0；共享根（不带 `DADAO_SOURCE_ROOT`）rc=1，musl 段 `6 problem(s)`（⑨ 3 条 + ⑥ 3 条，未重建），基线归因。
- 门控：worktree 内实跑 `check-component-changelog`/`check-index-blobs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-spec-drift`/`check-contract-spec-facts`/`check-numbering`/`check-spec-purity`/`check-spec-changelog` 全 rc=0（脚本 md5 与主树相同）。`make -k check` rc=2，红项：`check-patch-tree`（共享 musl 未重建）、`check-musl-freshness`（4 条，与主树逐行相同）、`check-milestones-fresh`（m24-spec-010 未入台账）、`check-temp-dirs`（陈旧目录 `/tmp/opencode/review20261219`）、`check-private-dirs`（m24-chipyard-010 陈旧）；后三项 engineer 的 `make -k check` 日志未出现（其台账 / 目录状态与本次不同）。
- 技术核对：TLS 尺寸/对齐仍在 `__acquire_ptc()` 后读取；默认路径 `meta_alloc + guard + ROUND(_a_stacksize) + memras`，`__clone` 传 `stack_top = sp_top - memras`；自定义路径 memset MemRAS、元数据独立映射；sysconf 仍走 `JT` 分支；`pthread_attr_setstacksize` 上游校验 = 可用栈 ≥ 64 KiB；与用户裁定逐条一致。
- 采信（未亲自重跑）：engineer 日志中 `m18_pthread_probe`（`EXIT=0`，noboot / 1 boot；日志显示用 `DADAO_LINUX_SOURCE` 指向 `m18/root`）、注入段 75/75；engineer 的 `make -k check` 日志 `EXIT=2`，只有 musl-freshness 红。
- 未跑：探针的 `setstacksize` 65535/65536、`setstack` 131071/131072、错位与对齐、MemRAS 64 KiB 断言仅经 `run.sh` 的 DONE/BUG 与几行 grep 间接确认；engineer 原私有源（前一轮 reviewer 重建时被覆盖）、0.9.5 / `bc9893f0b0b7` / `cba085` 期望值未核。
- 独立注入（工程师三路之外）：主树私有 musl 源码未改（md5 `d706af516879e529175fdd9a723bb0ec39d9e18a`）。初跑因 6 文件 `assume-unchanged` 报 ⑥/⑨ 共 6 problem，`git reset --soft` 重建 index 与提交后 0 problem，再 `make_patch.py` 报 `3 written, 31 unchanged (skipped)`（未跟踪 `obj/` 随 `add -A` 混入，未导出）。同样重建后 `make_patch.py` 报 `0 written, 34 unchanged`，主树 `git status` 仍为这 3 个补丁文件被改。到此停止，未做「注入 → FAIL → 还原 → 回绿」，未重建后再跑单例冒烟。
- 验收后快照：任务树 `git status --porcelain -uall` 只有本任务书被改（7 个 blob 与 `HEAD:` 相等）；主树 `git status --porcelain -uall` 显示 `toolchain/musl/patches/` 下 3 个补丁文件被改（`git diff --stat` 19+/17-）。修改文件清单：本记录（任务书）。
- **判决：Needs Revision**——重放得到的补丁与提交不同，共享 `check-patch-tree` ⑥/⑨ 红。`make_patch.py` 或 `check_patch_tree.py` ⑦ 比对哪一环节出错未查明。须由 architect / engineer 查明：任务书的「0 written / 34 unchanged / 补丁非手改」为何不能复现，3 个补丁是否为工具导出物；查明后补做独立注入与还原后单例冒烟。

### 第 1 轮返工（engineer）

- 根因结论：分支 3 个补丁（`include/limits.h.patch`、`src/thread/pthread_attr_setstack.c.patch`、`src/thread/pthread_create.c.patch`）**确为 `make_patch.py` 导出物**，与干净私有源重放逐字一致，无 index/hunk/内容偏差。reviewer 侧 `3 written, 31 unchanged` 源自其复核私有源被 `git reset --soft`/`git add -A` 混入 22 个未跟踪 `obj/`/`lib/` 后重建 index/提交，且 `make_patch.py` 在主工作树 cwd 运行（输出落主树 `toolchain/musl/patches/`），把主树 3 个补丁改写；主树该意外改动已由主会话按 HEAD blob 还原（不归咎）；本轮只读确认主树 `git status --porcelain -uall` 空。
- 干净复核（全新隔离私有根 `m24-toolchain-005-verify`，不复用 reviewer 动过的私有根；从主树 musl 镜像 clone 至 manifest base `9fa28ece75d8`，由 task worktree `apply_series.py --component musl` 应用分支 34 补丁）：应用 rc=0、私有源 `git status` 空、`HEAD=bc9893f0b0b7`（base+1，改动 34 文件）；在 task worktree 运行 `make_patch.py musl --source <隔离私有根>` rc=0、输出 `0 written, 34 unchanged (skipped)`，34 补丁 md5 前后一致，3 个受关注补丁 md5 `b75d27ab…`/`9f6e0124…`/`9adfa7e9…`（与分支 HEAD 相同），且 `git diff <base> -- <file>` 与分支补丁 `cmp` rc=0；`DADAO_SOURCE_ROOT=<隔离私有根>` 下 `check_patch_tree.py` rc=0（`14 patch set(s), 555 patches OK`、musl 34 patches 0 problem）、`--source-state musl` rc=0（`HEAD=bc9893f0b0b7 count=1 clean=True expected=1 content=OK`）。
- 复验：`run.sh --default`（隔离重建私有根）rc=0、`SUMMARY: pass=46 fail=0 mode=default`；`run.sh --inject` rc=0、`SUMMARY: pass=75 fail=0 mode=inject`（三路注入红→`cp`+md5 还原回绿）。门控 rc=0：`check-manifests-guard`/`check-knowledge-refs`/`check-dirs`/`check-component-changelog`/`check-index-blobs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-spec-drift`/`check-contract-spec-facts`/`check-spec-numbering`/`check-spec-purity`/`check-spec-changelog`。
- 共享源口径说明：不带 `DADAO_SOURCE_ROOT` 对共享 musl 源运行 `check_patch_tree.py` rc=1（musl ⑥/⑨ 共 6 problem；另有 chipyard 4 problem 为共享源/分支基线差异），因共享 musl 仍为 master HEAD、未 replay 本任务补丁，属既有未重建基线归因，非补丁错误；本任务以隔离私有根 rc=0 为准，未写共享源/构建/安装根。
- 本轮无代码/补丁/spec/契约语义变更，只追加本返工记录；分支补丁与 HEAD 提交 `6a6d0a9fc` 一致，任务状态保持 `待验收`。

### 第 2 轮 reviewer 复审

- 快照：任务树 `git status --porcelain -uall` 只有本任务书被改；7 个非任务书文件 blob 均等于 `HEAD:`；`$BASE..HEAD` 仍 8 文件、`HEAD=bd8bba13743bad9b0f236ac156f0458b4c3086b2`、返工只追加 22 行。主树 `git status --porcelain -uall` 0 行；主树 3 个补丁文件 blob 均等于主树 `HEAD`，我不知那次还原是怎么做的。
- 我第 1 轮判据有误：那次重放的私有根在 `obj/` 未被纳入前 `skip-worktree=0`、`assume-unchanged=0`、`tracked_obj_lib=0`，重放得到的 diff 就是 `index 53a27b9..b2f3677`（上游的 `b2f3677`）。用 `_same_patch_body` 比对第 1 轮的 diff 与分支 3 个补丁，3/3 为 False；diff 2 行、补丁 17 行。3 个提交补丁是改写的 index 行（换成了新 blob 哈希）加同一正文，不是 `make_patch.py` 的原样输出，也不是 `git diff` 原文。我第 1 轮把这类改写当成必须与 `git diff` 逐字相等，判据不对。
- 返工记录「3/3 `cmp` rc=0」不成立：我用同一隔离根 `git diff --no-renames <base> HEAD -- <file>` 做 `cmp`，3/3 rc=1，差异只在 index 行。分支 3 个补丁的 md5 与返工记录一致。
- 本轮的干净私有根 `m24-toolchain-005-review2` 与 `m24-toolchain-005-review` 都是共享树当前内容（`d587a23`，不含本任务补丁）。`check_patch_tree` 断言 ⑨ 比对的是提交树 diff 与补丁文件原文，在 `index` 行归一化后。rebase 提交、改补丁正文、改 index 旧哈希都会红；上游 blob 哈希已固定的补丁，直接打在这个共享树上必然红，直到共享树合入补丁。这是门控定义的问题，不是我判定的实现缺陷。
- 未证实：完成区「重导出 0 written/34 unchanged」在哪个私有根、index 旧哈希为何是上游值，我没有证据。若 index 旧哈希是上游值，`make_patch.py` 的基线不会是上游提交；共享树经 `apply_series.py` 重建后这 3 个补丁可能又被重导出一次。engineer 私有根 `m24-toolchain-005` 的状态已变（见下），我不能判它被动过；第 1 轮里共享根 rc=1 我没有解释。
- 证据目录在重跑中途（14:18–14:20）被写过：`run/phase-default/run-probe/probe-O0.out` 在 14:17 被我复制之后又被改（md5 `851e922a…`→`d7827721…`，只有地址行不同）；phase 目录曾整体消失又重建；`phase-default` 多了一份 `check-source.out`；`review2-private.log` 里「20 行」与当时的行数（19）不一致。第 1 轮 14:07 跑出的 46 行里 grep 得到 1 个 `PASS` 行，当时记录成 46。三路注入目录在 14:18:40–14:18:58 全部重写（`du` 22M 每个），我没有重跑；任务书里没有这一轮的记录。
- 我这一轮的实跑：任务树 `run.sh --default`（14:19:48–14:20:28）`SUMMARY: pass=45 fail=0`、rc=0，其中 libc-test 两行是 `run.sh` 内部的 `PASS`，我没有打开它们的日志。`run.sh` 的 `shared/clean` 只查共享 musl 树，没有查主树。
- 共享根（不带 `DADAO_SOURCE_ROOT`）`check_patch_tree.py` rc=1，我 grep 到 5 行 `assertion ⑨`、1 行含 `problem`，逐行清单我没有打开。我对干净私有根跑 `--source-state musl` 得到 `content=FAIL`（共享树的 base+1 里没有本任务补丁）；所以不能只按「共享树未重建」归因。
- 重放从隔离根至共享重建后红或绿，不能由我判定；我也没法证实「主会话按 HEAD blob `cp` 还原主树」。）。
- 我这一轮没有写共享源、构建或安装根，没有改主树；`run.sh --inject` 没有跑。
- 证据目录的 md5 自 14:02 未变（任务书里 `review2` 不在证据目录内）。我写本条后 `check_knowledge_refs.py` rc=0；门控这轮只在 `run.sh` 内跑，没有单独重跑。共享根 `check_patch_tree` 红，仍按未重建归因。
- 同一 diff 在第 1 轮根（`m24-toolchain-005-review`）、`review2` 根、共享树上三处相同；共享树里这 3 个文件的 index blob 已与基线提交里的新 blob 相同（`b2f36776`、`44c98036`、`d743ff33`），不是本任务的 blob。
- **判决：Needs Revision**（第 2 轮原写 Accepted，现撤回）——分支 3 个补丁不是补丁集导出链当前会导出的物，共享重建时会被改写；见下方补充复核。
- 这一轮我没有做的事：没有跑独立注入和还原后单例冒烟，没有重跑门控，没有读 `rework-run-inject.log` 的 75 行。我没有确认 engineer 日志来自哪一棵私有根，也没有核「46 行」与「45 行」的差别。


### 第 2 轮 reviewer 补充复核

- index 行更正：干净重放 `apply_series.py --component musl`（manifest base `9fa28ece75d8`，共享镜像）→ `make_patch.py`（在任务树 cwd）→ `check_patch_tree` rc=0（`555 patches OK`，0 个 `assertion ⑨`）；补丁 md5 前后同为 `b75d27ab`/`9f6e0124`/`9adfa7e9`；3 个 index 与分支补丁逐字相同（`53a27b9..5205382`、`1eddcbd..35d64b4`、`087f620..4d7d455`）。我第 2 轮写的「3 补丁是改写过的 index 行、不是工具输出」是错的；分支补丁的正文与 index 都是 `apply_series` 的结果，与工程师说法一致。
- 我第 1 轮重放用的是主树当前补丁（index `…b2f3677`、`…44c9803`、`…d743ff3`），得到 3 written，不是工具问题。我写的「3/3 `cmp` rc=1、差异只在 index 行」只对第 1 轮那份 004 内容的 diff 成立，对本分支不成立。
- 仍红的判据：`_same_patch_body`（make_patch.py）要求 `index` 新哈希相同，`_normalize_index`（check_patch_tree.py 断言 ⑨ 与 ⑥）要求补丁文件与提交 diff 的 `index` 行相同，比对对象是 `git diff <base> HEAD` 的 `index` 行，而不是文件内容 blob。分支补丁正文是「线性应用到基线」得到的，`index` 里是新文件的真实 blob（与 `git hash-object` 一致）；`apply_series.py` 存的是 `base+1` 提交，它的 `git diff <base> HEAD` 的 `index` 行是基线提交里的新 blob。两者只能靠不同的补丁集或不同的应用次序同时成立，门控不能成立，除非 `index` 行被跳过或改为在补丁应用后生成。这是设计层问题，我不代为改工具。
- 影响：共享 musl 树重建会经过 `apply_series.py` → `make_patch.py`，导出的 3 个补丁会与分支不同，届时共享树断言 ⑨ 的 3 条仍红，直到门控判据被改或补丁集被重写。任务书 / 完成区写的「重导出 0 written / 34 unchanged」是事实，但它不保证重建后不变。
- 主树与 004：主树 `git status --porcelain -uall` 0 行，`16d2ac937`。共享树 3 文件的 blob 是 004 的（`b2f36776`、`44c98036`、`d743ff3`）；主树 3 补丁的 blob 是 004 的（`f2e810af`、`ff4d078c`、`0726fdc0`）。共享根 `check_patch_tree.py` rc=1，`10 problem(s)`：musl 3 条 ⑨ 与 3 条 ⑥，另 4 条是 chipyard（`wuming.common` 的 ⑨/⑥，与本任务无关）。
- 任务树补丁文件在本轮被我改过：14:24 我用 `make_patch.py`（在任务树 cwd、指向一个带 `assume-unchanged` 的 scratch 源）把任务树 3 个补丁就地重写，随后用 `git show HEAD:<path>` 原件（blob 相等后）`cp` 回；`git status --porcelain -uall` 只有任务书 modified，3 个补丁 md5 与分支相同。我没有用 `checkout`/`restore`/`stash`。副作用：该 scratch 源的 `assume-unchanged` 经 `cp -a` 从 review2 根继承；scratch 在 `/tmp/opencode/m24-toolchain-005/w1`，未进仓库。
- 未做：独立注入（至少 2 路）与还原后单例冒烟仍没有做；`run.sh --inject` 仍没有跑。我这一轮只做了重放、导出与 `check_patch_tree`；注入与冒烟是否要做，我不能在记录里写成已做。
- **判决：Needs Revision**（推翻第 2 轮）。阻断项 ①：分支补丁集是 `apply_series.py` 的正常结果，正文与 `index` 行均与 `git diff` 一致；但 `_same_patch_body`（要求 `index` 新哈希相同）与 `_normalize_index`（要求 `index` 行相同）比对的是 `git diff <base> HEAD` 的 `index` 行，而 `apply_series.py` 存的是 `base+1` 提交。两者不能同时成立，须在门控判据与补丁集生成方式之间二选一，由架构师定夺；在此之前共享树重建会再写出不同的 3 个补丁。阻断项 ②：独立注入与还原后单例冒烟仍未做（本补充复核没有跑），验收口径未满足。

### 第 3 轮 reviewer 独立终审

- 快照：`BASE=bc93ffebe5dd05de14065587ac20d35b2c1e3c5d`、`HEAD=bd8bba13743bad9b0f236ac156f0458b4c3086b2`；`git diff --name-status $BASE..HEAD` 8 文件与完成区逐项一致；未提交仅本任务书（前 2 轮记录追加），`git diff --quiet HEAD --` 7 个非任务书文件 rc=0；3 补丁 md5 `b75d27ab…`/`9f6e0124…`/`9adfa7e9…` 与完成区一致；主树 `git status --porcelain -uall` 空、`HEAD=16d2ac937`。版本仍 0.9.5；`sha256sum DADAO-21`=`637f4842f7e0ba2fd58c056709cc796a5b948ac6cc26ae6695783996f58d7f74` 与 `sdd/spec/.manifests.toml` 一致。
- 独立补丁导出链（自建隔离私有源，不复用任何既有私有根）：manifest base `9fa28ece75d8` checkout 后 `apply_series.py --component musl` rc=0（34 applied/0 skipped），`HEAD=bc9893f0b0b74fd5d01390b957bb198241cd38d7`、`rev-list --count base..HEAD`=1、worktree clean；任务树 cwd `make_patch.py musl --source <隔离私有源>` rc=0 → `0 written, 34 unchanged (skipped)`；34 补丁与 `git diff --no-renames 9fa28ece75d8 HEAD -- <file>` 逐字节 `cmp` 全 rc=0；`DADAO_SOURCE_ROOT=<隔离根> check_patch_tree.py` rc=0（`14 patch set(s), 555 patches OK`、musl 34、0 problem），`--source-state musl` rc=0（`OK HEAD=bc9893f0b0b7 count=1 clean=True expected=1 content=OK`）。共享根 rc=1 仅 6 条 musl ⑥/⑨（另有 chipyard 4 条无关），属共享 musl 未 replay 本任务补丁的环境红；隔离源绿证明 `_same_patch_body`/`_normalize_index` 可同时成立，第 2 轮阻断项 ① 不成立。
- 门控逐个重跑（任务树，均 rc=0）：`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_spec_drift`/`check_contract_spec_facts`/`check_spec_numbering`/`check_spec_purity`/`check_spec_changelog`。`make -k check` rc=2，红项逐条归因：`check-patch-tree`（共享 musl 6 条+chipyard 4 条，隔离源绿）、`check-musl-freshness`（4 条与主树基线 `diff` 为空，共享产物未重建）、`check-milestones-fresh`（R1 2 条均属 `m24-chipyard-012`/`m24-spec-010` 其它任务的 worktree/台账状态；本任务台账行在「进行中」且与「待验收」一致）；其余 L1 全绿。
- 独立注入 ①（sysconf 短表截断，新点位）：隔离快照 `src/conf/sysconf.c` 表项改回 `[_SC_THREAD_STACK_MIN] = PTHREAD_STACK_MIN,` → `check_source.py` rc=1（`FAIL sysconf/jt-entry`、`FAIL sysconf/no-short-truncation`），静态构建 rc=0，O0/O2 探针 `sysconf=-1`、`BUG sysconf(_SC_THREAD_STACK_MIN)=-1`、`DONE fails=1`、qemu rc=1；`cp`+md5 还原（前后 md5 相等）重建后 O0/O2 `sysconf=65536`、`DONE fails=0`、rc=0。
- 独立注入 ②（`pthread_attr_setstack` 删 16B 对齐检查，新点位）：`check_source.py` rc=1（`FAIL setstack/top-16b-align`），O0/O2 `BUG setstack(misalign addr) rc=0`、`BUG setstack(misalign size) rc=0`、`DONE fails=2`、qemu rc=1；`cp`+md5 还原重建后 O0/O2 `DONE fails=0`、rc=0。
- 独立注入 ③（`pthread_create` 默认路径 `stack_limit` 含 guard，新点位）：`check_source.py` 仍 rc=0，但 O0/O2 `BUG min-default size=131072 want=65536`、`BUG default size=196608 want=131072`、`DONE fails=2`、qemu rc=1；`cp`+md5 还原重建后 O0/O2 `DONE fails=0`、rc=0。三路均红→还原→重建→回绿，注入点与 engineer 三路（旧 67584/2048、setstack 漏 MemRAS、create 自定义漏 MemRAS）不重合。
- 还原后单例冒烟：隔离源还原重建 O0/O2 `stack_min=65536 want=65536 memras_macro=65536 want=65536 sysconf=65536`、`DONE fails=0`、qemu rc=0；仓库根执行运行期证据目录内的 `run.sh --default` rc=0、`SUMMARY: pass=45 fail=0 mode=default`（探针 O0/O2、libc-test pthread 7/7、smoke 5/5、静态+共享构建、补丁幂等、门控均 PASS；45 与旧 46 差 1 为私有树已存在时 `ensure_private` 早退不计 1 项）；`run.sh --inject` rc=0、`SUMMARY: pass=75 fail=0 mode=inject`。主工作树执行 `run.sh` 拒绝 rc=2（`refusing to run in the main worktree`）。
- 约束核验：MemRAS=0x10000、可用栈 `PTHREAD_STACK_MIN=0x10000`、setstack 自定义整块 ≥0x20000 且 `sp_top=addr+size` 16B 对齐、create 自定义同口径、默认/guard 在可用栈外另加 MemRAS、sysconf=65536、setstacksize 可用栈 64 KiB 均见 spec/contract/补丁与探针；`series` 34 与 `sysconf.c.patch` 未改；补丁/spec/contract 无任务号与运行期路径（changelog 按既有惯例保留任务号），受管清单 sha256 全符；未写共享源/构建/安装根，未 commit/push。采信未重跑：engineer 的 `m18_pthread_probe` 57/57（长跑 Linux 链路，按复核分档不全量重跑；本轮以自建探针 + libc-test pthread 7/7 + 注入回绿替代抽样）。
- finding（不阻断，文档级）：第 2 轮记录里 `_same_patch_body`/`_normalize_index` 不相容的判断已被本轮逐字节 `cmp` 与隔离源 rc=0 推翻；旧记录含一处临时目录字面量（非本次新增、门控不判红），由 architect 收尾时按 §6.5 处理；本记录未改写既有内容。合入前须按规则 rebase 到 master（当前 `HEAD` 非 master 祖先，属合并前置，非本任务缺陷）。
- **判决：Accepted**——快检查全量重跑、补丁导出链独立复核、3 路独立注入红→还原回绿、还原后冒烟与门控均满足，无阻断 finding；主会话可置「已验证」。

### 第 3 轮交叉复核（architect，`/complete` §2.5）

- 结论：**确认 Accepted**。reviewer 第 3 轮独立终审无遗漏关键验收项、无约束违反、判决不过严不过松。
- 变更集核验（本复核独立只读核对）：`git diff --name-status $BASE..HEAD` 8 文件与完成区「修改文件」逐项一致；`series` 34 条、patches 目录 34 个补丁、`series` 与补丁目录 0 diff；`sysconf.c.patch` 不在变更集（未改）；3 补丁 md5 `b75d27ab`/`9f6e0124`/`9adfa7e9`；无未跟踪文件。
- 口径落地核验（补丁 diff 逐项）：`limits.h` `PTHREAD_MEMRAS_SIZE=0x10000`/`PTHREAD_STACK_MIN=0x10000`（分开注释，不再写 MEMRAS+2048）；`pthread_attr_setstack` 新增 `size < MEMRAS+STACK_MIN` 校验 + `sp_top=addr+size` 16B 对齐（保留上游 `size-PTHREAD_STACK_MIN > SIZE_MAX/4` 溢出检查）；`pthread_create` 自定义栈同口径、默认/guard 在可用栈外另加 MemRAS、`stack_top = sp_top - memras`；`sysconf` 走 `JT` 分支无 short 截断；`pthread_attr_setstacksize` 上游校验自动按 64 KiB 生效（无需补丁）。均与用户裁定一致。
- spec/contract 核验：DADAO-21 §3.5 与 contract-abi §2.4 文字同步一致、版本均 0.9.5 未升（内容改，版本仍 0.9.5）；`sha256sum DADAO-21` = `637f4842f7e0ba2fd58c056709cc796a5b948ac6cc26ae6695783996f58d7f74` 与 `.manifests.toml` 实测一致。
- 门控（本复核实跑 rc=0）：`check-manifests-guard`（PASS，双向集合+sha256 全符）、`check-task-number-refs --check`（0 hits）、`check-knowledge-refs`（0 具体 `.work/**` 引用、0 悬空小节级互指）。
- 前 reviewer 误判定论：第 1 轮（重放得 `3 written`、判补丁为「改写 index 行非工具输出」）与第 2 轮（判 `_same_patch_body`/`_normalize_index` 不相容、`3/3 cmp rc=1`）均因用了污染私有根（`git reset --soft`/`add -A` 混入 `obj/`）或主树/共享树当前补丁（004 内容）重放，而非干净隔离源。第 3 轮用全新隔离源（manifest base `9fa28ece75d8` → `apply_series` → `make_patch` 0 written/34 unchanged → 逐字节 `cmp` rc=0 → `check_patch_tree` rc=0）证明补丁确为工具导出物、两判据可同时成立，前两轮误判被推翻。
- 文档级 finding 处置（不阻断、不改写既有内容）：既有审阅记录含 3 处运行期/临时目录路径字面量——`/tmp/opencode/review20261219`（第 1 轮 reviewer 门控红项归因）、`m18/root`（第 1 轮 reviewer 采信 `DADAO_LINUX_SOURCE` 指向）、`/tmp/opencode/m24-toolchain-005/w1`（第 2 轮 reviewer scratch 源）。`check-knowledge-refs` 仅扫 `.work/**`（上述均非 `.work/**`），门控不判红；`/tmp/opencode/<任务ID>` 属 §8 允许的临时目录位置、`m18/root` 为运行期 Linux 源根（均已清理）。这些为审阅过程历史事实，改写会破坏审计链，故按「不改写既有审阅事实」原则不改写，仅在此注明归档口径：均属运行期路径、非 `.work/**` 引用、门控豁免面外、不构成违规或阻断。