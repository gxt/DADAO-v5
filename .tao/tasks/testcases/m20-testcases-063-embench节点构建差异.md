# m20-testcases-063: embench 在 ics 节点比主控慢 31×（同源、ELF 不同）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：是（只碰 embench 驱动与构建输入）
**预估**：2–4 h
**档位**：大改（若涉及工具链/运行时）
**状态**：待开始
**执行环境**：本地 + ics150

## 背景（2026-12-07 实测）

同一个 benchmark `aha-mont64`（`--profile tiny --engine qemu --opt O2 --only aha-mont64 --jobs 1`）：

| 机器 | 单跑墙钟 | 结果 |
| --- | --- | --- |
| 主控机（EPYC 7773X） | **30.02 s** | PASS |
| ics150（Xeon E5-2630 v4） | **939.59 s** | 撞 900 s 预算 FAIL |

排除项：
- **不是 CPU 差距**：同一 Python 单核循环 2.45 s vs 4.54 s（1.85×）；`inst` 单例 8.13 s vs 10.62 s（1.3×）；
- **不是并发**：ics150 单跑（新 work-dir）同样 939 s；
- **不是 qemu 二进制**：两侧 `qemu-system-dadao` md5 相同 `b9ba8edf…`；
- 但**两次构建出的 ELF md5 不同**（大小都是 16560 B）：`2d5c5f83…`(主控) vs `12b01f4a…`(ics150)。

## 目标

1. 定位两次构建差异：编译/链接输入（`embench_runtime.c`、`mem_runtime_user.ll`、crt0、`-DWARMUP_HEAT`/`GLOBAL_SCALE_FACTOR`、clang/llc 版本）逐项对比，给出**哪一项导致 ELF 不同且慢 31×**。
2. 若属构建非确定性（同输入不同输出）：修成可复现（记录输入指纹）。
3. 若属工具链在节点侧退化（如 llc 在 E5 上生成差代码、或 host-tools 版本不一致）：给出根因与修法。
4. 结论落到任务书：embench 在 ics 上的合理预算**或**是否该退出 longrace（按「超时就不放」规则，但必须有节点实测依据）。

## 验收

- 差异表：输入 md5、ELF md5、`llvm-objdump` 指令数/关键序列对比；
- 复现命令与对比脚本写在运行期证据目录内 `run.sh`（正例 PASS + 注入 FAIL）；
- 结论明确到可执行（修哪一处 / 或剔除并给节点实测墙钟）。

## 约束

不改 `spec/`、`.tao/contracts/`、版本号；不改测试语义；日志 `<任务ID>-<purpose>.log`；不提交 git。
