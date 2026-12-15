# m21-testcases-021: musl sigframe 探针与 2048 几何断言更新

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-019`（musl `mcontext_t`/`sigcontext` 2080B 线格式已修）；`m21-testcases-020`（同模块 testcases 串行，合入后）
**可并行分片**：否（`tools/infra`/`tdd` 单写者）
**预估**：4–8 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m21-testcases-019` reviewer 发现：归档 `m20-infra-028` 的几何断言仍写 `sizeof(mcontext_t)==2048`/旧字段口径，`tools/infra/musl_sigframe_probe.c` 与 `musl_sigframe_probe_user.c` 仍使用 D02 后已不存在的 `uc_mcontext.ip` 顶层字段（实际为 `uc_mcontext.regs.MC_PC` 等，且 `mcontext_t` 为 2080B、`ucontext` 2248B、`uc_mcontext@168`）；这些探针/断言已无门控引用但已失效。另 `pthread_cancel.c` 的 `#ifdef CANCEL_GOT` 分支 `uc_mcontext.MC_GOT` 在不定义 CANCEL_GOT 的 DADAO 配置下未编译到（先于 019，记录待查）。

## 目标

1. 盘点并更新 `tools/infra/musl_sigframe_probe.c`、`musl_sigframe_probe_user.c` 及任何引用旧 `uc_mcontext.ip`/2048B 几何的活脚本/测试（含 `m20-infra-028` 归档口径：归档文件不改历史正文，但若其断言可复跑，须在现行工具/后继说明中标明已变更的 2080/2248 几何与字段，避免后继复跑误用）。
2. 按修后 musl 头与内核 uapi 补丁（`__dadao_user_regs` 2048B、`sigcontext` 2080B、`ucontext` 2248B、`uc_mcontext@168`、`regs.MC_PC` 等）更新探针，重新构建并实跑（如 GCC/静态/动态）验证几何/字段；补可达 FAIL（注入旧几何/旧字段 ⇒ 断言红、`cp`+md5 还原绿）。
3. 评估 `pthread_cancel.c` `CANCEL_GOT` 分支：记录/给出清理或门控建议（不扩大为无关重构；若需改 musl 源码/补丁按组件门控）。

## 验收

1. 探针/活断言与现行 musl 头完全一致（2080/168/2248/2048 与字段）；实跑真实输出（build/run/几何）；不再存在活引用 `uc_mcontext.ip` 或 `==2048` 的错误断言（grep 证据+豁免仅归档历史/说明）。
2. 可达 FAIL 注入红、`cp`+md5 还原绿；门控 `check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs`、相关 `tdd/`/infra 门控 rc=0；`sdd/` 0 改；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
3. 证据固定运行期证据目录 `run.sh` + 日志/`*_EXIT`；主树执行拒绝 rc=2；不改 `sdd/`/ISA 语义。

## 约束

- 只改 `tools/infra/musl_sigframe_probe*` + 相关 `tdd/**`/测试/文档 + 任务书；归档历史文件仅可加不改历史的现状说明（若规则允许）或在新任务/知识中登记；不改 `sdd/`；不提交/不 push。
- 不改 musl 语义/头（019 已完成）；如确需 musl 补丁改动写待裁定。

## 待裁定

- 无（`CANCEL_GOT` 死分支仅记录/建议，不擅自删改 musl 源）。

## 完成区

**测试结果**：默认段 19/19 PASS、注入段 19/19 PASS；全 K5 探针 41/41 PASS；`run.sh` 退出码 0；主工作树执行拒绝 rc=2。
**修改文件**：`tools/infra/musl_sigframe_probe.py`；`tools/infra/musl_sigframe_probe_user.c`；`.tao/archive/M20/infra/m20-infra-028-kernel-musl-picolibc ABI 收尾批.md`（仅追加现状说明）；本任务书。
**验收结果**：修后 musl 头现场几何 `ucontext=2248 mc_off=168 mc_size=2080 mcontext_t=2080 sigcontext=2080 user_regs=2048 regs_off=0 rd=0 rb=512 ip=512 pc=680 ra=1024 rf=1536 status=0`；K5 探针原始事实 `frame-size=2248 mc-size=2080 sigcontext-size=2080 userregs-size=2048 mc-off=168 regs-off=0 ip-off=680 mc-pc-off=680 rd-off=168 ra-off=1192 rf-off=1704 minsigstksz=2376 sigstksz=8192`，`handler.status=1`、`handler.ip==resume-label`、四组哨兵/restorer/altstack/bounds/done 全命中；活源码 `uc_mcontext.ip` 与旧 `==2048` 断言 0 处；门控 `check-knowledge-refs`/`check-index-blobs`/`check-manifests-guard`/`check-task-number-refs`/`check-archive`/`check-run-artifacts` 全 rc=0；`sdd/` 0 改。
**新发现/坑**：① 归档 `m20-infra-028` 历史「mcontext_t=2048」为当时快照，已仅在文末追加现状说明（2080/2248/`regs.MC_PC`），未改历史正文；② `pthread_cancel.c` 的 `#ifdef CANCEL_GOT` 分支：`CANCEL_GOT` 仅 `arch/sh/pthread_arch.h` 定义，DADAO 未定义、未编译到，且其 `uc_mcontext.MC_GOT` 无对应字段；若将来启用需 `regs.MC_GOT` 与寄存器文件扩槽，本轮不改 musl 源；③ `qemu-dadao` 下 `handler.status=0`（内核 K5 为 1），完整探针判据须走 K5 内核；④ `sim/gem5/README.md` 仍描述旧 1200 B 帧/`uc_mcontext.MC_PC`，属 gem5 组件文档、未改。
**遗留问题**：无阻塞。`CANCEL_GOT` 死分支仅记录建议，如确需删改 musl 补丁另立任务/待裁定；运行期证据见运行期证据目录内的 `run.sh`；**非阻断发现处置（记档，不返工）**：① 分支基线过期（落后 master 的 m21-gem5-020 改动）已由本次 rebase 处理，合并前 rebase 后复跑 L1 即可；② `sim/gem5/README.md` 仍写 1200 B 帧/`uc_mcontext.MC_PC`（gem5 组件文档、非本任务范围），主会话另立小任务对齐 gem5 信号帧口径（已拟 `m21-gem5-025`）；③ `CANCEL_GOT` 仅 `arch/sh` 定义，维持「不改 musl 源、另立任务/待裁定」；④ qemu-dadao 注入段 `handler.status` 恒 0 属环境差异（该段只断言 frame-size，权威判据在 K5 段），不作缺陷。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 `musl_sigframe_probe.py`、`musl_sigframe_probe_user.c` 与归档现状说明：字段访问全部走 `uc_mcontext.regs`，`MC_PC` 直接取 musl 的 `pthread_arch.h` 宏（`rb[0]`@512）；新增编译期静态断言与运行期几何键覆盖 2048/2080/2248/168/0/680；py 判据同步 2248/mcontext 2080 并去除旧 `168+2048`；注释只留契约/几何事实，无任务号/日期/辩解句。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 用户探针仍用旧顶层字段 `uc_mcontext.ip`/`rd`/`status` 等，且旧几何断言失效 | ✅已修 | 字段改 `uc_mcontext.regs.*`（PC 用 `regs.MC_PC`），加 `pthread_arch.h` 与 7 条 `_Static_assert`，输出 `mc-size`/`sigcontext-size`/`userregs-size`/`regs-off`/`mc-pc-off` | K5 探针 41/41 PASS，几何行全中 2248/2080/2048/168/680 |
| F2 py 判据 `frame-size` 仍期望 `168+2048`，未校验新几何键 | ✅已修 | 更新为 `168+2080=2248` 并加 `mc-size`/`sigcontext-size`/`userregs-size`/`regs-off`/`mc-pc-off` 判据 | 默认段 `probe-console-geometry` PASS；注入旧判据 `frame-size` FAIL、还原后不再 FAIL |
| F3 证据脚本首次几何链接把原参数误传给 `ld.lld` 致 2 FAIL | ✅已修 | `build_geometry` 不再向 `link_user` 透传 `$@` | 默认段复跑 19/19 PASS |
| F4 归档 `m20-infra-028` 旧几何口径与 `CANCEL_GOT` 死分支需登记 | ✅已记录 | 归档仅追加现状说明；`CANCEL_GOT` 评估写入完成区，不改 musl 源 | `check-archive` rc=0；`CANCEL_GOT` 仅 sh 定义（grep 实证） |

**判决**：finding 全部已修/已记录，状态标「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录（全部本人在仓库根执行，退出码取被检命令自身）**
- `bash 运行期证据目录内的 run.sh` → `SUMMARY phase=default checks=19 fails=0`、退出码 0；`full-k5-sigframe-probe expected_rc=0 actual_rc=0`；`probe-console-geometry` 期望与实际逐字相同（`frame-size=2248 mc-size=2080 sigcontext-size=2080 userregs-size=2048 mc-off=168 regs-off=0 ip-off=680 mc-pc-off=680 rd-off=168 ra-off=1192 rf-off=1704`）；探针日志 `musl_sigframe_probe: 41/41 passed, 0 FAIL`，console 为真实 K5 启动（`Linux version 7.2.10-00001-g4f7d4b1e7a86 ... #1 Wed Dec 16 00:48:25 CST 2026`）且 `handler.ip`==`resume-label`（141188==141188）。
- `bash 运行期证据目录内的 run.sh --inject` → `SUMMARY phase=inject checks=19 fails=0`、退出码 0；三路注入真红（`error: no member named 'ip' in 'struct sigcontext'`、`error: no member named 'regs' in 'struct __dadao_user_regs'`、`[FAIL] frame-size: want=2216 got=2248`），`restore-*-md5-equal` 与我开工前快照逐字相同（probe.py `2c23366f…`、user.c `0255331e…`）。
- 主工作树执行 → `run.sh: refusing to run in the main worktree`、`MAIN_RC=2`。
- **独立注入（我自选，改独立 oracle 输入**：信号头补丁保留字 `__unused[4]`→`[8]`）→ `SUMMARY phase=default checks=19 fails=0` 前先红：`checks=19 fails=5`、退出码 1（`geometry-probe-build-run`、`geometry-values`、`probe-user-compile`、`changeset-scope-and-sdd-zero` 均 FAIL）；`cp`+md5 还原（`9df0504b6ed520be8cf888f69e82af75` 前后相同）→ 复跑 `checks=19 fails=0`、退出码 0、`41/41 passed`。
- 活引用 `git grep`（`.tao` 外）：`uc_mcontext.ip`、`==2048`、`168+2048` 均 0 命中；`python3 tools/infra/check_task_number_refs.py --check` → `PASS (0 hits)` rc=0。
- 门控（本人重跑）：`check-knowledge-refs`/`check-index-blobs`/`check-manifests-guard`/`check-task-number-refs`/`check-archive`/`check-run-artifacts` 全 rc=0。

**输入绑定**：`check-patch-tree` musl/linux 段 0 problem；`--source-state` `musl: OK … clean=True content=OK`、`linux: OK`。几何独立 oracle 来自内核 uapi 补丁与 musl 头（`user_regs_struct` 2048 + 4 保留字 = `sigcontext` 2080；`uc_flags+uc_link+uc_stack+uc_sigmask` = 168 ⇒ `ucontext_t` 2248；`ip` 与 `MC_PC` 同为 `rb[0]` @512），与探针输出三方一致，非自比。

**约束核验**：变更集 = 未提交 ∪ `$BASE..HEAD` = 恰 4 文件（probe.py / probe_user.c / 归档 / 任务书），`sdd/` 0 改；归档仅文末追加 4 行现状说明；`HEAD=a0eb7828d` 未动、分支 0 提交、未 push；完成区 5 行 ≤30 且无运行期路径；`**状态**` 待验收；第 1 轮自审在位；`_Static_assert` 7 条与头文件/内核 uapi 一致。

**发现（均不阻断）**：① 分支基线 `a0eb7828d` 落后 master `243185ea9`（m21-gem5-020 改了 7 份 gem5 minor 补丁并已刷新共享源树）⇒ 本人重跑 `make check` 在 `check-patch-tree` 红（11 problem 全在 gem5、`check-source-state` gem5 FAIL），同命令在 master 上 rc=0；`check_patch_tree.py` 对本任务 4 文件 0 引用 ⇒ 判**过期基线/并发**红，主会话合并前 rebase 后复跑即可，**不判 engineer 返工**。② `sim/gem5/README.md` 仍写 1200 B 帧与 `uc_mcontext.MC_PC`（gem5 组件文档、非本任务范围）⇒ 建议 M21 另立小任务对齐 gem5 信号帧口径。③ `CANCEL_GOT` 死分支仅 `arch/sh` 定义 ⇒ 维持「不改 musl 源、另立任务/待裁定」建议。④ 注入段判据跑在 `qemu-dadao` 上时 `handler.status` 恒 0（完成区已记），该段只断言 `frame-size`、权威判据在 K5 段 ⇒ 已知环境差异，不作缺陷。

**判决：Accepted** —— 快检查（6 门控 + py_compile + 活引用 grep + 静态断言 + 主树 rc2）全绿，长跑证据（musl/linux 输入绑定 + 全 K5 探针本人重跑 41/41 + 独立注入红→`cp`/md5 还原→回绿）在本人执行下闭环，约束无违反；L1 红项按发现 ① 交主会话 rebase 后复核。
