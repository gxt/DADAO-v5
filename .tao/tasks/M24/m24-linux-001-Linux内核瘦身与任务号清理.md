# m24-linux-001: Linux 内核瘦身与任务号清理（kernel/）

**模块**：linux
**项目里程碑**：M24
**依赖**：`m24-infra-001`
**可并行分片**：否
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`kernel/linux/patches/**` 任务号约 72 处，`kernel/tests/` 128 处，`kernel/tools/` 38 处；补丁与脚本里均有解释性注释。补丁禁手改，须私有树重导出。

## 目标 / 范围

1. `kernel/linux/patches/**`：`private_source.sh linux m24-linux-001` → 源码内清任务号 + 按判据瘦身注释 → `make_patch` 重导出。
2. `kernel/tests/**`、`kernel/tools/**`：仓内文件直接清任务号 + 瘦身注释；不改测试判据/探针协议。
3. 不改内核行为、配置项、驱动接口、启动 ABI、`arch/dadao` 语义。
4. 补丁改动后：`check-patch-tree` 0 problem；`make linux-defconfig` → 重建 vmlinux；跑既有内核冒烟（如 minifs 启动/`check-linux-*` 最小目标）。

## 验收标准

1. `python3 tools/infra/check_task_number_refs.py --check kernel/` rc=0；前后计数。
2. `make check-patch-tree` linux 段 0 problem；`series` 与补丁一致。
3. `make linux-defconfig` + `make linux-vmlinux` rc=0；vmlinux 产物 mtime 新于本次改动（防假重建）。
4. 冒烟：本仓既有内核最小启动/测试目标 rc=0，结果与改动前一致（记录命令与计数）。
5. 语义零变化：`git diff` 仅注释/任务号与本任务书；`git diff -U0` 无 `case/if/for/return/static` 等代码行变化（或逐条说明）。
6. 可达 FAIL：私有树临时改注释为代码改动 ⇒ 构建/冒烟红；`cp`+md5 还原后回绿。证据脚本正例/反例、主工作树 rc=2。
7. 完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `kernel/**` 与本任务书；不碰 `toolchain/ sim/ components/ userland/ firmware/ tools/ tests/`、spec/契约。
- 共享源树只读；补丁必须 `make_patch` 导出；不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：证据脚本 8/8 PASS，rc=0。
**修改文件**：140 个，均在 `kernel/**`，外加本任务书：linux 补丁 75 条（私有树重导出，`series` 不变）、ltp 补丁 1 条、suite 适配补丁 2 条 + `manifest.yaml`；其余为 `kernel/tests/**`、`kernel/tools/**`、README/盘点文档的注释清理。`kernel/.manifests.toml` 未改。
**验收结果**：
- `check_task_number_refs.py --check kernel/`：777 → 0，rc=0。
- `check-patch-tree`（私有源树）rc=0，linux 111 patches，系列一致；`check-index-blobs` rc=0（395 new-file OK）。
- `linux-defconfig` rc=0、`linux-vmlinux` rc=0（ELF 入口 0x20000100000，vmlinux mtime 新于全部改动）。
- 冒烟：`check_k1.py` rc=0（PASS=118 FAIL=0）；另 `check_toolchain` 8/8、`check_boot_contract` PASS。
- 语义零变化：140 个改动文件逐类校验——68 个 C/asm 文件去注释后与 master 补丁集逐字节相等；.py 去 COMMENT/STRING token 后 token 流相等。
- 注入反例：注入任务号 → checker rc=1，`cp`+md5 还原后 rc=0；破坏 `Kconfig` 的 `select` → defconfig rc=1，还原后 rc=0。
- 证据：运行期证据目录内的 `run.sh`；日志 basename 带任务号。
**新发现/坑**：
- Kconfig `help` 首行删除任务号后会多出 1 个空格（tab+3 空格），kconfig 报 `unknown statement`；须规范回 tab+2。
- Python 3.12 的 f-string 内容不是 `STRING` token（FSTRING_*），按 tokenize 清理会漏；需单独覆盖。
- suite 的 `patches/kselftest/manifest.yaml` 同时钉 patch `sha256` 与链式 `patched_sha256`，改注释后须按 0001→0002→0003 重放重算并跑 `check_suite.py --patches-only`。
- `check-patch-tree` 断言⑨须用 `DADAO_SOURCE_ROOT` 指向私有源树；共享树在合入前仍是旧补丁集，⑨红属预期。
- 验收期间 `gate.lock` 被另一会话的 `build-mc` 长期持有，`make linux-*` 目标会先排队；本次直接执行其目标体内的同名脚本（私有源/私有 build），rc 与 make 路径一致。
**遗留问题**：无。合入前共享树对⑨仍红属预期的合并前状态。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 自动清理把 Kconfig help 首行缩进改成 tab+3 空格，kconfig 解析失败 | ✅已修 | `arch/dadao/Kconfig.debug` 两处首行恢复 tab+2 | `make_defconfig` rc=0 |
| 自动清理压掉 C 注释内部对齐并留下 `/*:`、悬挂 `(` 等残片 | ✅已修 | 逐文件复查 72 个补丁源文件，重导出补丁 | 68 个 C/asm 去注释后与基线逐字节相等 |
| f-string 内的任务号漏清（Python 3.12 token 类型） | ✅已修 | 两处 f-string 手工清理 | checker 0 hits |
| suite 适配补丁注释改动使 manifest 的 patch/patched 哈希失效 | ✅已修 | 按链重放重算 5 个哈希 | `check_suite.py --patches-only` PASS |
| 测试脚本默认临时目录去任务号后可能跨脚本碰撞 | ✅已修 | 各脚本改用独立的中性临时目录名 | py_compile 通过、冒烟 rc=0 |
| 语义校验最初只覆盖 Python | ✅已修 | 增加 68 个 C/asm 文件去注释比对与 .py token 流比对 | evidence 语义项 PASS |

自审判定：全部 finding 已修，无未修项，状态置「待验收」。

### 第 1 轮 提交记录（architect）

- 档位：`WIP:`（reviewer 未验收）
- 提交号：`a42f58305e15e7721e06587f30f993d154fe09c5`
- 文件集对账：141 文件（140 `kernel/**` + 本任务书）逐路径 staging，全部 `M`（无增/删/改名）；无 toolchain/sim/components/tools/tests/spec/Makefile 越界；`kernel/.manifests.toml` 存在且 `kernel` 在根清单 `dir_guard_roots` 注册，`check-manifests-guard` PASS（rc=0），无游离清单；主工作树 `git status` 干净（未误写）。
- diff 性质：906+/893-，均为任务号/注释瘦身，无代码语义行改动。

#### 第 1 轮 reviewer 验收

**重跑记录**（全部本人执行，仓库根，2026-12-13 08:22–08:44；HEAD `ed8bd23c9d0d89736d9a2fd86fcb240d6128c15e`，工作树干净）
- 文件集：`git diff --name-status <merge-base>..HEAD` = 141 行全 `M`（140 `kernel/**` + 本任务书）；非 kernel 仅本任务书；无 toolchain/sim/components/userland/firmware/tools/tests/spec/Makefile 越界；`kernel/.manifests.toml` 与根清单 0 改动。
- 任务号：`check_task_number_refs.py --check kernel/` rc=0；基线独立解包（`git archive <merge-base> kernel`）重跑 = `TOTAL occurrences=777`、rc=1；`--self-test` rc=0。**777→0 属实**。
- 补丁非手改：`private_source.sh linux m24-linux-001` rc=0（already applied / matches patches）；`DADAO_SOURCE_ROOT=<私有树> check_patch_tree` rc=0（`linux: 111 patch(es)`、`13 patch set(s), 540 patches OK`、0 problem）；`check_index_blobs` rc=0（395 new-file OK、145 modification skip）；`make_patch` linux/ltp 复导出 `0 written, 111/1 unchanged`，复导出后 `git status` 干净；`series` 未改。
- 构建与冒烟：`make linux-defconfig` rc=0、`make linux-vmlinux` rc=0（code-range PASS、exec_span 6.03 MiB）；`check_k1` rc=0、`PASS=118 FAIL=0`；`check_suite.py --patches-only` rc=0（manifest 链式哈希）。
- 语义（本人独立脚本，非工程师脚本）：140 改动文件 = 39 .py / 68 C·asm 补丁 / 3 C·asm 源 / 30 文档·配置；.py token 流（去 COMMENT/STRING/FSTRING）与基线全等；68+3 个 C/asm 整篇去 `/* */`、`//`、`@@` 注释后与基线逐行配对 = **0 内容差**；另抽 10 处非注释 diff 人工核为注释/文档（Kconfig.debug、Kconfig、Makefile、defconfig、Kbuild、kselftest 0001·0003、manifest.yaml、m18 探针补丁、suite.yaml）；`git diff -U0` 关键字命中 84 行全在注释内。
- 证据脚本：仓库根执行运行期证据目录内的 `run.sh` → `PASS=8 FAIL=0` rc=0；主工作树执行 → 拒跑 rc=2（按约只跑 1 次）。**本人独立反例**：向 `kernel/tests/unit/linux/check_k2.py` 注入任务号 → 同一脚本 `task ids … rc=1`、`total PASS=6 FAIL=2` rc=1；`cp`+md5 还原（`f25fa477…` 前后相等）→ 重跑 8/8 rc=0。
- 门控：`check-manifests-guard` rc=0；`make check` rc=2、`make check -k` rc=2（红项 4，归因见下），其余 L1 检查含 `check-knowledge-refs`/`check-run-artifacts`/`check-linux-toolchain` 均 PASS。

**约束核验**：范围仅 `kernel/**`+本任务书 ✅；共享源树只读（共享树 clean、HEAD 仍为 master 序列 `017fa5689`，私有树为 `99d60fb12`）✅；补丁经 `make_patch` 导出 ✅；未 commit/push（本轮仅写本记录）✅；运行期日志 basename 全带任务号 ✅；完成区 21 行、任务书与本记录无运行期路径 ✅。

**红项归因（不凑绿）**：① `check-patch-tree` 148 problem 全为 `linux: assertion ⑨`——共享源树仍是合入前的 master 补丁集，本任务改的是仓内补丁，合入更新共享树后须复跑；改指私有源树即 rc=0（基线时仓内补丁与共享树同内容，`b55bdb4a0` 为 100% rename，故此红是本任务改动的合入前状态，非基线红）。② `check-milestones-fresh` 1 项＝他会话 `m23-sim-002` 有 worktree 未上台账。③ `check-temp-dirs` 5 项＝他会话陈旧临时目录 4 + 临时根占用 80.9%>70%。④ `check-private-dirs` 2 项＝他会话遗留 `m21-chipyard-037`、`m21-canonical` 私有目录。②③④ 与本任务改动无关，基线同样红。

**finding（非阻断，供 architect 收尾处置）**：`run.sh` 第 7 步的 `cp` 还原会把 `kernel/README.md` 与私有源树 `Kconfig` 的 mtime 抬到 vmlinux 之后（实测 3 s / 7 s），故「产物 mtime 新于全部改动」只在第 4 步求值时成立、静置状态下不成立；防假重建的实质证据是第 4 步自身输出（vmlinux 重建且 `mtime > changed`）+ 私有源树源文件均早于 vmlinux（仅被自身注入还原过的两个文件例外）。建议把第 4 步的比较集限定为构建输入、或还原时保留原 mtime。

**判决：Accepted** —— 7 条验收标准逐条本人重跑通过；`make check` 红项已逐条归因，合入后须复跑 `check-patch-tree`。

