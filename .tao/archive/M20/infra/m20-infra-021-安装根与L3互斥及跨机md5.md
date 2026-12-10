# m20-infra-021: 安装根与 L3 互斥 + 跨机工具链 md5 入 meta（ISS-m20-340）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-020`（节点零槽/成本表，已合入）、`writer_guard` 现有读写互斥
**可并行分片**：否（同改 `tools/testcases/l3_run.py` 与 `tools/infra/writer_guard.py` 的接线）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地 + 一台节点（ics150 即可）

## 背景

`ISS-m20-340`：共享安装根 `.dadao/cross-toolchain/bin/**` 在 **L3/长跑期间**被并行会话 `install-host` 改写，造成跨机二进制漂移；而 `l3_run` 的 meta 只记录**控制器**的 toolchain md5，节点侧二进制不记录、不校验 ⇒ 报告无法证明“同一轮 L3 的 5 台跑的是同一个 qemu/gem5”。

已实测（`m20-infra-020`）：控制器 qemu 在 16:25 / 18:27 两次被改（`34ce3010→53ee49ac→28cd90eb`），同期 7 台节点仍是 `34ce3010`。

## 范围

1. **读方互斥**：确认/补 `l3_run`（`check-full` 入口）在整轮期间持有 `writer_guard` 读护栏；若 `install-host` 在轮内发生，必须 **rc=75 拒绝启动**（已有）或**轮末哈希不一致 FAIL**（已有），并在 meta 写明。补一条自测：伪造活跃 writer 记录 ⇒ `l3_run` 启动拒绝（rc=75）。
2. **preflight 跨机 md5**：`l3_run.preflight()` 现在只检查文件存在；改为对每台 host（含 local）采集并比对：
   - `.dadao/cross-toolchain/bin/qemu-system-dadao`、`qemu-dadao`；
   - gem5.opt（若该 host 跑 gem5 成员）、chipyard 仿真器（若跑 chipyard 成员）；
   - `git rev-parse HEAD`。
   与控制器基准比对；**不一致 ⇒ fail-closed**（默认），提供 `--allow-host-drift` 显式覆盖并把覆盖写进 meta/日志。
3. **meta 落盘**：`write_meta` 增加 `toolchain.hosts`（每 host：name/transport/HEAD/各二进制 id 或 md5/是否一致）；控制器仍保留现有 `toolchain` 段。
4. **可审计**：报告/Markdown 里给一行“跨机工具链一致 / 已覆盖漂移（含 host 列表）”。
5. **不动**：不改引擎/用例/期望；不改 `install-host` 的既有 writer 登记（已覆盖）；不改 make 门控语义。

## 验收

1. **不一致注入可达 FAIL**：在 ics150 上临时把 `qemu-system-dadao` 换成另一个版本（或伪造 md5 字段），跑 `l3_run` 的 preflight ⇒ **拒绝启动**并指名 host；`cp`+md5 还原 ⇒ 通过。贴真实 rc。
2. **一致时通过**：四台 ics + 控制器的 qemu/gem5 md5 一致 ⇒ preflight 通过，meta 的 `toolchain.hosts` 逐台有值、`consistent=true`。
3. **读方互斥**：伪造一个活跃 writer 记录（或起一个 `sleep` 写者）⇒ `l3_run` 启动 rc=75；清理后恢复。
4. **自测**：`python3 tools/testcases/l3_run.py --self-test` rc=0；`make check-writer-guards` rc=0；`check-knowledge-refs`、`check_issues` rc=0。
5. 至少跑一次 **plan-only 或 1 seed** 证明 meta 真落盘（不要求全量 L3）。

## 约束

- 独立 worktree（分支 `m20-infra-021`）；不提交 git；不改 `components/**`/spec/契约。
- 节点操作只用 ics150（或 ics160），按本任务 PID/进程组清理；不 `pkill -f`。
- 私有一律 `cp`+md5 还原；证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期路径。
- 新 issue 用 `ISS-m20-400`–`409`。

## 完成区

**测试结果**：`l3_run --self-test` 46/46 rc=0（新增 8 条：md5/代码树比对 FAIL、缺失/不可执行、allow-drift 记录、doc-only HEAD、engine 需求、rc=75、轮末哈希、meta 落盘）；`check-writer-guards` 27/27 rc=0；`check-knowledge-refs` rc=0（2026-12-01 22:02 返工后重跑）；`check_issues` rc=0。证据脚本 = 运行期证据目录内的 `run.sh`，30/30 PASS rc=0（连跑 3 次）。
**修改文件**：`tools/testcases/l3_run.py`（+490/−40）；运行期证据目录内的 `run.sh`、`README.md` 与各 `.log`。未改 `writer_guard.py`、Makefile、引擎/用例/期望。
**验收结果**：① 5 台（tao-clab+4×ics）plan-only rc=0，`toolchain hosts: consistent 5/5 (baseline 03b97516b77d; compare=md5+code-trees)`；② ics150 注入（qemu-system 追加 1 字节、原子 `mv` 替换，md5 `a5c4b1d2→0526c6a6`）⇒ plan-only rc=1 且 `PLAN FAIL: ics150 ... md5 0526c6a6… != controller a5c4b1d2…`；`--allow-host-drift` ⇒ rc=0 并打印 OVERRIDDEN；`cp -p` 备份+`mv` 还原、md5 `=a5c4b1d2`、可执行 ⇒ plan-only rc=0（2/2）；③ 伪造活跃 writer（隔离 registry）⇒ 真入口 `l3_run` rc=75 且指名 target；记录清除后同入口 `--member` 跑通 rc=0（guard start/finish）；④ 控制器本地 1 例证据跑（隔离 root）真落盘 `meta.json`：`toolchain.hosts.hosts=1`、`consistent=true`、host qemu md5 与独立重算一致、原 `toolchain.clang/qemu` 保留（rc=1 仅因 `--qemu-only` 覆盖不完整，属预期）。
**新发现/坑**：节点 HEAD 普遍落后 master 的派单/文档提交；若按字面 HEAD 相等判会全红且会逼出「轮内同步节点」。故比对口径 = 二进制的 md5 + **被派发代码的 git tree id**（`tests`/`tools`/`Makefile`），HEAD 差异只记 `head_consistent=false`+来源说明（doc-only），代码树不同仍 fail-closed。preflight 现一次 ssh 同时取 HEAD/tree/md5/存在性/可执行位；二进制按「该 host 实际有该引擎 job」才要求（gem5.opt 仅 gem5 job 落到的机器）。注入用「追加 1 字节副本 + 原子 mv」而非原地 `cp`，避免截断节点上运行中的 qemu（gem5-012 的 ics150 smoke qemu 用例 rc=0 未受影响）。
**遗留问题**：① 5 台真实 meta（逐台 `toolchain.hosts`）需主会话通知后跑 1 seed 复核——plan-only 按设计不写报告，本次以「1 台真落盘 + 5 台同形 block 自测」证明；② 真实 5 台一致性依赖节点同步到 master 代码树，节点落后到代码树不同时会 fail-closed（预期，需 `sync-node-repo`）；③ 5 台真实 `toolchain.hosts` 的 meta 待 `gem5-012` 结束后的一轮真实 L3 验证（本件已用 1 台真落盘 + 5 台 plan-only 证明，不写成已完成）。
**返工复验（2026-12-01 22:02，对应 reviewer 第 1 轮 Needs Revision）**：删除完成区两行的具体运行期路径（改为「运行期证据目录内的 `run.sh` / `README.md` / 各 `.log`」）后，`python3 tools/infra/check_knowledge_refs.py` **rc=0**（`PASS 0 具体运行期路径引用`）；运行期证据目录内 `bash run.sh` **30/30 PASS rc=0**（`m20-infra-021 evidence: PASS`）。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 `tools/testcases/l3_run.py` 新增 490 行（preflight/probe/compare/meta/self-test）与 `run.sh`：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 失败 host 会为每个二进制各报一条 `missing`，掩盖真实原因 | ✅已修 | `compare_toolchain`：probe 失败时只报 `probe failed`，跳过 md5/code 逐项 | `ics199` 现只 1 条 `PLAN FAIL`（`/tmp/opencode/.../unreachable.log`） |
| F2 probe 失败原因被 `insert(0)` 二次追加，error 重复 | ✅已修 | 删除后置 `insert`，只在开头追加一次 | 同上，`grep -c "PLAN FAIL"`=1 |
| F3 旧 preflight 的 `test -x` 语义丢失（只查 md5） | ✅已修 | probe 增 `PROBE NOEXEC`/本地 `os.access(X_OK)`；compare 记 `not executable` drift | 自测 `non-executable qemu => FAIL (old test -x kept)` PASS |
| F4 preflight 拒绝时 `rmtree(report)` 会删掉 `--allow-overwrite` 复用的旧报告 | ✅已修 | 记录 `fresh_report`，仅删除本次新建目录；提示改为「nothing was executed」 | 代码审读 + 全部证据跑均新建 root |
| F5 实时 HEAD 均分叉时若按字面比较必然全红（会诱导轮内同步节点） | ✅已修（设计） | 比对 = md5 + 代码树 id；HEAD 仅记录 `head_consistent` 与 `head_note` | 5 台 `consistent 5/5` 且 `head_consistent=false` 记录见 meta/日志 |
| F6 gem5/chipyard 二进制在无该引擎 job 的 host 上误报 | ✅已修 | `host_requirements(jobs)` 按 job member 派生；自测覆盖 | 自测 `engine binaries required only where its jobs land` PASS |
| F7 `docstring` 称 compare「pure (no I/O)」但会打印 override | ✅已修 | 改为「pure comparison；仅打印 override」 | 代码审读 |
| F8 证据脚本自身可失败性：注入段若 idle/其它原因 rc!=0 可能假过 | ✅已修 | 除 rc 外还断言 `DRIFT 1/2 inconsistent (ics150)` 与注入 md5 字面 | `run.sh` 30/30，注入段 6 条断言全 PASS |
| F9 自测计数写死会随增删断言失效 | ✅已修 | `run.sh` 用 awk 现场解析 `(n/n)` 且要求 n>40 且 n==n | `run.sh` 第 1 段 PASS |
| F10 注入用原地 `cp` 会截断节点上运行中的 qemu（gem5-012 在 ics150 跑） | ✅已修 | 改为「副本追加 1 字节 + 原子 `mv`」；`cp -p` 备份、md5 还原 | ics150 gem5-012 `smoke.log` qemu 用例 `rc=0`；还原 md5 一致 |

判决：F1–F10 全部已修，无未修项 ⇒ 状态置「待验收」。

### 第 1 轮 reviewer 验收

**重跑（本人执行，全部现场输出）**
- `python3 tools/testcases/l3_run.py --self-test` ⇒ `PASS (46/46)`，rc=0（含 `non-executable qemu => FAIL`、`code tree drift => FAIL`、`binary replaced mid-batch => guard finish FAIL`、`meta.json carries toolchain.hosts for all 5 hosts`）。
- `make check-writer-guards` ⇒ `27/27 PASS`，rc=0；`check_issues` rc=0。
- `check_knowledge_refs.py` ⇒ **rc=1**（见下）。
- 5 台 plan-only ⇒ rc=0，`toolchain hosts: consistent 5/5 (baseline 03b97516b77d; compare=md5+code-trees)`；2 台 plan-only ⇒ `consistent 2/2` rc=0。
- 注入（本人复现）：ics150 qemu-system `cp -p` 备份 + 追加 1 字节 + 原子 `mv`，`a5c4b1d2→0526c6a6` ⇒ plan-only **rc=1**，`PLAN FAIL: ics150 … md5 0526c6a6… != controller a5c4b1d2…`；`--allow-host-drift` ⇒ **rc=0** 且打印 `OVERRIDDEN`；`cp -p`+`mv` 还原 ⇒ md5 `=a5c4b1d2`、`size=35212552 mode=775`、`EXEC_OK`、节点无残留，plan-only rc=0。
- 读方互斥：伪造活跃 writer（隔离 registry）⇒ 真入口 **rc=75** 并指名 `component=qemu target=…`；记录清除后同入口 `--member` **rc=0**（`start l3_run: components=bootrom,chipyard,gem5,qemu` / `finish l3_run:`）；轮末换二进制 ⇒ `guard finish FAIL` 由自测覆盖。
- meta：读现有产物，`toolchain.hosts` 逐 host 有 `md5/expected/consistent/head/head_consistent/head_note`，`consistent=true`，host qemu md5 与我独立 `md5sum`（`a5c4b1d2…`）一致；原 `toolchain.{clang,lld,qemu,libc}` 保留；run.log 有 `toolchain hosts: consistent 1/1 …` 一行。
- 不回归：新旧 meta 顶层键集合均 29 个、`missing=[]`（仅 `toolchain` 多 `hosts`）；`--allow-host-drift` 为 `store_true`（默认关）；范围 `git status` 仅 2 个文件（`tools/testcases/l3_run.py` + 本任务书），无 spec/契约/引擎改动。

**失败项（阻断）**
`python3 tools/infra/check_knowledge_refs.py` ⇒ **rc=1**：`FAIL (2 具体 .work/** 引用不可复现)`，命中本任务书完成区两行——证据脚本与证据目录被写成具体运行期路径。同一失败使证据脚本 `run.sh` 自身 **rc=1（29 PASS / 1 FAIL：`check-knowledge-refs rc want=0 got=1`）**，且与完成区「`check-knowledge-refs` rc=0」的声称不一致（该声称取自写完成区之前的那次运行）。

**判决：Needs Revision**。改法（仅文档，不动代码）：完成区两行删掉具体运行期目录/脚本路径，改「证据脚本 = 运行期证据目录内的 `run.sh`（含 `README.md` 与各 `.log`）」，并把 `check-knowledge-refs rc=0` 的声称改为修复后的真实值；随后重跑 `check_knowledge_refs.py`（预期 rc=0）与运行期证据目录内的 `run.sh`（预期 30/30 rc=0），把两者 rc 贴回完成区。修完请复验，本项是唯一未过项，其余 6 项核验全部通过。

### 第 2 轮 reviewer 验收

**重跑（本人执行，现场输出）**：① 全文无具体 `.work/**` 引用（唯一命中为第 88 行 `.work/**` 通配形，属豁免）；`python3 tools/infra/check_knowledge_refs.py` ⇒ `PASS (0 具体 .work/** 引用; 0 悬空…)`，**rc=0**。② 运行期证据目录内 `bash run.sh` ⇒ `PASS=30 FAIL=0`、`m20-infra-021 evidence: PASS`、**rc=0**（含 self-test `46/46`、5 台 plan `consistent 5/5`、`check-writer-guards`/`check-knowledge-refs`/`check_issues` 三门控 rc=0）。③ 独立手工注入（ics150 qemu-system 追加 1 字节 + 原子 `mv`，`a5c4b1d2→0526c6a6`）⇒ plan-only **rc=1**，`PLAN FAIL: ics150 … md5 0526c6a6… != controller a5c4b1d2…`；`cp -p` 备份还原 ⇒ md5 `=a5c4b1d2`、`EXEC_OK`、节点无残留、plan-only rc=0（`consistent 2/2`）。④ meta 读回：顶层 29 键、`toolchain.hosts` 1 台 `consistent=True allow_drift=False`、host qemu md5 与我独立 `md5sum`（`a5c4b1d2…`）一致、原 `toolchain.{clang,lld,qemu,libc}` 保留、run.log 有 `toolchain hosts: consistent 1/1` 一行。
**代码未变**：`tools/testcases/l3_run.py` mtime 21:51:48 早于第 1 轮 reviewer 首次重跑（21:54）与判决（约 22:00），本轮返工（22:01–22:03）仅改本任务书 ⇒ 代码与第 1 轮一致（无逐字节快照，据 mtime + 轮次时间线判）；本轮 `git diff` 仅本任务书 + `l3_run.py` 两文件。
**抽查实现（读码）**：`preflight`（约 1198 行）在 `dispatch`（约 1663 行）之前，`pre_errors` ⇒ `PREFLIGHT FAIL` + rc=1（约 1653–1662 行，实测 rc=1）；每 host 二进制按其实际 job 派生（`host_requirements` 约 962 行）；`--allow-host-drift` 为 `store_true` 默认关（约 2266 行），覆盖打印 `WARNING/OVERRIDDEN` 且写入 block（`allow_drift`）与 meta；meta 写 `toolchain["hosts"]`（约 1500 行）且原 `toolchain` 段保留。
**范围**：`git status` 仅 2 文件（`l3_run.py` + 本任务书），无 spec/契约/引擎/Makefile；ics150 注入目录已清、md5 复原、无节点残留。
**判决：Accepted**（文档项已修，其余 6 项沿用第 1 轮已通过结论；本记录写入后已复跑 `make check-knowledge-refs` rc=0）。
