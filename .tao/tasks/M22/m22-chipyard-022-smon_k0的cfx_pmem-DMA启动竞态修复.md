# m22-chipyard-022: `smon_k0` 的 `cfx_pmem` DMA 启动竞态修复

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-linux-001`、`m22-linux-002`、`m22-chipyard-021` 已合入 master；关联 `ISS-m22-001`
**可并行分片**：否（BootROM 固件 + 综合 + 板上单写者）
**预估**：4–8 h
**档位**：大改（固件/BootROM + 50 MHz bit + 板上，复核 ≤90 min）
**状态**：待开始
**派发条件**：无

## 背景

- `m22-linux-002` 完成 Linux marker/semihost 板上验证时发现既有 `tdd/ee-vast/smon_k0_vast.S` 的 `cfx_pmem` DMA 使用存在 START 竞态：每次 START 前未清 sticky `DONE`/`ERROR`，且只等 `BUSY=0`；板上多轮 k0 启动约 3/40 次在进内核前以固定码 `0xC5` 退出（重试可通过）。该频次目前只有口头记录，运行期证据目录无原始抽样日志（reviewer F5）。
- 影响：Linux 启动链（`power → hmon_k0 → smon_k0 → kernel`）及后续 `m22-linux-003`/`004` 的板级重复启动稳定性；属于 BootROM 固件缺陷，需重建 BootROM 与 50 MHz bit，单独立项。
- 规范依据：`sdd/spec/DADAO-12 §4.8` / `contract-see` 的 `cfx_pmem` DMA 状态语义；`cfx_pmem` `STATUS` 的 `BUSY`/`DONE`/`ERROR` 是 sticky/W1C，START 前若有残留状态须按规范清；完成后按 DONE/ERROR 判完成而非只看 BUSY。`smon_k0_vast.S` 里建页表 DMA（`smon` 多处分块 8 KiB 拷贝/读回）及 `hmon_k0` 相关路径需逐处检查。

## 目标

1. **复现并留证**：在当前 master（含 021/002 的 RTL/BootROM）用板级 k0 marker（`board_vast_linux.py marker` 或等价最小启动）重复足够多次（建议 ≥60 次或直到稳定复现），保留原始 attempt/log（包括 `0xC5`/失败计数、分母、bit md5）；记录修复前频率。若当前环境无法复现，也须用可构造的 stale-status/提前 BUSY 场景做独立反例证明判据有效。
2. **修复 `smon_k0_vast.S`**：按 `cfx_pmem` 规范在每个 DMA START 前正确处理 sticky `DONE`/`ERROR`（清/置位方式按契约与 RTL 实现），START 后等待 `DONE` 或 `ERROR`（并确认 `BUSY=0`），错误码路径与现有 `0xC5` 失败语义保持；检查 `hmon_k0`/`smon_k0` 及测试构建器中的所有 `cfx_pmem` DMA 使用点，避免同源竞态；不改变 Linux ABI/bootinfo/PTE 语义。
3. **BootROM/补丁链**：`make build-bootrom` rc=0；`bootrom.vast.linux.fpga.hex` 及其 chipyard 补丁资源（`bootrom.vast.linux.fpga.hex.patch` 等）按组件补丁流程重导出（`make_patch`），`check-patch-tree`/`--source-state` 通过；同步 `firmware/README.md`/`tdd/ee-vast/README.md` 若涉及。
4. **测试/门控**：BootROM 检查（`check_vast_linux_bootrom` 等）覆盖新等待逻辑；板上修复前后对比；至少一路可达 FAIL（例如恢复只等 BUSY/不清 sticky 的旧等待 ⇒ 复现失败或注入测试红；`cp`+md5 还原后绿）；重复启动统计；不改 guest ABI/semihost 服务。
5. **新 50 MHz bit 与板上回归**：用唯一 `WumingVastFPGAConfig`（Linux BootROM）重建 50 MHz bit（`--node server208` 或空闲节点、`--route-dir RuntimeOptimized`），记录 WNS/TNS/资源/bit md5/payload；同一 bit 板上跑 Linux marker 重复样本 + `semihost-vast` 脚本/交互回归 + cfx5 22 槽 + registry 14 例；通过即接受 50 MHz；失败留现场。
6. **证据/文档**：运行期证据目录内 `run.sh`（bootrom 构建、重复启动统计、bit 绑定、板上、门控、注入）；更新相关文档/changelog；完成区 ≤30 行、不写运行期路径；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. 修复前复现统计（尝试数/失败数/样本日志/0xC5）与修复后同样样本（如 ≥60 次）0 次 0xC5 或明确统计对比；无法复现时给反例注入证明。
2. BootROM 构建/检查 rc=0；`smon_k0_vast.S` 的 DMA 等待逻辑与规范字段对照；相关补丁树/清单/索引门控 rc=0。
3. 新 50MHz bit：EXIT/FLOW_OK、50 MHz 核组/全设计 WNS/TNS/资源、bit md5/payload/大小；板上同 bit marker + semihost + cfx5 + registry 回归结果。
4. 可达 FAIL 至少一路（注入→红→`cp`+md5 还原→绿）。
5. 门控 9 项 + manifests + 相关测试 rc=0；完成区 ≤30 行、不写运行期路径；不提交 git。

## 约束

- 独立 worktree；chipyard 补丁用 `tools/infra/private_source.sh chipyard m22-chipyard-022` + `make_patch`；固件源文件 `tdd/ee-vast/` 直接改；不提交 git。
- 不改 `sdd/spec`/`sdd/contracts` 语义与版本号；不改 kernel/app semihosting ABI、L1 cache、LLC/coherence 配置（021 已定）；不新增第二 FPGA config。
- 板级按 `Process-07`：JTAG 烧录可远程自动，上下电/拔插/复位须用户确认；Board 锁；server208/fire 与其他任务串行。
- 临时目录 `/tmp/opencode/m22-chipyard-022/`；新文件落点沿现有 `tdd/ee-vast/`、`tdd/unit/host/`；完成区不写运行期路径。
- 若 50 MHz/资源不可接受或重复启动仍有其他失败模式，保留现场停下报告（不自行降频/改容量）。

## 待裁定

- 无（按 `DADAO-12 §4.8`/`contract-see` 现有语义修；若发现规范缺口停下记录）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
