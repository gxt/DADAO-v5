# m21-gem5-025: gem5 README 信号帧口径对齐与 CANCEL_GOT 死分支记录

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-testcases-021`（合入后）；`m21-gem5-024` 等同组件 gem5 任务按主会话串行排序
**可并行分片**：否（`sim/gem5` 文档/组件）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m21-testcases-021` reviewer 发现：
1. `sim/gem5/README.md` 仍描述旧 1200 B 信号帧/`__gregs[129]`/`uc_mcontext.MC_PC`；`m21-gem5-021` 合入后 SE 信号帧实际为 **2376 B**（`ucontext` 2248、`mcontext_t` 2080、`uc_mcontext@168`，`rd/rb/ra/rf@0/512/1024/1536`，`MC_PC=rb[0]`），musl 头已由 `m21-testcases-019` 修正（`__dadao_user_regs` 2048）。
2. `pthread_cancel.c` 的 `#ifdef CANCEL_GOT` 分支（`uc_mcontext.MC_GOT`）仅 `arch/sh` 定义，DADAO 未定义、未编译到；属既有死分支，记录口径（不擅自改 musl 源）。

## 目标

1. 更新 `sim/gem5/README.md` 信号帧/`mcontext_t`/字段说明到现行 musl 布局（2080/2248/168/2048/`regs.MC_PC` 等），去除旧 1200 B 与旧字段引用；与 `m21-testcases-019/021`、`toolchain/musl` 头/内核 uapi 真源一致。
2. 在合适文档/任务书登记 `CANCEL_GOT` 死分支事实与处置（不修改 musl 源；若未来启用需 `regs.MC_GOT` 与扩槽）；仅记录不扩 scope。
3. 若仓库其它 gem5 文档/注释仍有旧帧尺寸，只最小同步受影响处并列出（不改历史归档正文）。

## 验收

1. `sim/gem5/README.md` 与 musl 头/内核 uapi/019/021 口径一致（列出改前后对照/出处）；活文件旧 1200B/旧字段 grep 0（历史/归档豁免）。
2. 可达 FAIL：`run.sh` 检查 README 口径（注入改回旧 1200B/旧字段 ⇒ FAIL；`cp`+md5 还原绿）。
3. 门控：`check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs` 等 rc=0；`sdd/` 0 改；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据固定运行期证据目录 `run.sh` + 日志/`*_EXIT`；主树执行拒绝 rc=2。

## 约束

- 只改 `sim/gem5/README.md`（及必要最小文档/任务书）；不改 musl/`sdd/`/gem5 代码语义；不提交/不 push。

## 待裁定

- 无。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
