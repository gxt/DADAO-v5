# m21-testcases-012: 随机差分——trap-mode（异常定向触发）

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-009`、`010`
**可并行分片**：是（与 011/013 文件不交，但同目录需注意）
**预估**：8–12 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

主线随机流不触发异常（调研 §4.3：UNDI/IALIGN/RASOF/RASUF 是孤儿）。trap-mode 用**定向构造**覆盖 ILLI/MALIGN/IALIGN/UNDI/RASOF/RASUF，并验证“异常后继续执行”与 E2 归并口径。

## 范围

1. `tests/fuzz/gen.py` 增 trap-mode：每类异常按调研 §4.3 的触发条件构造（SBZ 非零、错位地址、`pc+2` 跳转、保留编码、RAS 过深/过浅）。
2. 异常后继续：handler 返回后继续执行后续随机流（保证现场可恢复）。
3. E2 归并：异常对象（`cause/info/ip/regs`）按 `trace-format.md` 投影，IDL↔QEMU 逐字段比。

## 验收

1. 六类异常各 ≥10 例，IDL↔QEMU 异常对象逐字段一致；异常后继续的后续指令 trace 一致。
2. 注入：关掉某一类触发（如 IALIGN 的 `pc+2`）⇒ 覆盖断言 FAIL；`cp`+md5 还原回绿。
3. 覆盖报表给出每类实际触发数（现场派生）。
4. 只改 `tests/fuzz/`；不改 `spec/`/`contracts/`；不提交/不 push；完成区 ≤30、无运行期路径。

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
