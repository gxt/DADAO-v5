# m21-testcases-011: 随机差分——QEMU 腿与两方差分驱动

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-010`
**可并行分片**：否（`tests/fuzz/legs/qemu.py`、`driver` 单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

IDL↔QEMU 是第一对可运行差分。QEMU 用 `qemu-system-dadao` 跑同一 ELF，trace 走现有 `idl_qemu_trace.py` 或等价（如无现成 hook，按 `tests/ee-tiny/run_inst_tiny.py` 的 QEMU 腿取签名/退出，trace 用现有工具）。

## 范围

1. `tests/fuzz/legs/qemu.py`：镜像 → QEMU 运行 + trace/签名/退出码。
2. `tests/fuzz/driver.py`：IDL↔QEMU 按 `seq` 对齐、字段比对、失败定位、报表（JSON）。
3. Makefile：`check-isa-fuzz` 冒烟入口（100 例，种子固定）。

## 验收

1. 100 例 IDL↔QEMU 逐字段一致（或差异按 `known-diff` 显式登记，不得静默）。
2. 注入：改 QEMU 侧一条 trace/签名 ⇒ 差分 FAIL 并定位；`cp`+md5 还原回绿。
3. 报表含种子/清单哈希/失败 `seq`+字段。
4. 只改 `tests/fuzz/` + Makefile（如需 target）+ 任务书；不改 `spec/`/`contracts/`；不提交/不 push。
5. 完成区 ≤30、无运行期路径。

## 完成区

**测试结果**：证据脚本 27/27 CHECK PASS（rc=0）；100/100 例 IDL↔QEMU 逐字段一致（每例 1 处已登记 known-diff `semihost-syswrite-rd8`、未登记差异 0）；`test_qemu_leg.py` 14/14、`test_idl_leg.py` 14/14。
**修改文件**：`tests/fuzz/legs/qemu.py`（新：QEMU 腿+两方差分+known-diff+收缩接点）；`tests/fuzz/test_qemu_leg.py`（新：判据正/负分支、真实两方差分、注入未知差异、收缩接点）；`tests/fuzz/run.py`（`--engine qemu`、报表 `fuzz-diff/1`、`failure_details`）；`tests/fuzz/legs/idl.py`（`run_words(init_state=…)`）；`tests/fuzz/legs/__init__.py`；`Makefile`（`check-isa-fuzz`；成功即删本次 workdir）；本任务书。
**验收结果**（运行期证据目录内的 `run.sh`，结尾 ALL CHECKS PASS）：
- 批跑：`batch_rc=0`；报表 `schema=fuzz-diff/1`、`engine=qemu`、`baseline=idl`、`seed=21011`、`manifest_sha256` 与清单实测哈希一致、`known_diffs=100`、`known_diff_kinds=["semihost-syswrite-rd8"]`、`failures=0`。
- 独立复算（不调产品 compare/classify）：100 例首条 `pc==entry`、`seq` 连续、字段/宽度/`dst` 顺序/禁 `rb0`/`rd0` 全过、QEMU/IDL 记录数相等；每例登记 seq 经独立解码是唯一 `SYS_WRITE` trap（`records=31600`、`problems=0`）。
- 确定性：100 对 `trace.r0/r1` md5 逐对相同；注入 A（改 QEMU trace 一条 `val`）⇒ `--compare-trace` rc=1 定位 `seq=<n> field=val`，`cp`+md5 还原后 rc=0。
- 注入 B（改 QEMU 基线 trace）⇒ 批跑 rc=1、`基线差分: seq=<n> field=val`；还原 md5 相等、批跑回绿、默认段 trace md5 未变；`make check-isa-fuzz`（gate.lock 下）输出 `100/100 例通过` + `PASS`、EXIT=0。
- 卫生：`check-isa-fuzz` 成功后按本次精确 workdir（`harness/isa-fuzz/<本次 pid>` 前缀校验）删除、失败保留现场并打印路径；复跑 rc=0 后该目录不存在（注入失效时保留 3 例现场 + 3 份 trace，`cp`+md5 还原后回绿且目录删除）。

**新发现/坑**：
1. IDL 参考必须用 QEMU 观测的**入口态**起跑（`init_state`）：不 seed 时 BootROM 入口残留（如 `rd20/rd25`）从 seq=38 起制造假差异（口径 `idl/docs/trace-format.md §2.2/§5`）。
2. IDL 执行器无块写通道 ⇒ `SYS_WRITE` 返回请求长度且不落 semihosting 字节流，QEMU 真写并返回 0 ⇒ 只窄口径豁免 `rd8`（`KNOWN_DIFFS` 同时校验 id/服务号/cfxha/寄存器集合）。
3. QEMU impl-defined 服务集合（0x03/0x10/0x18/0x20）与 IDL `_IMPL_DEFINED_SERVICES` 不一致（缺 0x04/0x19）；当前 epilogue 只用 0x05/0x18，trap-mode 前需复核。
4. `idl_qemu_trace.observe(keep_log=…)` 会把 semihosting 临时文件留在系统临时目录；本腿自建 `observe` 复用其 parse/collapse/entry_state，dump 与 guest 字节流都落运行期目录。
5. 日志根有 A3 命名门控，批跑 workdir 改用测试产物根 `harness/isa-fuzz/`（`harness` 已在 `manage_tests.SCOPE_MAP`）；`make check-isa-fuzz` 走 gate.lock，本次等到一个已死会话的 stale 锁 ~97 s 后跑绿。

**遗留问题**：
- trace 无内存写回 ⇒ 签名只对「QEMU 自产字节流长度/哈希 + 产品侧 24 B 断言」；与 IDL 逐字节比需给 IDL 加块写通道（另立任务）。
- `--shrink` 仅 qemu 腿可用（IDL 腿无对齐入口态的第二方，rc=2 显式拒绝）；本批无失败例，收缩判据由 `test_shrink.py`/`test_qemu_leg.py` 覆盖，未做真实失败例长收缩；gem5/RTL 腿不在本件。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 `legs/qemu.py`/`run.py`/`test_qemu_leg.py`/`Makefile` 改动 + 证据脚本，当场修复项：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| known-diff `val` 分支用 `left ∩ right` 取寄存器名（值是十六进制串，交集恒空 ⇒ 登记永不命中） | ✅已修 | 改为取基线记录 `dst`，`dst` 分支才用两侧集合 | 2 例批跑由 FAIL→PASS；`test_01_val_diff_matches` |
| `qemu=None` 被 `str()` 成 `"None"` 传给 `run_qemu` ⇒ FileNotFoundError | ✅已修 | `qemu or qt.DEFAULT_QEMU` | `test_qemu_leg.py` 14/14 |
| 测试 `_record(cfxha=63)` 只覆盖记录字段、未进指令编码（用例假失败） | ✅已修 | `_record` 把 `cfxha` 传入 `_trap_word` | 14/14 |
| 证据脚本签名路径写错（漏 `<stem>.` 前缀） | ✅已修 | `semi.r0.out` → `<stem>.semi.r0.out` | `independent_report` 0 problems |
| 证据脚本 `default_phase_untouched` 两侧同一表达式、签名断言自比（恒真） | ✅已修 | 注入前抓 md5 再比；签名改与字节流文件/哈希对账 | 27/27 CHECK PASS |
| 证据脚本按「报表 seq」自身反查 known-diff（自证） | ✅已修 | 独立解码全 trace 找唯一 `SYS_WRITE` trap，再与报表 seq 对账 | `problems=0` |
| Makefile workdir 放日志根下触发 A3 命名门控 | ✅已修 | workdir 改测试产物根 `harness/isa-fuzz/`，日志 `check-isa-fuzz.log` | `check-run-artifacts`/`check-test-artifacts` PASS |
| `--shrink-against`/`_second_leg` 对 IDL 腿无法对齐入口态（假发散） | ✅已修 | 删除该参数；`--shrink` 仅 qemu 腿，IDL 腿 rc=2 显式拒绝 | `idl_shrink_rejected=2` |
| 未登记差异是否真能 FAIL（防登记吞掉一切） | ✅已验证 | 单测注入非 known seq 的 `val` + 错退出码 | `test_01/02` 断言未登记 + `wrong_exit_code` |
| reviewer 验收后：`check-isa-fuzz` 每次留 ≈5.5 GB workdir | ✅已修 | Makefile 成功后按精确路径删本次 workdir（带 `harness/isa-fuzz/` 前缀校验）；失败保留并打印路径 | 复跑 rc=0 且目录不存在；注入失效⇒FAIL 保留 3 份 trace，`cp`+md5 还原后回绿且目录删除；证据 39/39 |

判决：9 项 finding（含 reviewer 验收后 1 项）全部已修/已验，无未修项。状态置「待验收」。


#### 第 1 轮 reviewer 验收

**重跑（任务 worktree、仓库根执行；证据指运行期证据目录内的 `run.sh`）**
- `run.sh` 首跑 rc=0（`27 CHECK PASS / 0 FAIL`，`independent-report: cases=100 records=31600 problems=0`）；注入 A/B 两次 rc=1（见下）；还原后末跑 rc=0、27/27 同输出。
- `make check-isa-fuzz`（gate.lock 下）rc=0：`run: 100/100 例通过（engine=qemu repeat=2 jobs=48 known-diff=100 耗时 7.2s）` + `check-isa-fuzz: PASS`；`make _locked-check-isa-fuzz` 单跑 rc=0（14.4 s）。
- `python3 tests/fuzz/test_qemu_leg.py` → `Ran 14 tests … OK` rc=0；`test_idl_leg.py` → 14/14 rc=0。
- 报表复算：`schema=fuzz-diff/1 engine=qemu baseline=idl seed=21011 count=100 failures=0 known_diffs=100 known_diff_kinds=[semihost-syswrite-rd8]`；`manifest_sha256` 报表值 == 清单实测 `88889f7f…a23eae`；100 例 `records=316`、QEMU/IDL 记录数相等、两侧退出码 == 清单例号哈希；`failure_details=[]`。
- 确定性：`determinism_pairs=100 mismatches=0`。

**known-diff 窄口径（本件最大风险）：真实数据注入（ex000，known seq=307）**
- 正分支命中；7 条负分支全 `None`：真实 `rd8` 记录 seq=198（`sub.so`，非 trap）改 `val`、同服务换 rd9、rd8+rd9 双寄存器、同寄存器换服务 0x06（`semihost_service` 实测 0x6≠0x5）、known seq 换 `pc`、缺记录、seq 错位。
- 全批复算：100 例各 1 处差异、`unregistered=0`，全部窄口径命中。

**反例注入 → FAIL → 还原 → 回绿（改被测 `legs/qemu.py`；`cp`+md5 还原，未用 git 还原）**
- 注入 A（`classify_known_diff` 无条件放行）⇒ `run.sh` rc=1、`CHECK FAIL unit_qemu_leg`（6 failures+1 error，负分支全红）；还原 md5 `594e691a…` 相等。
- 注入 B（`diffs=[]` 假装两方全等）⇒ `run.sh` rc=1、`CHECK FAIL independent_report` + `unit_qemu_leg`（批跑仍打印 `100/100 例通过 … known-diff=0`，靠独立复算抓到）；还原后 rc=0、27/27。
- 自注入：基线 trace 改 `seq=51`（非 122/307）⇒ rc=1、`基线差分: seq=51 field=val` 定位，`cp` 还原 md5 相等 ⇒ rc=0；`--compare-trace` 改 `seq=61` ⇒ rc=1 定位、还原 rc=0。
- 脚本审核：27 条断言均有可达 FAIL（上两注入即证），无恒真/两支同源；注入段用独立目录（默认段 ≠ 注入段）；主树实测 `run.sh: refusing to run in the main worktree` rc=2。

**约束核验**
1. 100 例逐字段一致、known-diff 显式入报表、未登记差异 0 ✅（本人重跑）。
2. 注入 QEMU 侧 trace ⇒ FAIL 并定位、`cp`+md5 还原回绿 ✅。
3. 报表含种子/清单哈希/失败 `seq`+字段 ✅（注入失败时 `failure_details` 实测含 seq+field）。
4. 改动面 = `tests/fuzz/**` + `Makefile` + 任务书；`spec/`/`contracts/` diff 0 行；`git status` 与开工快照逐行相同；`git ls-remote origin refs/heads/m21-testcases-011` 为空（未 push）✅。
5. 完成区 20 行、无运行期路径（构建树/临时目录/宿主绝对路径）✅。
- 复用 ✅：`legs/qemu.py` 仅调 `idl_qemu_trace` 的 `run_qemu/parse_dump/entry_index/collapse/entry_state/derive_trace/elf_entry/ImageMap/Decoder/_machine_profile`（逐一 grep 确认存在），无自写 dump 解析或第二份 trace 派生。
- Makefile ✅：`check-isa-fuzz` 入 `GATE_LOCKED_TARGETS`、`help` 有条目、`ISA_FUZZ_SEED=21011` / `ISA_FUZZ_COUNT=100` / `--repeat 2`、`TEST_JOBS=核数×3/4`（实测 jobs=48）；主树实测 `No rule to make target 'check-isa-fuzz'` rc=2（改动未合入），`run.sh` 的主树拒绝只作用于证据脚本、`run.py`/Makefile 无主树限制 ⇒ 合入后主树可跑，两者不冲突。

**finding（不阻断，交 architect 定夺）**
- `make check-isa-fuzz` 每次在测试产物根留 `harness/isa-fuzz/<pid>` ≈ 5.5 GB（100 例 × 2 份 29 MB QEMU dump），`run.sh` 只清自己那一次；建议 target 成功后清 workdir、失败留现场。`check-run-artifacts`/`check-test-artifacts` 实测 PASS（不拦）。
- known-diff 无 seq 白名单（按结构匹配任意 `SYS_WRITE` trap 的 `rd8`）：语义成立（IDL 无块写通道对所有 `SYS_WRITE` 成立），7 条负分支已验；报表 `manifest_sha256` 与复算同源（弱断言、非恒真）。

**判决：Accepted**（验收 5 条 + 重点核验 1–6 全部由本人重跑证实；上述 finding 不属验收面）。
