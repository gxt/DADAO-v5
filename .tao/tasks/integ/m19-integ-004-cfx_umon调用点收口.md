# m19-integ-004: `cfx_umon`/`cfx_power` semihosting 调用点收口（components + tools）

**模块**：integ
**项目里程碑**：M19
**依赖**：`m19-spec-007`（semihosting 收紧为 `cfx_hmon`）、`m19-testcases-014`（`tests/` 侧已收口）
**可并行分片**：否（跨组件，且 `components/linux`/`picolibc` 各有写者）
**预估**：4–8 h
**档位**：中改
**状态**：待开始
**派发条件**：`components/linux` 与 `components/picolibc` 无其它写者时派

## 背景

`m19-testcases-014` 只收口了 `tests/` 里的 **`cfx0`** 调用点；reviewer 实测 `tests/` 仍有 **55 行 `cfx_umon` + 2 行 `cfx_power`**（已并入 014 返工）。本任务负责**仓库其它位置**：

| 位置 | 命中（reviewer 实测） | 性质 |
| --- | --- | --- |
| `components/linux/**`（`traps.c`、`early_console`） | 4 + 1 | **真代码**：Linux 侧 semihosting 桩 |
| `components/picolibc/**` | 1 | **真代码**：picolibc syscall 桩 |
| `tools/chipyard/cfx/**` | 2 | 探针 |
| `tools/testcases/integ/cfx3/**` | 6 | 生成脚本 |
| `tools/testcases/arch/min_rom_probe_*` | 6 | `cfxha=0` 探针 |

按 `contract-semihosting §1`（`cfxha==3` 且 `immu18[17:8]==0x3FF`），在 `m19-chipyard-024` 收紧后，非 `cfx_hmon` 的 semihosting 会退化为一般 trap/ILLI。

## 目标

1. `components/linux` 与 `components/picolibc` 的两处**真代码**改为 `trap cfx_hmon`；导出补丁并跑各自构建冒烟。
2. `tools/` 三处探针/脚本同步；**逐条判定** `cfxha=0` 的 min_rom 探针是否属 semihosting（若是则改，若否保留并说明）。
3. 更新 `arch/umon/expected.yaml` 等**约定/期望**中的 cfxha 记录（若 014 未覆盖）。
4. 给出全仓 `grep` 结果：`trap (cfx0|cfx_umon|cfx_power), 0x3FF` **0 命中**（历史/归档除外，逐条说明）。

## 验收（逐条贴真实 rc/输出）

1. 各位置改动清单（文件+行+判定）；`grep` 证明 0 残留（给模式与输出）。
2. Linux/picolibc 构建冒烟：`build-linux`/`build-picolibc` 或等价 rc=0；picolibc 自测抽样 3 例在 chipyard 通过。
3. **可达 FAIL**：把一处改回 `cfx_umon` ⇒ grep 断言红；还原回绿。
4. 门控：`check-patch-tree`（linux/picolibc 段）、`--source-state`、`check-component-changelog`、`check-index-blobs` rc=0。
5. 不改 RTL/spec；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；跨组件按「同一组件单向」逐个落地（linux → picolibc → tools），每步跑该组件门控。
