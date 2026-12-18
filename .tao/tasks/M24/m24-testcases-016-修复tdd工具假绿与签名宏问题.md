# m24-testcases-016: 修复 tdd 工具假绿与签名宏问题

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（多 tdd 工具/签名宏文件）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 7 节；证据含局部复现/核对/推理）：

1. **#57**：`tdd/tools/lib/guest_sh.c:482` 在 fork 前不刷新输出，且 `\$` 仍会展开；修复 fork 前刷新 stdout/缓冲与 `$` 转义语义（按 shell/guest_sh 现有约定）。
2. **#58**：`tdd/shared/asm/signature.inc:105` 签名宏 `br.nn` 应为 `br.n`，会误红；修正指令并检查受影响的签名数据/测试（如需 `make inst-signature-data`/`check-case-ledger` 重生成并核幂等）。
3. **#59**：`tdd/arch/run_arch.py:513-523`、`tdd/arch/common/platform.py:308` 报告写 cache-model 开启、实际关闭；核对参数传递路径，使报告与实际一致（或真正透传 flag，不静默）；按实际能实现的语义修复并留证。
4. **#60**：`tdd/ee-tiny/run_inst_tiny.py:309,478` 平台名拼错时静默少跑；改为 fail-closed 校验平台集合，未知平台报错非零（不静默跳过）。
5. **#61**：`tdd/tools/longrace.py:1589-1612` 空成员集也报 PASS；空成员集必须报错/非零（空扫描面不算成功），并加自测。

## 目标 / 范围

1. 逐项先写/跑能失败的测试/复现（guest_sh 用局部复现、signature 宏构造误红、run_arch 报告/参数核对、run_inst_tiny 未知平台、longrace 空成员自测）；确认后直接修改对应文件。
2. 验证各项修复与既有 CLI/报告格式/自测兼容；#58 同步生成物并保证幂等；跑相关测试与门控。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥5 路）撤修复后对应测试红，还原回绿。
4. 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make validate-vectors`/`check-inst-asm`（如 #58 影响）、`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」。

## 约束

- 允许改：`tdd/tools/lib/guest_sh.c`、`tdd/shared/asm/signature.inc`、`tdd/arch/run_arch.py`、`tdd/arch/common/platform.py`、`tdd/ee-tiny/run_inst_tiny.py`、`tdd/tools/longrace.py`、受影响生成物（`tdd/data/inst-signature/*`/`tdd/case-ledger.tsv` 如需要）、必要测试/本任务书；不改 spec/contracts/组件补丁；不 commit/push；临时目录按 `AGENTS.md` §8。
- 注释遵循 `AGENTS.md` §9；不干扰当前 longrace/并行任务；只清自己的 PID/进程组与隔离测试目录。

## 完成区

（待填写）

## 审阅记录

（待填写）
