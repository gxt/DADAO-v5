# m21-testcases-021: musl sigframe 探针与 2048 几何断言更新

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-019`（musl `mcontext_t`/`sigcontext` 2080B 线格式已修）；`m21-testcases-020`（同模块 testcases 串行，合入后）
**可并行分片**：否（`tools/infra`/`tdd` 单写者）
**预估**：4–8 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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
