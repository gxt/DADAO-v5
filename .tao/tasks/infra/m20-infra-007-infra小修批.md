# m20-infra-007: infra 小修批（写守卫归属 / tset 私有根守卫 / builtins 前置 / gem5 建目录 / interface 计数 / 日志名归档）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（相关框架 `m20-infra-003`（写守卫）、`m20-infra-006`（check-module）已合入，非阻塞）
**可并行分片**：否（动 `tools/infra/`、`tools/llvm/check_lit_bytes.py`、`tools/gem5/build_gem5.py`、`Makefile`，全局串行；与任何动这些文件的任务串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景（6 个 issue，逐条现状 + 真源）

### ① ISS-m20-011：共享树写守卫归属判定偏窄

`tools/infra/apply_series.py:121` `refuse_shared_write(label, source, shared_root)` 只比对
`source.resolve() != (shared_root / label).resolve()`，故 `--source <共享根>/<另一组件>` 或共享根本身
被判为非共享而放行（`m20-infra-003` reviewer F-a 实测放行）。token 本就是「自证非认证」，绕过代价与直接设
token 等价 ⇒ 不阻断，但归属判定应改对。建议改为 `source == shared_root or shared_root in source.resolve().parents`。

### ② ISS-m20-012：`check-tset-*` 缺 `guard_private_source_root`

`Makefile:41` 已定义 `guard_private_source_root`（非 `.work/source` 即 `$(error)`），`build-musl`/`build-picolibc`/`build-busybox`
（`Makefile:1121/978/1180`）均已接线；但 `check-tset-*`（已改用 `$(DADAO_SOURCE_ROOT)`）**未加该守卫** ⇒ 私有 root 下报「not found」而非「not supported」，误导使用者以为是缺产物（`m20-infra-003` reviewer F-c）。与 `$(error)` 口径统一。

### ③ ISS-513：`_locked-build-builtins` 前置缺 `build-lld`

`Makefile:742` `_locked-build-builtins: manifest-check build-mc`，recipe `:747` 断言
`test -f $(LLVM_BUILD)/bin/ld.lld` 存在，但前置无 `build-lld` ⇒ 冷树上 `make -jN install-host`
（前置含 `build-builtins` 与 `build-lld`，`-jN` 下并发）会先跑 builtins 再报 `ld.lld not found`
（`zzx-NF5280` 首次引导实测）。建议把 `build-lld` 加入该目标前置，或 recipe 里显式构建。

### ④ ISS-355：`build_gem5.py` 在 `.work/build/gem5` 不存在时 ValueError（疑似已修，需现场核实）

`tools/gem5/build_gem5.py` `link_build_dir`（约 L83-101）：`.work/build/gem5` 与 `.work/source/gem5`
非父子目录时 `Path.relative_to` 抛 `ValueError`。**现场核实**：当前树（commit `0f6f03988`，`m13-infra-001`）
已改为 `build_link.parent.mkdir(parents=True, exist_ok=True)`（L100）+ `os.path.relpath(...)`（L101），
且注释已引 ISS-355 ⇒ 疑似已修。本件须**现场核实**：若已完全解决则只需关闭 issue + 留一条可达 FAIL 证据（如临时把
`os.path.relpath` 改回 `Path.relative_to` 复现 ValueError）；若仍有缺口（如 `build_link` 为非 symlink 目标时误判）则补。

### ⑤ ISS-left-030：`check-interface` lit 计数 295≠312

`tools/llvm/check_lit_bytes.py:134` 报 `N ({n_matched}) != independent count ({independent_count})`，实测 295≠312
（M18 交接记 294≠309，随 lit 增加同步变大）。根因：严格正则 `OBJ_RE`（`check_lit_bytes.py:27-33`，要求
`{{[0-9a-f]+:}}` 4 字节 + mnemonic）与宽松计数 `OBJ_LITERAL_RE`（`:36`，字面 `@@ OBJ:`）口径不一致 ⇒ 17 条
`@@ OBJ:` 行不匹配严格正则、不被计入 `n_matched`。处置：现场对齐两个计数口径（扩展 `OBJ_RE` 覆盖这些行，或收敛
`independent_count` 到严格语义），更新到当前 lit 集合；**不写死计数**（保持现场派生）。

### ⑥ ISS-left-029：运行期日志目录 675 个历史日志名不合规

L1 `check-run-artifacts` 长期红：运行期日志目录里 675 个历史日志名不符合 `check-<name>.log` /
`<TASK-ID>-<purpose>.(log|json|txt)`（如 `ansibench-out/*.log`、`linux/m14-linux-025-regress/*.log`、`qemu/rebuild-*.log`）。
全部早于 2026-11-28 `.work` 清理（非新增）。处置：按任务号前缀批量改名，或把已收口任务的历史日志归档后删除；
**门控保持只报告不删除**（不改 `check-run-artifacts` 判据）。

## 目标

1. ① 写守卫归属判定改为 `source == shared_root or shared_root in source.resolve().parents`，`--source <共享根>/<另一组件>` 与共享根本身判共享并拒绝。
2. ② `check-tset-*` 目标加 `guard_private_source_root`（与 build-musl/picolibc/busybox 同 `$(error)` 口径）。
3. ③ `_locked-build-builtins` 前置补 `build-lld`（或 recipe 显式构建），消除冷树 `install-host` 的 `ld.lld not found`。
4. ④ ISS-355 现场核实并收口（修/证已修 + 关 issue）。
5. ⑤ `check_lit_bytes.py` 两个计数口径对齐，`check-interface` rc=0。
6. ⑥ 675 个历史日志批量改名/归档，`check-run-artifacts` 回绿（只动日志文件，不动门控判据）。

## 范围（真源与落点）

- `tools/infra/apply_series.py`（①）、`Makefile`（②③，最小接线）、`tools/llvm/check_lit_bytes.py`（⑤）、`tools/gem5/build_gem5.py`（④，仅当有缺口）、本任务书。
- ⑥ 只动运行期 `.work/log/**`（改名/归档），**不写盘入库**（日志不入 git）；完成区不写具体 `.work/**` 路径。
- **不碰** `spec/`、`.tao/contracts/`、引擎（qemu/gem5/RTL/linux/llvm 语义）、chipyard 补丁。

## 约束

独立 `git worktree`（分支 = `m20-infra-007`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径；`Makefile` 只做最小接线（不改变 `check`/`check-modules`/`check-full` 成员行）；还原一律 `cp`+md5。

## 验收（逐条贴真实 rc）

1. 真跑：`make check-interface`、`make check-run-artifacts`、`make check-writer-guards` rc=0；`check_lit_bytes.py` 输出 `N == independent count`（`check_lit_bytes: N patterns OK`）。
2. ② 私有 root 下 `make check-tset-libc-smoke`（带非 `.work/source` 的 `DADAO_SOURCE_ROOT`）报 `$(error)` 的「not supported」而非「not found」。
3. ③ 冷树（或删 `$(LLVM_BUILD)/bin/ld.lld`）下 `make build-builtins` 不再报 `ld.lld not found`（前置顺序正确）。
4. **可达 FAIL ≥2 路**：注入①把 `refuse_shared_write` 归属判定改回只比对 `(shared_root/label)` ⇒ `--source <共享根>/<另一组件>` 被放行 ⇒ 红；注入⑤把 `OBJ_LITERAL_RE` 改回与 `OBJ_RE` 同源（或反过来）⇒ `N != independent count` 红；均 `cp`+md5 还原后回绿。
5. 基线红判据：若某门控在 master 基线即红，证据按「与基线逐行相同」判 KNOWN-RED 并在完成区登记（不假绿）。

## 完成区

**测试结果**：证据脚本 16/16 PASS（rc=0）；`make check-interface` rc=0；`make check-run-artifacts` rc=0；`make check-writer-guards` 27/27；`make check-dirs` rc=0；`make check` L1 rc=2 停在基线红 `check-index-blobs`（3 条 chipyard patch index 失配，与 master 逐行相同）；`make -k check` 余下失败仅 `check-milestones-fresh`/`check-temp-dirs`/`check-private-dirs`，均与基线逐行相同。
**修改文件**：`Makefile`（②六个 check-tset 目标加守卫；③builtins 前置加 build-lld）；`tools/infra/apply_series.py`（①归属判定）；`tools/llvm/check_lit_bytes.py`（⑤计数口径）；本任务书（⑥两处具体日志目录路径措辞改为「运行期日志目录」，消除 check-knowledge-refs 红；完成区/审阅记录）。
**验收结果**：①共享根/另一组件、共享根本身、指入共享根的符号链接均拒绝，私有树放行，token 放行；②私有 root 下 `check-tset-libc-smoke` 报 not supported rc=2（注入移除守卫后该消息消失）；③`make -p -q _locked-build-builtins` 前置含 build-lld（注入移除后消失）；④跨目录建链 rc=0、链接解析到源树 build/（注入旧 `Path.relative_to` 复现 ValueError）；⑤`check_lit_bytes: 300 patterns OK`（300 == 派生计数；注入把 17 条 `<unknown>` 负例计入 ⇒ `300 != 317` 红）；⑥运行期日志目录 689 个不合法名归档到仓库级 `.cache/legacy-logs-20261129.tar.gz`（27,413,518 B），逐个 sha256 对账后删除，门控回绿（注入非法名仍红）。
**新发现/坑**：⑤ 295≠312 的 17 条全是反汇编负例（行尾 `<unknown>`，字节仍能匹配 opcodes.yaml，不能按「无匹配」处理），正确口径 = 有 mnemonic 的 `@@ OBJ:` 行；⑥ 现场已从 675 涨到 689，归档脚本按门控 A3 判据现场派生列表；基线红来自派单批次（新任务册未入台账、worktree 早于任务书提交）与他人任务陈旧临时/私有目录，非本任务引入。
**遗留问题**：无。可关 issue：ISS-m20-011、ISS-m20-012、ISS-513、ISS-355（已修，本次补可达 FAIL 证据）、ISS-left-030、ISS-left-029。

## 审阅记录

### 第 1 轮 engineer 自审

逐行核对：①`resolve()` 后比较根相等或根在 parents，覆盖根/任意子路径且不受符号链接欺骗；②六个 `_locked-check-tset-*` 守卫均为首条 recipe 行，默认 root 下不展开、行为不变；③前置顺序由 make 保证，build-lld 不依赖 builtins，无环；④未改代码（现场已修）；⑤负例判据取行尾 `<unknown>` 字面，独立于 P1 的 mnemonic 正则，正例计数仍现场派生；⑥删除前全量 sha256 对账，列表按门控 A3 现场派生。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| ②守卫若在 mkdir 后会被副作用先行 | ✅已修 | 守卫置为 recipe 首行 | 证据 ②a/②b |
| ③b 注入用 grep -v 删了整条前置行（非仅 build-lld），注入不真实 | ✅已修 | 改为 python 精确替换，并要求注入后精确等于旧行 | 证据 ③b |
| ②b 只验「not supported 消失」不足以证注入有效 | ✅已修 | 追加「推进到下一探针（not found）」 | 证据 ②b |
| ⑥直接删日志无法证明内容留存 | ✅已修 | 先 tar 并全量 sha256 校验才删 | 归档脚本输出 + 证据 ⑥b |
| 本任务书含具体日志目录路径致 check-knowledge-refs 红 | ✅已修 | 改为「运行期日志目录」 | 该门控 rc=0 |
| check-index-blobs / milestones-fresh / temp-dirs / private-dirs 红 | ❌不修 | 基线红，逐行相同 | 基线对账日志 |

### 第 1 轮 reviewer 验收

**重跑**（仓库根；证据 = 运行期证据目录内的 `run.sh`，无参数）
- 该 `run.sh` → `evidence: PASS=16 FAIL=0`，rc=0
- `make check-interface` → `总计: 89 项 | PASS: 89 | FAIL: 0`，rc=0（含 `check_lit_bytes: 300 patterns OK`）
- `make check-run-artifacts` → `A3 8327 new file(s) checked, 0 illegal`，rc=0；`make check-writer-guards` → `27/27 PASS`，rc=0
- `make check-dirs` / `make check-knowledge-refs` / `python3 tools/llvm/check_lit_bytes.py`（`300 patterns OK`）→ 均 rc=0

**逐项**
1. ①自建 7 例探针（共享根本身 / 共享根下另一组件 / 指入共享根的符号链接 / 私有树 / 非共享根私有路径 / 共享根+token / 另一组件+token）全符合预期 rc=0；注入旧窄判定后 `run.sh` ①a 变 `other=allowed`。
2. ②6 个 `_locked-check-tset-*` 首行均接守卫；私有 root 逐个跑均 rc=2 + `is not supported by this target yet`；默认 root 干跑 6 个均 rc=0 且守卫不展开（默认行为不变）。
3. ③`make -p -q _locked-build-builtins` → `_locked-build-builtins: manifest-check build-mc build-lld`；`build-lld` 由 gate-locked-rule 定义、与既有 `_locked-install-host: … build-lld …` 同形（嵌套放行、无环）。
4. ④`tools/gem5/build_gem5.py` 未改（对 HEAD 与对 master 均无 diff），含 `mkdir(parents=True, exist_ok=True)` + `os.path.relpath`；我方独立把 `relpath` 换回 `Path.relative_to` → `ValueError: … is not in the subpath of …`，rc=0。
5. ⑤独立统计：`@@ OBJ:` 行 317、行尾 `<unknown>` 17，二者与 P1 可解析集合**交集为 0**，其余 300 条全被 P1 匹配且过 opcode+mnemonic ⇒ 判**口径统一**（任务书明列的第二种处置，非放宽）：计数仍现场派生、等式仍可 FAIL（注入后 `300 != 317` 红）。**非阻断 finding**：17 条负例的 4 字节仍未经 P1 校验（P1 要求 mnemonic），我方验其字节在 opcodes.yaml 中 17/17 唯一匹配 ⇒ 更强修法是 P1 对无 mnemonic 行只校验字节，建议另立 issue。
6. ⑥归档 689 成员 / 27,413,518 B，`tar -tzf` 计 689 且无重复；按门控 `LEGAL_LOG_NAMES` 复判 689/689 全为非法名、**0 个合法名被归档**；随机抽 3 成员均可解出（42,282 / 18,858 / 209 B）；运行期日志目录仍存 14,268 文件、epoch/baseline 两标记未动；`git status` **0 删除项**、归档脚本只遍历运行期日志目录 ⇒ 未动其外。
7. ⑦`git status -uall` 恰 4 项（`Makefile`、`tools/infra/apply_series.py`、`tools/llvm/check_lit_bytes.py`、本任务书），`master..HEAD` 无新提交 ⇒ 与任务书「范围」一致（派单提示的 `tools/testcases/` 为笔误，真源在 `tools/llvm/`）；完成区 9 行 ≤30、无运行期/临时/绝对路径（`check-knowledge-refs` rc=0）。

**独立注入 → FAIL → 还原 → 回绿**：注入前记 md5 `4779a2488a784a9c5c536ed7573b3f5a` + mtime；把①改回旧窄写法后跑同一 `run.sh` → `PASS=13 FAIL=1`，rc=1（①a 实测 `other=allowed`）；复查 md5 仍为注入态 `8fcdd66d6de5fdc6ee8d5abfb1f438ae` 后 `cp` 还原 → md5 回 `4779a248…`、`md5sum -c` 4/4 OK，再跑该 `run.sh` → `PASS=16 FAIL=0`，rc=0；最终 `git status` 仍恰 4 项。

**采信未独立重跑**：`make check` / `make -k check` 全量（共享门控锁可能被并行任务占用）；基线红只做因果核验——4 个红门控成因（chipyard 补丁、台账、临时/私有目录）对 master 无 git 差异、违规项不含本任务，并采信运行期证据目录内的基线对账日志。

**判决：Accepted**（7 项逐项 rc 如上、证据 16/16、范围恰 4 文件、约束无违反；上述 finding 由 architect 收尾处置）。

