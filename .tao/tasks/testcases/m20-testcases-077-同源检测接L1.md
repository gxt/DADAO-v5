# m20-testcases-077: 同源寄存器检测接 L1（reg 缺口归零）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-073/074/075/076`
**可并行分片**：否
**预估**：0.5–1 h
**档位**：小改
**状态**：待开始
**执行环境**：本地

## 背景

`check_inst_same_source` 已把 24 个 `reg` 缺口全部补齐（074/075/076），现仅剩 `imm 2 + note 4`（非寄存器同源：`DIVREM_REL` 的 a/b 是立即数值、`BBD`/`FPSCLB` 跨 bank），不应阻断。工具目前只有 `--check`（任何缺口 ⇒ rc=1），且 docstring 写明「不接 L1」。

## 范围

1. 工具新增 `--check-reg`：只在 `kind=reg` 缺口 >0 时 rc=1；`imm`/`note` 只打印计数（`--report` 行为不变）；
2. `Makefile` 新增 `check-inst-same-source` 目标（跑 `--check-reg`），加入 L1 `_locked-check` 列表与 `help` 说明；
3. 工具 docstring 去掉「不接 L1」的旧口径，写清三类判据；
4. `--selfcheck` 增一项：模拟 1 个 reg 缺口 ⇒ rc=1；只剩 imm/note ⇒ rc=0。

## 验收

- `make check-inst-same-source` 现状 **rc=0**（reg 0 / imm 2 / note 4）；
- 注入一个 reg 缺口（如删 074 某条同源）⇒ 该目标 rc=1，`cp`+md5 还原回绿；
- `make check` 全绿；`check-knowledge-refs` PASS；
- 变更集只含工具、Makefile、任务书。

## 约束

不改 `.S`、spec、契约、版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。
