# m24-toolchain-004: 修复 musl pthread_create TLS 竞态与栈最小值

**模块**：toolchain
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-toolchain-003`；同组件串行）
**可并行分片**：否（同组件 musl 补丁单写者）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

2026-12-19 第二轮复审发现 musl 问题：

1. **[中] #20 agent 只修一部分：`pthread_create.c.patch:28-31` 在 `__acquire_ptc()` 之前读取 TLS 大小，与并发 `dlopen` 竞态**（推理）。应在取得 ptc 锁后读取/使用 TLS 大小，或按既有 musl 线程创建同步协议修正竞态；补复现/测试（并发 dlopen + pthread_create 或静态锁序证明）。
2. **[小] 自备线程栈至少需 64 KiB + 2048 字节，但 `PTHREAD_STACK_MIN` 仍为 2048，ABI 规范也未写**：按 `m24-toolchain-002` 线程栈 MemRAS 口径（栈顶 64 KiB + 最小栈数据），更新 musl 补丁中的 `PTHREAD_STACK_MIN` 及必要校验/测试；`sdd/spec/`/`sdd/contracts/` ABI 规范补写若需改动语义文字，按封闭清单写「待裁定」交主会话/用户确认，本任务不擅自改 spec/contracts 或升版本号。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh musl m24-toolchain-004` 建私有源/构建（不写共享源/构建/安装根），先复现/测试现状（并发 dlopen 与 pthread_create 竞态路径、PTHREAD_STACK_MIN/自备栈最小值）。
2. 修复 `toolchain/musl/patches/src/thread/pthread_create.c.patch`（TLS 大小读取移到锁内/同步正确）及 `PTHREAD_STACK_MIN`（对应 patch/limits 定义；与 `m24-toolchain-002` MemRAS 常量复用单一真源），`make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `toolchain/musl/changelog.md`；补可达 FAIL 测试（竞态注入/旧 PTHREAD_STACK_MIN 拒绝），注入红→`cp`+md5 还原重建回绿。
3. 验证 musl 静态/共享构建、线程探针/既有 `m18_pthread_probe`/`check-tset-libc-smoke`/libc-test 代表不回归（私有构建，必要时 QEMU/gem5 用户态单例验证）；`series` 不变、版本未升、无 spec/contracts 越界。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（基线红逐行归因）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务；勿用裸 flock 包 make。

## 验收标准

1. TLs 大小读取竞态修复并有可验证测试/锁序证据；`PTHREAD_STACK_MIN` 与自备线程栈最小需求一致且线程栈/MemRAS 既有测试不回归；ABI spec 未擅改（如需补写列待裁定）。
2. 补丁非手改导出、`series` 不变、版本未升；注入红→还原回绿；证据脚本与门控合规。

## 约束

- 允许改：`toolchain/musl/patches/**`（私有树导出）、`toolchain/musl/changelog.md`、必要测试/任务书；不改 spec/contracts/其它组件；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 待裁定

- ABI 规范补写：`sdd/spec/DADAO-21` 与 `sdd/contracts/contract-abi.md` 未写入线程栈最小尺寸/`PTHREAD_STACK_MIN` 口径（本任务按约束未改 spec/contracts、未升版本号）；是否补写语义文字待主会话/用户确认。
- 任务书要求 `series` 不变，但 `PTHREAD_STACK_MIN` 定义于上游 `include/limits.h`，且 `sysconf` 的 `short values[]` 表放不下 67584，必须新增 `include/limits.h.patch` 与 `src/conf/sysconf.c.patch`（`series` 32→34）；请主会话/用户确认接受该范围偏差。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 最终 rc=0（默认 39/39、注入 70/70，共 109/109）。默认 O0/O2：探针 rc=0、`DONE fails=0`；`__acquire_ptc` 锁内增大 `libc.tls_size`/`tls_align`（模拟并发 dlopen）时修复后无崩溃、子线程 TLS=11；`PTHREAD_STACK_MIN=67584`、`PTHREAD_MEMRAS_SIZE=65536`、`sysconf(_SC_THREAD_STACK_MIN)=67584`；`pthread_attr_setstacksize`/`pthread_attr_setstack` 的 min 接受、min-1 EINVAL、2048 EINVAL，自定义最小栈（可用 2048 B）与 256 KiB 栈 `size=196608`、顶 64 KiB MemRAS 全零可读写；私有 musl 静态+共享构建 rc=0（`libc.so` ET_DYN/soname）；libc-test `functional/pthread*` 静态 7/7 pass、smoke 代表集 5/5 pass；`m18_pthread_probe`（私有 musl + 独立构建根）57/57 checks 通过（`--no-boot` 与 1 boot 均 rc=0）。修复前基线/注入旧序探针 O0/O2 均 rc=139（SIGSEGV）。注入 3 路（TLS 读取移回锁前 / `PTHREAD_STACK_MIN=2048` / `sysconf` 表项直存）O0/O2 均红，`cp`+md5 还原重建后回绿。
**修改文件**：`toolchain/musl/patches/src/thread/pthread_create.c.patch`、`toolchain/musl/patches/src/thread/pthread_attr_setstack.c.patch`、`toolchain/musl/patches/arch/dadao/pthread_arch.h.patch`、`toolchain/musl/patches/include/limits.h.patch`（新）、`toolchain/musl/patches/src/conf/sysconf.c.patch`（新）、`toolchain/musl/series`（32→34，字典序）、`toolchain/musl/changelog.md`、本任务书。
**验收结果**：私有源根 `check-patch-tree` rc=0（musl 34 patches、0 problem）；`--source-state musl` rc=0（`content=OK count=1 clean=True`）；`make_patch.py musl --source` 幂等 rc=0（0 written/34 unchanged）；`check-index-blobs`/`check-component-changelog`/`check-musl-freshness`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0；`DADAO_SOURCE_ROOT=<私有源根> make check` rc=0（`repository checks (L1): PASS`，日志在运行期日志目录）；主工作树拒绝 rc=2；变更集=未提交∪分叉点..HEAD 仅声明 8 文件；共享源/构建/安装根未写；无版本号/ spec/contracts 越界。
**新发现/坑**：① dlopen 在 `__inhibit_ptc()` 写锁内 `update_tls_size()` 更新 `libc.tls_size/tls_align`，`pthread_create` 必须在 `__acquire_ptc()` 后读取并据此计算 `meta_need/meta_alloc`；② `PTHREAD_STACK_MIN=67584` 放入上游 `sysconf.c` 的 `short values[]` 会截断为 2048，须走 `JT` 分支返回；③ 上游 `size-PTHREAD_STACK_MIN > SIZE_MAX/4` 已覆盖最小值，`PTHREAD_STACK_MIN` 含 MemRAS 后不得再叠加 `PTHREAD_MEMRAS_SIZE`；④ 任务 worktree 未软链镜像目录，`private_source.sh` 在 worktree 内缺少镜像会失败，证据脚本回退为主工作树镜像 clone + 本分支 `apply_series.py` 应用补丁集；⑤ 以私有 musl 跑 `m18_pthread_probe` 需把 `DADAO_LINUX_SOURCE` 指到临时根（`linux` 为共享源顶层条目符号链接、同级 `musl` 指向私有 musl）并给 `DADAO_LINUX_BUILD` 独立构建根；⑥ 探针用强符号 `__acquire_ptc/__release_ptc` 在锁内模拟 TLS 增长，旧序 O0/O2 均写 guard 页 SIGSEGV（rc=139）。
**遗留问题**：① ABI 规范文字补写（`DADAO-21`/`contract-abi` 线程栈最小尺寸）见「待裁定」；② `series` 32→34 偏差见「待裁定」；无其它未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

- 审查范围：5 个补丁源改动、`series`、`changelog.md`、探针/证据脚本、任务书；对照 `contract-abi`「进程与线程初始上下文（Kaiwu-Vast Linux）」与 `DADAO-21`「进程与线程初始上下文」，并核对 `ldso/dynlink.c` 的 ptc 写锁协议（`__inhibit_ptc()` 后 `update_tls_size()`）。
- 逻辑/边界：TLS 尺寸计算移至 `__acquire_ptc()` 后且元数据分配/清零一致；`PTHREAD_MEMRAS_SIZE` 单一真源，`PTHREAD_STACK_MIN=MEMRAS+2048`；默认/自定义栈布局与 MemRAS 语义未变；min/min-1/misalign 边界与 sysconf 一致。
- 注释/§9：新增注释均为契约指针/锁协议事实，无任务号/日期/辩解句；无版本号升级；运行期/宿主路径未写入完成区与审阅记录。
- 防造假：`run.sh` 默认+注入 109/109，静态结构检查与运行时探针互证；三路注入均红→`cp`+md5 还原重建回绿；日志命名/临时目录按 §8。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `PTHREAD_STACK_MIN=67584` 被 `sysconf.c` `short values[]` 截断为 2048 | ✅已修 | 新增 `JT_THREAD_STACK_MIN` 分支返回宏值 | 探针 `sysconf=67584`；注入表项直存红 |
| F2 `pthread_attr_setstack` 旧检查与 `PTHREAD_STACK_MIN` 双重计 MemRAS | ✅已修 | 删除重复尺寸检查；`pthread_create` 改 `< PTHREAD_STACK_MIN` | min 接受 / min-1 EINVAL / 2048 EINVAL |
| F3 TLS 大小/对齐在 ptc 锁前读取的竞态 | ✅已修 | 计算移到 `__acquire_ptc()` 后并补锁协议注释 | 静态锁序检查；锁内注入旧序 rc=139/新序 rc=0 O0/O2 |
| F4 `series` 不变要求与新增 `include/limits.h.patch`、`src/conf/sysconf.c.patch` 冲突 | ✅已修 | `series` 32→34 字典序；在「待裁定」披露偏差 | `check-patch-tree` rc=0；`make_patch` 0 written/34 unchanged |
| F5 探针初版误设子线程 TLS 继承主线程值 | ✅已修 | worker 自写自读 `tls_v` 并断言 `tls_read=11/41/71` | default/inject 全绿 |
| F6 `m18_pthread_probe` 默认路径无法用私有 musl（`musl_dir()` 取源同级） | ✅已修 | 临时根共生 `linux` 符号链接 + 私有 `musl`，独立构建根 | `--no-boot` rc=0；boot 57/57 PASS |

### 第 1 轮 architect 提交 + 文件集审核

- 档位：**WIP**（`**状态**` 仍 `待验收`，reviewer 未验收 ⇒ 前缀 `WIP:`）。
- 文件集对账：`git status --porcelain -uall` 共 8 项，与完成区「修改文件」声明逐项一致（6 改 + 2 新，无漏提/多提/越界）。范围核：TLS 大小/对齐读取确已移至 `__acquire_ptc()` 后（`pthread_create.c.patch` 声明 `tls_align/meta_need/meta_alloc` 不再以声明初值、锁内计算）；`PTHREAD_MEMRAS_SIZE`/`PTHREAD_STACK_MIN` 单一真源收敛到 `include/limits.h`（`pthread_arch.h.patch` 与 `pthread_create.c.patch` 内重复定义已删）；sysconf 走 `JT_THREAD_STACK_MIN` 分支（`short values[]` 放不下 67584）；无 `sdd/spec`/`sdd/contracts` 越界、无版本号升级；补丁/任务书无任务号、无运行期/宿主路径、注释为契约指针/锁协议事实（§9 合规）。
- 受管清单：`toolchain/` 在 `dir_guard_roots`，`check_manifests_guard.py` rc=0（PASS，双向文件/子目录集合一致、sha256 全符）；`toolchain/.manifests.toml` 为组件注册清单（`patch_dir`/`patch_series`），新增 2 补丁文件由 musl 组件 `patch_dir` 覆盖，无需逐文件登记。
- `series` 32→34 偏差评估：**确属必要范围**。`PTHREAD_STACK_MIN=67584` 定义在上游 `include/limits.h`（单一真源须新增 `include/limits.h.patch`）；`sysconf.c` 的 `static const short values[]` 表项为 `short`（上限 32767），67584 直接入表会截断为 2048，须走 `JT_THREAD_STACK_MIN` 分支（新增 `src/conf/sysconf.c.patch`）。两补丁非手改（`make_patch.py` 幂等，diff 头 `index`/hunk 行数一致）；`series` 仍字典序（`include/limits.h.patch` 于 `configure.patch` 后、`src/conf/sysconf.c.patch` 于 `ldso/dlstart.c.patch` 后）。已由 engineer 在「待裁定」披露，architect 确认可接受，范围偏差成立。
- 共享源树核：`.work/source/musl` 的 `include/limits.h` 仍为 `PTHREAD_STACK_MIN 2048`，本任务补丁未写共享源（正确）。
- 提交：仅 commit、未 push；未 merge master、未删 worktree、未动主工作树台账。
- 提交 1（engineer 7 文件）：`fa588f3b7ee48f62357b40dd44a377a02c30024a`

### 第 1 轮 reviewer 验收

- **判决：Accepted**（无阻断 finding；2 项非阻断观察见末）。
- 重跑记录（命令 → 真实输出/退出码）：
  - 任务 worktree（仓库根）执行运行期证据目录内的 `run.sh`（无参数=默认+注入）：`SUMMARY: pass=109 fail=0 mode=all`、`RUN_RC=0`；默认 39/39、注入 70/70（现场计数）；默认探针 O0/O2 `DONE fails=0`、`stack_min=67584 want=67584 memras_macro=65536 want=65536 sysconf=67584`、默认栈 `size=131072`、min-custom `size=2048`、custom `size=196608`。
  - 主工作树执行同一 `run.sh --default`：`run.sh: refusing to run in the main worktree`，rc=2。
  - 门控逐项：`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_index_blobs`/`check_component_changelog`/`check_musl_freshness` 均 rc=0；私有源根 `check_patch_tree` rc=0（`musl: 34 patch(es)`、`14 patch set(s), 555 patches OK`）、`--source-state musl` rc=0（`OK HEAD=d587a23224a2 count=1 clean=True content=OK`）；`DADAO_SOURCE_ROOT=<私有源根> make check` rc=0（`repository checks (L1): PASS`）。
  - 补丁非手改：34/34 与私有源树 `git diff <base>`（去 index 行）逐字一致；`make_patch.py musl --source <私有源>` `0 written, 34 unchanged`；`apply_series.py` `34 applied, 0 skipped`。
  - `m18_pthread_probe.py --no-boot`（私有 musl + 独立 Linux 构建根）：`PASS (image built; boots skipped)` rc=0，`/init sha256=7ccb48f4a155` 与运行期 boot 日志一致（boot 57/57 采信长跑日志，输入 sha256 绑定）。
  - 独立反例（不沿用三路）：临时源快照恢复 `pthread_attr_setstack` 的 `PTHREAD_MEMRAS_SIZE + PTHREAD_STACK_MIN` 双重计数检查：`check_source.py` rc=1（`FAIL single-source/setstack-no-double-count`）；构建 rc=0；O0/O2 探针 rc=1（`BUG setstack(min) rc=22`、`BUG min-custom size=131072 want=2048`、`DONE fails=3`）；`cp`+md5 还原（相等）重建后 O0/O2 rc=0（`DONE fails=0`）。
- 约束核验：变更集=未提交∪BASE..HEAD 仅声明 8 文件（验收前后 `git status --porcelain -uall` 均空、7 产物 md5 前后一致 diff rc=0）；`series` 32→34 字典序/双向/现场 34 对 34；无 `sdd/spec`、`sdd/contracts` 改动、无版本号升级、共享源/构建/安装根 `git status` 干净；新注释为契约/锁协议事实，无任务号/日期；引用提交 `fa588f3b7ee48f62357b40dd44a377a02c30024a` 与 HEAD `aef7fe29fbf0c2d76262202772e4ec57d086e425` 均 `git cat-file -t`=commit。
- 非阻断观察：① `PTHREAD_STACK_MIN=67584` 同时提高 `pthread_attr_setstacksize` 的最小可用栈（musl 仍另加 64 KiB MemRAS），与自定义栈「总 67584、可用 2048」语义不同；任务/用户已明确 67584 口径，ABI 文字在「待裁定」，请定稿时区分 setstack 与 setstacksize 语义。② `PTHREAD_MEMRAS_SIZE` 暴露在公共 `limits.h`（单一真源所需），定稿时一并写明。

### 交叉复核（/complete 步骤 2.5，architect）

- **判决：维持 Accepted**（无阻断 finding；非阻断观察与「待裁定」两项一致，交用户 ABI 文字定稿，不在本任务改 spec/contracts）。
- 独立快核（不重跑私有构建全量）：
  - 锁序：`pthread_create.c.patch` 现声明 `size_t tls_align, meta_need, meta_alloc;` 并在 `__acquire_ptc()` 后计算，注释「dlopen 在 ptc 写锁内 update_tls_size」与源 `ldso/dynlink.c` 实况一致（`__inhibit_ptc()` L2113 → `update_tls_size()` L2208 → `__release_ptc()` L2215）；锁前不再读取 TLS 尺寸，竞态消除。
  - `PTHREAD_STACK_MIN`：`include/limits.h.patch` 单一真源 `PTHREAD_MEMRAS_SIZE 0x10000` + `PTHREAD_STACK_MIN = 0x10000+2048 = 67584`；`pthread_arch.h.patch` 与 `pthread_create.c.patch` 内重复定义已删；`pthread_attr_setstack.c.patch` 删除双重计数检查、仅留 `size-PTHREAD_STACK_MIN > SIZE_MAX/4` 与 16 字节对齐。
  - sysconf：`JT` 宏 `-256|(x)`，`JT_THREAD_STACK_MIN JT(14)` 为新增（`&255`=14，与既有 JT(1..13) 无冲突）；`static const short values[]` 上限 32767 放不下 67584，走 `case JT_THREAD_STACK_MIN & 255: return PTHREAD_STACK_MIN` 正确。
  - `series` 32→34 必要：新增两补丁非手改、字典序（`include/limits.h.patch` 于 `configure.patch` 后、`src/conf/sysconf.c.patch` 于 `ldso/dlstart.c.patch` 后），`sort -c` 通过；偏差已列「待裁定」。
  - 范围/受管/注释：`git diff master...HEAD --name-only` 仅 8 文件（7 musl + 任务书），无 `sdd/spec`/`sdd/contracts` 改动、无版本号升级；`toolchain/musl/` 子目录无游离 `.manifests.toml`（musl 由 `toolchain/.manifests.toml` 的 `patch_dir` 覆盖）；补丁/任务书无任务号（仅 `changelog.md` 合规出现）；共享源 `.work/source/musl/include/limits.h` 仍 `PTHREAD_STACK_MIN 2048`（补丁未写共享源，正确）。
  - 提交号：`fa588f3b7ee48f62357b40dd44a377a02c30024a`、`aef7fe29fbf0c2d76262202772e4ec57d086e425` 均 `git cat-file -t`=commit（真实存在）。
- 文件集对账：本次提交仅任务书（追加交叉复核记录），与完成区「修改文件」中「本任务书」项一致；无漏提/多提/越界。
- 非阻断观察处置：两项观察（setstack/setstacksize 语义、`PTHREAD_MEMRAS_SIZE` 暴露公共 limits.h）与任务书「待裁定」一致，属 ABI 文字定稿范畴，交主会话/用户确认，本任务不改 spec/contracts、不升版本号。
