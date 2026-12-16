# m24-chipyard-002: WuqingMdu FP 加减乘等待误用 fpDivLatency（待裁定）

**模块**：chipyard
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（`hdl/chipyard/patches/**` 单写者）
**预估**：待裁（A 方案含 RTL 改动/重建/275 镜像重标，预估 6–12 h；B 方案仅文档口径，预估 1–2 h）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（chipyard 私有源树）

## 背景

来源：`m21-chipyard-062` 归档任务书「待裁定」与「遗留问题」；证据与代码位置如下：

- `hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingMdu.scala.patch` 的 `fpWait`：非浅层、非 FMA 的 FP 操作取 `fpLat = Mux(ib.isFo, fpDivFo, fpDivFt)`；`fpAddMulLatency = 9` 仅声明、未参与等待计数（各 FP 加减乘与 `ftdiv`/`fodiv` 同等待）。
- 实测证据（最终 275 镜像 `WuqingTinyTraceConfig`，见 `docs/core-wuqing-cycle-model.md` §2.5）：`ftadd`/`ftsub`/`ftmul` `first_write` 最小 34（中位 36，n=25/18/15）；`foadd`/`fosub`/`fomul` 最小 63（中位 65，n=26/18/15）；与 `ftdiv`/`fodiv` 同值；wuming 模型 B4 的 FP 加减乘为 7。

## 用户裁定（2026-12-16）

**选 A：修 RTL。** `WuqingMdu` 的 FP 加减乘 `fpWait` 改走独立加法/乘法等待参数 `fpAddMulLatency`（不再误用 `fpDivLatency`；FMA 保持 `fmaLatency`，DIV/ROOT/REM 保持 `fpDivLatency`，浅层 FP 操作保持 `fpShallowLat`）；不改功能数据通路/运算本身。

`fpAddMulLatency` 的预期值需核定：当前源码声明 `9`，`docs/core-wuming-cycle-model.md` §3 B4 的 wuming 参考值为 7，且 wuqing WB 结果队列实测偏置为 +2；由实现按 RTL 结构/重标实测核定最终取值并在完成区记录依据（不得从 gem5/QEMU 反填）。

改后重跑 `WuqingTinyTraceConfig` 275 镜像重标，同步 `docs/core-wuqing-cycle-model.md` §2/§2.5/§3/附录 与 `docs/core-wuqing-microarch.md` §1.3/§7（含删除「FP 加减乘等待走 fpDivLatency」旧偏差说明），chipyard 补丁走私有树 `private_source.sh` → `make_patch` 重导出、重建，补 275 镜像功能签名不变（只改等待拍数）与注入/还原证据。

## 目标 / 范围（按用户裁定分支执行）

1. 按选定分支改 RTL 或文档/口径；不得从 gem5/QEMU 反填周期。
2. 不改 `sdd/spec/`、`sdd/contracts/` 语义/版本号。
3. 若改 RTL：补丁经私有树修改 + `make_patch` 重导出；`check-patch-tree` chipyard 段 0 problem；重建 `WuqingTinyTraceConfig` 与 275 镜像重标（记录样本/中位/最小）；同步周期模型册与微架构册；注入反例 + `cp`+md5 还原回绿。
4. 若选 B：仅更新 `docs/core-wuqing-cycle-model.md` §2.5/相关偏差说明与 `docs/core-wuqing-microarch.md` 口径（不含新数字/不造事实），跑文档/知识门控。
5. 证据脚本落运行期证据目录 `run.sh`：正例 rc=0、反例可达 FAIL、`cp`+md5 还原、变更集 = 未提交 ∪ `$BASE..HEAD`、主工作树 rc=2。

## 验收标准（按选定分支）

- A：RTL 补丁重导出、`check-patch-tree` 0 problem、重建与 275 镜像重标完成、文档同步、注入/还原绿、相关门控 rc=0。
- B：文档修改与实测证据一致、`check-knowledge-refs`/`check-task-number-refs`/`check-dirs`/`check-manifests-guard` rc=0、`make check` 记录基线红归因。
- 均：完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 `hdl/chipyard/**` 与/或 `docs/core-wuqing-*.md` + 本任务书；不改 `sdd/spec/`、`sdd/contracts/`；不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 共享源树只读；chipyard 补丁必须 `make_patch` 导出，不手改。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
