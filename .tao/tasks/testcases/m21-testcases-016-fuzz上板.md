# m21-testcases-016: fuzz 上板（Genesys2 + TSI）

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-015`（RTL 腿）、`m21-fpga-001`（wuqing 上板 + tests/inst；板锁/装载链）
**可并行分片**：否（板是共享资源；生成器/板腿单写者）
**预估**：6–8 h（含板测批跑）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地 + Genesys2 板

## 背景

fuzz 目前只有四条**仿真/模拟**腿：IDL、QEMU、gem5（SE timing）、RTL（Verilator）。
上板只跑了 `tests/inst` 275（`m21-fpga-001`），**fuzz 的随机镜像从未上板**。

可行性：
- fuzz 镜像已是 Tiny ELF（`inst_sweep.assemble`，sim 链接脚本），数据区/签名/退出块与板上布局同源（`tests/ee-tiny/runtime.yaml`：entry `0xffffff002000`、signature `0x1000`、exit `0x30`）；
- 板级装载链已有：`tests/unit/host/board_inst_run.py`（board 链接脚本 + objcopy payload + TSI 装载）+ `board_common` 的板锁/重试；
- 需要补的是生成器的 **board 目标**（board=True 链接脚本、payload）与一条 `legs/board.py`。

## 范围

1. `tests/fuzz/layout.py`/`manifest.py`：新增 `target=board`（board 链接脚本、payload 产出、地址/窗口校验与 sim 版一致）。
2. `tests/fuzz/legs/board.py`：复用 `board_inst_run` 的装载/读回（签名 + `EXIT_BLOCK`），`run.py --engine board`；板锁沿用 `.dadao/board.lock`。
3. 先主线随机流（30 例）与 IDL/QEMU 签名/退出码对照；trap-mode 若板上语义不同（hmon 路径），显式登记或后置。

## 验收

- 30 例上板 PASS：签名、`EXIT_BLOCK`、退出码与 IDL/QEMU 对照一致（签名逐字节；`EXIT_BLOCK` reason/code 同）。
- 注入：翻签名 1 字节 ⇒ FAIL；`cp`+md5 还原 ⇒ 回绿。
- 板锁：与 `m21-fpga-001` 同一 inode；编程前 `ps` 检查；失败重烧 ≤3 次。
- 只改 `tests/fuzz/**` + 任务书（必要时 `tests/unit/host/board_inst_run.py` 的薄扩展，需在完成区披露）；不改 RTL/`spec/`/`contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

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
