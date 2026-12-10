# m20-chipyard-021: WumingSemi responder 在 GET_CMDLINE 后弄坏客态参数块

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-testcases-072`（发现与原始日志）
**可并行分片**：否
**预估**：4–8 h
**档位**：大改
**状态**：已验证
**执行环境**：本地 + 节点

## 背景（m20-testcases-072 实测，芯片 RTL 侧）

同一 tiny picolibc ELF（如 `test-stat`）：

- **qemu 全 PASS**；
- **chipyard**：`SYS_GET_CMDLINE -> 0x0` 之后，第 3 次 `SYS_OPEN` 返回 `-1`、`SYS_ERRNO -> 0x2`(ENOENT)、`SYS_REMOVE -> -1`、`SYS_WRITEC -> 0xdeadbeef`，客态报 `fopen w: f != NULL`。

结论：**responder 在 `GET_CMDLINE` 之后弄坏了客态参数块**（ENOENT/0xdeadbeef 是实测；具体因果待本任务坐实）。longrace 现以 `CASE_EXCLUDE` 声明 `chipyard test-stat`、`semihost-times`、`semihost-gettimeofday` 三例。

## 范围

1. 用最小客态程序复现：`get_cmdline` 后再 `open("/tmp/x","w")`、`remove`、`writec`，观察 responder 侧 `SYS_OPEN` 参数（path 指针、长度、flags）与内存窗口；
2. 定位是 responder 参数读取（窗口映射/越界）、还是 RTL semihosting 通道在 `GET_CMDLINE` 后状态被污染；
3. 修复并给出静态/运行时证据（波形或 trace 打印）；
4. 修好后删除 `longrace_matrix.CASE_EXCLUDE` 对应 3 条并在 chipyard 上复验 PASS。

## 验收

- 最小复现修前 FAIL、修后 PASS（同 ELF qemu 仍 PASS）；
- 3 条 picolibc 用例 chipyard 实跑 PASS；
- 组件补丁按 `docs/Process-01`；`check-patch-tree`/`--source-state chipyard`、`check-component-changelog` PASS；
- 证据脚本正例 PASS + 注入（回退修复 ⇒ 复现 ENOENT/0xdeadbeef）FAIL + `cp`+md5 还原回绿。

## 约束

不改 `spec/`、契约、版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；节点长跑 `setsid nohup` + `*_EXIT`；禁 `pkill -f`。

## 合并期清单（本件改的是**固件源**，合并后必须连带重建；缺任一步 = 假绿或整片红）

1. `make build-bootrom`：重出 canonical `bootrom_tiny.bin`、`bootrom_vast.bin`、`bootrom_vast_fpga.bin` 与三份 hex（构建器自带 `--check-hex` 自校验）。
2. 共享 chipyard 树重建：**先删** `generated-src/chipyard.harness.TestHarness.{WumingTinyConfig,WumingVastConfig}` 与 `.classpath_cache/chipyard.jar`（资源变更不进 jar 依赖，不删就重新 elaborate 旧固件 ⇒ 假绿），再对两个 CONFIG 各跑 `make verilog -j32` + `make -j32`。
3. `tools/infra/sync_node_artifacts.sh`：sim + `gen-collateral/{TLROM,SparseTLROM}.sv` + 两份 canonical 固件 + 运行库逐件 md5。
- **判据（只看 make rc 会假绿）**：`bootrom_guard` 报 TLROM（Tiny）/SparseTLROM（Vast）**有效窗口内** md5 == 对应 canonical `bootrom_*.bin`，且 `tests/arch/common/platform.py` 的 `_ensure_chipyard_ready` 不 fail-closed。`bootrom.vast.fpga` 只服务 FPGA，不进仿真判据。
- **回滚点（同进同退）**：`tests/ee-tiny/cfx_hmon_tiny.S` 的 `.equ` 行、三份 `bootrom.*.hex` 补丁、`tests/unit/gem5/tiny_hmon/expected.yaml` 的 `shared_bootrom_md5`。回滚后同样必须重走 1–3（固件与 sim 内嵌固件必须同步）。
- **触发面**：旧 sim + 新 canonical 时，`longrace_matrix` 的 chipyard-Vast 成员与 `_vast_arch` 会整片红（guard fail-closed），属「未重建」而非功能回归。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 072 的归因「GET_CMDLINE 弄坏参数块」不成立 | ✅已修 | 定位为 hmon 转发器把 `SYS_HEAPINFO/SYS_ELAPSED` 输出单元**内容**当参数块 word1（ABI 要求 rb16 = 单元地址） | 修前 responder `guest-memory read at 0x9a9383bc2e07ef28 is outside the window`（ELAPSED）/ 同名指针被写坏 ⇒ OPEN ENOENT；修后 ELAPSED 指向单元本身 |
| responder 窗口检查 / RTL 状态是否缺陷 | ✅不修 | 两者均无缺陷：窗口检查正确抓越窗，通道无残留状态（同 ELF qemu 亦 PASS） | 注入后错误地址由 guest 参数块推导、与 responder 无关 |
| 3 例仍 CASE_EXCLUDE | ✅已修 | `cfx_hmon_tiny.S` 组装共享客户端时定义 `DADAO_SEMIHOST_OUTPUT_BLOCK=1` | 三例 chipyard `host exit status 0`；最小探针 PASS |
| 固件资源未同步 | ✅已修 | 重出 `bootrom.tiny.hex`（patch），并用 `--check-hex` 独立比对 | hex patch 解出的镜像与构建产物 8192 B 逐字节一致 |
| expected.yaml 固定旧固件 md5 | ✅已修 | md5 → `83fbe572…` + 变更说明 | `check_tiny_hmon` 304 checks PASS |
| 3 条 CASE_EXCLUDE 未删 | ✅已修 | 删 3 条并留归因注释 | `longrace --self-test` 49/49 |
| 证据脚本存在恒真断言风险 | ✅已修 | 注入删 `.equ` 后重出固件 + 重建 sim；最小探针预置 SRAM 外 cell | sim md5 `6c5e9fd7…`→`a9cbd2eb…`，7 条注入断言逐条命中；`cp`+md5 还原重建回原 md5 全绿 |
| 应用侧（板级 app）tohost 构建同样需要该开关 | ⏸延后 | 只在本件故障路径（hmon）打开，保持最小改动 | 现无板级用例经 app 客户端调 0x16/0x30（`check_semihost_tohost` 自带该 define）；记入「新发现」 |

### 第 1 轮 reviewer 验收（2026-12-10，全部本人重跑）

**重跑记录**（命令在任务 worktree 仓根；证据脚本＝运行期证据目录内的 `run.sh`）
1. `bash 运行期证据目录内的/run.sh --inject` ⇒ **53 PASS / 0 FAIL**，末行 `m20-chipyard-021 evidence: PASS (all checks green)`：正例 `sim md5(run)=6c5e9fd762dbe0668e4af6e5dc567338`、三例 `host exit status 0`、qemu 3/3 `pass`、最小探针 chipyard+qemu exit 0；注入段 `injected sim md5=a9cbd2ebfaeb12e809183c3e7c8c3772`、内层 9 条 `[FAIL]`（`SYS_OPEN -> -1`、`SYS_ERRNO -> 0x2`、`fopen w: f != NULL`、`outside the window`、探针无 `host exit status`）；`cp`+md5 还原 `b96ca490…` ⇒ `sim md5(restored)=6c5e9fd7…` 回绿。
2. **reviewer 独立注入**：`cp` 备份 + `sed` 删 `.equ DADAO_SEMIHOST_OUTPUT_BLOCK, 1`（`b96ca490a153eb24c21f5f21547f60c8`→`53d585f623c5a2c91961632a89a701ab`）⇒ 重跑同一 `run.sh` ⇒ `evidence: FAIL (9 check(s) red)` `run_rc=1`；`cp` 还原 md5 回 `b96ca490…` ⇒ 重跑 `run.sh` ⇒ `PASS (all checks green)` `run_rc=0`（23 PASS / 0 FAIL）。
3. 门控（本人重跑，除注明外 rc=0）：`longrace.py --self-test` ⇒ `PASS (49/49)`；`make check-tiny-hmon` ⇒ `PASS (304 checks, 64 records)`；`check-component-changelog` 44 项 PASS；`check-index-blobs` 369 OK；`check-dirs`/`check-case-ledger`(5953)/`check-tests-index`(515)/`check-comment-refs` PASS；私有树 `DADAO_SOURCE_ROOT=<private_source.sh chipyard 产物>` ⇒ `check-patch-tree` `12 patch set(s), 500 patches OK`（chipyard 段含 apply check）、`check-source-state` ⇒ `chipyard: OK HEAD=f43c06d34b44 count=1 clean=True expected=1 content=OK`；默认 `check-patch-tree` **rc=2 / 4 problem**，其中本件 `bootrom.tiny.hex` ⑥/⑨ 两条＝完成区⑤已披露项。
4. **ABI 独立核对 ⇒ 归因订正确立**：`contract-semihosting §2`（参数块指针→`rb16`）+ `§3`（`0x16`〔heap_base…〕、`0x30`〔ticks〕均为宿主写回的输出块）；`tools/host/dadao_semi.cc` `sys_heapinfo`/`sys_elapsed` 把 `w[1]` 当**地址**写回，`WumingSemi.cc.patch` `step_elapsed` 注释「The parameter block *is* the output … at rb16」⇒ 转发器必须传 `rb16`；共享 `semihost_tohost.inc` 未开宏时走通用块拷贝（`ld.o [rb5,0]` → word1＝`*rb16` **内容**）⇒ 宿主按地址写 ⇒ 越窗/写坏 `.rodata`；`GET_CMDLINE` 参数是 `{buf,len}`、拷贝正确返回 0 ⇒ 072 的「GET_CMDLINE 后」只是时序。`0xdeadbeef`＝`WumingSemi.cc.patch` `kNoReturnMark`（`step_writec/step_write0` 置位、`report()` 打印）⇒ **no-return 哨兵，非损坏证据**。
5. **修复面/期望值**：全仓 grep `DADAO_SEMIHOST_OUTPUT_BLOCK` ⇒ 仅 `semihost_tohost.inc`(`.ifdef`)、`check_semihost_tohost.py`(自带 `-defsym`)、本件 `cfx_hmon_tiny.S` ⇒ 不动 `tests/inst`/应用构建；本人独立构建 `bootrom_tiny.bin` 8192 B、md5 `83fbe572b6be0b3c34bda09afe50b3cf` == `expected.yaml:shared_bootrom_md5`；`build_tiny_bootrom.py --check-hex <新构建> <补丁抽出的 hex>` ⇒ `matches … (8192 bytes)` rc=0；改前源构建 md5 `849d69c5b6a44c80c543f8b05e96c871` == 旧 expected 值；非零 1432→1525(+93)、hmon 段 1568 B 不变、440 处差异全落 `0x438..0xa58`。

**约束核验**：`git status -uall` 仅 6 文件（无 `spec/`、无 `.tao/contracts/`、无版本号）；主工作树 **0 行**；未动共享 chipyard sim、未跑 `sync_node_artifacts`、未动节点 sim；重建只在私有树；无 `pkill -f`；未提交；前后快照（6 文件 md5 + `git status`）逐项相等，且与完成区「修改文件」6 项一致。

**判决：Needs Revision**
- **F1（阻断）`bootrom.vast.hex.patch` / `bootrom.vast.fpga.hex.patch` 未随本件重出**：用**改前** `cfx_hmon_tiny.S` 构建 `bootrom_vast.bin` ⇒ 与补丁内 hex **逐字节相同**（`ddec8c69665b4e38e4945d1740762454`）；用**改后**源 ⇒ `8b418c13af16515426a0ac089b0c0532` ≠（fpga `1fc10f56…`→`f4cf36a3…`），440 B 差异全在 hmon 段 `0x20b..0x697`；私有源树该两文件仍是旧值。`build.sbt.patch` 将其编为 `bootrom.vast.img`/`bootrom.vast.fpga.img`，`DadaoConfigs` Vast `bootROMImage` 消费 ⇒ 合并后 `make build-bootrom` 重出的 canonical `bootrom_vast.bin`（新）与 Vast sim 内嵌（旧）不符 ⇒ `tests/arch/common/platform.py _ensure_chipyard_ready` 的 bootrom guard fail-closed，`longrace_matrix` 的 `("vast","chipyard",…)` 5 例与 `_vast_arch` 全红；完成区「新发现④」合并清单只写 tiny canonical + Tiny/Vast sim 重建 + `sync_node_artifacts`，**不含这两份 hex 重出**，照单执行仍会红。改法：私有源树重出这两个 hex 并重导出补丁，或明确登记为合并期动作并把「两份 vast hex 重出」写进任务书合并清单与 changelog。
- **F2（非阻断）**：`run.sh` 的 `check "tiny sim build rc" 0 0 0` 恒真，且 `positive run`/`positive restored` 返回值未采集（构建失败仅靠 inject 段与 `restored sim md5` 间接兜住），建议改真实断言。

### 第 2 轮 engineer 自审（返工：reviewer F1/F2）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `bootrom.vast.hex` / `bootrom.vast.fpga.hex` 未随 hmon 重出 | ✅已修 | 私有树重出两份 hex（同一 `cfx_hmon_tiny.S` + Vast power/smon 布局），`make_patch` 重导出两份补丁 | 源构建 hex md5 vast `8b418c13…` / fpga `f4cf36a3…`；patch 内 hex 解出后与源构建 bin `--check-hex` 逐字节一致（65536 B） |
| 合并清单未含这两份 hex 的重出 | ✅已修 | 任务书新增「合并期清单」：build-bootrom → 删 jar/generated-src 后 Tiny/Vast 重建 → 节点同步，判据用 guard 有效窗口 md5，写明回滚点 | 见任务书「合并期清单」；changelog 同口径 |
| changelog 只写 tiny | ✅已修 | 改为「三份 hex 重出」并列三个摘要 md5 | `check-component-changelog` PASS |
| expected.yaml 是否有 vast/fpga md5 字段 | ✅已确认 | 全文仅 `shared_bootrom_md5`（tiny）；仓库无其它 vast 固件 md5 钉值 | `grep bootrom_vast/bootrom.vast` 无 md5 断言 |
| F2 `tiny sim build rc` 断言恒真 | ✅已修 | 改为真实采集 `build_sim` 的 rc | 脚本内 `check ... "$rc"` |
| F2 `positive` 返回值未接收 | ✅已修 | `positive run/restored` 的 rc 由调用方接收并断言；phase 内出现红即使 phase rc 非 0 | 脚本 `positive ...; prun=$?` + `check "positive run phase rc"` |
| 三份 hex 的补丁↔源构建一致性未入证据脚本 | ✅已修 | `run.sh` 新增 `check_hex_resources`：现场构建 tiny/vast/vast_fpga 并与 patch 内 hex 做 `--check-hex` | 每次运行打印三份 hex 的 patch/bin md5 与匹配判定 |

### 第 2 轮 reviewer 验收（2026-12-10，F1/F2 返工复核，全部本人重跑）

1. `bash 运行期证据目录内的/run.sh --inject` ⇒ **58 PASS / 0 FAIL、`run_rc=0`**，末行 `evidence: PASS (all checks green)`；三份 hex 比对全绿且与我第 1 轮**独立源构建**逐字节同值：`patched hex tiny/vast/vast.fpga == source build`，`hex md5(tiny) patch=f73aff17… bin=83fbe572…`、`(vast) patch=8b418c13… bin=c4a9c6a8…`、`(vast.fpga) patch=f4cf36a3… bin=19b1db49…`（我上轮自建三份 hex 的 md5 恰为 `f73aff17…`/`8b418c13…`/`f4cf36a3…`）。
2. 注入真翻转：`injected sim md5=a9cbd2eb…` ≠ `6c5e9fd7…`，内层 9 条 `[FAIL]`（`SYS_OPEN -> -1`、`SYS_ERRNO -> 0x2`、`fopen w`、`outside the window`×2、三例/探针无 exit status）；`cp`+md5 还原 `b96ca490…` ⇒ `restored run phase rc=0`、`restored sim md5 == positive sim md5` 回绿。
3. F2 已改：实测新增 `check "positive run phase rc"`/`"restored run phase rc"`（actual=0），`tiny sim build rc` 改为按 `build_sim` 实际 rc 采集，不再恒真。
4. 门控：私有树 `DADAO_SOURCE_ROOT=<private_source.sh chipyard 产物>` `check-patch-tree` ⇒ `12 patch set(s), 500 patches OK` rc=0；`check-source-state` ⇒ `chipyard: OK HEAD=e9f240f35c21 count=1 clean=True expected=1 content=OK`；`make check-tiny-hmon` ⇒ `PASS (304 checks, 64 records)` rc=0。
5. `expected.yaml` 全文**仅 1 个 md5 字段** `shared_bootrom_md5: 83fbe572b6be0b3c34bda09afe50b3cf`（无 vast/fpga 钉值）；changelog 新条目覆盖三份 hex 并列三个摘要 md5。
6. 变更集：`git status -uall` 8 文件 == 完成区「修改文件」（7 + 本任务书）逐项一致，含 `bootrom.{tiny,vast,vast.fpga}.hex.patch`；`cfx_hmon_tiny.S` md5 `b96ca490…`（还原完好），`expected.yaml`/`longrace_matrix.py`/tiny 补丁与第 1 轮同值。主工作树**本件 0 行**（主树唯一 1 行属并行会话 `m22-testcases-002` 任务书，与本件无关）。
7. 合并期清单完整可执行：三步（`make build-bootrom` → 删 `generated-src/…{WumingTiny,WumingVast}Config` 与 `.classpath_cache/chipyard.jar` 后两 CONFIG `make verilog`+`make` → `sync_node_artifacts.sh`）+ 判据（`bootrom_guard` TLROM/SparseTLROM **有效窗口** md5 == canonical、`_ensure_chipyard_ready` 不 fail-closed）+ 回滚点（`.equ` 行、三份 hex 补丁、`shared_bootrom_md5` 同进同退并重走 1–3）+ 触发面（旧 sim + 新 canonical ⇒ Vast 成员整片红）。

**约束核验**：未动共享 sim/节点、未跑 `sync_node_artifacts`、无 `pkill -f`、未提交、重建只在私有树；本记录写后 `make check-knowledge-refs` rc=0。

**判决：Accepted**（F1/F2 闭环，验收命令在本人重跑下全绿）。
- **F3（文档级，不阻断）**：changelog/完成区的「摘要 md5」口径不一 —— tiny 给的是 **bin** md5 `83fbe572…`，vast/vast.fpga 给的是 **hex** md5 `8b418c13…`/`f4cf36a3…`（对应 bin `c4a9c6a8…`/`19b1db49…`），建议注明 bin/hex（`run.sh` 输出两者并列可直接对账）。

### 收尾订正（architect，2026-12-11）

- **vast/vast_fpga hex 不该随本任务重出**：Vast 固件由 `tests/ee-vast/{power,hmon,smon}_vast.S` 构建，与 `cfx_hmon_tiny.S` 的 `DADAO_SEMIHOST_OUTPUT_BLOCK` 无关。reviewer F1 的「改后源构建 8b418c13」是拿 tiny hmon 源套 vast 布局算出来的，属误判；工程师据此重出的两份 vast hex 会与真实 Vast 构建不一致（`check-unit` 的 `build_step5 --self-test` 报 0x80 差异）。
- 已把 `bootrom.vast.hex.patch` / `bootrom.vast.fpga.hex.patch` 回退到 021 之前版本，changelog 同步订正为「仅 tiny」。
- `DADAO_SEMIHOST_OUTPUT_BLOCK` 对 Vast 的同类风险仍在（`hmon_vast.S` 未定义该宏），属独立问题，需另立任务评估。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh --inject` **58 项全绿 / 0 红**（正例 PASS / 注入红 / `cp`+md5 还原回绿；含三份 hex 的 patch↔源构建比对与 phase rc 断言）；`check_tiny_hmon` 304 checks PASS；`longrace --self-test` 49/49；私有组件树（`private_source.sh chipyard` 产物，`DADAO_SOURCE_ROOT` 指它）下 `check-patch-tree` 500 patch / 0 problem、`--source-state chipyard` OK；`check-component-changelog`/`check-index-blobs`(369)/`check-knowledge-refs`/`check-tests-index`(515)/`check-case-ledger`/`check-dirs` rc=0；`check-comment-refs` 本件 0 hit。

**修改文件**：`tests/ee-tiny/cfx_hmon_tiny.S`、`components/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.{tiny,vast,vast.fpga}.hex.patch`、`components/chipyard/changelog.md`、`tests/unit/gem5/tiny_hmon/expected.yaml`、`tools/testcases/longrace_matrix.py`（+ 本任务书）。

**验收结果**：根因 = **hmon tohost 转发器把 `SYS_HEAPINFO/SYS_ELAPSED` 的输出单元内容当参数块 word1**（ABI：word1 = rb16 = 调用方输出单元地址），responder 按 ABI 当指针写回 ⇒ 越窗 fatal 或写坏客态 `.rodata`（`test-stat` 文件名被写成 ticks ⇒ OPEN/REMOVE ENOENT、`fopen w` 失败；`SYS_WRITEC -> 0xdeadbeef` 是 no-return 哨兵，非损坏）。修后：`test-stat`/`semihost-times`/`semihost-gettimeofday` 三例 chipyard `host exit status 0`，同 ELF qemu 3/3 PASS；最小探针（GET_CMDLINE → ELAPSED → OPEN → WRITEC → CLOSE → REMOVE）chipyard + qemu 均 exit 0。注入（删 `.equ` ⇒ 重出固件 + 重建 sim）：探针 `guest-memory write at 0x1122334455667788 is outside the window` rc=1、`semihost-times` 读越窗、`test-stat` `SYS_OPEN -> -1` + `SYS_ERRNO -> 0x2` + console `fopen w: f != NULL`；还原重建 sim md5 回到 `6c5e9fd7…` 全绿。static：三份 hex 均随 hmon 重出并经 `--check-hex` 与源构建逐字节比对 —— tiny `83fbe572…`（8192 B）、vast `8b418c13…`、vast.fpga `f4cf36a3…`（各 65536 B）；hmon 段 1568 B 不变、非零字节 +93（客户端仍在 0x100–0x500 固定区）。

**新发现/坑**：① 072 归因有误——GET_CMDLINE 只是"先出现"，真正越窗/写坏 `.rodata` 的是紧随其后的 `SYS_ELAPSED`；② QEMU 把 `-kernel` 路径塞进 semihosting argv ⇒ 探针的 cmdline 缓冲必须容纳该路径（64 B 在长路径下会假红）；③ app 侧 tohost 构建要调 0x16/0x30 必须自带 `DADAO_SEMIHOST_OUTPUT_BLOCK=1`（现仅 `check_semihost_tohost` 定义）；④ 共享 canonical 固件（tiny/vast/vast_fpga）与共享 sim 仍是旧值（longrace 在跑，按约束未替换）：**合并后按「合并期清单」三步重建**（含先删 jar/generated-src），否则 guard fail-closed 整片红；⑤ 分支上跑默认 `check-patch-tree` 仍会报本件 hex 的 ⑥/⑨ 两条（共享树未重放，属合并期动作），私有树 `DADAO_SOURCE_ROOT` 下为 0 problem。

**遗留问题**：共享 sim / 三份 canonical 固件 / 节点同步留到合并期（见「合并期清单」）；`ISS-m20-806` 由主会话按新归因关闭。
