# docs/ — 工程文档索引（**给别人看**）

> **定位**：本目录收录 **仓库级索引 + `DDLN/` 讲义素材**，面向「**给别人看**」（读者 / 协作者）。工程流程规范（`Process-0x`）在 `sdd/process/`。结论 / 设计 / 口径（给自己看 = agent / 主会话）归 `.tao/knowledge/`；技术规范（上游基线 + v5 自定技术册）归 `sdd/spec/`。三分界口径见 `AGENTS.md`「文档分层与单一真源」。

## 工程流程规范（`sdd/process/`）

| 文件 | 内容 |
| --- | --- |
| `sdd/process/Process-01-组件补丁组织与构建编排.md` | **组件补丁组织与构建编排规范**：树形补丁集 + 一文件一补丁 + `git apply`；`patches/` 为纯镜像、清单在 `hdl/<name>/series`；子模块补丁集（`hdl/<name>/submodules/<path>/`）另成一套；十条断言由 `make check` 的 `check-patch-tree` 校验 |
| `sdd/process/Process-02-合约编写规范.md` | 合约（投影）文件组织、写法要点、版本管理 |
| `sdd/process/Process-03-ADR编写规范.md` | ADR 判据、提醒义务、落点命名与模板、流程 |
| `sdd/process/Process-04-里程碑归档规范.md` | 里程碑达成后的任务书 / 台账归档（判据、落点、README 模板、原台账处理、验收） |
| `sdd/process/Process-05-里程碑TDD规范.md` | 里程碑测试驱动开发（三层向量 L1/L2/L3、规模与移植原则、反例门控、落点） |
| `sdd/process/Process-06-spec目录保护规范.md` | `sdd/spec/` 目录保护：上游只读册只读引用、`sdd/spec/` 改动须用户事先授权、下发 / 验收 / 提交三处固定检查、只读册 `sha256` 哈希锁门控 |
| `sdd/process/Process-07-门控分层规范.md` | **门控分层规范**：L1/L2/L3 分层定义与各层组成、触发点、新检查归属规则、层间不重复、每层须可达 FAIL、与 `AGENTS.md` 分工 |
| `sdd/process/Process-08-测试运行产物与日志组织规范.md` | **测试运行产物与日志组织规范**：一次跑一个运行目录（`run.json`/`run.log`/`meta.json`）、权威跑与 `latest`、`--json-out` 必填、日志命名 `<任务号>-<用途>.log` / `check-<name>.log`、归档与搬迁边界、L1 门控 `check-run-artifacts`（A1–A3 + 存量 epoch 豁免） |
| `sdd/process/Process-09-测试组织规范.md` | **测试组织规范（生效，P6 定稿）**：`inst/arch/unit/tset` 四 scope、源码目录与根级 `tdd/*.yaml` 索引、生成物 scope→目录映射表 + `clean-tests`/`test-repro`、`tdd/tools` 收拢、平台、任务/L1/L2/L3/里程碑/回归运行门控、迁移分期（P1–P6 已完成） |

> **不设版本号**：`Process-0x` 属**工程过程规范**（可逆、单项目），不设 `x.y.z` 版本，亦不见于根 `README.md` 版本表。

## 仓库级文档

| 文件 | 内容 |
| --- | --- |
| `docs/repository-layout.md` | **仓库布局**：纳入版本控制的目录（含三分界）、一次性工作区 `.work/`、持久对象库 `.cache/` |
| `docs/fp-oracle-design.md` | **FP 独立 oracle 方案**（被 `contract-fp.md`、`sdd/data/fp_semantics.yaml` 引用） |
| `docs/core-implementation-tiers.md` | **核实现分层**：三型（`wuming` / `wuqing` / `wuxing`）定义、两条正交轴、平台映射、不变量（实现口径，非 ISA 规范） |
| `docs/core-wuming-cycle-model.md` | **wuming 核的指令周期模型**：分类周期表、逐册逐族、快路径 CPI、实测回填规则（实现口径，非 ISA 规范） |
| `docs/core-wuming-latency-and-fmax.md` | **wuming 评测与定频报告**：逐族「取指 / 执行 / 总拍」（Tiny/Vast 三取指路径）、50 MHz 标准流实测 Fmax 折算、20/40/50 MHz 建议、与旧周期表对照（实现口径，非 ISA 规范） |
| `docs/core-wuqing-cycle-model.md` | **wuqing 核的指令周期模型**：`WuqingTinyTraceConfig` RTL trace 实测口径、S5–S18 新结构重标与结构偏置、275 镜像/263 id 逐 id 实测、聚合 CPI、复测与同步规则、与 Minor 分层关系（实现口径，非 ISA 规范） |
| `docs/core-wuqing-microarch.md` | **wuqing 核的微架构规格**：五级流水线划分、DADAO 差异、Rocket 对应、与 Minor 参数同源表、结构判据与频率记录（周期模型见 `docs/core-wuqing-cycle-model.md`）（实现口径，非 ISA 规范） |
| `docs/gem5-minor-cycle-layering.md` | **gem5 Minor 周期表分层**：`wuming` / `minor` / `wuqing` 三层口径 + 机器生成的比值报告块（实现口径，非 ISA 规范） |
| `docs/execution-environment-tiers.md` | **执行环境分层**（Draft）：C 库 / syscall 接口 / 内核行为 / 平台四层的分工与选择、平台 × 能力矩阵、测试与基准矩阵（M7 快照，M14 后复审） |
| `idl/docs/trace-format.md` | **逐指令 trace 格式**：JSONL 记录字段、写回/异常口径、与 QEMU `-d cpu` 的比对与四类文档化等价、M20 Minor/wuqing 复用约定；样例 `idl/docs/trace-sample.jsonl` 由脚本生成 |
| `idl/docs/four-way.md` | **IDL 四方差分口径**：签名槽 + 退出码判据、平台集（L2 = IDL+QEMU）、`SYS_WRITE` 不可用回退口径、`[[case]]`/`[[pending]]` 清单集合断言 |

## 测试报告（`TestReports/`）

| 文件 | 内容 |
| --- | --- |
| `docs/TestReports/README.md` | 本目录约束：命名、收什么/不收什么、必备四项、禁止项 |
| `docs/TestReports/M11-三平台一致矩阵.md` | M11 跨引擎一致性矩阵快照（原 `tdd/parity/matrix-M11.md`） |
| `docs/TestReports/M11-三平台一致矩阵-凡例.md` | 该快照的口径、硬门与重生成方式（原 `tdd/parity/README.md`） |
| `docs/TestReports/M13-三平台差分-qemu-gem5.md` | M13 阶段性结论：Tiny hmon 一致性、长尾计时、差异清单 |
| `docs/TestReports/M13-三平台差分矩阵.md` | M13 三平台（qemu/gem5/chipyard）逐例差分矩阵快照；chipyard 列未就绪记 `N/A`，由已入库 JSON 重建 |
| `docs/TestReports/M13-FP-IEEE对齐审计.md` | `scope: fp` 全量 66 条逐条对齐 IEEE 754-2019：条文/三实现/结论/动作；52 行按附录 A 排版，偏离 4 行（gem5 quiet 比较 `NV`、`rootn(±0,2)`） |
| `docs/TestReports/M13-三平台差分-矩阵.md` | M13 收口冻结矩阵：整数 637 + FP 227 = 864 镜像三平台逐例一致、差异 0；含引擎 md5 与 `input commit` |
| `docs/TestReports/M14-K0-toolchain-gaps.md` | M14 K0 工具链缺口矩阵快照：8 行（归档/剥符号工具、`asm goto`、栈保护、数据伪指令、inline asm 约束、code model）逐行「声明 == 实测」+ 可消费规避法；`make check-linux-toolchain` 现场重跑 |
| `docs/TestReports/M20-语料判读结论.md` | M20 语料判读结论落档：ansibench `coremark` 用例环境不适用、`hint` 模型速度限制、libc-test dynamic `malloc-brk-fail` KNOWN-RED；每条含判定/依据/复评条件/关闭方式 |

## 历史与设计理念素材（`DDLN/`）

| 文件 | 内容 |
| --- | --- |
| `docs/DDLN/README.md` | DDLN 索引 |
| `docs/DDLN/DD-A001-发展历程--古法编程.md` | **DADAO 的发展历程**：0.1（2021）→ 0.4（2023）各版本更新；含本科毕设与课程致谢 |
| `docs/DDLN/DD-A002-发展历程--AI编程-0628.md` | **DADAO-0628**：用 AI Agent 从零实现软件栈；四路 ISA 验证链；与前身 `gxt/DADAO` 的关系 |
| `docs/DDLN/DD-B001-大道至简--设计理念.md` | **设计理念 TAO**：设计顺序与 DRY；指令系统设计；寄存器设计 |
