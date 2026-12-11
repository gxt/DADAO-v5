# m21-testcases-009: 随机差分——固定槽位布局 + `swym 0` 收缩

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-008`
**可并行分片**：否（`layout.py`/`shrink.py` 单写者）
**预估**：6–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

调研 §5 的方案：一条随机程序 = 固定布局镜像（每条指令一个 4 B 槽，`ENTRY+4*i`），prologue 置寄存器/数据区，主体随机流，epilogue 写结果缓冲 + 退出码；收缩 = 槽替换为 `swym 0`（地址不变、无副作用），delta-debugging。生成物只落运行期证据，`tests/fuzz/` 只存代码/种子。

## 范围

1. `tests/fuzz/layout.py`：槽位、prologue/epilogue、数据区与结果缓冲布局；按 `tests/ee-tiny/runtime.yaml` 与 `contracts/machine.yaml` 计算**数据上界**（256 KiB RAM 窗口内），地址全绝对常量。
2. `tests/fuzz/manifest.py`：种子 → 镜像/清单/哈希（JSON）；落运行期证据目录。
3. `tests/fuzz/shrink.py`：`swym 0` 槽替换 + 标准 delta-debugging（按块/单条、自后向前），判据由调用方传入（trace 是否仍发散）。
4. 冒烟：生成 10 个镜像，QEMU 能跑完并给出退出码（不比对语义，先证明布局可执行）。

## 验收

1. 10/10 镜像在 QEMU 上正常退出（退出码 = 例号哈希，可复现）。
2. 收缩：对一个**人造发散**用例（改一条指令的期望 trace）能缩到最小槽；给出收缩前后长度与槽号。
3. 注入：关闭收缩/改 `swym` 槽号 ⇒ 断言 FAIL；`cp`+md5 还原回绿。
4. 不写 `.S`/`.yaml` 到 `tests/inst/`；生成物只落运行期目录；不改 `spec/`/`contracts/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径。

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
