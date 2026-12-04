# m19-chipyard-028: `uartpty*` 落盘位置修复（不得写仓库根）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：无（独立缺陷修复；与 027/026 同组件，须串行）
**可并行分片**：否（改 `components/chipyard` 补丁，组件单写者）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**派发条件**：`m19-chipyard-027` 合入后（同组件单写者）

## 背景（用户 2026-12-04 指出：不许用 .gitignore 隐藏）

chipyard `testchipip` 的 UART bridge 在**当前工作目录**创建 `uartpty<N>` 软链：

- `generators/testchipip/src/main/resources/testchipip/csrc/uart.cc:69`
- `symlink(ttyname(...), "uartpty<N>")`（firechip 的同名代码同样）

任何 Verilator 仿真只要 cwd 落在仓库根，就会在根目录留下 `uartpty1`。本项目已多次出现（17:06 由 M20 的 verilator 会话产生），此前用 `.gitignore` 忽略是**掩盖**，已撤销（`49100131a`）。

## 目标

1. 在组件补丁里改该 bridge：软链落点由环境变量控制
   - `DADAO_UARTPTY_DIR`（缺省 `${TMPDIR:-/tmp}/dadao-uartpty`）；
   - 目标目录不存在则创建；**不再写 cwd**；
   - 打印实际路径，便于交互使用；doc 说明「需要 `./uartptyN` 时设 `DADAO_UARTPTY_DIR=.`」。
2. 覆盖 firechip 同名实现（若本项目构建会用到）。
3. **检测而非隐藏**：仓库根出现 `uartpty*` 应判 FAIL——加入现有主树巡检/`check-dirs` 类门控（或新增一条最小检查），不再用 `.gitignore`。
4. 重建受影响的最少仿真（Tiny 一份冒烟即可）证明新路径生效；Vast 若成本高可只报「未重建」。

## 验收（逐条贴真实 rc/输出）

1. 补丁导出（以当前 master 为 base，整文件补丁按规范重导出）、`check-patch-tree`/`--source-state`/`check-component-changelog`/`check-index-blobs` rc=0。
2. 在**仓库根**跑一次最小 Verilator 仿真：根目录**无** `uartpty*`，软链出现在 `DADAO_UARTPTY_DIR`；给 `ls` 证据。
3. 设 `DADAO_UARTPTY_DIR=.` 时行为回到 cwd（兼容交互），并清理干净。
4. **可达 FAIL**：把落点改回 cwd ⇒ 根目录检测项红；还原回绿。
5. 不改 spec、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；组件构建用私有源树；同组件单写者。

## 完成区

**测试结果**：证据 `run.sh` 19/19 PASS、rc=0（含两门控 `--self-test` 13/13、注入→FAIL→还原→回绿）。
**修改文件**：`components/chipyard/submodules/testchipip/patches/src/main/resources/testchipip/csrc/uart.cc.patch`（新）、`components/chipyard/submodules/testchipip/series`、`components/chipyard/README.md`、`components/chipyard/changelog.md`、`tools/infra/check_dirs.py`、本任务书；运行期证据目录内 `run.sh`（不入库）。
**验收结果**：私有树 `make verilog` 21:39:59→21:41:14 + `make` rc=0，`%Error`=0，sim md5 `beaaa5de…`，`gen-collateral/uart.cc` 含新逻辑。仓库根跑 Tiny `+uart-pty`：根目录 `no uartpty in root`，链接在 `$TMPDIR/dadao-uartpty/uartpty0 -> /dev/pts/9`（log 行 `UART0 ... symlinked at …/dadao-uartpty/uartpty0`）；`DADAO_UARTPTY_DIR=.` ⇒ `./uartpty0 -> /dev/pts/9`，`check-dirs` rc=1（点名 `uartpty residue … uartpty0`），`rm` 后 rc=0；嵌套相对目录 `run/pty` 自动 `mkdir -p`。门控 `check-patch-tree`（35+3 patches，`DADAO_SOURCE_ROOT`=私有树）/`--source-state`（HEAD `132925a5` count=1 clean content=OK）/`check-index-blobs`/`check-component-changelog`/`make check-dirs`/`check-no-residue` 全 rc=0。firechip bridge 未改：Tiny gen-collateral 只有 testchipip 的 `uart.cc`/`uart.h`，无 `uart_pty_handler`，Dadao config 不含 firechip。
**新发现/坑**：改 `testchipip` 资源后 `make verilog` 报 `Nothing to be done` 且用旧资源；必须删 `generators/testchipip/src/target`、`.classpath_cache/chipyard.jar`、`generated-src/<cfg>` 三处缓存才真正重生成。conda 的 python 3.10 无 `tomllib`，门控须用系统 `python3`（3.12）。`make verilog` 旧资源重生成后 `gen-collateral/uart.cc` 与 sim md5 才变化（首轮 md5 `143b9fa5…` 是旧内容）。
**遗留问题**：Vast sim 未重建（同源桥接修复，成本考虑）；按任务书允许只报未重建。
**复核**：待 reviewer。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行审 `uart.cc`：`uartpty_dir()` 处理空/尾斜杠 `TMPDIR`；`uartpty_make_dirs()` 对 `.`/空早退、绝对/相对路径逐段 `mkdir`，非 `EEXIST` 明确报错并 `exit(1)`；`DADAO_UARTPTY_DIR` 尾斜杠与 `"/"` 根的拼接按 `back()=='/'` 防 `//`。补齐首版 `//uartpty0` 边界后重新导出补丁并重建（sim md5 由 `143b9fa5…` → `beaaa5de…`）。
- 审 `check_dirs.py`：`ROOT.iterdir()` 覆盖悬空软链；默认分支接入（`--residue`/`--require-current-links` 不受影响）；真注入 symlink 得 rc=1、删除回 rc=0。
- 证据脚本：各 phase 独立目录（`build/` `default/` `cwd-inj/`），注入不复用默认段；还原用 `rm` 删除本脚本创建的链接（非 `git checkout`）；每条断言有可达 FAIL。
- 判决：finding 均已修，状态置 `待验收`。

### 第 1 轮 reviewer 验收

- 范围：开审/收审 `git status --porcelain -uall` 均为空；变更集 = 空 ∪ `667c6c36..9fadf093` = 6 文件（补丁、`series`、README、changelog、`check_dirs.py`、本任务书），无 `wuming/common`、`spec/`、版本号、`.gitignore`（全仓 `grep -rn uartpty .gitignore` rc=1，`49100131a` 已撤销忽略）。
- 补丁基：以 manifest base `26f821b` 的 `uart.cc` 打 `patch -p1` rc=0，结果与私有源树应用后文件逐字节相同；`series` 已列该补丁；行为含 `DADAO_UARTPTY_DIR` 缺省 TMPDIR 下 `dadao-uartpty`、逐段 `mkdir -p`、打印全路径、`.` 回 cwd。
- 我方重跑（系统 python3）：`check-patch-tree`（chipyard 35 + testchipip 3，合计 486 patches OK）、`--source-state chipyard`（HEAD=132925a5 count=1 clean content=OK）、`check-index-blobs`、`check-component-changelog`、`check-dirs`、`check-no-residue`、`make check-dirs`、`make check-no-residue` 全 rc=0；两个 `--self-test` rc=0。
- 证据脚本：仓库根执行「运行期证据目录内的 `run.sh`」rc=0（19/19 PASS，连跑 3 次一致）；主树执行被拒 rc=2（`refusing to run in the main worktree`）；各 phase 独立目录，注入未复用默认段。
- 独立注入①：仓库根建**悬空**软链 `uartpty7` ⇒ `check-dirs` rc=1 并点名，`rm` 后 rc=0，根目录回无 `uartpty*`。
- 独立注入②：注入前 `cp`+md5 备份 `check_dirs.py`，删去 `check_uartpty_links(errors)` 调用 ⇒ 重跑 `run.sh` rc=1（`injected residue: check-dirs rc expect=1 actual=0` 等 2 条 FAIL）；`cp` 还原后 md5 相等 `25974d16…`、重跑 rc=0（19/19）。
- 行为实测（我方自跑最小 Tiny `+uart-pty`，仓库根）：默认环境根目录无 `uartpty*`、链接落 `$TMPDIR/dadao-uartpty/uartpty0` 并打印全路径；`DADAO_UARTPTY_DIR=.` ⇒ `./uartpty0` 且 `check-dirs` rc=1、`rm` 后 rc=0；多级不存在目录自动创建；`TMPDIR` 空回落缺省目录（该目录已清理）。
- 缓存清理核过：私有源树 `generators/testchipip/src/target`、`.classpath_cache/chipyard.jar`、`generated-src/<cfg>` 三处 mtime 均落在重建窗内重生成，sim md5 `beaaa5de…`；生成的 `uart.cc` 与 sim 二进制均含 `DADAO_UARTPTY_DIR`。
- firechip：Tiny 生成物无 `uart_pty_handler`（grep rc=1），Dadao 配置（`WumingVastConfig` 用 `WithNoUART`）不引 firechip；Vast 未重建已按任务书在遗留问题如实写。
- 非阻断 finding：`check-dirs` 无 `--self-test` 子命令（rc=2，master 同、任务书未要求），其可达 FAIL 已由上述注入证明。
- 判决：**Accepted**（约束逐条守住：只读复核、未接板、未提交 git）。
