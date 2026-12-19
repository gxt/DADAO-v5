# m24-toolchain-004: 修复 musl pthread_create TLS 竞态与栈最小值

**模块**：toolchain
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-toolchain-003`；同组件串行）
**可并行分片**：否（同组件 musl 补丁单写者）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
