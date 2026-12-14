# m24-testcases-009: shl.o_orri 补「全 1 左移 63」边界用例

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tdd/inst/` 与生成物）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-14 复核 `rev`/`rol`/`shl` 测试向量时指出：`shl.o_orri_rd.S` 缺「`rdHC` 为全 1、左移 63 位」的边界用例。现有该文件只有 `全 1 << 1`（点 10）与 `1 << 63`（点 8），没有两者叠加；`orr` 形态的 `shl.o_orrr_rd.S` 点 19 已有全 1 << 63，`orri` 形态缺失。

## 目标 / 范围

只改 `tdd/inst/04-arith-logic-octa/shl.o_orri_rd.S`：

1. 在 `__TEST_END` 之前追加点 13：
   - `TEST_AR_ORRI 13, shl.o, rd5, 0xFFFFFFFFFFFFFFFF, rd6, 0xFFFFFFFFFFFFFFFF, 63, 0x8000000000000000`
   - 注释写明「全 1 左移 63 位：仅保留最低位到 bit63，其余全 0（`0xFFFF...FFFF << 63 = 0x8000...0000`）」。
2. fault 段 `TEST_FAULT_ALU_ORRI 13` → `14`（保持点号连续唯一）。
3. 重生成入库数据（禁手改）：
   - `make inst-signature-data`（`tdd/data/inst-signature/{expected.tsv,inputs.sha256}`）
   - `python3 tools/infra/check_case_ledger.py --write`（`tdd/case-ledger.tsv`）

期望值按 `spec/SimRISC-04`（`shl.o` 左移、immu6=0..63）独立计算，不从实测反推。

## 验收标准

1. `make validate-vectors` rc=0；`check-inst-sig.py --data-only`（或当前等价命令）rc=0；`sha256sum -c tdd/data/inst-signature/inputs.sha256` 全 OK。
2. `python3 tools/infra/check_case_ledger.py --write` 后 `make check-case-ledger` rc=0。
3. `make check-inst-asm` rc=0（275/275；本镜像检查点 13→14、字节数加 8）。
4. 该镜像 qemu + gem5 实跑 PASS；chipyard 可用则跑（记 rc）。
5. 可达 FAIL：把新点期望改错（如 `0x8000000000000000`→`0x8000000000000001`）⇒ 镜像 rc=1 点名 13；`cp`+md5 还原后回绿。
6. `make check` rc=0（含 `check-task-number-refs`/`check-manifests-guard`/`check-dirs`）。
7. 证据脚本正例/反例、`BASE..HEAD`、主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改上述 `.S`、3 个生成物、本任务书；不改宏、其它册、`spec/`、`sdd/contracts/`、`tdd/inst.yaml`。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
