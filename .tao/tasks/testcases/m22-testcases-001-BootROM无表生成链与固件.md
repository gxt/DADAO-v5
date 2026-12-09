# m22-testcases-001: BootROM 无表生成链与 power/hmon/smon 固件

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-spec-001`（已验证；`spec/Kaiwu §6.1/§6.2` 已改为无表 + 构建期段常量）、`ADR-0043` rev. 2026-12-09
**可并行分片**：否（生成链 + 固件 + 三平台镜像，单写者）
**预估**：8–16 h
**档位**：大改（boot 链 + 固件 + 跨平台，复核 ≤60 min）
**状态**：待开始
**派发条件**：无（spec-001 已定稿）

## 背景

`m22-spec-001` 已删除 image index table：Tiny/Vast 的 BootROM 镜像改为 **power + hmon（+ Vast smon）flat 段、8 字节对齐顺序拼接**，每段实际偏移/大小由构建器计算并写入加载代码（`--defsym`/常量头），运行期不解析表。

本任务把 spec 契约落到生成链、固件与三平台镜像；并清掉 spec 变更留下的下游旧引用（reviewer finding 4）。历史任务书（`m20-chipyard-004/005` 等）不改写。

## 目标

1. **生成器** `tools/testcases/arch/build_step5_bootrom.py`：
   - 删除 `TABLE_OFF=0xE000`、表头/表项校验、`--check-hex` 的表期望；
   - 用 `objcopy`（或等价）把 power/hmon/smon ELF 转 flat binary；按 8 字节对齐顺序拼接；
   - 两遍计算：先链 power 得大小 → `--defsym HMON_OFF/HMON_SIZE` 重链 power；Vast 同理给 hmon 注入 `SMON_OFF/SMON_SIZE`；
   - 输出 Tiny/Vast 镜像（`bootrom.*.hex/.img`）与段常量头（或等价注入物）。
2. **固件**：`tests/ee-vast/power_vast.S`、Tiny 的 power、`tests/ee-vast/hmon_k0_vast.S`、`smon_vast.S` 去掉表读取/校验；按构建期常量搬 hmon/smon；保留 hmon 窗口的 `VERSION`（`+0x0000`）/`MAILBOX`（`+0x0100`）放核轮询（FPGA 用）。
3. **三平台镜像**：QEMU/gem5/chipyard 消费新镜像；`--check-hex`、`arch` 探针、BootROM 校验脚本同步。
4. **下游旧引用**：修 `tests/**`、`components/**`、`tools/**`、`idl/tools/idl_exec.py` 中对 `spec/Kaiwu §6.1`/`0xE000`/`0x1F00` 的旧引用（finding 4）；历史任务书不改。
5. 8 字节对齐、段大小/偏移与固件常量**现场对账**；hmon 段容量断言（Tiny ≤3 KiB，Vast 按新布局）保留。

## 验收（逐条贴真实 rc/输出）

1. 生成器跑通：Tiny/Vast 镜像生成 rc=0；每段偏移/大小与镜像实际字节现场比对一致（8 字节对齐）；`--check-hex` 无表版本 PASS。
2. 固件：power 搬 hmon、hmon 搬 smon 的常量与镜像一致；三平台启动（QEMU/gem5/chipyard）到预期移交点；`arch` 代表集 PASS。
3. **可达 FAIL ≥2 路**：① 故意把 `HMON_OFF` 改错 ⇒ 启动失败/签名不符；② 去掉 8 字节对齐 ⇒ 构建器断言红。
4. 下游旧引用：`grep -rn "0xE000\|0x1F00\|image index table"` 在 `tests/**`/`components/**`/`tools/**`/`idl/**` 只剩历史任务书/归档（列出白名单）；非历史命中 0。
5. 门控：`check-patch-tree`（相关组件段 0 problem）、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` 真实 rc=0。
6. 不提交 git；完成区 ≤30 行；不写运行期路径；数字现场派生。

## 约束

- 独立 `git worktree`（分支 = 任务号）；`components/chipyard` 用 `private_source.sh chipyard m22-testcases-001` 私有树；补丁只由私有树 `make_patch` 导出。
- 不改 `spec/`/ADR（已定稿）；不改历史任务书/归档。
- 不接板；板上冒烟留给平台任务。
- 与 `m22-fpga-001` 的 `power_vast.S` 候选改动**不合并**：本任务以 master 为基线，fpga-001 的该文件候选由本任务接管（收尾时在完成区说明）。

## 待裁定

- 段常量注入用 `--defsym` 还是生成 `.inc`/头文件：默认 `--defsym`，若 objcopy/链接器限制则改用生成头，写完成区。
- Vast smon 是否仍由 hmon 搬移（spec-001 默认是）；若改 power 直搬，先写待裁定。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
