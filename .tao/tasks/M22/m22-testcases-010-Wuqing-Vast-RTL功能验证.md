# m22-testcases-010: Wuqing Vast RTL 功能验证（QEMU/gem5 对拍）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-chipyard-023`、`m22-chipyard-024` 均已合入 master（Wuqing Vast core + `WuqingVastConfig`/唯一 `WuqingVastFPGAConfig` + 50MHz bit `a0d2203e…`）
**可并行分片**：是（仅测试驱动/用例/tdd 数据与验证脚本，和 024 的 chipyard config/综合文件不相交；若需改 `run_arch`/驱动公共入口须串行协调）
**预估**：8–16 h
**档位**：大改（RTL 功能验证/用例，复核 ≤60 min）
**状态**：待开始
**派发条件**：无

## 背景

- Wuqing 已在 Kaiwu-Tiny 上通过 M21 验证；Vast 范围新增 VM/PTW/TLB/cache、Gewu cfx Vast 面、S 态/U 态/异步中断、PA RAM/DDR、semihost 等，Tiny 测试不能覆盖。
- 共享 Gewu 模块（GewuPtw/Cache/Pmem/Time/File）已在 Wuming Vast 通过逐 cfx 验证（M22 007–009、021/022/003）；Wuqing 需验证自己在 Vast 配置下通过同一 Gewu 接口与 QEMU/gem5 语义一致，重点抓 Wuqing 流水线与 Vast 存储/异常/异步边界的组合缺陷。
- 本任务只做 **RTL/chipyard 仿真功能验证**（必要时补板级单例由 024/005 的 bit 承接）；不改 Linux 镜像/应用，不新增 Gewu 语义。
- 当前 master 已合入 023/024：`WuqingVastConfig`（sim）与唯一 `WuqingVastFPGAConfig`（50MHz bit md5 `a0d2203e7f7ed5f6fcdc307007f36eed`/payload `befe1d0d37d7`，50MHz 核组 WNS +1.925/全设计 +0.126）可用；`chipyard_engine.loadmem_plusarg` 已识别 `WuqingVast*`，`run_arch` 支持 `--chipyard-config WuqingVastConfig`（缺省仍 `WumingVastConfig`）；测试入口/驱动既有 carrier 可复用，具体交接见 023/024 任务书完成区。

## 目标

1. **Vast 代表集**：用 `WuqingVastConfig`（023/024 提供，必要时兼容 `run_arch`/chipyard driver 选择）运行 Vast 核心用例，至少覆盖：
   - ISA/`tdd/inst` 代表集（含分支/访存/异常/大端/对齐/FPU/RA/RAS）；
   - `tdd/arch` 的 Vast 相关 cfx：`cfx0 umon`、`cfx2 smon`、`cfx3 hmon`、`cfx4 ptw`（TLB/PTW/A-D/PTWFAULT）、`cfx5 cache`（64 KiB I/D、VIPT、TrueLRU、clean/invalidate/flush all/单行/区间）、`cfx15 hart`（lr/sc/异步定时器）、`cfx32 pmem`（DMA 与 D-cache 维护）、`cfx62 time` 等已有 Vast 用例的 Wuqing 适配；
   - Vast 启动链/权限：`power→hmon→smon`、S/U/H 模式转换、`cfx_ptw`/`cfx_cache` supv 权限、`cfx_pmem`/`cfx_blk`（按当前 RTL 实现范围）；
   - Wuqing 特定风险：异步中断入口 `intr.valid/ack`/`runMode/curCfx` 时序（003 的共享 GewuFile 修复在 Wuqing 侧的效果）、I/D cache + PTW 协同、MEM 单次/迭代器与 cache/PTW 异常边界、cfx2rd/cfx2rc 仲裁、semihost trap。
2. **跨平台一致性**：同一 Wuqing Vast 用例/镜像在 QEMU、gem5（如适用）、chipyard Wuqing Vast 上逐槽签名/输出/退出码一致；已知差异按既有 `KNOWN-DIFF`/GAP 口径登记，不得用 Wuqing 单独期望自证。
3. **测试入口/测试资产**：如现有 `run_arch`/driver 仅绑定 Wuming/Tiny Wuqing，按最小改动增加 Wuqing Vast config/核心选择与驱动；新增/修改用例沿 `tdd/arch`/`tdd/inst`/`tdd/unit/host` 现有结构，几何/参数期望独立从契约/规格派生，不复制 Wuming 结果；必要文档索引/`arch.yaml`/README 同步。
4. **失败处理与可达 FAIL**：发现 Wuqing Vast RTL 缺陷时保留命令/日志/退出码，能最小修复的在本任务修复并回归（涉及共享 Gewu 语义/接口改动转 023/停下请示）；至少一路可达 FAIL 注入（例如故意破坏期望/禁用 cache/PTW 路径）证明判据有效，`cp`+md5 还原后绿。
5. **证据/门控**：运行期证据目录内 `run.sh`（列出用例清单、逐条 rc、失败摘要、注入、门控）；9 门控+manifests rc=0；完成区 ≤30 行、不写运行期路径；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. Wuqing Vast 代表集逐类 PASS/失败记录（QEMU/chipyard 对照；用例总数、关键槽/签名、rc）。
2. `tdd/inst` 代表例、Vast arch cfx 组、启动链/权限/异步中断重点项结果；Tiny Wuqing 回归（若改公共驱动/入口）。
3. 可达 FAIL 注入证据（红→`cp`+md5 还原→绿）。
4. 门控/清单/文档更新 rc=0；完成区≤30 行、无运行期路径、不提交 git；变更集对账与给 024/005 的遗留/风险说明。

## 约束

- 独立 worktree；不修改共享 `sdd/spec`/`sdd/contracts` 语义与版本；chipyard 若需改配置/补丁须与 023/024 协调（优先只改 chipyard 私有源并 `make_patch` 或由 023/024 提供；不提交 git）。
- 新文件/用例落点沿现有 `tdd/arch/`、`tdd/inst/`、`tdd/unit/host/`、`hdl/tools/chipyard/`；临时目录 `/tmp/opencode/m22-testcases-010/`；完成区不写运行期路径。
- 不手改期望以凑绿；失败保留现场并继续推进（修/绕/有据重试 ≤3 次），语义争议停下写待裁定。

## 待裁定

- 若发现 Wuqing Vast 与规范/QEMU/gem5 的语义缺口（非实现缺陷），保留最小复现停下请示，不自行改 spec/contract。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
