# m20-testcases-045: 语料判读结论落档（coremark / hint / malloc-brk-fail）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（同属语料判读结论，一次成档）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

三条不是 bug、但要落结论的语料判读项：coremark 假定 4 GiB 内存、hint 超例内预算、libc-test dynamic `malloc-brk-fail`。本册把三者的结论正式落档，且**不写豁免**——任何「用例不适用/模型速度/KNOWN-RED」结论只在用户书面认可后才能进 `expected-divergences.yaml`，任务书只记「候选」。

## 范围（逐个失败例）

1. `ISS-m20-101`：ansibench `coremark` 在 qemu-system 上 SIGSEGV（rc=139）——100000 次迭代按语料公式申请线性内存 4 GiB，被内核 `__vm_enough_memory` 拒绝（console `bytes: 4294967296 not enough memory`）后语料未处理 ENOMEM 即解引用。判「测试假定可用内存 ≥4 GiB 与 Vast PA 1 GiB + overcommit 上限不符」的**用例环境不适用**（非 overcommit/brk 缺陷、非内核 bug）。
2. `ISS-m20-102`：ansibench `hint` 超例内预算（rc=124，`--timeout 300 s`）——初始化阶段在 TCG 模型速度下 300 s 跑不完。判「模型速度限制」（已构建并运行，非移植失败）。
3. `ISS-m20-038`：libc-test **dynamic** 档 `regression/malloc-brk-fail` FAIL——`m20-testcases-034` 用 strace 定位为 mallocng 的 prime 预算/布局对动态装载后地址空间估计失准（非内核 brk 语义缺口）。判 KNOWN-RED（dynamic 档按基线子集口径读）。

## 验收

1. 三条结论正式落档：每条写「结论 + 判定依据（console/rc 现场）+ 处置口径（用例不适用 / 模型速度 / KNOWN-RED）」，引用真源（issue 条目 + 报告）。
2. 逐条生成「候选 divergence」条目（用例名 + 判定 + 证据）写入任务书「完成区·遗留问题」，**不写** `expected-divergences.yaml`；待用户书面认可后另立任务落地（本册不得自行落豁免）。
3. 若某条判据已过时（如 038 的「两档均 FAIL」已部分过时，现 static PASS/dynamic FAIL），按现场订正结论并注明。
4. 范围对账：本册**不新增豁免、不改引擎/内核**；改动仅限报告文档（如需订正 `docs/TestReports/**` 或任务书）与本任务书。

## 约束

独立 worktree（分支 `m20-testcases-045`）；不提交 git；不改 `spec/`/契约/引擎/RTL/内核；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用预留号段 `ISS-m20-113`–`119`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
