# sdd/data/ — 机器可读合约数据

从 `sdd/contracts/contract-*.md` 与 ADR 派生的**机器可读合约数据**，供各模块工具与实现消费。**人读契约正文在 `../contracts/`**（本目录只放机器数据）。

## 文件说明

| 文件 | 内容 | 来源 |
|------|------|------|
| `opcodes.yaml` | 每条指令的编码字段、mask、value、变体 | `contract-isa.md`；**生成物**：只由 `sdd/tools/generate_opcodes.py` 产出（`make check-opcodes-repro` 逐字节守漂移，禁手改；`ISS-416`） |
| `abi.yaml` | 参数寄存器编号、callee-saved 列表、DataLayout | `contract-abi.md` |
| `legality_rules.yaml` | 非法编码组合、非对齐访问规则 | `contract-isa.md` 异常条款 |
| `fp_semantics.yaml` | FP（`scope: fp`）语义投影：FCSR 环境、12 族、`id→family→spec_cite→semantics_ref→legality_refs`（不含编码、不含期望值；条数以 `contract-fp.md`/`opcodes.yaml` 为准） | `contract-fp.md` |
| `linux-boot.yaml` | 启动 ABI 投影：boot info 15 字段（偏移/宽度/`kind`）、内存分区、进入状态、装载规则；与 `Kaiwu §6.3` 逐字段一致 | `contract-linux-boot.md` |
| `wuming-cycles.yaml` | **RTL/契约侧周期模型数据（历史口径）**：263 条指令 → 类 / 周期 / 动态参数（`ld`/`st`/`ldm`/`stm` 分行给值）；gem5 不再消费 wuming-cycle（2026-12-16 用户裁定），仅由生成器与 `docs/gem5-minor-cycle-layering.md` 生成块保持可复现 | `docs/core-wuming-cycle-model.md` + `opcodes.yaml`（生成器 `sim/tools/gem5/gen_wuming_cycles.py` 重生成） |

## 原则

- **独立于实现**（Independent oracle）：只从 `sdd/spec/` 与合约派生，不从 LLVM/QEMU 反推。
- **载体分工**：扁平锁 / 清单 → TOML（如 `.manifests.toml`）；嵌套合约数据 → YAML（本目录）；叙述型契约正文 → Markdown（`../contracts/`）。
- `opcodes.yaml` 须自检：每条指令的 mask & value 唯一、同 mnemonic 的变体共享基名、无编码空间重叠（由 `sdd/tools/validate_encoding.py`）。
- **工具脚本不放这里**：生成/校验脚本在 `sdd/tools/`，各模块检查脚本在 `tools/<module>/`。
- 黄金模型（Python 独立 oracle）属 `golden` 模块（M2），不在此目录。
