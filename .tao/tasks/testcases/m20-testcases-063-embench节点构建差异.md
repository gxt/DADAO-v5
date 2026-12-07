# m20-testcases-063: embench 在 ics 节点比主控慢 31×（同源、ELF 不同）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：是（只碰 embench 驱动与构建输入）
**预估**：2–4 h
**档位**：大改（若涉及工具链/运行时）
**状态**：待验收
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

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 证据脚本把源码 `trap cfx_…` 的行数当二进制 site 数（源码 2 处＝注释+asm；ELF 3 处＝内联进 3 个 hook） | ✅已修 | 拆成「源码 2 处」+「反汇编计数 master 4 hmon/0 umon、stale 3 umon/1 hmon」 | `[ ok ] trap cfx_* instructions …`（4 项） |
| `llvm-objdump` 输出首行是空行，`sed 1d` 只删空行 ⇒ diff 多出 `file format` 头 2 行（8 而非 6） | ✅已修 | 只取指令行 `^[0-9a-f]{12}: ` 再 diff | `disassembly diff lines=6` |
| include 目录内容哈希两侧路径前缀不同（`./x` vs `tests/…/x`） | ✅已修 | 两侧都 `cd` 进目录、只哈希 md5 列表 | `[ ok ] input/…embench_include content hash` |
| master ELF 的 hmon 数是 4 不是 3（crt0 的 SYS_EXIT 也是 hmon） | ✅已修 | 断言改为 4/0/3/1 四个数 | 同上 |

判决：无未修项。

### 第 1 轮 reviewer 验收（2026-12-07）

**重跑（全部本人执行，未采信完成区转述）**
1. 独立 worktree 里执行运行期证据目录内 `run.sh` ⇒ **rc=0**、`== RESULT: PASS ==`（7 段全绿，287 s）：`master guest: rc=0 wall=0.03s`、节点 `Results: 38/38 passed` + `WALL=43.32s`（再跑 `43.57s`）、`node check-patch-tree rc=0`（`embench-iot: … content=OK`）、`stale ELF md5=12b01f4a…`、`[restore] … rc=0 … 2d5c5f83…`。
2. 注入反例（改本 review worktree 的驱动文件，md5 `fa73c8c8…`→`4bfdeed8…`）⇒ **rc=1**、`== RESULT: FAIL ==`、`[FAIL] input/run_embench_tiny.py md5: expected …, actual …`（恰 1 条）；`cp`+md5 还原回 `fa73c8c8…` 后重跑 ⇒ **rc=0**（注入→红→还原→回绿三次真实输出）。
3. 主工作树执行同一脚本 ⇒ `run.sh: refusing to run in the main worktree (<仓库根>)`、**rc=2**（ISS-left-019 判据成立）。
4. 结论链独立重算（对象取**修前 ics150 构建产物**，非注入副本）：7 个 `.o` 中 **6 个 md5 相同**、仅 `boardsupport.o` 不同（`9d783779…` vs `c039e141…`）；`cmp -l` **恰 3 处** `9326 9374 9422`，值 `17 3`＝0x0f→0x03；两侧 `llvm-objdump` 指令数均 **1091**，反汇编 diff 恰 6 行且仅 `trap cfx_hmon`↔`cfx_umon`。
5. 陈旧输入证据：ics150 `boardsupport.c` 现为 `trap cfx_hmon, 0x3FF00`（29/39 行）；组件补丁集 `tests/tset/embench/patches/examples/dadao/boardsupport.c.patch` 自 `a13d1f2d3` 起即 `cfx_hmon`；**修前节点 ELF 反汇编 3×cfx_umon / 1×cfx_hmon**，且本地注入产物 ELF `12b01f4a…` 与 `boardsupport.o` `c039e141…` 与修前节点产物**逐字节相同** ⇒「修前是 cfx_umon」可复现（源文本未留存，以二进制等价为准）。
6. 构建可复现：同机两次 ELF `2d5c5f83…` ＋ 7 `.o` 全等；跨机（主控 vs ics150）ELF ＋ 7 `.o` 全等；输入指纹 clang `a81909bb…`／llc `cbd16d2c…`／llvm-mc `a0c6c677…`／ld.lld `bb33384f…`／qemu `b9ba8edf…`／bootrom `b7bbee6e…` 与版本 `23.1.3`、commit `1ac06f4a`、QEMU `11.1.1` **两侧逐项相等**（两侧各本人跑一遍）。
7. 墙钟：主控全量 38 例 **WALL=32.97s**（完成区记 32.5 s，同量级）、节点 **43.32 s**（记 43.4 s）＝**1.31×**；节点 guest 亲跑 **rc=0 wall=0.03s**；QEMU case 预算 `PLATFORM_CASE_TIMEOUT_S=1800`（`longrace_sched.py`）⇒「longrace 预算无需放宽」有数据支撑（单例 0.03 s、全量 43 s vs 1800 s）。
8. 遗留复核（节点侧只读）：ics150 五处 `content=FAIL` **非误报**——08:25 日志 6 行 `content=FAIL`、末行 `rc=1`；但 08:57 本人重跑 `--source-state` ⇒ **REAL_RC=0、0 行 FAIL**（`qemu`/`musl` 已 OK），因并发会话 m20-infra-054 自 **08:46** 起在节点重放组件 ⇒ 该遗留**已被覆盖**；ics160 `embench-iot` 现亦 `content=OK`（`boardsupport.c` mtime **08:47:21**，晚于完成区 08:44:17），且全仓日志与证据目录**无任何 `embench-iot: FAIL`** ⇒「ics160 同缺陷」**无可回溯日志**。

**约束核验**：`git diff --stat` 对 BASE `c3b75b927` **仅任务书 1 个文件**（工程侧 26+/1−，加本记录共 44+/1−，现场值），与完成区「修改文件」一致；`git diff --name-only` 无 `spec/`、`.tao/contracts/`、版本号；未触任何测试文件（无测试语义改动）；`run.sh` 在被 ignore 的证据目录下（不入库）；完成区与本记录无具体 `.work/**` 引用（仅豁免形 `.work/source/**`）、无 `/tmp`、家目录、宿主绝对路径；主工作树 `git status --porcelain -uall` 空。证据目录已按 `cp`+md5 还原到验收前状态（manifest 仅差我自己的备份副本），`run.log` md5 保持 `1cecb9a5…`。

**非阻断 findings（交 architect 收尾处置）**：①完成区「修前 `content=FAIL` 点名 boardsupport.c」「ics160 同缺陷」无留存日志（前者可由修前 ELF 必然推出，后者已被并发重放覆盖）；②`m20-testcases-063-node-source-state.EXIT` 记 `0` 而同名日志末行 `rc=1`（两命令不同，易误读）；③完成区 32.5 s 与本人实测 32.97 s 差 1.4%（噪声级）；④longrace `tiny-qemu-system embench` 于 2026-12-07-03 **19/19 case 全超时**、横跨 7 台节点，本任务只重放 ics150（ics160 由并发会话覆盖），其余待 `m20-infra-055` 收口；⑤完成区 exec-trace 细节（5 s 内 10842 次重启）本人**未复算，采信**。

**判决：Accepted** —— 上述 1–8 全部在本人重跑/重算下成立，验收命令块 rc 全绿，约束无违反；架构师仍可终审。

## 完成区

**结论（根因）**：不是构建非确定性、也不是节点工具链退化。ics150 的共享组件树 `.work/source/embench-iot` **陈旧**（仍是 `m19-testcases-014` 之前的 `trap cfx_umon, 0x3FF00`）：两侧 6/7 个目标文件逐字节相同，唯一差异是 `boardsupport.o`；两 ELF 仅差 **3 个字节**（3 处 trap 的 cfxHA `0x0f`→`0x03`；`cmp -l` 偏移 9326/9374/9422），ELF 头、节表、指令数（1091）全同 ⇒ 差异不是代码质量。按 `contract-semihosting §1` 该 trap 不是 semihosting（要求 `cfxHA == 3`），Tiny 只实现 `cfx3 hmon`/`cfx63 power`（Kaiwu §1）；实测控制转入 hmon SRAM 起始 `0x0fff_0000_0000`（exec trace 第 4 字段 `ff000001`），随后 BootROM 重装内核：5 s 内 10842 次重启、每轮 crt0 bss 清理 49 次 ⇒ **永不产生判定，预算耗尽**（939.59 s 是 timeout 记账，不是"慢 31×"）。
**测试结果**：证据脚本（运行期证据目录内 `run.sh`）**rc=0**，7 段全绿；注入反例（hmon→umon，md5 `cd69…`→`ade8…`）⇒ 构建立即 rc=1、guest rc=124 挂起、ELF `12b01f4a…` ⇒ 还原后 ELF 回 `2d5c5f83…`、guest rc=0（红→绿可复现）。
**输入指纹（两侧全等，修后）**：clang `a81909bb…`、llc `cbd16d2c…`、llvm-mc `a0c6c677…`、ld.lld `bb33384f…`、qemu-system `b9ba8edf…`、bootrom `b7bbee6e…`（版本同为 `23.1.3`/commit `1ac06f4a`）；main.c/beebsc.c/boardsupport.h/mont64.c/embench_runtime.c/mem_runtime_user.ll/crt0.S/lds 逐项 md5 相等。
**修法**：ics150 上按 `nodes.md §8` 手工重放——`git -C .work/source/embench-iot reset --hard <manifest base>` → `DADAO_SHARED_SOURCE_OWNER=node-single-writer apply_series --component embench-iot` → `check_patch_tree --source-state embench-iot` **rc=0**（修前 `content=FAIL`，点名 `examples/dadao/boardsupport.c`）。
**墙钟（修后实测）**：`aha-mont64` guest 主控 **0.03 s** / ics150 **0.03 s**；全量 38 例（19×O0/O2）主控 **32.5 s**（jobs 48）vs ics150 **43.4 s**（jobs 30）＝ **1.33×**，与节点单核 1.85×／inst 1.3× 同量级 ⇒ **不存在小时级**，longrace 预算无需放宽。
**修改文件**：本任务书；运行期证据目录内 `run.sh`（新增，不入库）；ics150 的 `.work/source/embench-iot`（重放，非仓库改动）。未改 spec/契约/版本号/测试语义。
**验收结果**：`run.sh` rc=0（输入指纹 16 个文件 + 1 个目录内容哈希全等、源树门控、两次同机构建 ELF 相等、跨机构建 ELF 相等、3 字节判别、注入挂起、还原回绿、节点全量 38/38 PASS）；master 侧 `check-patch-tree --source-state embench-iot` rc=0。
**新发现/坑**：①节点就绪判据只看 L1/`make check`，**不看**逐组件 `check-patch-tree --source-state`；ics150 修后仍有 musl/qemu/picolibc/chipyard(+testchipip)/linux 五处 `content=FAIL`（llvm/embench/busybox/ltp/libc-test OK），ics160 的 embench-iot 同样陈旧 ⇒ 建议把「逐组件 source-state」纳入节点同步/就绪门控（`sync_node_repo.sh --reset-components`）；②陈旧输入造成的挂起会**吃满预算**并以 `timeout(900s)` 记账，极易被误读成"节点慢 31×"——跨机比时间前必须先对齐输入 md5；③Tiny 上一般 trap 不是 ILLI 退出，而是被 BootROM 重启成静默空转（建议另立任务评估"限定重启次数/早退"）。
**遗留问题**：①ics150 其余五个组件树仍 `content=FAIL`（超出本任务范围，命令已给）；②ics160/170/180 未逐台核查（ics160 已确认同缺陷）；③未提交 git（由主会话处理）；④**基线红（非本任务引入）**：`check-run-artifacts` 报 3 个驱动 `--json-out required=False`（`run_libc_test_user.py`/`run_llvm_ts_user.py`/`run_embench_user.py`），三文件都不在本任务变更集内。
