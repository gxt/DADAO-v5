# m24-spec-001: Vast semihost 内部邮箱登记入 Kaiwu 规范

**模块**：spec
**项目里程碑**：M24
**依赖**：`m24-infra-014`
**可并行分片**：否（改 `sdd/spec/Kaiwu-测试机运行环境.md`）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

Vast FPGA semihosting 实现层（宿主 `hdl/host` 与 FPGA `hdl/board-genesys2/dpi_stubs.sv`）使用 hmon mode SRAM `+0x1800` 起 5 个 64 位字（REQ/OP/ARG/RESULT/ACK，占 `0x1800–0x1827`）作内部邮箱；guest ABI 仍走 `trap cfx_hmon`，guest 不可见。`sdd/spec/Kaiwu-测试机运行环境.md` 的 Vast mode SRAM 布局表仍把 `0x1800–0x1FFF` 写成保留（全零），属实现层偏离（原 `ISS-m22-002`）。用户 2026-12-18 裁定：**接受现状并补规范，版本号不升**。

## 目标 / 范围

1. 核对实现层邮箱的真实布局与语义：`hdl/host/dadao_semi.h`、`hdl/host/dadao_tsi_host.cc`、`hdl/board-genesys2/dpi_stubs.sv`、相关固件/文档中的偏移、字数、写序与使用范围（仅 Vast FPGA semihost，还是 QEMU/gem5/chipyard 仿真也使用；hmon/smon/umon 是否各一份）。
2. 更新 `sdd/spec/Kaiwu-测试机运行环境.md` 的 Vast 64 KiB mode SRAM / umon 保留区布局表与说明：将 `0x1800–0x1827` 登记为 Vast FPGA semihost 内部邮箱（5×64 位内部握手字：REQ/OP/ARG/RESULT/ACK；host↔FPGA 引擎经 TSI；实现层专用、guest 不可见、guest ABI 不变），剩余 `0x1828–0x1FFF` 保留全零；若实现仅 hmon 使用，明确仅 hmon 侧，其他 mode 保持保留。同步该节涉及 `SIGNATURE + 0x800 = +0x1800` 后面「保留区」的措辞，避免自相矛盾。
3. 在该册变更记录补一条 2026-12-18 的事实记录（内容改、版本号不升，按用户裁定）；不升级版本号。
4. 扫描/清理本文件内可能残留的 `M<nn>` 历史提及（与依赖任务口径一致；若依赖任务已清则无残留）。
5. 验证：`sdd/spec/` 相关门控（`check-spec-*`、`check-spec-cite-targets`、`check-spec-purity` 等 Makefile 目标）与 `check-knowledge-refs`、`check-dirs` rc=0；差异只涉及本册与任务书。

## 验收标准

1. 规范布局表/正文准确反映实现层邮箱偏移、字数与作用范围，且与实现源码一致（给出源码/行级引用作为自审证据）；其余保留范围与 `ENTRY` 起点不变。
2. 版本号未升、无合约文件改动、无 RTL/BootROM/固件改动；变更记录已加一条。
3. 门控全 rc=0；无运行期/宿主路径；完成区 ≤30 行；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。
4. 如核对发现测试侧 `ENV_PERM_SAVE` 与邮箱同偏移存在实际冲突，在任务书「新发现/坑」如实披露并给出证据，不擅自改测试或实现。

## 约束

- 只改 `sdd/spec/Kaiwu-测试机运行环境.md` + 本任务书；不改合约、不改版本号、不改实现；不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

（待填写）

## 审阅记录

（待填写）
