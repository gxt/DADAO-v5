# m21-chipyard-043: 拆分 wuqing config 到独立文件（隔离 M22 Vast 改动）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-036`（`idSecondCycle = true` 的来源）、`m21-chipyard-039`（当前 master 上该行由 039 恢复）
**可并行分片**：否（`DadaoConfigs.scala` 单写者；须在 039 合入后开工）
**预估**：4–6 h（含 `make verilog` 两配置 + 275/40 回归）
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树）

## 背景

wuqing 只做 Kaiwu-Tiny，但它的三类 config（`WuqingTinyBaseConfig`/`WuqingTinyTraceConfig`/`WuqingTinyFPGAConfig`）和 wuqing 专用 fragment（如 `WithDadaoFPGA50MHz`）都挂在 `generators/chipyard/src/main/scala/config/DadaoConfigs.scala` 里，与 M22 的 Vast/LLC/PA-RAM 配置**共享同一个上游文件**。M22 的改动因此会整文件覆盖到 wuqing 的行（已发生两次：`idSecondCycle = true` 丢失、M21 changelog 段丢失）。

## 目标

把 **wuqing 专属**的 config/fragment 从 `DadaoConfigs.scala` 原样移到新文件：

```
generators/chipyard/src/main/scala/config/WuqingConfigs.scala
```

- 类名、参数、注释**逐字不变**（外部按类名引用，不能改名）；
- `DadaoConfigs.scala` 只留 wuming/Tiny/Vast 与公共 fragment；
- 新增补丁文件（`components/chipyard/patches/generators/chipyard/src/main/scala/config/WuqingConfigs.scala.patch`），`series` 登记，`changelog.md` 追加一条；
- **`WuqingTinyBaseConfig` 必须显式含 `idSecondCycle = true`**（以 `489535aa1` 的 036 原文为准；039 在 master 上恢复的同一行）。

## 验收

1. `make verilog CONFIG=WuqingTinyTraceConfig` 与 `CONFIG=WuqingTinyFPGAConfig` 均 rc=0（类名可解析、elaboration 参数打印 `idSecondCycle=true`）。
2. 275/275 签名槽 + trace 40/40；周期与 039 一致（同镜像，275/275 拍数相等）。
3. `components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch` 中不再含 `WuqingTiny*`/`WithDadaoFPGA50MHz`；新补丁文件含全部 wuqing config。
4. `check-patch-tree`（私有树）0 problem、`--source-state` base+1 clean content=OK；`check-component-changelog`、`check-index-blobs`、`check-manifests-guard` 全 rc=0。
5. 注入：从新文件删一个 wuqing config ⇒ `make verilog` 解析失败（可达 FAIL）；`cp`+md5 还原回绿。
6. 只改 `components/chipyard/{patches/**,series,changelog.md}` + 任务书；不改 RTL 语义、不改 `spec/`/`contracts/`/`.tao/contracts/`；不提交/不 push。
7. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
