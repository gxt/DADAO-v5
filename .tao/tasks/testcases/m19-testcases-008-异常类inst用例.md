# m19-testcases-008: 补异常类 inst 用例（ISS-547 收口）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m21-chipyard-008`
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：已验证
**派发条件**：无（随时可派；不写 chipyard 补丁）

## 背景

`ISS-547`：`m21-chipyard-008` 把异常判定拆成两段（`ILLI`/`UNDI` 与 cfx 地址/权限在 `sDec`；RAS/MALIGN/CFXESC/TLB 在 `sExec`），但 45 张 oracle 图不含 `tests/inst/11-cfx/*` 与 `ILLI`/`UNDI`，该语义改动目前**只有源码核对 + `static` 断言覆盖、没有功能回归**。后续每一刀都可能再动这条路径，缺一条固定回归。

## 目标

1. 在 `tests/inst/` 增补异常类代表例（各一条即可，规模按「一能力一向量」）：
   - **非法指令**（`ILLI`）与**未定义指令**（`UNDI`）各一条，覆盖「译码段判定」路径
   - **cfx 地址异常**与**cfx 权限异常**各一条，覆盖 `sDec` 里的 cfx 地址/权限检查
   - 若已有现成向量（`tests/inst/11-cfx/` 等）可直接纳入代表集，不重复造
2. 纳入 `tests/inst` 的 oracle 图与代表集清单，使后续时序任务的 46 例回归自动包含这些例。
3. 期望值必须**独立派生自 spec**（不从 RTL 反推）：退出码按 spec §7.1 分段编码；`cause_info` 按 spec 的异常记录口径。

## 验收（逐条贴真实 rc/输出）

1. 新增/纳入的用例在 chipyard 上跑通，签名**逐字节**与 spec 派生的期望一致（贴用例名与签名/退出码）。
2. 代表集清单更新后，回归总数与 `check-case-ledger` / `check-tests-index` 一致（rc=0）。
3. **可达 FAIL ≥2 路**：① 把某条期望退出码改错 ⇒ 该例红；② 把 RTL 的 `sDec` 判定改成 `sExec`（或反向）⇒ 至少一条异常例行为变化（如无法在预期时点进入 hmon）并给出真实输出；均 `cp`+md5 还原回绿。
4. 不改 chipyard 补丁实现（只读）；不改 spec 语义；不升版本号；不接板。
5. `ISS-547` 关闭并更新 issue 计数锁；`check_issues.py` rc=0。
6. 完成区 ≤30 行，不写具体 `.work/**` 路径。

## 约束

独立 `git worktree`；**不提交 git**；测试向量与期望值不得从 LLVM/QEMU 生成（须独立派生自 `spec/`）。

## 完成区

**测试结果**：运行期证据脚本 `run.sh all` rc=0（list/gates/func/inject-expect/inject-sdec 全过；`static` 单独跑 rc=0、三项 PASS；func 4/4 镜像 chipyard+qemu 逐字节一致、rc=0）。
**修改文件**：`tests/inst/representative.txt`（新，49 图 + 1 零号探针 = 50）、`tests/inst/README.md`、`tools/testcases/inst_representative.py`（新）、`.tao/knowledge/issues-m19.yaml`（ISS-547 closed）、`manifests/issues-counts.lock.toml`（`check_issues --update`）、本任务书。
**验收结果**：
- 代表集（复用既有向量，不新造）：`fence_ciii_cfx.S`(ILLI)、`undi_reserved.S`(UNDI)、`cfx2rc_crrr_cfx.S`(CFXREG)、`cfxreg_deny_cfxperm.S`(CFXPERM)。chipyard sim md5 `d043f916…`（私有树；`static` 三项 PASS：017 `sDec` / `sDec` live fault / 018 `split=2`）；qemu md5 `bcff8cdd…`。
- 签名（chipyard = qemu 逐字节）：fence `3d8017be…`112B；undi `d41d8cd9…`0B（纯故障链）；cfx2rc `01ae6479…`112B；cfxreg_deny `2bbaff33…`24B；4/4 rc=0，链例 + 故障链 17 例全过。四向量的检查点期望内联在 `.S`（`spec/` 派生），签名只作回归指纹、不作期望值。
- 门控：`check-case-ledger` rc=0（5899 条 = asm 5333 / lit 566）、`check-tests-index` rc=0（514 条）、`validate-vectors` rc=0（274 载体 / 16 非 id）、`check_issues` rc=0（90 open / 87 closed）。代表集校验 49 图；5 类注入反例均 FAIL-as-expected。
- 可达 FAIL ①（期望）：fence 15 `ILLI→UNDI`（md5 `adbdd0d1…→92f361da…`）⇒ 该镜像 rc=15 红；`cp`+md5 还原回 `adbdd0d1…` ⇒ 4/4 绿。
- 可达 FAIL ②（RTL）：`sDec` 的 ILLI/UNDI cause id/info 改用 sExec 寄存器视图（`d`/`inst`），源码 md5 `92cdda26…→55e9eb3a…`、sim `d043f916…→0d5148d7…` ⇒ `undi_reserved` rc=1 红（`SYS_EXIT code=0x1`，cause 错分类；其余 3 例绿）；`cp`+md5 还原源码 `92cdda26…`、重建 sim 回 `d043f916…` ⇒ 4/4 绿。
**新发现/坑**：① bash 动态作用域：`run_images` 的循环变量 `f` 覆盖 `inject_expect` 的源文件路径，造成「已还原」假象（md5 比到签名文件）；改 `sigf` 并核对源文件 md5。② `DADAO_INSTALL_ROOT` 指 `.dadao`（SDK 根），不是仓库根。③ conda chipyard 的 python 3.10 无 `tomllib`，证据脚本固定 `/usr/bin/python3`。④ 整段 sDec 判定改寄存视图会让仿真停在 boot 前（max-cycles），改为只换 cause id/info 视图后得到可归因的干净红。⑤ `make verilog` 会静默复用旧生成树，重建前须删 `generated-src/<cfg>` + `.classpath_cache/chipyard.jar`。
**遗留问题**：无。后续时序任务从 `tests/inst/representative.txt` 取代表集（`inst_representative.py --list`）；本证据的 sim 固定在派单基线 015–018（472 patches），不复用共享树后续 M20 补丁集的 sim。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 `tools/testcases/inst_representative.py`、`tests/inst/representative.txt`、README 段、`run.sh` 与 issue 锁变更；实跑见完成区。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `run_images` 循环变量 `f` 覆盖 `inject_expect` 的源文件路径（bash 动态作用域）⇒ 还原写到签名文件 | ✅已修 | 循环变量改 `sigf`；还原后核源文件 md5 | 注入 rc=15 → 还原 4/4 绿，源 md5 `adbdd0d1…` |
| F2 代表集加载器只查前缀/后缀，`tests/inst/../arch/*.S` 可逃出 scope | ✅已修 | `PurePosixPath` 判 `..` 且前两段 = `tests/inst`；自测加 traversal 反例 | 5 类注入均 FAIL-as-expected |
| F3 conda python 3.10 无 `tomllib` ⇒ `run_inst_tiny` 启动失败 | ✅已修 | 证据脚本 `PY=/usr/bin/python3` | `func` rc=0，4/4 |
| F4 `DADAO_INSTALL_ROOT=<repo>` 解析成 `<repo>/cross-toolchain`（错一层） | ✅已修 | 指到 `<repo>/.dadao` | func 4/4 |
| F5 `local tag=$1 plats=$2 work=$EV/work-$tag` 在 `set -u` 下 `$tag` unbound | ✅已修 | 拆成三条 `local` | `bash -n` rc=0，func 跑通 |
| F6 整段 sDec 判定改寄存视图 ⇒ 全核 livelock（无 boot 打印/max-cycles），归因弱 | ✅已修（精确注入） | 只把 ILLI/UNDI cause id/info 换成 `d`/`inst`（条件仍 live） | `undi_reserved` rc=1，还原回绿 |
| F7 代表集清单是否让 `check-tests-index`/ledger 漂移 | ❌不修（已证无影响） | — | 两门控 rc=0；清单不冒充 `.S` 载体 |

**判决**：所有 finding 已处置；`run.sh all` rc=0、两路注入均有可达 FAIL 且 `cp`+md5 还原回绿。状态置 `待验收`。

### 第 1 轮 reviewer 验收

**重跑记录（命令 + 真实输出/退出码，均我在任务 worktree 亲跑）**
- 覆盖：`python3 tools/testcases/inst_representative.py --check` rc=0「49 images (+1 zero probe = 50 func images)」；`--list | wc -l`=49；`--self-test` rc=0（empty/duplicate/missing/outside/traversal 5 反例均 FAIL-as-expected）。清单尾部 4 例 = ILLI `11-cfx/fence_ciii_cfx.S`、UNDI `00-isa-design/undi_reserved.S`、CFXREG `11-cfx/cfx2rc_crrr_cfx.S`、CFXPERM `11-cfx/cfxreg_deny_cfxperm.S`；m21-chipyard-008 证据脚本注释「45 representative」⇒ 45+4=49+1=50，与任务书口径一致。
- spec 派生核对（我逐条对 spec，未采信完成区）：ILLI one-hot `0x0100=1<<8`、UNDI `0x0200=1<<9`、CFXREG `0x0004=1<<2`、CFXPERM `0x80=1<<7` ↔ `spec/DADAO-12 §4.1` 异常原因表；位索引 8/9/2/7 ⇒ `0xF8/0xF9/0xF2/0xF7` ↔ `spec/Kaiwu §7.1` monitor 段（Tiny 恒 hypv）；失败码=点号 ↔ guest FAIL 段 `0x01–0x7F`；`cfxreg_deny` 落点断言 cause_info=触发指令地址 ↔ §4.1「cfx2rd/cfx2rc 拒绝 = 触发指令地址」；ILLI/UNDI 语义 ↔ `SimRISC-11 §5`/`SimRISC-00 §2.9`。四 `.S` 本分支未改（commit 仅 6 文件）。
- 实测：仓库根运行期证据目录内的 `run.sh func` rc=0，4/4 PASS、chipyard=qemu 逐字节：fence `3d8017be…`112B、undi `d41d8cd9…`0B、cfx2rc `01ae6479…`112B、deny `2bbaff33…`24B，与完成区数字一致。
- 我的独立注入（脚本未内置；`cp`+md5 备份后改被测产物）：`cfxreg_deny_cfxperm.S` 期望 cause_id `0x…80→0x…81`（md5 `b08b4ef0…→7875d1e5…`）⇒ 同一 `run.sh func` rc=1、该例双平台 rc=4 红（签名 24B→0B）、余 3 例绿；`cp` 还原 md5 回 `b08b4ef0…` ⇒ 重跑 `run.sh func` rc=0 4/4 绿。
- 主工作树执行同一脚本 ⇒ rc=2「refusing to run in the main worktree」（ISS-left-019 判据实跑确认）。
- 门控（我直跑 make 对应脚本）：`check-case-ledger` rc=0（5899 = asm 5333 / lit 566）、`check-tests-index` rc=0（514）、`validate-vectors` rc=0（274 载体 / 16 非 id）、`check-inst-macro-scope` rc=0 PASS、`check-tasks` rc=0（报告型①=4 含本任务）、`check-knowledge-refs` rc=0（悬空 0）、`check_issues` rc=0（90 open / 87 closed）；另跑 `check_issues --update` rc=0 且锁文件无 diff ⇒ 计数锁确为 `--update` 生成。
- ISS-547：`issues-m19.yaml` status=closed / closed_in=M19 / resolved_by=m19-testcases-008 ✓。
- 私有树/约束：`DADAO_SOURCE_ROOT=<运行期私有 source> check_patch_tree.py` rc=0「12 patch set(s), **474** patches OK」、`--source-state chipyard` rc=0（HEAD=b5f04dc count=1 clean=True），sim md5 `d043f916…` == 脚本 pinned 且路径在私有树；`git diff master...HEAD` 仅 6 文件（代表集/README/脚本/issues/锁/任务书），无 chipyard 补丁、无 spec、无版本号升级；`git status --porcelain -uall` 空；我全程未提交 git。

**采信（未亲跑，注明来源）**：engineer 两路注入取自证据日志并我对账还原态——`inject-expect` fence rc=15 红→还原绿、`inject-sdec` undi rc=1 红→还原绿；源码 `WumingCore.scala` 与备份 md5 同为 `92cdda26…`、`fence_ciii_cfx.S` 与备份同为 `adbdd0d1…`、sim md5 == pinned。

**finding（文档级，不阻断）**：完成区「472 patches 基线」现场为 **474**（m20-gem5-014、m20-qemu-008 各 +1，与本任务无关；chipyard 35 段与 015–018 基线相同）⇒ 数字笔误，architect 收尾改。

**判决：Accepted** —— 验收项在我自己的重跑下全绿、硬约束无违反；架构师终审。
