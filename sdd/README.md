# sdd/ — 规范驱动开发层

本目录承载「规范 → 契约 → 数据 → 工具 → 流程」这一条链的全部入库材料：技术规范正文与
其派生的机器可读数据、人读契约、规范校验工具与工程流程规范。主仓库其余目录（`hdl/`、
`sim/`、`toolchain/`、`kernel/`、`tdd/` 等）只消费本层结论，不在本层之外另立真源。

## 子目录

| 子目录 | 内容 | 真源与守卫 |
| --- | --- | --- |
| `sdd/spec/` | 技术规范正文（上游 SimRISC/DADAO 册 + v5 自定技术册） | **唯一真源**；只读册由 `sdd/spec/.manifests.toml` 的 `sha256` 锁定，改动须用户事先授权（见 `sdd/process/Process-06-spec目录保护规范.md`；门控 `make check-manifests-guard`） |
| `sdd/contracts/` | 人读契约正文（`contract-*.md`，归一化叙述） | 规范正文的归一化投影；契约「待定」须带 ADR/ISS 指针（`make check-contracts-pending`） |
| `sdd/data/` | 机器可读合约数据（`opcodes.yaml`、`machine.yaml`、`cfx-aliases.txt`、`legality_rules.yaml` 等） | 由 `sdd/contracts/` 与 ADR 派生；生成物只由生成器写（`make check-opcodes-repro` 等逐字节守漂移） |
| `sdd/tools/` | 规范校验与生成工具（`check_*.py` / `gen_*.py` / `generate_*.py`） | 判据真源；由 `make check` 的规范门控调用，各工具自带 `--self-test` |
| `sdd/flow/` | 流程与治理工具（fetch / apply / 补丁 / 清单 / 台账 / 节点 / 运维，Python 标准库） | 判据真源；由 `Makefile` 与 L1 门控调用，各工具自带 `--self-test` |
| `sdd/process/` | 工程流程规范 `Process-01`–`Process-09` | 流程真源（组件补丁、合约编写、ADR、归档、TDD、spec 保护、门控分层、运行产物、测试组织） |

## 约定

- **改动顺序**：先改 `sdd/spec/`（或经授权的契约变更），再改 `sdd/contracts/`，最后重跑生成器
  更新 `sdd/data/` 与生成物；反向（改数据反推规范/契约）不允许。
- **生成物不自造**：`sdd/data/` 与 `sdd/contracts/` 内的生成物带 `AUTO-GENERATED` 头，只由
  `sdd/tools/` 下的生成器产出，禁手改。
- **规范门控**：`sdd/spec/`、`sdd/contracts/`、`sdd/data/` 的内容级一致性门控全部在 L1
  （`make check`），分层口径见 `sdd/process/Process-07-门控分层规范.md`。
- **索引**：规范正文总索引见 `sdd/spec/README.md`；合约（人读 / 机器数据）的载体分工见
  `sdd/contracts/README.md`、`sdd/data/README.md`。
