# m21-chipyard-028: wuqing 前端 F1/F2/IBuf + ID（译码/操作数读/冒险）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-027`（generator 骨架 + 参数面）
**可并行分片**：否（`WuqingCore` 单写者，前端是 029 的前置）
**预估**：24–40 h（粗估；译码 + 立即数 + 四组读口是规格认定最重级）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树）

## 背景

`docs/core-wuqing-microarch.md` §2.1–2.4 定义 F1/F2/IBuf/ID 四级；§3 差异清单 W1（四组 2R1W/1R1W 读口）、W5（IP=当前指令）、W6（大端取指）、W7（立即数分片拼装）、W8（RAS 架构状态，`ra0` 合成读出）、W12（`cfx2rd` Gewu 组合读）。本件实现取指到译码 + 操作数读 + 冒险检查，是整条流水线的**最重组合锥**（§6.2 的 ID 切段点）。

## 范围

1. **F1（fetch1）**：持 `ip`，每拍向 SRAM 主存发 1 个 `beatBytes=8` 取指请求，填 `fetchBeats=8` 深取指缓冲；`f1_exc`（总线错 / `ip[1:0]≠0` ⇒ IALIGN）；`flush_all` 清 FIFO。
2. **F2（fetch2）**：从取指缓冲取队头 beat，按 `f1_ip[2:0]` 选 32 位指令字并**大端重排**（`bits[31:24]` 在最低地址）；4 字节对齐检查。
3. **IBuf**：吸收取指抖动，向 ID 每拍供 1 条（`issueWidth=1`）。
4. **ID（decode）**：
   - 译码：`opc` + `opx` → 控制包 `ctrl`（ALU 操作码/位宽/符号/条件码/目的组与目的数/写使能/访存尺寸/控制转移/cfx 类别）；
   - 立即数拼装：`imms12`/`imms18`/`immu18`/`imms24`/`immu6`/`immu16`（6 位分片重组 + 左移 2）；
   - 四组寄存器读：`rd`/`rb`/`rf` 2R1W、`ra` 1R1W + 特殊 0 号旁路（`rd0`=0、`rb0`=**`id_ip`**、`rf0`=FCSR、`ra0`=`RACNT‖MRPTR` 合成）；
   - Gewu 组合读（`cfx2rd`，`ADR-0053` D3）；
   - 冒险检测：**scoreboard 查询端口 + busy 恒 0 的桩**（030 替换为真 scoreboard，端口签名不变）+ WB→ID 前推（§5.1）。

## 接口规范

- 输入：`docs/core-wuqing-microarch.md` §2.1–2.4/§3 W1/W5–W8/W12/§5.1、`contracts/opcodes.yaml`（263 id 译码）、`spec/SimRISC-00`（立即数/寄存器组/`rb0`）、`ADR-0053`（Gewu IO）。
- 输出：`generators/dadao-wuqing/src/main/scala/wuqing/{Frontend.scala,Decode.scala,RegFile.scala}.patch`（或等价拆分）。
- 约束：只结构参考 Rocket/wuming，不复制代码；不改 `spec/`、`contracts/`、`.tao/contracts/`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 取指能从 SRAM 读到指令字且**大端**正确（定向镜像 `pc`/`insn` 对照）；`ip[1:0]≠0` 触发 IALIGN。断言固化在运行期证据目录 `run.sh`（现场计数、主工作树执行拒绝 rc=2、注入段）。
2. 译码 263 id 全对——**新建 wuqing 译码断言**（对照 `contracts/opcodes.yaml`，形态参考 `tools/chipyard/check_decode_bitmap.py`，不依赖 `check_decode.py`）。
3. 立即数拼装正确（各分片 + 左移 2，定向例）。
4. 四组读口 + 特殊 0 号正确（`rd0`=0、`rb0`=`id_ip` 随流水携带、`rf0`=FCSR、`ra0` 合成）。
5. Gewu 组合读（`cfx2rd`）能读回 cfx 寄存器。
6. 验收引用 `m21-chipyard-027` 已建的 **`WuqingTinyConfig` Verilator harness**（不重复归件）；§7 参数（`Stages`/`earlyMemIssue` 等）按 027 参数面取值、**不硬编码**。
7. **注入**：译码错一 id / 立即数拼装错一位 ⇒ 断言 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/chipyard/{patches/**,series,changelog.md}`（+ 本任务书）；新增/修改补丁必须登记 `components/chipyard/series`、追加 `components/chipyard/changelog.md`；私有 chipyard 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：ID 是否现在就按 §6.2 预留 `idSecondCycle`（第二拍读第三源 / 译码切段），还是先单拍实现、超预算再切——建议先单拍、032 时序收敛时按 WNS 决定。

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
