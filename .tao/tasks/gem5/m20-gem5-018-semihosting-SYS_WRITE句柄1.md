# m20-gem5-018: gem5 semihosting SYS_WRITE(handle 1) 不达 console（ISS-m20-190）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-gem5-016`、`m20-gem5-017`（`components/gem5` 单写者串行；016 的 PA 直通是 `SYS_WRITE` 缓冲指针可读的前提）
**可并行分片**：否（`components/gem5` 单写者）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min；组件 semihosting 改动 + 三平台验证）
**状态**：待验收
**执行环境**：本地（私有 gem5 树 + qemu/RTL 三平台对照）

## 背景（ISS-m20-190，P2；qemu 侧已修，本件只修 gem5）

semihosting `SYS_WRITE(handle 1)` 在 `qemu-system-dadao` 与 gem5 不落 chardev（`SYS_WRITEC` 正常、chipyard RTL 正常）。**qemu 侧已由 `m20-qemu-005` 修复**（`SYS_WRITE(1)` 落 chardev、与 RTL 逐字节一致），并把 gem5 同因登记为「后续 gem5 任务」——本件即该任务。gem5 现码：`BaseSemihosting` 只占位 `files[0]`，`SYS_WRITE` 走通用 `callWrite(1)` ⇒ `EBADF`（`src/arch/dadao/semihosting.cc` 的 `calls` 表把 `SYS_WRITE` 指向 `&Semihosting::callWrite`）。

## 范围

1. 按 `contract-semihosting §3` 对齐 handle 语义：句柄 1 = stdout/console sink（与 qemu `common_semi_std_out`、RTL `init_gfiles()` 同口径）。落点 `src/arch/dadao/semihosting.cc`：预开 0/1/2，或对**未打开**的 1/2 回退到 DADAO console sink（`get_guestfd` 命中已打开句柄时以打开者优先，避免抢占 `SYS_OPEN(":tt")` 后的句柄，参照 m20-qemu-005 的「不占号位」结论）。
2. 三平台验证：qemu（已修，验证不回退）、gem5（本件修）、chipyard RTL（oracle，逐字节一致）。
3. 不改 `contract-semihosting`；qemu/RTL 零改动。

## 验收

1. gem5 上 `SYS_WRITE(handle 1)` 落 console：去回落探针 gem5 console 非 0 B，且与 chipyard RTL 同一消息逐字节一致（qemu 亦一致）。
2. `check-patch-tree`（私有树）gem5 段 0 problem；私有树 base+1；不提交 git；证据 `run.sh`；完成区 ≤30 行。
3. 注入：关掉 handle 1 的 console 回退 ⇒ gem5 console 0 B 复现（红）；`cp`+md5 还原 ⇒ 非 0 B（绿，贴真实 rc）。

## 约束

独立 worktree（分支 `m20-gem5-018`，从 016/017 起 stacked）；私有 gem5 树；`cp`+md5 还原；不写共享源树；不提交 git；证据脚本固定名 `run.sh`；新 issue 号段 `ISS-m20-650`–`659`（派单口径）。

## 完成区

**测试结果**：证据 `run.sh` **30/30 PASS**（rc=0）。三引擎同一探针（handle1 单写/三段写/2048 B 块写、handle2、SYS_WRITEC 循环、handle0 必须丢弃）：qemu console **2136 B** == 独立期望；gem5（私有树 `gem5.opt` md5 `e60013e4…`）**2136 B** == 期望 == qemu；chipyard RTL（WumingVastConfig）semiout **2117 B** == 期望−handle2，`rtl.log` 中 handle2 消息恰 1 条，拼回后与 qemu 逐字节一致；handle0 未出现在任何 console。注入（关掉 handle1 回退）⇒ gem5 console **41 B**（仅 handle2+WRITEC，红）；`cp`+md5（`12aea5f9…`==）还原重建 ⇒ **2136 B** 回绿、私有树 clean。SE 冒烟（复用 `m20-gem5-016` 的 SE 探针）rc=0、console=`SE\n`（未纳入 `run.sh`）。
**修改文件**：`components/gem5/patches/src/arch/dadao/semihosting.cc.patch`、`...hh.patch`（`make_patch.py` 重导出：2 written / 108 unchanged，`series` 110 不变）；`components/gem5/README.md`（semihosting「标准输出句柄」段）；`components/gem5/changelog.md`（m20-gem5-018 条）；本任务书。qemu/RTL/spec/契约零改动。收尾（architect）闭 `ISS-m20-190`：`.tao/knowledge/issues-m20.yaml`、`manifests/issues-counts.lock.toml`（`check_issues.py --update`）。
**验收结果**：私有树 base+1（`c8222cc..HEAD`=1）、`git status` clean、`gem5.opt` 重建 rc=0；`DADAO_SOURCE_ROOT=<私有树> check_patch_tree.py` **gem5 段 110 patches / 0 problem**（480 patches OK，rc=0）；`check-tset-libc-smoke` rc=0；`check_component_changelog.py` PASS（44 项）；未提交 git。
**复核**：第 1 轮 Accepted（2026-12-04；30/0、独立注入 handle!=2 ⇒ 4 FAIL/还原绿、契约未改）
**新发现/坑**：① RTL `WumingSemi init_gfiles()` 把 handle2 指宿主 **stderr**（qemu/gem5 的 1/2 都写 `--console-out`）——RTL oracle 的 handle2 不在 semiout，证据按「console 精确比对 + 从 `rtl.log` 取同一消息按已知写入位置拼接」三方逐字节对拍；② RTL `+loadmem` 入口已是可服务态，cfx3 式 `trap cfx_hmon,0` 归一化在本 bootrom 下会 CFXTRAP（cause=1）落 fault 向量，semihosting 是译码短路、直接写即可；③ `build_gem5.py` 的 `--build` 目录已存在时只留 note、产物实际在 `<源树>/build/DADAO/gem5.opt`（证据用实际路径）；④ 修复是**查找回退**：已打开句柄优先、`SYS_OPEN` 仍从 1 分配、handle0 仍 EBADF。
**遗留问题**：① SE `SYS_WRITE(1)` 未入 `run.sh`（非必须，最小做法已给：`probe.py` 加 `gem5-se` 引擎跑同一 guest 的 handle1 单写，秒级无需重建）；② RTL handle2→stderr 契约未定义 → 已由主会话登记 `ISS-m20-554`；③ `gem5.opt` md5 非确定（三次同源重建各异），不作判据；④ `m20-integ-012` 的 `SYS_CLOSE(1/2)` no-op 不在本件范围（未动 close）。

## 审阅记录

#### 第 1 轮 engineer 自审（2026-12-04）

审查范围：`semihosting.{cc,hh}`（唯一生产改动）+ `probe.py`/`run.sh` 证据 + README/changelog。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 回退抢占已打开句柄（`SYS_OPEN(":tt")` 后写 1 改道） | ✅已修（设计即查找回退） | `callDadaoWrite` 先判 `files[handle]`，命中即走共享层 | `SYS_OPEN` 首个句柄仍 1（不占号位）；探针不依赖 open 也全绿 |
| F2 handle 0 被误映射为 console | ✅已核（不改） | 只对 1/2 回退 | 探针首个 `SYS_WRITE(0)` 不出现在 2136 B console（三方） |
| F3 SE（`TranslatingPortProxy`）走新分支未单测 | ⏸延后 | 无改动；SE 复用 `portProxy()` | SE 冒烟 rc=0、console=`SE\n`；SE 的 `SYS_WRITE(1)` 无用例，记遗留① |
| F4 `fwrite` 短写/错误返回口径未定义 | ✅已修 | 返回未写字节数；短写 errno=`EIO`；`size==0` 返回 0 | 2048 B 块写在 qemu/gem5/RTL 逐字节一致 |
| F5 证据可能空注入 / 注入段覆盖默认段现场 | ✅已修 | 注入锚点断言唯一 + `git diff --name-only`=1 + 独立 `run/inject` phase 目录 | 注入 41 B 红 → 还原 2136 B 绿；默认段 console 保留 |
| F6 RTL 的 handle2 落 stderr 会让“三方对拍”误判 | ✅已修 | `run.sh` 按 console 精确比对 + 从 `rtl.log` 取消息按已知位置拼接（不取 expected） | `rtl spliced == qemu console` PASS |

判决：无未修阻断项 → 置「待验收」。

#### 第 1 轮 reviewer 验收（2026-12-04；命令与输出均我亲自执行）

**重跑记录**（均在仓库根执行）
1. 运行期证据目录内的 `run.sh`（无参数）第 1 轮：`EVIDENCE: 30 passed, 0 failed`、`RC=0`；还原后第 3 轮：`EVIDENCE: 30 passed, 0 failed`、`RUN3_RC=0`；`STRM expected=2136 rtl=2117 injected=41`，`qemu/gem5 console==expected`、`gem5==qemu`、`rtl 2117==expected−handle2`、`rtl spliced==qemu`、`injected 41`、`restore md5 12aea5f9…==12aea5f9…` 全 PASS。
2. 同一脚本在主工作树执行 ⇒ `run.sh: refusing to run in the main worktree (…)`、`RC=2`（仓库根判据有效）。
3. **独立注入**（非脚本自带）：改私有 gem5 树 `semihosting.cc` 的 `if (handle != 1 && handle != 2)` → `if (handle != 2)`，md5 `12aea5f9…→3e8e270a…`（`cp` 备份 + 校验）后重跑同一脚本 ⇒ `EVIDENCE: 26 passed, 4 failed`、`RC=1`：`restored console == expected (green)` expect=0 actual=1 FAIL，`check-patch-tree` 报断言⑥「patch does not reproduce worktree」+⑦「worktree is not clean」⇒ `2 problem(s)`；`cp` 还原回 `12aea5f9…`、预重建 `PREBUILD_RC=0` 后复跑回 30/0。
4. `make check-component-changelog` ⇒ `PASS（11 文件 × 4 断言 = 44 项）`、`RC=0`；`check-patch-tree` ⇒ `gem5: 110 patch(es)`、`12 patch set(s), 480 patches OK`、problem 行 0；`check-tset-libc-smoke rc=0`。
5. 数字独立重算：expected 2136 / injected 41 / rtl 2117 / splice 2095；四份 console 的 `handle0` 均 0 命中、`handle1 single` 各 1 命中。
6. 快照对账：`git status --porcelain -uall` 前后逐行一致（恰 5 文件）；5 个交付文件 md5 前后相同；私有树 clean、其 `semihosting.cc` md5 `12aea5f9…`。

**约束核验**：`callDadaoWrite` 挂 `SYS_WRITE`；已打开句柄先走共享层 `callWrite`；仅未打开 1/2 整块写 `console`（与 `SYS_WRITEC`/`SYS_WRITE0` 同一 sink）；返回 `size-written`（未写字节数）；handle0 与其它未打开走 `RetErrno(size, EBADF)`；`callOpen` 用 `files.push_back`，首句柄仍 1（不占号位）——逐条读码核过 ✓。`git diff -- .tao/contracts spec` 为空、RTL/qemu/spec 零改动、`series` 110 行无 diff（2 written / 108 unchanged 可信）✓；未提交 git（分支头仍是主会话台账提交）✓；未写共享源树 ✓；本任务书与本记录无运行期路径 ✓。

**非阻断 finding**：① SE `SYS_WRITE(1)` 未入 `run.sh` —— **不属必须**：任务书验收只覆盖 qemu / gem5 FS / RTL 三平台，仓内无 SE 调用方，engineer 已如实记遗留；最小可行做法 = `probe.py` 加 `gem5-se` 引擎跑同一 guest 的 handle1 单写，期望长度由 `gen` 现场写文件、加一条 `cmp`/`chk` 并入 `EVIDENCE` 计数（秒级、无需重建），是否补由架构师定。② RTL handle2→stderr：契约 §3 只定「写缓冲区到文件 / 返回未写字节数」、spec §5.3 只定 ISTTY 的 isatty，**均未定义 handle1/2 的 sink 归属** ⇒ 建议主会话立 issue 明确，不阻断本件。③ 完成区 `gem5.opt md5 e60013e4…` 与我三次同源重建所得 `cda90c7f…`/`b03553a0…`/`40ca6b38…` 均不同 ⇒ 构建非确定、该 md5 非判据（文档级）。④ `run.sh` 默认段复用上次构建的 `gem5.opt`、不现场重建：实测不致假绿（注入后末段仍红），建议默认段前加一次 build 或 md5 断言。⑤ `ISS-m20-190` 仍 open，收尾由 architect 按惯例标 `closed_in/resolved_by: m20-gem5-018`。

**判决：Accepted** —— 验收命令块在我的重跑下全部通过、约束无违反；上述 5 条 finding 均不属阻断面（代码行为 / 门控退出码 / 断言计数 / spec 语义），交 architect 收尾处置。

#### 第 1 轮 architect 收尾（2026-12-04）

档位：**正常提交**（reviewer Accepted）。`git merge master`（fast-forward → `cd199a313`，含 llvm-010 与 ISA 矩阵重派生）；闭 `ISS-m20-190`（`status: closed` / `closed_in: M20` / `resolved_by: m20-gem5-018`）+ `check_issues.py --update` 复跑 rc=0；完成区补「复核」行 + 遗留 3 条非阻断（① SE `SYS_WRITE(1)` 未入 `run.sh`、② RTL handle2→stderr 契约未定义→`ISS-m20-554`、③ `gem5.opt` md5 非确定），状态保持 `待验收`。重跑门控：`check-patch-tree`（私有树 `DADAO_SOURCE_ROOT=.work/private/m20-gem5-018/source`）**480 patches OK / 0 problem** rc=0；共享树默认跑 gem5 4 problem（⑥⑨ semihosting.cc/.hh，属预期——共享源树未重放、待主会话合并后 replay）；`check-issues` rc=0（50 open / 141 closed）；`check-knowledge-refs` PASS rc=0。文件集对账：显式 staging 7 文件 == 完成区「修改文件」+ 收尾闭 issue 两文件，无漏提/多提/越界。提交 `be3c34c7f`（7 files，+97/−16）；未 push、master 未动（仍 `cd199a313`）。

