# 测试组织规范（inst / arch / unit / tset）

> **状态**：**生效（2026-10-27，P6 定稿）**。P1–P6 六期已全部落地（`TESTCASES-071t`…`TESTCASES-076t`）；
> 本册现行口径 = 下文正文（「现状事实」/「工具与 runner」里标注「迁移前快照」的历史段落只作沿革）。
> **上位依据**：`docs/Process-07`（门控分层）、`docs/Process-08`（运行产物与日志）、`ADR-0016 D6`（测试产物根 `.dadao/tests`）。
> **关键词**：**必须**（MUST）／**应当**（SHOULD）／**可以**（MAY）。
> **前册**：`TESTCASES-067t`（2026-10-26）的盘点与主流调研；本册按用户 2026-10-26 的四分法重写。

---

## 1. 目标与范围

把现有混合布局的 `tests/` 与分散的 runner/门控，整理为**四个固定 scope**：

| scope | 测什么 | 执行环境字段 |
|---|---|---|
| **inst** | **每条指令/短序列**在平台上的执行语义 | per-case `profiles`（`tiny` / `vast` / `user`；现全部 `tiny`，见 §5） |
| **arch** | **cfx 资源管理与权限控制**：trap/escape/cfx2rd/cfx2rc、inner/global/switch/instruction 掩码、异常 cause、per-hart/per-system、TIMER/power（UART / J / 多核不在本 scope，见「目标与范围」注记） | per-case `profiles`，固定 `[vast]` |
| **unit** | **各模块自身功能**：LLVM（MC/CodeGen）、lld、QEMU、picolibc（仅 picolibc 下跑；LLVM/picolibc 资产自 `m23-toolchain-001` 起在 `toolchain/tests/unit/`）、仓库工具 | `platforms`：host / toolchain / system |
| **tset** | **外部套件**（third-party test suites）在成品系统上的运行：libc-test、llvm-test-suite、Embench | `platforms`：`user`（成品系统） |

- **`profiles` 语义**（2026-12-04 用户裁定，真源 = `contracts/exec-envs.yaml`，只读）：`tiny` = Kaiwu-Tiny 裸机/内核，不得与 `user` 组合；`vast` = Vast 裸机（无需内核）；`vast` + `user` = 在 Vast 上先启动内核再跑用户态程序（也覆盖 qemu-user / gem5-se）；`user` 隐含 `vast`。引擎/模式由 `exec-envs.yaml` 决定，不写用例上。

- **boot**（Linux/busybox）**预留**：整系统启动到用户态；下一里程碑再建，本册不排。原顶层 `e2e/` 已归 **unit**（`toolchain/tests/unit/llvm/e2e/`，工具链编译/链接/运行用例），不构成 `boot` scope。
- 判据：**上游/组件自己的测试套件 → `unit/<组件>`**；**跑在成品系统上的外部套件 → `tset`**。
- 本册只定**组织与门控**；运行目录/日志细节仍按 `Process-08`。
- **注释引用**：`components/`、`tests/`、`tools/`、`docs/` 的代码/测试/工具/文档注释**不写数字章节引用**（`§N` 形）；要指规范写**章节标题**或稳定锚点（盘查用 `make check-comment-refs`，报告式；阶段 B 收尾用其 `--check`；`spec/`、契约、`idl/`、ADR、任务书、`archive/` 豁免）。
- **arch 的 cfx 范围与机型**（2026-11-22，`m16-testcases-004`）：只测 Kaiwu-Vast 的 cfx0/2/3/4/5/15/32/34/63；UART / J / 多核不在本 scope，具体落点见 `tests/arch/PLAN.md`。

---

## 2. 现状事实（2026-10-26 盘点）

> **2026-10-27 更新（`TESTCASES-072t`，P2）**：inst 向量已由 `tests/vectors/*` 迁至
> `tests/inst/<ext>/`（`isa` → `base`），inst harness 已由 `tests/scripts/` 迁至
> `tools/testcases/{lib,inst}/`（旧入口留薄 wrapper + 别名门控 `check-qemu-{smoke,semantics}`）；
> 因此下文「`tests/vectors/`」「`tests/scripts/`」的计数是**迁移前快照**。
>
> **2026-10-27 更新（`TESTCASES-073t`，P3）**：旧 `llvm/` 的 `codegen/m5/` → `tests/arch/umon/`
> （cfx_umon）；min-ROM 探针 `min_rom_probe_*` → `tools/testcases/arch/`、端到端驱动
> `run_m5_e2e.py` → `tools/testcases/arch/`（旧路径留薄 wrapper）；bootrom 三件
> （`bootrom.S`/`bootrom_app.S`/`bootrom.lds`）→ `tests/shared/bootrom/`
> （迁移期的 `tests/scripts/` 符号链接已由 P6 删除）。门控：`check-arch-smoke`（L2）/ `check-arch`（L3），旧名 `test-semihost`
> 为别名。下文「资产 → scope 映射」里「`min_rom_probe_*` → arch」的**落点**以「工具与 runner」为准（驱动进
> `tools/testcases/arch/`，`tests/arch/` 只放用例资产）。

> **2026-10-27 更新（`TESTCASES-075t`，P5）**：三个 user-mode 上游套件驱动 →
> `tools/testcases/tset/{libc-test,llvm-ts,embench}/`（旧扁平路径留薄 wrapper，命令行
> 等价）；套件独有 glue（`embench_runtime.c`/`embench_user_boardsupport.c`/
> `embench_include/`）→ `tests/tset/embench/`（`tests/scripts/` 留符号链接，P6 已删除）。门控
> `check-tset-{libc,llvm,embench}-smoke`（L2，代表集机械派生；embench 为全量
> benchmark）。**运行目录名仍按 `Process-08`**（`<test-artifacts>/<suite>-user/…`），
> 不改 `tset/<suite>/` 形状（收口见 P6）。

> **2026-11-17 更新（`m15-testcases-011`/`012`，M15）**：执行环境专属资产按环境归口（平铺）——
> qemu-user / gem5 SE（12 脚本 + `minimal_crt0.s`/`dadao_mem_runtime.ll`/
> `dadao_user_dyn_probe.c`/`dadao-common.lds`/`dadao-dyn.lds`）→ `tests/ee-user/`；
> Tiny（4 脚本 + bootrom + `kaiwu-tiny{,-app}.lds`/`picolibc-tiny.ld`）→ `tests/ee-tiny/`；
> 测试集目录不动。`dadao-common.lds` 与 tiny lds 分居两目录 ⇒ 链接行须同时带
> `-L tests/ee-tiny` 与 `-L tests/ee-user`（lld 的 `INCLUDE` 只搜 cwd + `-L`）。

> **2026-11-18 更新（`m15-testcases-013`/`015`，M15）**：Vast 的 step5 BootROM 固件与
> `kaiwu-vast.lds` → `tests/ee-vast/`；`tests/shared/bootrom/` 的 Tiny 残留（`bootrom.lds`/
> `tiny_crt.S`/`tiny_smoke.S`/`semihost_msg.inc`）→ `tests/ee-tiny/`；K1 boot 链固件
> （原 `bootrom/k0/`，实为 Kaiwu-Vast，迁入后 `k0_*` 前缀）→ `tests/ee-vast/`；
> `tests/shared/bootrom/` 目录消失。

> **2026-10-27 更新（`TESTCASES-074t`，P4）**：旧 `llvm/` 的 `lit/{MC,CodeGen}`、
> `codegen/{M3,m4,m6}`、`ir-lli` → `toolchain/tests/unit/llvm/`（迁移期
> 符号链接已由 084t 删除）；picolibc 自测入口 → `toolchain/tests/unit/picolibc/`（仍只在 picolibc
> 构建下跑）。门控 `check-unit`（L2）= `check-lit` + `test-codegen` + `test-elf` +
> ir-lli 值级差分 + `check-picolibc-tests` fast；旧目标名保留、可单独调用。下文
> 旧 `llvm/` 的计数是**迁移前快照**。

> **2026-10-27 更新（`TESTCASES-076t`，P6 收口）**：`tests/scripts/`、`tests/qemu/`、
> `tools/integ/` **已删除**；共享 glue → `tests/shared/{crt0,linker,runtime}/`；
> 旧 Make 目标名（`check-qemu-{smoke,semantics}` / `test-semihost` /
> `check-{libc-test,llvm-ts,embench}-smoke`）已删。下文「现状事实」的计数是**迁移前快照**。

> **2026-10-28 更新（`TESTCASES-084t`）**：顶层 `e2e/` → **`toolchain/tests/unit/llvm/e2e/`**
> （工具链 E2E 属 unit/lit，`check-lit` 同跑）；旧 `llvm/` 迁移期符号链接与
> 旧 `min_rom_probe_*` 薄 wrapper 已删除，`tools/llvm` 默认路径、`spec/README`
> 与 README/INVENTORY 已同步。下文提及这两条旧路径处为迁移前快照。

- `tests/`：341 文件 / 13 个顶层项；`llvm`(216)、`e2e`(45)、`scripts`(30)、`vectors`(25)、`atomics/clmul`、`qemu`(1)。（`fma/minmax/roundint` 探针已于 `m13-testcases-044` 退役）
- `.dadao/tests/`：**19,967 文件 / 1.13 GB**，18 个子目录；含任务专属目录（如 `llvm-ts-user-050t`）、无 `clean` 目标、约 210 MB 不可重生成。
- 向量（**历史快照**，2026-10-26 盘点）：1,456 例 / 193 个 opcode 身份 / 22 个 YAML。**YAML 载体已于 `m13-testcases-043` 全退役**：现行载体 = `tests/inst/<册>/<id>.S`（逐条用例身份见 `tests/case-ledger.tsv` 的 `asm` 行；条数现场派生、不写死）。
- 现行门控（2026-10-27，`TESTCASES-076t`）：`check`（L1）、`check-modules`（L2）、`check-full`（L3）、`longrace`（回归运行，独立锁）、`check-milestone`；tset full 只在回归运行。
- 工具分散（迁移前快照，P6 后已删除）：`tests/scripts/`（inst harness）、`tools/testcases/`（生成器/oracle/套件驱动）、`tools/integ/`（集成驱动），有重复（embench runtime、两套 runner）。
- 平台：宿主 Linux x86-64；guest `qemu-system-dadao` / `qemu-dadao`；**无硬件在环**。

---

## 3. 源码目录（迁移完成后）

```text
tests/
  inst/                     # 指令用例（无 isa 子层）
    base/ atomics/ clmul/ rev/ bitcnt/ ...   # fma/minmax/roundint 已于 testcases-044 退役
  arch/                     # cfx/权限（只测 Kaiwu-Vast；范围 0/2/3/4/5/15/32/34/63）
    umon/ smon/ hmon/ ptw/ cache/ hart/ pmem/ time/ power/
                            # 每 cfx 一目录：用例、.lds、生成器、check_*.py、expected.yaml
    run_arch.py             # arch 驱动（--cfx / --platforms / --cache-model / --self-test）
    common/                 # arch 内共享薄壳（签名流等，转调 tests/shared/）
    data/                   # arch 盘点/矩阵等入库数据（不成册、不进索引）
  unit/                     # 模块自身（非工具链层：lld/qemu/infra 及 host/linux/gem5）
    lld/ qemu/ infra/
  tset/                     # 外部套件（套件独有 glue 就近）
    embench/
  shared/                   # 共享测试基础设施（非用例）
    bootrom/ linker/ crt0/ runtime/ macros/ expected/
  data/                     # 入库的机器可读测试输入/基线（非 scope，不成册、不进索引）
  inst.yaml arch.yaml unit.yaml tset.yaml   # 根级 case 清单（见「根级索引」）
  case-ledger.tsv           # 身份清单（生成物，L1 门控）
  README.md
```

- **两棵测试树**（`m23-toolchain-001`）：工具链层（LLVM/musl/picolibc）的用例与套件
  目录在 `toolchain/tests/` 下，**镜像**本册的 `unit/` 与 `tset/` 两层布局
  （`toolchain/tests/unit/{llvm,picolibc}/`、`toolchain/tests/tset/{libc-test,llvm-ts}/`）。
  `tests/{unit,tset}.yaml` 的 `file` 是**相对 scope 的路径**，门控先在两棵树的
  `tests/<scope>/` 解析（`check-tests-index` 打印两棵树的落点计数；两棵同时命中 = FAIL）。
  四 scope 模型本身不变——只是其中两棵树承载同一 scope 的不同资产。
- **禁止** `inst/isa` 子层、`unit/tools`、`tests/index/`、`tests/manifest/`。
- `tests/data/` 只放**被代码消费**的入库数据（语义矩阵、长尾基线 summary、冻结的
  三平台报告）；它不是 scope：没有 `data.yaml`、不进「根级索引」的 case 清单与载体断言
  （`m15-infra-004`；原 `.tao/knowledge/` 下 `refs/` 的活数据源在此落位）。
- `tests/qemu/`（占位 README）**已删除**（`TESTCASES-076t`）；QEMU 组件测试将来落
  `tests/unit/qemu/`（现在为空，不建空目录）。
- 工具链 E2E：`toolchain/tests/unit/llvm/e2e/`（`check-lit` 跑其 `lit/`）。原顶层 `e2e/`
  已由 `TESTCASES-084t` 归入 **unit**——它测的是工具链编译/链接/运行整链，
  不是整系统启动（`boot` scope 仍预留）。
- **scope 专用脚本/数据随 scope**（2026-11-22，`m16-testcases-004`）：arch 的驱动
  `tests/arch/run_arch.py`、共享薄壳 `tests/arch/common/`、盘点/矩阵 `tests/arch/`
  都在 `tests/arch/` 内；`tools/testcases/arch/` 只保留跨 scope 共享部分，arch 专属探针
  按 `tests/arch/PLAN.md` 的迁移清单**待迁**（迁移完成前门控不变）。
- `tests/arch/` 下的盘点/矩阵文件（如 `vast-arch-inventory.md`、`expected-divergences.yaml`）
  是 scope 内的入库数据，与 `tests/data/` 同性质：不被 `tests/arch.yaml` 当载体、不进「根级索引」的 case 清单。
- `tests/arch` **只测 Kaiwu-Vast**；Tiny 的 hmon 用例移出 arch（`sim/tests/unit/gem5/`，
  见 `tests/arch/PLAN.md`）。

---

## 4. 生成物（`.dadao/tests/`）

```text
.dadao/tests/
  <scope 目录>/<YYYYMMDDTHHMMSSZ>-<suite>-<mode>/   # Process-08 三件套
  longrace/<本地 YYYY-MM-DD-HH>/manifest.tsv            # 回归运行汇总（只读报告；目录用本地日期，meta 记 UTC）
  l3/<YYYYMMDDTHHMMSSZ>/manifest.tsv                # L3 汇总（只读报告）
```

- **生成物根** = `manifests/install-dirs.lock.toml` 的 `test_artifacts_dir`（当前
  `.dadao/tests`），经 `tools/infra/paths.py` 解析，禁硬编码。
- **scope → 目录的映射表**（单一真源 = `tools/testcases/manage_tests.py::SCOPE_MAP`；
  文档与门控都指它，不另列清单）。**现状（P6）**仍沿用历史目录名 —— 统一改名到
  `{inst,arch,unit,tset}/` 需先定 `e2e`/`boot` 归属，**留到 `boot` 立项时一次性做**：

  | scope | 生成物目录（`.dadao/tests/` 下） |
  |---|---|
  | `inst` | `harness/`、`smoke/` |
  | `arch` | `arch/`、`m5-e2e/`、`probes/` |
  | `unit` | `codegen-e2e/`、`codegen-m6/`、`elf-e2e/`、`elf-m6/`、`ir-lli-diff/`、`lit-output/` |
  | `tset` | `libc-test-user/`、`llvm-ts-user/`、`llvm-ts-user-050t/`、`embench-user/`、`m6-embench/`、`libc-argv-static/`、`libc-argv-dynamic/` |
  | `longrace` | `longrace/` |
  | `l3` | `l3/` |

- **未归属即红**：`.dadao/tests/` 顶层出现映射表与 `UNSCOPED`（= 构建产物 `bootrom/`）之外
  的目录 ⇒ `clean-tests`/`test-repro` **FAIL**（防新产物目录悄悄长出而清理/复现漏掉）。
  **禁止**任务专属运行目录（如 `llvm-ts-user-050t` 这类历史孤儿已在表内，新任务不得再建）。
- 运行目录形状、`run.json`/`run.log`/`meta.json`、权威跑，按 `Process-08`。
- **日志**不进生成物：仍落 `.work/log/<模块>/<任务号>-*.log`（门控自身 `check-<name>.log`）。
- `make clean-tests SCOPE=inst|arch|unit|tset|longrace|all [DRY_RUN=1]`：按映射表删目录；
  未知 scope / 未归属目录 ⇒ 非零退出。`SCOPE=all` 连 `bootrom/` 一起删（并打印清单）。
- **确定性**：只对**构建产物**要求逐字节可重生成；运行记录含时间戳/宿主信息，**不要求**。
  `make test-repro SCOPE=...` 的口径 = **清 → 跑 producer → 快照 → 清 → 再跑 → 快照 →
  逐文件 md5 比**；比较面 = 构建产物后缀白名单（`.o/.bin/.s/.elf/.ll/.mir/.yaml/.a/.so/.d`），
  运行记录（`run.json`/`meta.json`/`*.log`/`.lit_test_times.txt`）天然排除。
  **产物数 == 0 ⇒ FAIL**（比较不能是空的）；`SCOPE=longrace` **显式拒绝**（报告不可逐字节复现）。
  `--inject CMD` 在两次生产之间执行一次注入，用于证明比较可达 FAIL（证据脚本用）。
- **回归运行报告**（`Process-09「门控分层（一个检查只在一层）」` longrace 层）落 `longrace/<本地 YYYY-MM-DD-HH>/`，三件：
  `manifest.tsv`（表头 `scope<TAB>suite<TAB>rc<TAB>log`，逐成员一行）、
  `meta.json`（`command`/`started_utc`/`finished_utc` + `host`/`machine_id`/`git_commit`/`toolchain_id`）、`run.log`（汇总）。
  同日不覆盖（重跑须换日期或显式 `LONGRACE_ALLOW_OVERWRITE=1`）。
- **L3 报告**（`Process-09「门控分层（一个检查只在一层）」` L3 层，`TESTCASES-083t`）落 `l3/<YYYYMMDDTHHMMSSZ>/`，三件
  同格式：`manifest.tsv`（逐成员 `scope<TAB>suite<TAB>rc<TAB>log`）、`meta.json`
  （`command`/`started_utc`/`finished_utc`/`commit`/`toolchain` 摘要）、`run.log`（汇总 +
  `[exit marker] rc=N`）。由 `make check-full` → `tools/testcases/l3_run.py` 写；同戳不覆盖。
- **记录保留**：authoritative/回归运行 + **失败必留**（`run.json`/`meta.json`/日志）；普通 smoke 可落 `/tmp` 或跑后清理。

---

## 5. 根级索引（`tests/*.yaml`）

每 scope 一份，直接放 `tests/` 根（**不用** `index/` 或 `manifest/`）：

```yaml
# tests/inst.yaml
- id: inst-01-load-store-001
  file: inst/01-load-store/ld.o_rrii_ra.S   # 载体 = 执行型 .S（唯一载体模型）
  profiles: [tiny]               # inst 必填；tiny = Kaiwu-Tiny 裸机/内核
  level: full                    # smoke | full
  requires: []                   # 如 [user-mode]
```

驱动型 case（`kind: driver`）与 arch 的 `profiles`（2026-11-22 / 2026-12-04）：

```yaml
# tests/arch.yaml
- id: arch-ptw-001
  file: arch/ptw/check_tlb.py    # 载体 = scope 内驱动（kind: driver）
  kind: driver                   # asm | driver；asm = .s/.S 执行向量
  profiles: [vast]               # arch 固定 Kaiwu-Vast（tiny/user 由其它 scope 负责）
  level: full                    # smoke | full
  requires: [bootrom]
```

> **驱动型 case 与 `profiles` 字段**（2026-12-04，`m20-testcases-057`）：`kind: asm|driver`
> （缺省 `asm`）；`driver` 的 `file` 指向 scope 内驱动（arch = `tests/arch/<cfx>/check_*.py`），
> 由 `run_arch.py` 调起。`profiles` 取代原 `platforms`/`machine`：arch 固定 `[vast]`，
> 引擎/模式由 `contracts/exec-envs.yaml` 决定，不写在用例上。

> **非 id 载体**（`m13-testcases-043`）：`inst/00-isa-design/undi_reserved.S` 的文件名不是
> opcode id（保留编码 ⇒ UNDI），须在 `check_tests_index.NON_ID_CARRIERS` 与
> `validate_vectors.NON_ID_CARRIERS` **逐文件**登记并由本索引覆盖 —— 不做目录级豁免。

- **ID**：`inst-<ext>-nnn` / `arch-<cfx>-nnn` / `unit-<module>-nnn` / `tset-<suite>-nnn`。
- **独立 oracle**：期望值来自 spec/契约/参考模型，不从 QEMU 输出反推（承接 `Process-05「移植原则」`）。
- `check-*-index`（L1）：ID 唯一、文件存在、字段合法、scope/平台合法、计数现场派生。
- **载体现行集 == 索引集**（L1，`tests/inst/**/*.S` 与 `tests/inst.yaml` 的 `file:` 双向断言）：缺载体、幽灵索引（指向不存在的载体）、同一载体重复引用，三类分别报出并 rc≠0——只查「索引里的文件存在」会漏掉「载体没进索引」。

---

## 6. 工具与 runner（先分解，再整理）

目标：**跨 scope 共享的 runner/driver/generator 收拢到 `tools/testcases/`；scope 专用
脚本随 scope**（`tests/<scope>/`）。`tools/` 只放跨 scope 共享，`tests/` 放用例、
scope 专用驱动与 `shared/`：

```text
tools/testcases/
  lib/          # 共享 harness：构建、运行 qemu、超时/信号、run.json、md5
  inst/         # ISA 向量构建/运行（原薄 wrapper 区主体）
  arch/         # 【待迁】arch 专属探针原址；迁往 tests/arch/<cfx>/（m16-testcases-004 清单）
  unit/         # codegen/elf 端到端驱动（原集成驱动目录）、lit/codegen/ir-lli 校验、picolibc
  tset/         # 外部套件驱动（TESTCASES-075t 已落）
    libc-test/  # run_libc_test_user.py + run_libc_test_smoke_user.py（L2 代表集）
    llvm-ts/    # run_llvm_ts_user.py + run_llvm_ts_smoke_user.py
    embench/    # run_embench_user.py（L2 跑全量 benchmark）
  gen/          # 向量/oracle 生成器（ISA/rev/bitcnt/atomics/...）
  manage_tests.py       # make clean-tests / test-repro 的实现（scope→目录映射单一真源）
  longrace.py          # make longrace 的实现（tset full×3 + 长 arch + gem5 SE×3 + gem5 FS → 报告）
  check_longrace_report.py # 回归运行报告存在性/结构/结果检查（按需诊断；不阻断收口）
  l3_run.py             # make check-full 的实现（L3 逐成员执行 → l3/<UTC>/ 报告）
  check_l3_report.py    # L3 报告存在性/结构/覆盖/结果门控（里程碑层）
  report_io.py          # longrace/l3 报告 manifest/meta 格式单一真源
```

- **scope 专用脚本随 scope**（2026-11-22，`m16-testcases-004`）：只服务一个 scope 的
  驱动/生成器/判据放该 scope 内（arch → `tests/arch/<cfx>/`、`tests/arch/run_arch.py`、
  `tests/arch/common/`）；`tools/testcases/` 保留被 ≥2 scope 复用的 `lib/` 与跨 scope
  套件驱动。判据：**第二个 scope 也开始用**才上移 `tools/`。

- 仓库级**静态**一致性检查（`check_interface_alignment.py`）归 `tools/infra/`，不属测试驱动。

- `tests/scripts/`：**已删除**（`TESTCASES-076t`，P6）。去向：Python harness →
  `tools/testcases/{lib,inst}/`；共享 glue → `tests/shared/{bootrom,linker,crt0,runtime}/`；
  套件独有 glue → `tests/tset/<suite>/`。
- `tools/integ/`：**已删除**（`TESTCASES-076t`）。去向：codegen/elf 端到端驱动 →
  `tools/testcases/unit/`；embench 系统态端到端驱动 → `tools/testcases/tset/embench/`；
  跨模块接口一致性检查 `check_interface_alignment.py` → `tools/infra/`（静态检查，归 L1）。
- 旧 `tests/scripts/embench_*`（P6 已删除）与旧 `tools/testcases/run_embench_user_suite.py` 已合并为
  `tests/ee-user/run_embench_user.py` 一份（`TESTCASES-075t`；`m15-testcases-012` 迁入
  `tests/ee-user/`）；套件独有 glue → `tests/tset/embench/`，共享运行时 →
  `tests/ee-user/mem_runtime_user.ll`。
- `tests/shared/` 只放**非用例**数据（bootrom、linker、crt0、宏、公共期望）。
- **执行环境独有资产 → `tests/ee-<env>/`**（`env` 见 `contracts/exec-envs.yaml`；平铺、不建子目录）：
  `tests/ee-tiny/` = Kaiwu-Tiny 专属的驱动（asm/picolibc/embench/semihosting 四个脚本）+ bootrom + lds
  （`m15-testcases-011`）；`tests/ee-user/`、`tests/ee-vast/` 同规则。判据：只服务一个执行环境 ⇒ `ee-<env>/`；
  被 ≥2 环境复用 ⇒ `tests/shared/`。
- **机器/环境/矩阵三契约 + 运行布局（`m15-infra-001`）**：几何与能力 → `contracts/machine.yaml`；
  执行环境（机型/引擎/`load.kind`）→ `contracts/exec-envs.yaml`；套件开关 → `contracts/tests-matrix.yaml`；
  测试侧运行布局（entry/sp/image_window/kernel_*/exit_block/dump_base/fault_record/cfx）→
  `tests/ee-<env>/runtime.yaml`。读取统一走 `tools/testcases/lib/machine_profile.py`
  （`--profile {tiny,vast}` / `DADAO_TEST_PROFILE`；套件查询 `suite_enabled()`）。
- **glue（测试胶水）**：把上游套件/被测程序接到 DADAO 的**非用例**代码与数据，分三类：
  1. **链接/布局**：`tests/ee-tiny/tests_freestanding_tiny.lds`、`tests/ee-user/dyn_user.lds`、`tests/ee-vast/kernel_vast.lds`（基址、段、对齐）；
  2. **启动/运行时**：`crt0`（`tests/ee-user/crt0_user.s`）、Tiny 的固定固件 **64 KiB `bootrom/tiny/bootrom_tiny.bin`**（旧 trampoline 已于 M13 退役）、`embench_runtime.c`/`embench_user_boardsupport.c`、`tests/ee-tiny/crt0_tiny_picolibc.S`；
  3. **接口桩**：syscall/semihosting stub、`SYS_EXIT`/console 适配、公共宏/头（`embench_include/`）。
  - **不是 patch**：patch 只用于**改上游组件源码**（`components/<name>/patches/**`，如 picolibc `semihost-dadao.S`、embench `boardsupport.c`、musl `arch/dadao`）；测试胶水**不改上游**，是我们自己的文件。
  - **不只是链接脚本**：链接脚本只是第 1 类。
  - **落点**：**共享**（被 ≥2 scope/套件/执行环境复用，或基础 harness）→ `tests/shared/`；**执行环境独有** → `tests/ee-<env>/`（`contracts/exec-envs.yaml`）；**套件独有** → `tests/tset/<suite>/`；扩展独有 → `tests/inst/<ext>/`；cfx 独有 → `tests/arch/<cfx>/`；Python harness → `tools/testcases/lib`；**必须改上游源码** → `components/<name>/patches/`。

---

## 7. 平台

- **宿主**：Linux x86-64（当前）；Python + clang/lld/llvm-*。
- **guest**：`qemu-system-dadao`（system）与 `qemu-dadao`（user）；**无硬件在环**。
- `inst` 的 `.S` 载体现全部 `profiles: [tiny]`（Kaiwu-Tiny 裸机/内核；`make check-inst-asm` 只跑 Tiny）；将来需要 Vast 裸机 / 用户态的用例按 §5 的 `profiles` 组合登记，不改用例 ID。
- 将来硬件在环：新增执行环境由 `contracts/exec-envs.yaml` 决定，不改用例 ID。

### 7.1 arch scope 的平台与目录（2026-11-22）

arch 只测 Kaiwu-Vast（`profiles: [vast]`）；QEMU/gem5/chipyard 是同一 ELF 的三种承载，
不是三个 scope。目录固定为：

```text
tests/arch/
  <cfx>/        # 用例（.s/.S）、.lds、生成器、check_*.py、expected.yaml
  run_arch.py   # --cfx / --platforms / --cache-model / --self-test
  common/       # 签名等薄壳（转调 tests/shared/）
  data/         # 盘点矩阵等入库数据
```

- `tools/testcases/arch/` 的 arch 专属探针**待迁**到 `tests/arch/<cfx>/`
  （清单见 `tests/arch/PLAN.md`）；迁移完成前不改门控。

---

## 8. 门控分层（一个检查只在一层）

- **任务级（Task）**：任务书 `## 验证` 必须写 `scope`、`level`（targeted/smoke）、`cmd`；reviewer 重跑同一命令。**≤2 min**，如 `python3 tests/ee-tiny/run_inst_tiny.py --id <id> --platforms qemu`、`make check-arch-smoke CFX=...`、`make check-unit`、`make check-tset-libc-smoke`。
- **L1（静态）**：`tests/*.yaml` 索引、ID/文件/字段、`case-ledger`（`.S` 用例行 + lit pattern）、链接/引用、**跨模块接口一致性**（`check-interface`）、**代码跨度自检**（`check-code-range`）；**不跑 guest**。
- **L2（四 scope smoke）**：`check-inst-asm`（`.S` 载体全量；原 `check-inst-smoke` 的 YAML 代表集已随 YAML 退役删除，`m13-testcases-043`）、`check-arch-smoke`、`check-unit`、`check-tset-{libc,llvm,embench}-smoke` ⇒ `make check-modules`。**不含 FP 探针**（2026-10-27 用户裁定「L2 只保留四 scope smoke」）。
- **L3（全量）**：`check-arch`（全 cfx）、**`check-unit-full`**（= `check-unit` + `check-lit-full`）、**FP 语义**（四类探针已全部退役：`rnd`/`minmax`/`fma` 由 `m13-testcases-044`、`clmul` 由 `m15-testcases-008`；现由 `tests/inst/07-floating-point/` 的 `.S` 载体（L2 `check-inst-asm`）+ `toolchain/tests/unit/llvm/lit` + `e2e/lit` 承担）、`test-m6`（全量 lit + ir-lli + Embench E2E）⇒ `make check-full`；**inst 不在 L3 列**（`.S` 执行门控 = L2 `check-inst-asm`；原 `check-inst` 随 YAML 退役删除，Vast 的 ISA 执行覆盖明确放弃，`m13-testcases-043`）；运行时逐成员落 `.dadao/tests/l3/<UTC>/` 报告（`l3_run.py`），由里程碑层 `check-l3-report` 消费。
  - **一层一列**：`check-unit` 只在 L2 直接列出；L3 用 `check-unit-full`，它在 L3 只是
    **前置依赖**（`Process-07「层间不重复」` 明文允许「被上层前置依赖而间接跑到不算重复」）。
    **不设例外**（2026-10-27 用户裁定严格化）。
  - **tset 不在 L3 直接列出**（`TESTCASES-082t`，2026-10-27）：`check-tset-{libc,llvm,embench}-smoke`
    只在 **L2**；tset **full** 只在**回归运行**；`test-m6` 的 Embench E2E 属集成步骤，不构成 tset smoke 重复。
- **里程碑（Milestone）**：`check-milestone` = 归档结构/内容 sha + 同步不可屏蔽 + knowledge 白名单 + `m` 册/任务号 + **L3 报告存在性/结构/四 scope 覆盖/结果**（`check-l3-report`）；**不内联跑长套件**。L3 报告缺失 ⇒ **明确 FAIL**（不是 SKIP）。**回归运行报告不在其中**（观测，按需 `check-longrace-report`，`INFRA-126t`）。
- **longrace**：`make longrace` = `tset` full ×3（libc-test / llvm-ts / Embench，各 static+dynamic）+ 长 arch（QEMU system `cfx` + gem5 FS `inst/arch`）+ **gem5 SE static ×3**（libc-test / llvm-ts / Embench；复用 `TESTCASES-103t` 驱动，dynamic 全量证据见 `TESTCASES-104t`，成员不重复跑）；由**主会话** `setsid nohup` 启动 + `[exit marker] rc=N`；**独立锁 `.dadao/longrace.lock`**（`LONGRACE_LOCK`/`LONGRACE_LOCK_WAIT`，不占 `gate.lock`、不阻断门控）；报告落 `.dadao/tests/longrace/<本地 YYYY-MM-DD-HH>/`（`manifest.tsv`/`meta.json`/`run.log`；目录用本地日期，meta 记 UTC），供**按需诊断**（`make check-longrace-report`）消费；私有工作区固定 `.longrace/`（source/build/logs；每次启动默认清空全量重建，`--keep`/`LONGRACE_KEEP=1` 复用；所有成员/预构建/marathon 日志落 `.longrace/logs/`）；成员级兜底 timeout = 上一次成功 wall_s × `--timeout-factor`（默认 3，允许 2–3；首次 4 h，报告 `timeout_basis=default`），超时 rc=124 单列 `TIMEOUT` 不并 FAIL；单例超阈值的长尾清单落 `marathon.tsv`，由 `make marathon`（`MARATHON_MODE=list|run`，用户单独启动）消费；报告门控按 `scope:suite` 逐成员判缺（缺成员/空结果/构建失败/超时均 FAIL，超时单列），红项按「真缺陷 / 语料假设过时 / 环境」分诊——**观测结果不阻断收口**（2026-11-06 用户裁定 A，`INFRA-126t`；独立化 `INFRA-127t`；gem5 成员 `TESTCASES-105t`）。

---

## 9. 任务如何 check

任务书固定段（示例）：

```yaml
scope: inst/04-arith-logic-octa
level: smoke
cmd: python3 tests/ee-tiny/run_inst_tiny.py --id add.si_riii_rd --platforms qemu
```

- 任务只跑**自己 scope 的 smoke/targeted**；全量/回归运行不进任务。
- reviewer 独立重跑同一 `cmd`；不一致即 `Needs Revision`。
- 后续可加 `tools/testcases/check_task.py --task <ID>` 读该段执行；首期用约定 + Make 目标即可。

---

## 10. 参考体系

- **inst**：RISC-V `riscv-arch-test`（签名/合规）；上游 RV64 自检语料已于 `m13-testcases-045` 退役（精选值并入 `tests/inst/**/*.S`）。
- **arch**：`kvm-unit-tests`（特权/系统）+ QEMU `tests/qtest`（系统/设备）。
- **unit**：LLVM `lit`/FileCheck（`llvm/test`、`clang/test`）+ QEMU `tests/unit`。
- **tset**：libc-test、llvm-test-suite、Embench、picolibc 各自上游套件。
- **整体骨架**：QEMU `tests/{unit,qtest,tcg,functional}` 最接近「unit / 系统 / guest 指令 / 端到端」四分。
- **框架**：**暂不引入 pytest**（新增依赖 + 两套入口，收益有限）；`unit/infra` 若需标准化，优先 stdlib **`unittest`**；**cocotb 不适用**（RTL 仿真），除非将来做 RTL 验证。

---

## 11. 迁移分期（先分解，再搬家）

- **P0 分解**：本册「资产 → scope 映射」的映射表 + 缺口清单（不移动文件）。
- **P1 骨架**：建 `inst/arch/unit/tset/shared`、根级 `*.yaml`；旧目录不动。
- **P2 inst**（**已完成：`TESTCASES-072t`**）：`vectors/isa` + 探针 → `inst/`；harness → `tools/testcases/lib+inst`；smoke 绿后进 L2（当时的 `check-inst-smoke` / `check-inst`；两者已于 `m13-testcases-043` 随 YAML 退役删除，现由 `check-inst-asm` 承担）。
- **P3 arch**（**已完成：`TESTCASES-073t`**）：`llvm/codegen/m5` + `min_rom_probe_*` + bootrom
  → `arch/`；smoke 绿后进 L2（`check-arch-smoke` / `check-arch`）。
- **P4 unit**（**已完成：`TESTCASES-074t`**）：`lit/MC|CodeGen`、`codegen`（M3/m4/m6）、`ir-lli`、`picolibc` → `unit/`；smoke 绿后进 L2（`check-unit`）。
- **P5 tset**（**已完成：`TESTCASES-075t`**）：libc-test/llvm-ts/Embench 驱动 → `tools/testcases/tset`；套件独有 glue → `tests/tset/<suite>/`；`check-tset-{libc,llvm,embench}-smoke`（L2）绿。
- **P6 收口**（**已完成：`TESTCASES-076t`**）：删旧入口（三个目录 + 旧目标名）；共享 glue →
  `tests/shared/`；门控重写（L2 = 四 scope 代表集、L3 = 四 scope 全量 + `test-m6`；tset
  smoke 后由 `TESTCASES-082t` 收口为「只 L2」、full 只回归运行）；新增
  `make longrace` / `make marathon` / `check-longrace-report` / `clean-tests` / `test-repro`。

### 12. 资产 → scope 映射（P0）

- `tests/vectors/isa/*` + `atomics/clmul` 探针 → **inst**（`fma/minmax/roundint` 探针已于 `testcases-044` 退役）
- 旧 `llvm/` 的 `lit/MC`、`lit/CodeGen`、`codegen/m3/m4/m6`、`ir-lli` → **unit/llvm**
- 旧 `llvm/` 的 `codegen/m5`（semihosting/CFX 权限）+ min-ROM 探针 → **arch**
- 工具链 E2E（原顶层 `e2e/lit`，现 `toolchain/tests/unit/llvm/e2e/`）→ **unit/llvm**（`TESTCASES-084t` 落定）
- 旧薄 wrapper 区（bootrom/lds/crt0/harness）→ **`tests/shared/`** + **`tools/testcases/lib`**；其中 `embench_runtime.c`/`embench_user_boardsupport.c`/`embench_include/` → **`tests/tset/embench/`**；集成驱动 → **`tools/testcases/{unit,tset}`** + **`tools/infra/`**（P6 已完成）
- libc-test / llvm-ts / Embench → **tset**（ansibench 不保留：源码集合，非门控套件）
- picolibc 自测（仅 picolibc 下跑）→ **unit/picolibc**
- `case-ledger.tsv` → 根级（身份清单）

---

## 13. 待确认

已定：`inst` 只 `system`；pytest 不引入；ansibench 不保留；`e2e` 改名 **`boot`**（仅整系统启动，**下一里程碑**）；确定性只要求构建产物；记录保留 authoritative/回归运行 + 失败；glue 共享→`shared`、套件独有→`tset/<suite>`、上游改动→patch。

待确认：无（若有新增，另起条目）。

## 14. 验收（本册生效时）

- 四 scope 目录/根级 `*.yaml`/生成物固定名落盘；旧目录有明确迁移去向。
- L1 索引门控、L2 smoke、L3 full、longrace 四层各就位；一个检查只在一层。
- `make clean-tests`/`test-repro` 可跑；`case-ledger` 仍 byte-identical。
- 每个 scope 至少 1 个 smoke 用例端到端绿（inst/arch/unit/tset）。
- **P6 验收（2026-10-27）**：旧入口零残留（`grep` 无悬空引用，除历史归档/组件 changelog/
  锁定 `spec/README.md`）；`make check` / `check-modules` 绿；`clean-tests` / `test-repro`
  可跑且**可失败**；`check-longrace-report` 在无报告时**明确 FAIL**。

## 15. 测试报告归属（人读结论 / 里程碑快照）

> 本节只登记**归属与落点**；命名、收纳、必备四项、禁止项的**真源**是
> `docs/TestReports/README.md`，本节不另立第二套口径。用户 2026-11-10 裁定：
> 人读结论放 `docs/` 并加子目录，原始数据不入库，矩阵快照随结论同处。

四类产物按「给谁看 / 是否入库」分落点：

| 产物 | 落点 | 入库 |
|---|---|---|
| 运行产物（`run.json`/`run.log`/`meta.json`、`m5out/`、guest 日志、逐例 JSON） | 运行期目录 `<test-artifacts>/…`（`Process-08`）或任务运行期目录 | 否 |
| 被引用的原始数据 / 基线 summary | 原始数据落运行期目录（不入库）；被引用的 **summary** 按 `AGENTS.md`「被引材料不得只放 `.work/`」升格 `tests/data/` | 原始数据否；被引 summary 是 |
| 里程碑快照（现场生成的矩阵） | `docs/TestReports/<M>-<主题>.md` | 是（只 `cp`，不手改） |
| 人读结论（差分归因、阶段结论、口径/凡例） | `docs/TestReports/<M>-<主题>[-<后缀>].md` | 是 |

- **命名**：`<M>-<主题>[-<后缀>].md`（`M` + 数字），不带日期（日期写册头），不建二级主题子目录（规则见 `docs/TestReports/README.md`「命名」）。
- **必备四项**：每册头部写 **生成时间 / 数据来源 / 机器指纹 / 复现命令**（`docs/TestReports/README.md`「每册必备四项」）。
- **禁止项**：运行期绝对路径（`/tmp/**`、`/home/**`、具体 `.work/**`）、手改快照数值、二级主题子目录、把本目录当任务书/知识库（`docs/TestReports/README.md`「禁止项」）。
- **门控**：`make check-test-reports`（**L1**，登记见 `docs/Process-07「门控登记：契约口径与里程碑收尾」`）机械核 4 条静态断言：无运行期路径 / 快照首行 `<!-- 现场生成，勿手改 -->` / 文件名形态 / 册头四项。

### 15.1 四类产物归属：谁生成 / 是否入库（`m13-integ-001`）

上表按「给谁看」分；本表按**数据流四层**再补一列「谁生成」，两层不重叠、不改上表口径：

| 产物 | 典型内容 | 谁生成 | 落点 | 入库 |
|---|---|---|---|---|
| 原始基线 JSON（数据） | 逐例 `status`/`exit`/时长 + 机器指纹 | 跑批任务（如 `m13-testcases-00x`） | 运行期目录；被引用时升格 `tests/data/` | 原始数据否；被引 summary 是 |
| 逐例报告（派生） | 归一化逐例行 + 归因标记（机器派生；人读结论另册） | 生成器（`tools/testcases/parity/*.py`） | 运行期目录 | 否 |
| 矩阵快照（展示） | `docs/TestReports/M13-三平台差分矩阵.md` | 生成器渲染 + 证据脚本写入 | `docs/TestReports/<M>-<主题>.md` | 是（只重建，不手改） |
| 生成器（代码） | `run_parity.py` / `three_platform_matrix.py`（`tools/testcases/parity/`）、`tset_matrix_user.py`（`tests/ee-user/`） | 任务实现 | `tools/testcases/parity/` + `tests/ee-user/` | 是 |

- **快照只从已入库 JSON 重建**：三平台矩阵的 `--check` 要求入库册与重建结果**逐字节一致**；因此快照不写「重建时刻」（册头「生成时间」= 基线数据时间），也不写运行期路径，只写机器指纹（CPU / 引擎 md5+版本 / 源码 tree hash / driver md5）。
- **chipyard 列未就绪**：核未就绪（`m12-chipyard-007` 未开始）时该列记 `N/A` 并附依据（不是伪值）；填列由 `m13-integ-002`/`003` 用 canonical 输入完成，生成器对非 `N/A` 行强制 `owner` + `basis`（fail-closed）。

## 16. 多节点批量测试的调度原则（2026-11-10）

> 缘起：`m13-testcases-003` 两节点跑 150 例长尾，实测暴露「整波等最慢者」「套件内先跑完 qemu 才跑 gem5」「结果攒到最后才落盘」三类等待放大。本节定**调度原则与协议**，具体 runner 由任务实现。

### 16.1 五条原则（MUST）

1. **调度粒度 = 用例（case），不是套件（suite）**。队列里每个元素是一个 case；worker 取一个、跑一个、报一个。任何「同套件全部跑完才进下一步」都是等待放大源。
2. **结果即产即落（append-only）**。每完成一例立即追加一行 JSONL（含 `status`/`exit`/`seconds`/`reason`/`fingerprint`），**不得**攒到套件结束再写。中断后可 `--resume` 按已完成集合跳过。
3. **每例独立超时 + 分级**。超时是**每例**属性；按历史耗时把 case 分 `short`/`normal`/`long`/`xlong`，`xlong` 进独立队列、可给更大或无上限，**不得**让它挡住主队列。
4. **节点自描述、调度按状态**。派单前用 `remote.py status` 读 `loadavg`/`disk_alert`/`running`/`commit`；**禁止**在脚本里写死节点名单或固定分片。
5. **异构必须分组**。结果带机器指纹（CPU 型号/频率、二进制 md5、源码 tree hash）；**比值只在同指纹组内比较**，跨节点绝对值只作诊断。

### 16.2 等待放大的可判定指标

| 指标 | 定义 | 判据 |
|---|---|---|
| 吞吐 | 完成例数 / 墙钟 | 应随节点数**近线性**增长 |
| 等待放大系数 | Σ(单例耗时) / (墙钟 × 节点数) | 越接近 1 越好；>2 说明排队/屏障在空转 |
| 空转率 | 节点在「有活可派」时 idle 的时间占比 | 应接近 0 |
| 屏障次数 | 需「等一批全部结束」的次数 | 应为 0（除收尾） |

### 16.3 队列协议（供 runner 实现）

- **任务文件**：`cases.jsonl`，一行一例：`{case, suite, link_mode, budget_s, class, expect}`。
- **状态机**：`pending → running → done|failed|timeout|blocked`；每次状态变更追加 `state.jsonl`（带 UTC、node、attempt）。
- **幂等续跑**：启动时读 `done` 集合，跳过已完成；`failed/timeout` 可按 `--retry` 重排，**重试次数必须记录**。
- **结果回传**：worker 把 `result.jsonl` 追加写本地后 `rsync`/`remote.py collect` 回主控机**合并**（不去重覆盖）。
- **工作目录**：`<运行期目录>/<case-id>/`，含 `m5out/`、`run.log`、`meta.json`（`Process-08「每次测试跑 = 一个独立目录」`）。

### 16.4 禁止（MUST NOT）

- 以套件为单位的「先全 qemu 后全 gem5」波次（实测：一个 1103 s 的 qemu 会挡住 35 例 gem5 起跑约 18 min）。
- 结果攒批落盘（中断即全部丢失，且中途不可调度）。
- 写死节点列表或「任务-节点」绑死；新增节点须能直接加入队列。
- 跨机复制 Verilator 产物（机器相关，见 `AGENTS.md`「chipyard 分配」）。

### 16.5 现状与差距

- 现有 `run_gem5se_ratio_user.py` 是**套件粒度**、结果在套件结束落盘 ⇒ 仅适合小批量/里程碑门控，**不适合大规模长尾**。
- 差距由任务补齐：case 级 pool runner（读 `cases.jsonl`、按 16.3 协议、与 `remote.py` 配合）；在此之前，大规模跑批至少要做到「按耗时分组 + 长尾独立节点」。

## 17. 输出判据：分通道比对（stdout / stderr 分离，2026-11-10）

> 缘起：`ISS-357`。上游 `RunSafely.sh` 把 stdout 与 stderr 指向同一文件（`timeit --redirect-output`），参考输出是**单条交错流**；按 `2>&1` 捕获再与参考逐字节比，等于要求引擎复现 libc 的缓冲/交错顺序，与 ISA 语义无关（gem5 SE 的 fd1/fd2 本就落两个宿主文件，不存在"交错"）。

### 17.1 判据（MUST）

1. **分通道**：`stdout` 只对 `stdout`、`stderr` 只对 `stderr`，各自逐字节；退出码单独比。
2. **禁拼接/交错**：驱动**不得**把两路合并后比较或哈希，**不得**用 `2>&1` 或 shell 重定向把两路并到一个流；捕获必须是两个独立 fd / 两个独立文件。
3. **参考拆两路（一次性、确定性）**：上游单流参考按**源码里的 stderr 格式串**（`fprintf(stderr, …)`，含 `#define X stderr` 别名与字符串宏）拆成 `*.ref.stdout` / `*.ref.stderr`；内容匹配只作交叉校验。`stdout 行数 + stderr 行数 = 原参考行数`，各自保持原顺序；**拆不出 ⇒ 显式失败**（不猜、不跳过）。
4. **哈希型参考**（`HASH_PROGRAM_OUTPUT`：参考只有一个 md5）：摘要不含字节，**仅当一路为空**时该哈希才是合法的分通道判据（另一路为空 ⇒ 单流即该通道）；两路都非空 ⇒ `blocked`（需 fd 写序日志才能拆），**不得**当内容差异判 `fail`，也不得静默通过。
5. **测试向量**：自写 `inst`/`arch` 用例必须用 `write(1, …)` / `write(2, …)`（或 semihosting `SYS_WRITE` 带 fd），**不得**依赖 libc 缓冲或 `printf` 默认落哪一路。

### 17.2 落点

- 拆分器与入库参考：`tests/ee-user/gem5se_ref_split_user.py` → `toolchain/tests/tset/llvm-ts/refs/`（`index.tsv` 钉上游文档 sha256 与两路哈希；`--check` 防漂移，驱动加载时校验索引）。
- 驱动：`tests/ee-user/run_llvm_ts_user.py`（qemu 两路分文件捕获；gem5 直接用 `guest.stdout` / `guest.stderr`）。

