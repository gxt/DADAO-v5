# .tao — DADAO-v5 交互目录

本目录承载任务、知识与协作记录，由架构师/工程师/审查者角色流程使用。
全局规则见 `~/.config/opencode/AGENTS.md`（自动加载）；**角色 / 流程 / 命令**见项目 `AGENTS.md`「角色与流程」，agent 定义与命令（mode）见 `.opencode/agents/`、`.opencode/commands/`。

## 交互目录 $TAO_ROOT 定位

用 `git rev-parse --show-toplevel` 找到当前仓库根，交互目录即 `$REPO_ROOT/.tao/`。后续所有 `$TAO_ROOT` 均指该目录。

## 目录

- `tasks/M<nn>/` — 任务文件 `<PREFIX>-nnn<suffix>-描述.md`（按里程碑分子目录、目录内平铺）——M7 及以前的活跃任务书均已归档 `archive/<里程碑>/`
- 其余各子目录（`knowledge/`、`adr/`、`archive/<里程碑>/`、`archive/adr/`）的**职责与真源索引**见 `.tao/knowledge/MEMORY.md`「入口指针」（`issues-{left,m16…m19}.yaml` = **issue 台账**，按里程碑分册、各自会话独占写）
- `adr/` — 现役 ADR（`.tao/adr/adr-<nnnn>-<slug>.md`）；已失效或规范性语义已由 `sdd/spec/` 覆盖、只剩历史理由的 ADR 归档在 `archive/adr/`（索引 `archive/adr/README.md`）
- `archive/<里程碑>/` — **历史归档**（`Process-04` 里程碑归档规范）：任务书按模块子目录（`git mv` 保留 `R`）+ `README.md` + `m<i>-retrospective.md` + `issues-closed.md`；现有 `M1`–`M24`（`M24` 为 2026-12-21 归档；`M23` 为 2026-12-17 归档；`M22` 为 2026-12-17 归档；`M21` 为 2026-12-16 归档；`M11` 为 2026-11-09 归档；`M10` 为 2026-11-01 归档）
- **完成区禁止运行期路径（L1 门控）** — 任务书「完成区」「自审表」「遗留」里**不得写具体 `.work/**`、`/tmp`、`~/`、`/home/`、`/mnt/` 路径**，一律写「运行期证据目录内的 `run.sh`」或「任务树软链 `.work`/`.dadao`」；写完必须重跑 `make check-knowledge-refs`（017 教训：M20 有 4 个任务因此被判 Needs Revision）。
- **任务收尾自查** — 提交前可跑 `make check-tasks`（报告型，默认退出码 `0`；`--strict` 仅对第一清单命中 >0 时非零）：列出「`## 完成区` 已填但 `**状态**` 仍为 `待验收`」的任务书（自查漏 `/complete`）与「已立但仍 `待开始`」的任务书（队列可见性，`k`/`m` 类亦计入；不影响退出码）；**不并入** `make check` 阻断路径

## 模块与任务编号

任务书按里程碑分目录（`tasks/M<nn>/`，目录内平铺）：`tasks/M<nn>/<PREFIX>-nnn<suffix>-描述.md`，`nnn` 为模块内三位递增序号（跨后缀共享，前缀保证全局唯一）；后缀 `k`=启动 / `t`=普通任务 / `m`=里程碑。规则正文（状态机 / 编号 / 头部字段）真源见 `.opencode/agents/architect.md`。

| 模块 | 前缀 | 交付物 |
| --- | --- | --- |
| `infra` | `INFRA` | 构建基础设施（组件锁、fetch/apply、Makefile、容器） |
| `spec` | `SPEC` | 规范锁定、ISA 合约、编码表、ABI/ELF/SBI 合约 |
| `testcases` | `TESTCASES` | 测试用例：向量（schema/validator）+ benchmark |
| `llvm` | `LLVM` | LLVM MC + CodeGen |
| `qemu` | `QEMU` | QEMU |
| `integ` | `INTEG` | 集成验证（E2E 套件与回归 + 跨模块接口对齐） |
| `linux` | `LINUX` / `mNN-linux` | Linux 内核移植（`arch/dadao`、启动 ABI、initramfs、K0–K5） |
| `idl` | `mNN-idl` | ISA 语义结构化（IDL 语法/抽取/门控）+ 可执行参考模型（M15/M16） |
| `gem5` | `GEM5` | gem5：功能模型（SE/FS 已实现）+ 时序模型（wuming 待建） |
| `userland` | `USERLAND` | 用户态软件包与镜像：`userland/` 组装层、minifs/rootfs 配方与 manifest |

**文档三分界**：`sdd/spec/`（技术规范正文）/ `docs/`（工程流程规范 + 索引 + `DDLN/`）/ `.tao/knowledge/`（结论·设计·口径）——主判据与落点见 `AGENTS.md`「文档分层与单一真源」。
