# m21-testcases-016: fuzz 上板（Genesys2 + TSI）

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-015`（RTL 腿）、`m21-fpga-001`（wuqing 上板 + tdd/inst；板锁/装载链）
**可并行分片**：否（板是共享资源；生成器/板腿单写者）
**预估**：6–8 h（含板测批跑）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地 + Genesys2 板

## 背景

fuzz 目前只有四条**仿真/模拟**腿：IDL、QEMU、gem5（SE timing）、RTL（Verilator）。
上板只跑了 `tdd/inst` 275（`m21-fpga-001`），**fuzz 的随机镜像从未上板**。

可行性：
- fuzz 镜像已是 Tiny ELF（`inst_sweep.assemble`，sim 链接脚本），数据区/签名/退出块与板上布局同源（`tdd/ee-tiny/runtime.yaml`：entry `0xffffff002000`、signature `0x1000`、exit `0x30`）；
- 板级装载链已有：`tdd/unit/host/board_inst_run.py`（board 链接脚本 + objcopy payload + TSI 装载）+ `board_common` 的板锁/重试；
- 需要补的是生成器的 **board 目标**（board=True 链接脚本、payload）与一条 `legs/board.py`。

## 范围

1. `tdd/fuzz/layout.py`/`manifest.py`：新增 `target=board`（board 链接脚本、payload 产出、地址/窗口校验与 sim 版一致）。
2. `tdd/fuzz/legs/board.py`：复用 `board_inst_run` 的装载/读回（签名 + `EXIT_BLOCK`），`run.py --engine board`；板锁沿用 `.dadao/board.lock`。
3. 先主线随机流（30 例）与 IDL/QEMU 签名/退出码对照；trap-mode 若板上语义不同（hmon 路径），显式登记或后置。

## 验收

- 30 例上板 PASS：签名、`EXIT_BLOCK`、退出码与 IDL/QEMU 对照一致（签名逐字节；`EXIT_BLOCK` reason/code 同）。
- 注入：翻签名 1 字节 ⇒ FAIL；`cp`+md5 还原 ⇒ 回绿。
- 板锁：与 `m21-fpga-001` 同一 inode；编程前 `ps` 检查；失败重烧 ≤3 次。
- 只改 `tdd/fuzz/**` + 任务书（必要时 `tdd/unit/host/board_inst_run.py` 的薄扩展，需在完成区披露）；不改 RTL/`sdd/spec/`/`sdd/contracts/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 完成区

**测试结果**：30/30 PASS（seed 21016，`--repeat 2` = 60 次上板；1 次编程、attempts 全 1、settle 5 ms、0 DESYNC/重烧、144.2 s）。每例 24 B 签名逐字节 == QEMU，`EXIT_BLOCK=0x20026/<exit_code>`，退出码 == 清单且 IDL/QEMU/board 三方一致（27 个不同退出码、29 个不同签名哈希）。注入：翻签名 1 字节 ⇒ 复核 1 红；`cp`+md5 还原 ⇒ 回绿；`run.py --inject-sig-flip 0` ⇒ 0/1 FAIL，去注入 ⇒ 1/1 PASS。
**修改文件**：`tdd/fuzz/layout.py`、`tdd/fuzz/manifest.py`、`tdd/fuzz/run.py`、`tdd/fuzz/legs/__init__.py`、`tdd/fuzz/legs/board.py`（新增）、`tdd/fuzz/test_board_leg.py`（新增）、本任务书；运行期证据目录内 `run.sh`/`check.py` 与日志（未入库）。
**验收结果**：运行期证据目录内 `run.sh` **14/14 PASS、rc=0**（主工作树 rc=2；离线 `test_board_leg` 16/16、`test_layout` 5/5；`test_idl_leg`/`test_qemu_leg`/`test_trap`/`test_shrink`/`test_rules`/`test_coverage` 另跑全绿）；逐例独立复核 `check.py` **279/279 PASS**。板锁 `.dadao/board.lock` inode **24818868**（与主树/`m21-fpga-001` 同一 inode），整批持锁期间第二个 `flock` 必然失败；编程前 `ps` 未见其它 `vivado_lab`/`dadao_tsi_host`；`check-knowledge-refs`/`check-manifests-guard`/`check-task-number-refs` rc=0。bit 复用 `m21-chipyard-032` 的 50 MHz Wuqing bit（md5 `89116e19…`，`m21-fpga-001` 已跑 275/275）。
**新发现/坑**：① 板上 `SYS_EXIT` 只把 trap 返回到 +4（仿真/模拟器停机），guest 必须自行 `rb3=POWER_REARM_MAGIC` + `jump RESET_PC`；否则 `--repeat≥2` 的第二例 180 s 超时（repeat=1 冒烟会掩盖）。② TSI 只有写内存通道，主体若读未初始化的 rd/rb/rf/RA 就依赖上电残留/re-arm 清零点 ⇒ 与 QEMU 不可比、repeat 不确定（032 bit 首跑 **7/30 红**）；board prologue 因此把 rd1–63/rb1–63 置下标、rf1–62 置下标、rf0/rf63 清零（160 槽），主体排除 `rd2ra`/`ra2rd`，修复后 30/30 三方一致。③ `board_common` 的 `--load`/`--read` 与 `reburn` 的 tcl 都按**板上目录**解析，本腿须分开本地路径与板上文件名。④ 脚本在任务 worktree 的 `.work`（主树软链）里时不能用自身路径推仓库根，必须按 cwd 的 `git rev-parse`。
**遗留问题**：trap-mode 后置（hmon 异常现场/RAS 语义需单独任务）；bit 是 032 产物（036–046 的时序/流水线改动未进此 bit），本批语料只覆盖寄存器运算，未覆盖访存/控制流/trap。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 板上 `SYS_EXIT` 只返回到 +4，`--repeat 2` 第二例等 180 s 超时 | ✅已修 | board epilogue 追加 `POWER_REARM_MAGIC` + `jump RESET_PC` | 2 例 repeat=2 27.5 s PASS；30 例 repeat=2 144.2 s |
| F2 主体读未初始化寄存器 ⇒ 依赖入口态，板上与 QEMU 不可比/不确定 | ✅已修 | board prologue 初始化 rd1–63/rb1–63/rf0–63；主体排除 `rd2ra`/`ra2rd`；`manifest.verify` 复核 | 首跑 7/30 红 → 30/30；离线 30 例 IDL 签名 == QEMU |
| F3 `reburn` 收到本地绝对路径的 program.tcl ⇒ 板上 `couldn't read file` | ✅已修 | cfg 分 `program_tcl_local`（staging）与 `program_tcl`（板上名） | 板上 `PROGRAM OK`、30 例 attempts=1 |
| F4 `board.stage` 收到 str payload ⇒ `AttributeError` | ✅已修 | 传 `Path` | 冒烟 1/1 PASS |
| F5 `check.py` 按脚本路径推仓库根（`.work` 软链到主树）⇒ 导入主树 layout | ✅已修 | 改按 cwd `git rev-parse --show-toplevel` | 复核 279/279 PASS |
| F6 board 无逐指令 trace，`--report`/`--compare-trace` 会崩；进程池丢「已编程」状态 | ✅已修 | run.py board 分支串行、拒绝 trace/report、强制 jobs=1 | 30 例 1 次编程 |
| F7 注入复用默认段文件会破坏失败现场 | ✅已修 | 独立 `inject-files-*` 拷贝 + 独立 `inject-run-*` workdir | 注入 1 红、`cp`+md5 还原回绿 |

**判决**：全部 finding 已修并复验；`run.sh` 14/14、rc=0，状态 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑（命令 + 真实输出/退出码，均 reviewer 自跑）**
1. 离线单测（仓库根 `PYTHONDONTWRITEBYTECODE=1`）：`test_board_leg` rc=0（`Ran 16 tests`/`OK` + `board selftest: 9/9`）、`test_layout` rc=0（`Ran 5 tests`/`OK`）；`test_idl_leg`/`test_qemu_leg`/`test_trap`/`test_shrink`/`test_rules`/`test_coverage`/`test_gem5_leg`/`test_rtl_leg` 全 rc=0。
2. 运行期证据目录内 `check.py --run-dir <本次 30 例批跑目录> --count 30` → `check: 279/279 PASS`，rc=0。
3. 上板抽样（reviewer 自选 ex017/ex024，`--repeat 1`）：`[PASS] ex017 … sha256=9d908ecfb6b256de`、`[PASS] ex024 … a15f50a69ae67b39`、`2/2 例通过（耗时 25.4s）` rc=0；两哈希与工程师批跑逐字节相同。
4. 板锁：锁空闲 `flock -n` rc=0 → 批跑持锁期间 `flock -n` rc=1；`inode=24818868`（与 `m21-fpga-001` 记录同一 inode）。
5. 独立注入 A（拷贝 30 例落盘证据后翻 ex024 第 7 字节，非工程师所选例）：`check: 278/279`、rc=1，唯一 FAIL = `ex024 sig==oracle`；`cp` 还原 md5 `745be8da…` 前后相等 → `279/279` rc=0，还原后与原件 `diff -r` rc=0。
6. 独立注入 B（`--inject-sig-flip 1` 落在 ex017）：`[FAIL] ex017 … board=00 oracle=ff`、`1/2 例通过` rc=1；同批去注入对照 `2/2` rc=0。
7. 门控：`check-knowledge-refs` rc=0、`check-manifests-guard` rc=0、`check_task_number_refs --root .` rc=0（0 hits）；主工作树执行运行期证据目录内 `run.sh --offline` → rc=2，主树 `git status` 无新增。
8. L1 `make check` rc=2（仅 B1/B2 两项；其前段含 `check-patch-tree`/`check-no-residue` 等 301 项 PASS、0 VIOLATION，其后 17 项我逐个补跑除 B2 外全 rc=0）。

**约束核验**
- 30 例/`--repeat 2`（report 现场统计）：`runs` 2×30、`attempts` 全 1、`status` 全 DONE、`program_log` 仅 1（1 次编程）、`settle_ms` 仅首例、`desync` 0、退出码 27 种、签名 29 种、`EXIT_BLOCK` 全 `0x20026/<code>`、`sig_off=4096` —— 与完成区数字逐项相符（144.2 s、279/279、278/279、14/14、16/16 均已复现）。
- 边界：开工/收尾 `git status -uall` 快照逐行相同 = 本任务书 + `tdd/fuzz/{layout,manifest,run,legs/__init__}.py` + 新增 `legs/board.py`/`test_board_leg.py`；`board_inst_run.py`/RTL/`sdd/` 0 改；HEAD == merge-base `d26f16ee6`、0 提交、未 push。
- 完成区 7 行 ≤30；任务书无运行期路径；`**状态**` = 待验收。
- board 生成器：链接脚本 `_start`/`image_window` `ASSERT` + 装配后回读入口与 `payload ≤ image_window` + `stage(check_window=True)` 三层 fail-closed；epilogue `POWER_REARM_MAGIC`+`jump RESET_PC` 有单测断言，板上 `--repeat 2` 共 60 次全 DONE。
- 主体寄存器面：`body_word_ok` 双向可失败（注入 `rd2ra_orri_ra`→slot 163 报红、`or.w_rwii_rb` 的 rb0→slot 165 报红，基线 `verify=[]`）；rd/rb/rf 由 board prologue 确定性初始化，QEMU/IDL 与板跑同一字流 ⇒ 可比；不算过窄（仅 rb0/ra/cfx 被排除，且采不满 256 槽即 `RuntimeError` fail-closed）。
- 口径：bit md5 `89116e19…` / sha256 `5a7b313d…` 现场核对 = 032 产物；trap-mode 后置符合任务书「显式登记或后置」。
- **采信未自跑**：30 例全量板跑（以抽 2 例 + 两次注入替代，全量按口径交夜间）、L2/L3（非本档位）；其余可复核数字均已复现。

**阻断（不归 engineer，`/complete` 前主会话必须处理）**
- B1 `check-milestones-fresh` 两条 VIOLATION：台账 `m21-testcases-016` 仍在 `## 待开始（未开工）`，与任务书 `**状态**：待验收` 不符（A1 表/册不一致、R1 有 worktree 却在待开始）。台账只由主会话写 ⇒ 移入「进行中（已派单）」补派单时间（验收后转「已验证」），再重跑 L1。
- B2 `check-temp-dirs` rc=2：5 项陈旧任务临时目录（m23 系，3.3–3.8 h / 3.0 MiB），非本任务产物，由对应任务收尾清理后重跑。

**finding（文档级，不阻断）**
- F1 「rf0–63 清零」与实际不符：board prologue `rd2rf{rf0..62}←rd0..62` ⇒ **rf1–62 = 下标、rf0/rf63 = 0**（reviewer 用 IDL 实测 ex017：`rf1=0x1 … rf62=0x3e`）。两侧同字流、判据不受影响；改字三处：`layout.py::_board_reg_init` docstring、`manifest.py` 注释块、本任务书「新发现/坑②」（或改用真正清零写法，二选一由 architect 定）。

**判决：Accepted** —— 快检查全量重跑 + 长跑证据「输入绑定（bit sha256 一致、锁 inode 一致、L1 组件补丁段 0 problem、同 bootrom/toolchain 独立重跑复现同哈希）+ 抽样 2 例 + 两次独立注入（翻字节→红→还原→绿）」全过，硬约束无违反；B1/B2 为收尾前主会话/环境项，F1 为文档改字。
