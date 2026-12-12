# m24-testcases-007: tests/ 瘦身与任务号清理

**模块**：testcases
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否（同改 `tests/` 与生成物）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`tests/` 任务号约 801 处（含 `tests/inst/**/*.S`、`tests/unit/**`、`tests/ee-*` 驱动与 `tests/data/**`）。用户 2026-12-12 明确「连 tests 一起清」。其中不少号是「为何排除/已知失败/为什么加这条」的审计叙述，需逐条改写成事实或删除，不能盲替。

## 目标 / 范围

1. 清 `tests/**` 正文任务号；`.S` 头注释只保留固定 3 字段（id/语义/清单），其余自由注释按判据瘦身。
2. 注释判据同 `m24-infra-001`：删辩解型/合理型/出处装饰；保留测试意图、边界、期望来源（spec 名称）、已知失败**事实**（一句，含触发条件）。
3. 审计数据不丢：若某条注释的「为什么排除/已知失败」仍有价值，改写为不含任务号的短事实；无法改写则删除（历史在 `.tao/archive/`）。
4. 改动 `tests/inst/**/*.S` 或宏层后，重生成 `tests/data/inst-signature/{expected.tsv,inputs.sha256}` 与 `tests/case-ledger.tsv`（注释行位移会改 `source` 行号）。
5. 不改用例语义、期望值、点号、故障链；不改 `tests/inst.yaml` 清单字段。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check tests/` rc=0。
2. `make validate-vectors`、`check-inst-headers`、`check-inst-macro-scope`、`check-tests-index`、`check-case-ledger`、`check-knowledge-refs` 全 rc=0。
3. `make inst-signature-data` 后 `python3 tools/testcases/inst/check_inst_sig.py --data-only` rc=0；`sha256sum -c tests/data/inst-signature/inputs.sha256` 全 OK。
4. `make check-inst-asm` rc=0（275/275；注释清理不得改检查点/字节数）。
5. 语义零变化：`git diff` 仅注释/空白与本任务书；抽查 10 个 `.S` 的 `@@` 头 3 字段未变、`__CHECK_*`/`TEST_*` 行未变。
6. 可达 FAIL：临时改错 1 个 `.S` 的期望 ⇒ 对应镜像 rc=1 点名；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `tests/**`、3 个生成物与本任务书；不碰 `tools/`、组件补丁、spec/契约、Makefile。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 禁脚本盲替：任务号可能出现在用例说明、路径、变量名中，逐条判定。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
