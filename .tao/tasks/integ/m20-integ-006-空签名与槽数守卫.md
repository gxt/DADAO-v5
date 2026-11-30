# m20-integ-006: 签名流空/短流守卫（统一「字节数 == 槽数 × 8」判据）

**模块**：integ
**项目里程碑**：M20
**依赖**：`ISS-m20-005`（issue，非任务书）；无前置任务书依赖（只改 runner/驱动校验层，引擎已就绪）
**可并行分片**：否（共享 `tests/shared/signature.py` 单一判据 + 统一注入验收，需一个写者串行）
**预估**：2–4 h
**档位**：中改（多点校验层 + 注入证据，复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（主控机；注入/还原在本地跑，`check-idl` 全量 274/274 复现可按需派节点）

## 背景

`ISS-m20-005` 的 runner 侧（P2）：chipyard 腿在 62 并发全量 `check-idl-full` 下偶发对单个镜像
输出 **0 字节签名流**且进程 rc=0（`m20-testcases-009` 首次 273/274，失败项 `ftadd_orrr_rf`；
原样重试 1 次 274/274 四方一致，槽值无差异）。影响：并发下产生假红，且空签名 + rc=0 若 runner
只看 rc，会反向掩盖真红。处置分两半——本件只做 **runner/驱动的校验层加固**；RTL 侧签名 dump 的
flush/竞争窗口是另一半，**另立**（本件不改引擎/RTL/探针固件）。

## 盘点结论（先盘点再改，别一处改一处漏）

判据单一真源：`tests/shared/signature.py` 的 `parse(blob, count)` 已 fail-closed
（`len(blob) != count*8` ⇒ `SignatureError`）。本件的活 = 让所有消费签名流的路径都走该判据、
补齐 `count==0` /「未接线」边缘、并对手写等长校验路径逐一确认/对齐。

- **A 类 · 经共享 `signature.parse`（等长已 fail-closed）** —— 逐条注入测试确认，`count==0` 边缘复核：
  - `tests/ee-tiny/run_inst_tiny.py`（`check_variant`）
  - `idl/tools/idl_four_way.py`（`compare_case`）
  - `tools/testcases/inst/check_inst_sig.py`（`_slot_report`，旧诊断路径非门控）
  - `tests/arch/run_arch.py`（跨平台比较）
  - `tests/arch/common/platform.py`（`_collect`）
  - `tests/arch/cache/check_cache.py`、`check_cache_rtl.py`
  - `tests/arch/umon/umon_fence.py`、`check_fence_rtl.py`
  - `tests/arch/ptw/check_ptw_walk.py`、`check_ptw_tlb.py`、`check_ptw_regs.py`、`check_ptw_rtl.py`、`ptw_carrier_tlb.py`
  - `tests/arch/power/power_vast.py`、`check_power_rtl.py`
  - `tests/arch/time/check_time.py`、`check_time_rtl.py`
  - `tests/arch/common/check_mode_env.py`
- **B 类 · 手写等长校验（非共享 parse，需逐条确认/对齐）**：
  - `tools/integ/cfx3/run_probe.py`（`parse_slots`：`len != slots*8` 抛，已守卫）
  - `tools/chipyard/div/check_div.py`、`fma/tiny_probe.py`（`slots()`：`len != 8*count` 抛）
  - `tools/chipyard/mul/check_mul.py`（走 `tiny_probe.probe` + `sig.read_bytes().hex()` 逐字节）
  - `tools/chipyard/dcache/check_vastdcache.py`（`parse_stream` 截断到 8 的倍数 + `len(records)!=len(exp)`）
  - `tools/chipyard/cfx/check_m20cfx.py`（`len(raw) != SIG_SLOTS*8` 判 FAIL）
- **C 类 · `oracle.unpack` 归一化签名驱动（等长守卫在 oracle 模块内，需确认）**：
  - `tests/arch/{pmem,hart,cache,time,ptw,umon}` 的 `*_oracle.py` / `check_*.py`（`unpack` + `check`）
- **D 类 · `count==0` /「未接线（want is None）」边缘（本件核心缺口）**：
  - `idl/tools/idl_four_way.py` `compare_case` 的 `if not nslots:` 分支（0 检查点镜像，需显式记录）
  - `tests/arch/common/platform.py` `_collect`：`want is None` ⇒ `signature_count=0`（当前静默当 0 槽）
  - `tests/arch/run_arch.py` 跨平台 `want is None` ⇒ `sig_ok = len({blob})==1`（空流==空流 会被当一致）
  - `tests/arch/run_arch.py` 单平台 `nslots = st_size // 8`（从文件尺寸反推，非期望值）
- **E 类 · 非签名流判据（exit code / console，槽数断言不适用，记 GAP 不改造）**：
  - `tools/testcases/arch/run_m5_e2e.py`（exit code + console）
  - `tools/testcases/arch/min_rom_probe_*.py` + `node_probe_prelude.py`（BootROM 探针，console/log 判据为主）

## 接口规范（统一判据）

1. **判 PASS 三必要条件，缺一即 FAIL**：进程 rc==0 **且** 签名流解析成功（字节数 == 预期槽数 × 8，逐槽比对一致）**且** 槽数/槽值与期望一致。**禁止只看 rc 判 PASS**。
2. **预期槽数只来自期望文件 / 现场派生**（`expected.tsv` / `expected.yaml` / `scan_source` 检查点数 / 探针生成器 `plan` 的 `slots`），不写死、不从实测字节数反推。
3. **空（0 字节）或不足（< 预期槽数 × 8）⇒ 显式报错（驱动 rc≠0）并保留现场**（截断流 + 日志路径不删）。共享 `parse` 的「不等于即抛」已覆盖「不足」与「超出」，沿用即可，不放松。
4. **拿不到预期槽数的路径**（`want is None` / 未接线 / console 判据 case）：显式记为「无法断言槽数 + 理由」，**不得**把「空流==空流」当成已验证一致，**不得**造恒真断言。

## 范围

只改 runner/驱动的**校验层**；不改引擎 / RTL / 探针固件 / BootROM（那是 `ISS-m20-005` 另一半）。

- 主要改动面（D 类边缘 + B/C 类对齐）：
  - `tests/arch/run_arch.py`（跨平台 `want is None` 记 GAP/不适用；单平台 `st_size//8` 改从期望值取槽数或显式记不适用）
  - `tests/arch/common/platform.py`（`_collect`：`want is None` 显式记录；`signature.read_bytes()` 对缺失文件显式判红，不靠未捕获异常）
  - `idl/tools/idl_four_way.py`（`if not nslots:` 分支：`rec["expected"]==0` 时显式记录「0 检查点镜像，槽数无法断言」，不静默 PASS）
  - B/C 类手写校验：确认等长守卫在位；守卫缺失/可绕过的才修，不迁移共享 parse（KISS，不为了统一而改已守卫的）
- 明确不改 / 记 GAP：E 类（console/exit-code 判据）与 D 类「未接线」case——如实记「无法断言 + 理由」，不造恒真断言。

## 验收标准

1. **注入「签名流截断为 0 字节」**：每个被改路径都显式红（逐条贴 rc 与报错行；`cp`+md5 注入，还原后回绿）。
2. **注入「槽数少 1」**（截掉一个 8 字节槽）：每个被改路径显式红（`SignatureError`/手写等长校验都命中）。
3. **正常路径不回退**：`check-idl` 全绿（现场派生镜像数，基线 274/274）、`check-arch-smoke` 全绿、`run_probe` 代表组（如 `--engines qemu --machines tiny`）全绿。
4. **证据**：运行期证据目录内固定名 `run.sh` 含「注入 → FAIL → 还原 → 回绿」真实命令与退出码（捕被检命令自身退出码，禁 `cmd | tee` 吞码；还原用 `cp`+md5 对账）。
5. **完成区给清单**：改了哪几条路径、哪些路径记 GAP（含理由）。

## 约束

独立 worktree（分支 = `m20-integ-006`）；不提交 git；只动上文范围列出的 runner/驱动校验层文件；
还原一律 `cp`+md5；`git status` 干净不作还原证据；源码还原后不重建引擎（只改 Python 校验层，不触编译输入）。

## 待裁定

（无。统一判据与「拿不到槽数记 GAP」口径已由本任务书第 4 条与用户指令给定；若发现某路径的
「未接线」语义需要跨引擎统一而 spec 未明，登记后由用户裁定，不在本件擅自改判据。）

## 完成区

**测试结果**：证据脚本 42/42 CHECK 通过（rc=0）；行为探针 d1-idl 15 / d2-platform 17 / d34-runarch 21 / bc-guards 50 条断言全绿；4 个「注入→红→md5 还原→回绿」轮回全部符合预期。
**修改文件**：`tests/arch/common/platform.py`、`tests/arch/run_arch.py`、`idl/tools/idl_four_way.py`（+ 运行期证据目录内的 `run.sh`、`h_*.py`、`mutate.py`）
**验收结果**：
- 注入「截断 0 字节 / 少 1 槽」：D2 `_collect` ⇒ FAIL + `签名字节数 0 ≠ 24` / `缺文件`；D3/D4 `run_arch` ⇒ 跨平台 rc=1、单平台槽数取期望；D1 `compare_case` ⇒ 普通镜像红，0 检查点镜像红在「非空流 / 数据漂移」；e2e 真实引擎字节（24B→0B 红、16B 红、还原回绿）。
- 正常路径：`make check-idl` rc=0、274/274（现场派生 274；「无槽可断言 1 例」）；`make check-arch-smoke` rc=0（10 case + 25 svc + 33/33 carrier）；`run_probe --engines qemu --machines tiny` rc=0、`fatal=0`。
- 改动路径：D1 `idl_four_way.compare_case`（0 槽记 NOTE + `slots_asserted=False`，非空流仍红）；D2 `platform._collect`（`want=None` ⇒ `signature_count=None`/`applicable=False`；缺文件显式 FAIL）；D3 `run_arch` 跨平台（`want=None` ⇒ `signature_equal=null` + NOTE）；D4 `run_arch` 单平台（槽数取期望派生，删除 `st_size//8`）。B/C 类 17 条复核无缺口（h_bc）。
- 记 GAP：E 类 console/exit-code 判据（`run_m5_e2e`、`min_rom_probe_*`）不适用槽数断言；`want=None` 的 driver（arch-ptw-001/umon-011 等）与 0 检查点镜像（`undi_reserved`）显式记「槽数无法断言」，不造恒真断言。
**新发现/坑**：单平台摘要行旧码把 FAIL 也打 `PASS`（只按字面 tag），已改为按 verdict 打印；GAP 分支的「其余平台字节流全等」在 `want=None` 时等价空流==空流，已收窄。建议沉淀：消费签名流一律以「期望槽数 × 8」判长；无期望时记 not-applicable，禁「空流==空流」当一致。
**遗留问题**：RTL 侧签名 dump 的 flush/竞争窗口（`ISS-m20-005` 另一半）不在本件；并发下的 0 字节流仍可能由引擎产生，但 runner 现在会显式报红而非假绿。

## 审阅记录

#### 第 1 轮 engineer 自审

审查方式：自主逐行审查 3 个改动文件 + 证据脚本；复跑注入/还原与三门控。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 单平台摘要行把 FAIL 也打 `PASS`（旧码硬编码 tag） | ✅已修 | `run_arch.py` 改用 `res["verdict"]` 作 tag | 4 个 case 单跑 rc=0；`check-arch-smoke` 绿 |
| F2 want=None 提示语重复（「槽数无法断言」两次） | ✅已修 | 单平台打印直接用 `signature_note` | arch-ptw-001/umon-011 输出单层 |
| F3 GAP 分支仍以「其余平台字节流全等」判一致；want=None 时等价空流==空流 | ✅已修 | 只有登记期望时才比字节流 | h_runarch S5 + mut-d3 红 |
| F4 `_collect` 在签名流文件缺失时依赖未捕获异常 | ✅已修 | 显式判红「缺文件」 | h_platform missing 用例 |
| F5 0 检查点镜像「槽 0」静默 PASS | ✅已修 | 记 note + `slots_asserted=False`；`parse(…,0)` 仍拒非空流 | h_idl zero/zero+8B/drift |
| F6 预期槽数从 `st_size//8` 反推 | ✅已修 | 改为取期望派生的 `signature_count` | h_runarch S2 + mut-d4 红 |

判决：全部 finding 已修；证据脚本 42/42、注入四轮回绿。任务状态 → 待验收。

#### 第 1 轮 reviewer 验收

审查方式：独立重跑证据脚本 + 自写独立探针注入 + 改被测产物后重跑同一脚本；判决不采信完成区转述。

**重跑记录（均在仓库根、相对路径执行）**
- 仓库根执行「运行期证据目录内的 `run.sh`」：`42/42 CHECK passed`、`EXIT=0`；现场派生 `check-idl` 清单 `274`、`check_four_way: 274/274 … 无槽可断言 1 例`、`check-arch-smoke: PASS`（10 case × 1 平台 + 25 svc + 33/33 carrier）、`run_probe: PASS … fatal=0`。
- 自写独立探针（不复用 engineer 的 `h_*.py`）：`34/34 CHECK passed`、`EXIT=0`。
  - D1 `compare_case`：普通镜像截断 0 字节 / 少 1 槽 ⇒ `ok=False` + 「签名流不可解析」；0 槽镜像 `undi_reserved.S` 空流 ⇒ `ok=True` + `slots_asserted=False` + note（期望形态，**没有**造「截断 0 仍红」的假断言）；0 槽却出现 8 字节 ⇒ `ok=False`；现场派生检查点数≠0 ⇒ 「数据漂移」红。
  - D2 `_collect`：0 字节 / 少 1 槽 ⇒ `verdict=FAIL` +「签名字节数 0 ≠ 24」「…16 ≠ 24」；正常 ⇒ PASS；缺文件 ⇒ FAIL。
  - D3/D4 `run_arch`（真实 `_collect` + 真实聚合）：单平台 0 字节 / 少 1 槽 ⇒ `rc=1`，摘要行 `FAIL … 单平台`，且**无** `PASS … 单平台`；跨平台两腿 0 字节、一腿少 1 槽 ⇒ `rc=1`、`signature_equal=False`；正常 ⇒ `rc=0`；`want=None` 两腿空流 ⇒ `rc=0` + `signature_equal=null` + `N/A … 槽数无法断言`。
- **独立反例注入（改被测产物 `tests/arch/common/platform.py`，`cp`+md5 备份）**：删掉 `SignatureError` 分支里的 `verdict="FAIL"` → 重跑**同一** `run.sh` ⇒ `38/42 CHECK passed`、`EXIT=1`，红项为 `trunc0/short1/missing verdict expect='FAIL' actual='PASS'` 与 `h_e2e` 两条截断断言；`cp` 还原后 md5=`87e38fcf147ea84b660323406c223c41` 与改前一致 ⇒ 重跑 `42/42`、`EXIT=0`（注入→FAIL→还原→回绿 真实输出）。
- 旧 bug 核：`git show HEAD:tests/arch/run_arch.py` 原 L571 硬编码 `PASS  %-22s 单平台`；现码按 `res["verdict"]` 打印（上探针实测 FAIL 行）。

**约束核验**
- 范围：`git status -uall` = `tests/arch/common/platform.py`、`tests/arch/run_arch.py`、`idl/tools/idl_four_way.py` + 任务书，无 spec/契约/RTL/引擎改动；三文件 md5 与注入前快照逐行相等（`87e38fcf…`/`ef011ba5…`/`f0dfc66c…`）；未提交 git。
- 完成区 9 行 ≤30、无运行期路径；证据脚本计数现场派生（`grep -c`/清单现场取 274），4 个 mutation 轮次均「apply→红→还原 md5→回绿」，有可达 FAIL，未见恒真或两支写同一结果。
- GAP 如实：E 类 `run_m5_e2e`/`min_rom_probe_*`（console/exit-code）、`want=None` driver、0 槽镜像 `undi_reserved` 均列理由；`signature_equal=null` 非恒真；10 条 asm 载体经查无 expected 登记，记 not-applicable 属实。

**非阻断发现**：`run.sh` 未断言「单平台摘要行按 verdict 打印」，F1 回归只能由 reviewer 探针抓到——建议补一条 `ck_contains`（不改判）。

**判决：Accepted**——验收命令块在我自己的重跑下全部通过；两条注入（截断 0 字节 / 少 1 槽）在三条被改路径上均显式红（非异常栈、非静默 PASS）；无回退、无越界、无凑绿。

#### 第 1 轮 architect 提交

非阻断 finding 处置：在运行期证据 `run.sh` 补「单平台摘要行按 verdict 打印」断言（后端 `verdict="FAIL"` 场景 S7 + `ck_contains`「FAIL … 单平台」/ `ck_absent`「PASS … 单平台」）；`h_runarch.py` 加 `--out` 落盘 FAIL 场景 stdout。复跑 `run.sh` rc=0、44/44 CHECK（较 reviewer 42/42 增 2 条 F1 锚点断言）；`make check-idl` rc=0（274/274）、`make check-arch-smoke` rc=0。证据脚本不入库（`.work/` symlink 运行期证据）。

文件集对账：显式 staging 三代码文件 + 任务书，与完成区「修改文件」一致；无漏提/多提/越界。提交落在本任务分支 `m20-integ-006`，未 push。
