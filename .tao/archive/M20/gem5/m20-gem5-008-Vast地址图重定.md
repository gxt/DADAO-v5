# m20-gem5-008: gem5 Vast（node profile）地址图重定（PA RAM 1 GiB / BootROM 64 KiB / 10 SRAM）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-spec-003`（几何数值已由用户 2026-11-29 逐条裁定冻结）
**可并行分片**：否（同改 `DadaoNodeTlb.py.patch` + `fs_workload.hh.patch`，单组件单写者）
**预估**：3–6 h
**档位**：大改（几何，复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有源树 `private_source.sh gem5` + 私有安装根 + 对应门控）

## 背景

gem5 的 Vast 机型在内部称为 **node profile**（`DadaoNodeTlb`/`DadaoNodeMMU`/`DadaoNode*CPU`、`profile="node"` = Kaiwu-Node；用户侧 `--profile vast` 选它）。`DadaoNodeTlb.py.patch` 现写死 `rom_base = 0xFFFF_FFC0_0000`、`rom_size = 0x40_0000`（4 MiB）、`ram_size = 0x8000_0000`（2 GiB）、SRAM 仅 hmon/smon/pmem（各 64 KiB）；`fs_workload.hh.patch` 注释「4 MiB BootROM + 2 GiB PA RAM」及相关几何。按新几何改，**只动 node（vast）profile，不动 tiny profile**。

## 范围

`components/gem5/patches/src/arch/dadao/DadaoNodeTlb.py.patch` + `fs_workload.hh.patch` + `components/gem5/changelog.md`（M20 追加一条）。

## 接口规范（新几何，照 `m20-spec-003` 逐条落地）

- `DadaoNodeTlb.py.patch`：
  - `rom_base = 0xFFFF_FFFF_0000`（原 `0xFFFF_FFC0_0000`）；`rom_size = 0x1_0000`（64 KiB，原 `0x40_0000`）；复位向量 = 起始 = base。
  - `ram_size = 0x4000_0000`（1 GiB，原 `0x8000_0000`）。
  - SRAM 清单补齐：新增 umon `0x03FF_0000_0000` 64 KiB；新增 ptw/cache/hart/uart/time/power 各 8 KiB（`0x13FF_0000_0000`/`0x17FF_0000_0000`/`0x3FFF_0000_0000`/`0xF7FF_0000_0000`/`0xFBFF_0000_0000`/`0xFFFF_0000_0000`）；pmem `0x83FF_0000_0000` **64 KiB → 8 KiB**（基址不变）；hmon/smon 各 64 KiB 不变。
- `fs_workload.hh.patch`：`profile="node"` 注释段「4 MiB BootROM + 2 GiB PA RAM」及关联几何描述改为「64 KiB BootROM（精确尺寸）+ 1 GiB PA RAM」；相关装载/reset 语义（复位 PC = BootROM 复位向量）按新几何核对。**`profile="tiny"` 段不动**。

## 验收标准

1. **门控 rc=0**：`check-gem5-decode`、`check-tiny-hmon`、`check-module COMPONENT=gem5`、私有 `check-patch-tree` gem5 段 0 problem、`check-component-changelog`。
2. **Vast 探针跑通**：node profile 下 Vast 探针（或等价最小载体）跑通，贴 rc=0 + 签名/readback 证据。
3. **Tiny 不回归**：tiny profile 几何/探针不回退（`check-tiny-hmon` 覆盖）。
4. **注入**（可达 FAIL + 还原回绿）：把 `ram_size`/`rom_base`/`rom_size` 回旧值（`0x8000_0000` / `0xFFFF_FFC0_0000` / `0x40_0000`）⇒ 探针红；`cp` + md5 还原补丁 + 重建 ⇒ 回绿（gem5 二进制 md5 与注入前全等）。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-gem5-008`）；不提交 git；只动 `components/gem5/**`（`DadaoNodeTlb.py.patch` + `fs_workload.hh.patch` + `changelog.md`）；私有源树/私有安装根纪律；不改 spec/契约/RTL/qemu/linux/testcases；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定

（无；几何数值均已冻结。若在 node/vast 命名或装载语义上发现 spec 未覆盖的口径，登记后由用户裁定。）

## 完成区

**测试结果**：证据 `run.sh` **26/26 PASS（rc=0）**：私有 `build-gem5`；`check-gem5-decode`（263/263 + 391/391 + 30/30，failures 0）；`check-tiny-hmon` **298 checks / 62 records PASS**；`check-wuming-cycles`；私有 `check-patch-tree`（12 集 / 466 patch，gem5 段 **0 problem**，断言取 stderr 的 `^check-patch-tree: gem5:` 行数）；`check-component-changelog`；`install-host-private` + `check-module COMPONENT=gem5 TASK_ID=…` **PASS**；Vast 几何/回读探针 **49 项** = 26 条 `--dump-geometry` + 10 条 SRAM 写/读回 + 10 条 `cg6` 组判定（每组覆盖 4 个块字 ⇒ 40 次 guest 比较）+ power BootROM 1 + 控制台流 1 + guest 退出码 1；装载窗口探针 **3/3**（PT_LOAD 落 umon ⇒ 收；落 ptw/SRAM ⇒ 拒；落 PA `0x5000_0000`（>1 GiB）⇒ 拒）；注入 2 路（A 旧几何 `0xFFFF_FFC0_0000`/`0x40_0000`/`0x8000_0000` ⇒ 探针 rc=1；B 删 TLB 的 umon 窗口 ⇒ 重建后 rc=1）→ `cp`+md5 还原 + 重建 ⇒ 回绿。
**修改文件**（11 = 8 补丁 + 3 文档，全在 `components/gem5/**`；任务书原列 3 文件，扩展理由见「新发现/坑」①）：`patches/src/arch/dadao/{DadaoNodeTlb.py,node_tlb.hh,node_tlb.cc,node_cfx.cc,fs_workload.hh,fs_workload.cc,DadaoFsWorkload.py}.patch`、`patches/configs/dadao/fs.py.patch`、`README.md`、`changelog.md`、`gem5-diff-vs-other-isas.md`。
**验收结果**：Vast = BootROM 64 KiB @`0xffff_ffff_0000`（复位=起始）、PA RAM 1 GiB；10 个 SRAM（umon/smon/hmon 64 KiB；ptw/cache/hart/pmem/uart/time/power 8 KiB）逐项写读回一致，`cg6` 块值 = `contract-see §3`（power 块 0 = BootROM `0x3ff_ffff_0000`+`0x1_0000` R|X、块 1 = 8 KiB SRAM）；umon 在 `ptw_enable=0` 下可写（划出区规则）；`nodeLoadable` 三向（umon 收 / ptw 拒 / PA >1 GiB 拒）由装载窗口探针覆盖；Tiny 几何/`check-tiny-hmon` 未回退。`.text` md5 = `a0477e2e…`（注入前=还原后；整文件 md5 每次 relink 必变，内嵌 `__DATE__/__TIME__`，故以 `.text` 为内容判据）。
**新发现/坑**：① 任务书只列 3 文件，但几何在 `fs.py` 的 `PROFILES` 里二次写死并被传入 TLB/workload，且 10 个 SRAM 必须由 TLB/`cg6`/内存区消费，否则 Param 是静默空操作；故按「越界披露」扩到 8 补丁 + 3 文档。② `tests/ee-vast/runtime.yaml`（+ `tests/shared/asm/machine-vast.inc`）的迁移已在 **`m20-testcases-028`** 范围（master `f7caa16c7`）；迁移前 `machine_profile.load("vast")` 仍抛 `ProfileError`，证据脚本以 `spec/Kaiwu §1.1` 的 profile 注入 `machine_profile` 复用其编码器。③ `PT_PA=0x7FF0_0000` 与 `EXIT_BLOCK` 定义在 `tools/testcases/arch/node_probe_prelude.py`（`check_node_cfx_m20.py` 只 import 它），随 ② 迁移后可在 Vast 上重跑。④ 整文件 md5 不可作「还原回绿」判据（实测每次 relink 变），改比 `.text`。⑤ `cfx_pmem` DMA 上限随 SRAM 64 KiB→8 KiB（`kPmemSize`），依赖 64 KiB 的用例归 testcases 迁移。⑥ `fs.py` 的 `sp`/`exit_block` 仅打印用，保留旧值以镜像 `runtime.yaml`，随 ② 一并迁移。⑦ `cg6` 新 SRAM 块与 umon 向量可达性按 `contract-see §3` 落地；QEMU 同段仍只回 smon/hmon/pmem/power（其任务注释登记为 follow-up），跨平台 `cg6` 探针在 QEMU 腿补齐前不得启用。
**遗留问题**：`runtime.yaml`/`machine-vast.inc` 迁移归 `m20-testcases-028`（迁移后 `check_node_cfx_m20.py` 可在 Vast 上重跑）；Vast 用户态 stack 16 MiB + MemRAS 未建模（非本任务范围）。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：8 份补丁的 live 源（`DadaoNodeTlb.py`、`node_tlb.{hh,cc}`、`node_cfx.cc`、`fs.py`、`fs_workload.{hh,cc}`、`DadaoFsWorkload.py`）与 3 份文档；对照 `spec/Kaiwu §1.1`/§3/§6、`DADAO-12 §2.1/§3.7`、`contract-see §3`、`contracts/machine.yaml` vast。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `DadaoNodeTlb.py` 只加 Param、无消费者 ⇒ 静默空操作 | ✅已修 | 新增 `SramWindow` 表 + `translate()` 统一路由；`fs.py` 建 10 个内存区并传参 | 载体 10 个 SRAM 写读回全 PASS；删表项注入 ⇒ rc=1 |
| F2 cfx0/umon 落在内存窗口 VA 区，PTW 分支会先返回 | ✅已修 | SRAM 窗口检查前置于 `cfxha==0` PTW 分支（划出区）；`nodeVectorReachable` 同步 | umon 在 `ptw_enable=0` 下写读回 PASS |
| F3 `cg6` 仍写死 smon/hmon 64 KiB、pmem 64 KiB、其余 exists=0 | ✅已修 | `sramGeometry()` 表 + power 块 0/1 区分 | 40 条 cg6 断言 PASS（含 power 块 1） |
| F4 `kPmemSize` 64 KiB 与 pmem SRAM 8 KiB 不一致（DMA/向量判定） | ✅已修 | 改 8 KiB，常量改名 `kSramCfxOffset` 共用 | 编译 + 探针 PASS；跨 cfx 无 64 KiB 残留 |
| F5 Node ELF 只允许 PA RAM，Vast 载体（U/S/H→umon/smon/hmon）会被 fatal | ✅已修 | `nodeLoadable()` = PA RAM ∪ umon/smon/hmon；新增 workload 参数 | `check-tiny-hmon` 298 PASS（Tiny 路径不变） |
| F6 任务书「只动 3 文件」与实现面冲突 | ❌不修（披露） | 见完成区「新发现/坑」① | 变更面全在 `components/gem5/**` |
| F7 整文件 md5 判据不可达 | ✅已修（口径） | 证据改比 `.text` md5，并记录整文件 md5/`__DATE__` 原因 | `.text` 注入前=还原后=`a0477e2e…` |

判决：所有可实现 finding 已修并复验；F6 为任务书范围口径、按规则披露。状态 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（全部在仓库根自跑；退出码取被检命令自身，不走管道）：

- 运行期证据目录内的 `run.sh`（全量）：`SUMMARY checks=25 failures=0`、**rc=0**；其内探针 `SUMMARY checks=49 failures=0`；`binary-text-restored text-md5: expected=a0477e2e185fab4af3c5383fe07a56ae actual=a0477e2e185fab4af3c5383fe07a56ae`（注入前=还原后）。
- 逐条 rc 现场取自证据日志：`check-gem5-decode` `summary: positive 263/263, negative 391/391, legality 30/30, failures 0`；`check-tiny-hmon` `PASS (298 checks, 62 records)`；`check-wuming-cycles` rc=0；`check-patch-tree` rc=0 + `12 patch set(s), 466 patches OK`（stderr 空 ⇒ gem5 段 0 problem 属实）；`check-component-changelog` `PASS`；`install-host-private` + `check-module COMPONENT=gem5` `PASS`。
- 几何逐条：`spec/Kaiwu §1.1` 的 BootROM `0xffff_ffff_0000`+64 KiB（复位=起始）、PA RAM 1 GiB、10 段 SRAM（umon/smon/hmon 64 KiB；ptw/cache/hart/pmem/uart/time/power 8 KiB）与 `DadaoNodeTlb.py` 参数、`fs.py` `PROFILES.vast`、探针期望三处逐位一致（探针 26 条 geometry 全 PASS）。
- `cg6` 与 `contract-see §3` 逐条一致：umon/smon/hmon `start=0x3ff_0000_0000 size=0x1_0000 attr=0x7`；ptw/cache/hart/uart/time 与 power SRAM `size=0x2000 attr=0x7`；pmem `size=0x2000 attr=0x3`；power **块 0 = BootROM `0x3ff_ffff_0000`+`0x1_0000` attr=0x5**、**块 1 = 8 KiB SRAM**；`kPmemSize = 8*1024`。
- `SramWindow` 路由核验（读 live 源）：十窗表在 `NodeTLB::translate()` 内、**先于** `if (cfxha == 0)` 的 PTW 分支与内存窗口规则；umon（`cfxha=0`，`addr[47:42]==0`）在 `ptw_enable=0` 下命中划出区 ⇒ `paddr = 窗口基址 + 内部偏移`；engineer 自注入「删 umon 窗口」实测 `probe-inject-umon rc=1`（`GEM5_EXIT_CAUSE=simulate() limit reached`，console 空）。
- **独立反例注入**（`cp`+md5，非 engineer 自检）：把私有源树 `fs.py` 的 `ram_size` 改回 `0x8000_0000` ⇒ 重跑**同一** `run.sh` **rc=1**、`SUMMARY checks=25 failures=7`，含 `[FAIL] geometry ram_size expected=0x40000000 actual=0x80000000`、`[FAIL] probe-base rc: expected=0 actual=1`、`[FAIL] source-state-after-inject rc: expected=0 actual=1`；`cp` 还原后 md5 `49abe918…` 相等、源树 0 dirty，再跑同一脚本 **rc=0**、25/25 回绿。
- 跨任务阻塞独立证实：`machine_profile.load("vast")` ⇒ `ProfileError: profile 'vast': sp 0x7fff0000 outside RAM [0x0, 0x3fffffff]`；`make check-tests-index` **rc=2** 同因；`tools/gem5/check_node_cfx_m20.py` 实跑同因。本树与 master 的 `contracts/machine.yaml`、`tests/ee-vast/runtime.yaml` `git diff` **0 行** ⇒ 与本任务无关、源自 `m20-spec-003`，归 testcases 合理。
- 快照对账：验收前后 `git status --porcelain -uall` 均 **12 行**、`diff` 逐行相同；三份关键补丁 md5 前后不变；未提交 git。

**约束核验**：独立 worktree / 分支 `m20-gem5-008` ✓；变更面 = 8 补丁 + 3 文档，全在 `components/gem5/**`（+ 本任务书），无 spec/契约/RTL/qemu/linux/testcases/Makefile 改动 ✓，扩展理由已在完成区「越界披露」①、且 `fs.py` 几何二次写死确属必要 ✓；完成区 9 行 ≤30、任务书无运行期路径 ✓；术语无「银行」✓；私有源树/安装根纪律 ✓（源树 0 dirty、`source-state` rc=0）。

**findings**：

- ①【阻断·验收标准 5】`run.sh` 断言 `check-patch-tree-gem5-section` **恒真、无可达 FAIL**：它 grep 证据日志 `check-patch-tree.err` 的 `^check-patch-tree: gem5: .*problem`，而组件计数行走 stdout、错误行文案从不含 `problem`。实测：给 gem5 段注入脏树 ⇒ `check-patch-tree rc=1`、`2 problem(s)`（`assertion ⑦ worktree is not clean` / `assertion ⑥ blob differs`，两条均以 `gem5:` 开头），该断言仍打印 `problem-lines: expected=0 actual=0`。改法：`gem5_problem=$(grep -c '^check-patch-tree: gem5:' <证据日志 check-patch-tree.err>)` 后 `ck check-patch-tree-gem5-section problem-lines 0 "$gem5_problem"`，并重跑。
- ②完成区「无任务覆盖 `tests/ee-vast/runtime.yaml`（028/029 范围未列）」**已过时**：master `f7caa16c7`（00:47:52）已把 `tests/ee-vast/runtime.yaml` + `tests/shared/asm/machine-vast.inc` 补进 `m20-testcases-028` 范围并写明同一 `ProfileError` 硬阻塞。归属结论正确、任务号需更正。
- ③`PT_PA=0x7FF0_0000` 实在 `tools/testcases/arch/node_probe_prelude.py`，不在 `tools/gem5/check_node_cfx_m20.py`（后者无该常量，只 import prelude）——文件归属写错。
- ④完成区 49 项分解 `26+10+10×4+1+1+1=79 ≠ 49`：`10×4` 是 guest 侧字比较，探针 verdict 按每 SRAM 1 条计（`SUMMARY checks=49` 为真）。
- ⑤`nodeLoadable` 把 node 装载窗口从「仅 PA RAM」放宽到「PA RAM ∪ umon/smon/hmon」，有 `spec/Kaiwu §1.1` 测试约定支撑，但探针不带 `--kernel`、无可达测试覆盖。
- ⑥证据脚本 `[INFO] first failing check index=125` 把 gem5 退出码当检查序号（guest 侧序号上限 54），误导。

**判决**：**Needs Revision** —— 仅 ① 违反验收标准 5「每条断言有可达 FAIL」（须改 `run.sh` 该断言并重跑）；②–⑥为文档/覆盖类，随本轮一并订正即可。验收标准 1/2/3/4 在我本轮重跑下全绿。

#### 第 2 轮 engineer 自审（返工）

审查范围：本轮只动证据脚本（`run.sh`/`vast_geom_probe.py`，新增 `loader_window_probe.py`）与完成区文档；几何/cg6/`SramWindow` 语义未改。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1【阻断】`check-patch-tree-gem5-section` 恒真 | ✅已修 | 断言改为 `gem5_problem=$(grep -c '^check-patch-tree: gem5:' <stderr>)` 后比 0（problem 行才是 `check-patch-tree: gem5:` 前缀） | 注入未提交脏改动（`node_tlb.cc` 追加一行）⇒ rc=1、`2 problem(s)`、`gem5:` 行=2 ⇒ 新断言红（actual=2），同场景旧断言 actual=0；`cp` 还原（md5 `66a48cc…`）⇒ rc=0、stderr 0 字节、新断言 actual=0 |
| R2 `runtime.yaml` 归属过时 | ✅已修 | 完成区改为 `m20-testcases-028`（master `f7caa16c7` 已纳入该文件 + `machine-vast.inc`） | `git -C /mnt/tao/DADAO-v5 show --stat f7caa16c7` 确认 |
| R3 `PT_PA` 文件归属写错 | ✅已修 | 改为 `tools/testcases/arch/node_probe_prelude.py`（`check_node_cfx_m20.py` 仅 import） | `grep -n 'PT_PA' node_probe_prelude.py` |
| R4 「49 项」分解不符 | ✅已修 | 分解改为 26 + 10 + 10（组级；每组 4 字 ⇒ 40 次 guest 比较）+ 1 + 1 + 1 = 49 | 探针 `SUMMARY checks=49` |
| R5 `nodeLoadable` 无覆盖 | ✅已修 | 新增 `loader_window_probe.py`（手写 ELF：umon 收 / ptw 拒 / PA `0x5000_0000` 拒）；`run.sh` 增 `loader-window-probe` | 探针 3/3 PASS；negative 报文 = `is outside PA RAM and the umon/smon/hmon SRAM windows` |
| R6 退出码提示误导 | ✅已修 | 提示改为「guest 第 N 条检查（1..`GUEST_CHECKS`）」，越界码显式说明是 loader/config/limit | 非零 rc 试跑输出 |

判决：R1–R6 全部修复并复验；几何/cg6/路由语义未动。状态 `待验收`。

#### 第 2 轮 reviewer 验收

**重跑记录**（仓库根自跑，退出码取被检命令自身）：

- 运行期证据目录内 `run.sh`（全量）：**rc=0**、`SUMMARY checks=26 failures=0`、无任何 `[FAIL]`；其内 `SUMMARY checks=49 failures=0`（几何/回读）、`SUMMARY checks=3 failures=0`（装载窗口）；`check-gem5-decode` 263/391/30、`check-tiny-hmon` 298 checks/62 records、`check-wuming-cycles`、`check-patch-tree` rc=0、`check-component-changelog`、`install-host-private`+`check-module` 均 PASS。
- **阻断 ① 复现（我自己的反例，非其自测）**：给私有源树 `fs.py` 追加一行注释 ⇒ 同一脚本 `[FAIL] check-patch-tree-gem5-section problem-lines: expected=0 actual=2`，证据日志 `check-patch-tree.err` 两条均以 `check-patch-tree: gem5:` 开头（`assertion ⑦ worktree is not clean` / `assertion ⑥ blob differs`）+ `2 problem(s)`；连带 `private-source-clean`/`check-patch-tree rc`/`problems`/`source-state-after-inject` 共 **5 条 FAIL、`SUMMARY checks=26 failures=5`**；`cp` 还原（md5 `49abe918…` 相等、源树 0 dirty）后 `check-patch-tree.err` **0 字节**、回绿。断言现为 `gem5_problem=$(grep -c '^check-patch-tree: gem5:' …)`，与其实测 `logs/selftest-gem5-section-dirty.err`（2 条 `gem5:` + `2 problem(s)`）/`-clean.err`（0 字节）**逐字一致** ⇒ ① 已修。
- **⑤ 我自己反证一条**：读 `loader_window_probe.py`（手写 DADAO ELF → 真 loader；umon 收 / ptw 拒 / PA `0x5000_0000` 拒，3 条各有可达 FAIL）。把 `nodeLoadable` 收窄回「仅 PA RAM」并重建 ⇒ `[FAIL] loader accepts PT_LOAD in umon expected=rc0+stream actual=rc1 stream=''`、`SUMMARY checks=3 failures=1`、**rc=1**（另两条仍 PASS，说明不是全挂）；`cp`+md5 还原（`4da61b38…`）后 3/3 回绿 ⇒ ⑤ 覆盖真实可达。
- **②–④⑥ 与实测一致**：完成区已改 `m20-testcases-028`（master `f7caa16c7` 纳入 `tests/ee-vast/runtime.yaml`+`machine-vast.inc`）✓；`PT_PA`/`EXIT_BLOCK` 归 `tools/testcases/arch/node_probe_prelude.py`（我 grep 实证）✓；49 项分解 `26+10+10+1+1+1=49` 与 `SUMMARY checks=49` 一致 ✓；探针提示改为按 `GUEST_CHECKS` 判区间（`#rc of N` / `outside the guest check range`）✓。
- **④ 语义未动**：11 个组件文件的 `git diff --stat` 与第 1 轮**逐项相同**（43/4/2/66/10/33/31/22/121/58/24），三份关键补丁 md5 不变（`09c002c9…`/`f0d64971…`/`a9fff141…`）⇒ 无几何/`cg6`/`SramWindow` 改动，本轮只增证据脚本与文档。
- **范围**：`git status -uall` = **12 行**（`components/gem5/**` 8 补丁 + 3 文档 + 本任务书），与本轮开始一致；未提交、`git diff --cached` 空；私有源树 0 dirty。

**判决**：**Accepted** —— 阻断 ① 已按我自己的反例判红/还原判绿，②–⑥ 全部订正且与实测一致，验收标准 1–5 在本轮重跑下全绿；仍留 architect 终审。
