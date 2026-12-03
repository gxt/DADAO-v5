# m19-testcases-013: `trap_ciii_cfx` 删去 `__case1`（semihosting 段）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-fpga-008`、`m19-testcases-010`
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：已验证
**派发条件**：`m19-fpga-009`（全量 274 复跑）跑完后做板上验证；代码/仿真部分现在就能做

## 背景（用户 2026-12-04 裁定）

`tests/inst/11-cfx/trap_ciii_cfx.S` 的 `__case1` 用 `trap cfx_hmon, 0x3FF10` 断言 **semihosting 窗口短路**（不进向量、要返回）。板级没有 semihosting 应答者（`ISS-551`），该例卡在 `sSemi`，**导致其后 8 个正常 trap 检查点一个都没执行**（板上签名全零、0/9 槽）。

用户的意图：**这条用例要测的是正常 `trap` 指令，不是 semihosting 短路语义** ⇒ 删掉 `__case1`。

## 目标

1. 删除 `trap_ciii_cfx.S` 的 `__case1` 块（含 `__fail1` 与相邻跳转），使**首个用例从原来的 `__case2` 开始**：
   - 检查点编号连续化（`__CHECK_RD` 的序号参数与 `__EXIT` 失败码相应顺移）；
   - 头部注释的「链例 9 + 故障例 6」等计数、`@@ 用例：` 段、以及 `boundary` 描述同步更新；
   - **不要**动其余语义用例（`immu18 = 0/1/2/0x100/0xFFFF` 等）。
2. 仿真侧三方（chipyard / QEMU / IDL）复跑该例：退出码 0、签名槽数与 `expected.tsv` 一致、逐槽通过。
3. 重生成 `tests/data/inst-signature/`（`make inst-signature-data`），`--data-only` rc=0；并说明本次 `expected.tsv` 的差异**只**来自删掉的这一例（槽数 −1 及后续编号顺移）。
4. **板级验证**（等 `m19-fpga-009` 结束后做）：`trap_ciii_cfx` 在板上 **PASS**（退出码 0、签名与 sim 逐字节一致）；给真实输出。
5. 更新 `ISS-551`：说明该缺口**不再由本用例暴露**（本条用例已删该断言）；是否新建「semihosting 短路」的仿真专属用例，属待裁定（见下）。

## 验收（逐条贴真实 rc/输出）

1. 源码 diff：只有 `__case1` 删除 + 编号/注释顺移；其余用例逐字未动。
2. chipyard/QEMU/IDL 三方签名逐槽一致（贴 `expected.tsv` 与实测）。
3. `--data-only` rc=0；差异归因给「删 1 例 + 编号顺移」。
4. 板级单例：**exit 0**、签名 md5 == sim oracle（每例前重烧；§5d 目录）。
5. **可达 FAIL**：把某槽期望改一字节 ⇒ 该例红；还原回绿。
6. 门控：`check-case-ledger`、`check-tests-index`、`validate-vectors`、`check-inst-macro-scope`、`check-knowledge-refs` rc=0。
7. 不改 RTL/spec/契约、不升版本号、不提交 git；完成区 ≤30 行。

## 待裁定

- 是否另建 `trap_semi_ciii_cfx.S`（仿真专属）来保留「semihosting 短路」覆盖？**未定**，本任务不做；删掉后该语义在仿真侧也不再有专门用例。

## 约束

独立 `git worktree`；**不提交 git**；板级操作按 §5d，自动重烧 ≤3 次，上下电须用户在場。

## 完成区

**测试结果**：默认证据脚本 9/9 PASS；`--inject` 4/4 PASS；`--data-only` rc=0；板级未跑（板卡被 `m19-fpga-009` 占用）。
**修改文件**：`tests/inst/11-cfx/trap_ciii_cfx.S`；`tests/data/inst-signature/{expected.tsv,inputs.sha256}`、`tests/case-ledger.tsv`（重生成）；`.tao/knowledge/issues-m19.yaml`（ISS-551 更新）。
**验收结果**：
- 源码结构：`checks=8 faults=[9,10,11,12,13,14] pts_ok=True semihosting_removed=True`；删 `__case1`/`__fail1`/`.org 0x11B0`，链例 1–8、故障 9–14 顺移，头部计数与 GAP③ 同步。
- 四方仿真：`[PASS] trap_ciii_cfx exc 槽 8 / rc {idl:0,qemu:0,gem5:0,chipyard:0}`，四方均 `bytes=64`（要求三方，实测含 gem5 四方逐槽一致）。
- 数据差异：`expected.tsv` 该例 9 行→8 行（槽 1..8 全 `0x1`，源行号顺移）；`inputs.sha256` 仅该 `.S` 一行哈希变；`case-ledger` 该例 14 行身份顺移；总槽 4691→4690（−1），其余镜像 0 变化。
- `--data-only`：`274 镜像 / 4690 槽 … PASS（--data-only）` rc=0。
- 可达 FAIL：槽 1 期望 `0x...01→0x...02` ⇒ 四方 rc=1、`[FAIL] trap_ciii_cfx`；`cp` 还原 md5 `43e6cc71…` 一致后 IDL+QEMU 回绿 rc=0。
- 门控五项（写完完成区后复跑）：`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-inst-macro-scope`/`check-knowledge-refs` 全 rc=0。
**新发现/坑**：`--data-only` 内含 case-ledger 对账，改 `.S` 用例行须同步 `check_case_ledger.py --write`；删除后 `tests/inst` 不再有 semihosting 短路用例；证据脚本注入段用独立 phase 工作目录，默认段现场不受影响。
**遗留问题**：**板级验证待验**——`m19-fpga-009` 07:00 起占用板卡（`ps` 现场为 `board_inst_run.py --remote fire`，预估 4–5 h），未抢板；待其结束后按 §5d 每例前重烧跑该例：期望 exit 0、签名 == sim oracle（8 槽 64 B）。其余无。

## 审阅记录 → 第 1 轮 engineer 自审

逐行审查删除块边界（`@@ boundary：0x3FF10`..`__fail1` 的 `__EXIT 1`）与 `.org 0x11B0` 三行；链例 2..9→1..8 的标号/跳转/点号/注释、故障 10..15→9..14；八个 `.org` 落点与 `__TRAP_CHKINFO`/`__CHECK_MEM` 点号逐一对齐；trap 操作数（`0x7F0C0000`/`0x7F0C0100`/`1`/`2`/`cfx3,0x100`/`0xFFFF`/`0x3FEFF`/`0`）与 `cause_info` 期望映射逐条核对未变；`scan_source` 返回 `pts_ok=True`。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 板级未跑 | ⏸延后 | — | `m19-fpga-009` 07:00 起占用板卡（`ps` 现场 `board_inst_run.py --remote fire`），预估 4–5 h；按任务书标「待验」 |
| 删 `__case1` 后头部 GAP③（semihosting 服务号）失去指代 | ✅已修 | 删 GAP③，改为「本文件不再含 semihosting 短路用例」说明 | `grep` 仅剩该说明行 |
| 数据/清单未随用例删除更新 | ✅已修 | `make inst-signature-data` + `check_case_ledger.py --write` | `--data-only` rc=0；4691→4690 槽 |
| 证据脚本 C4 误从 `records[0]` 取 `parties` | ✅已修 | 改取顶层 `doc["parties"]` | 默认段 C4 PASS（四方 8 槽 64 B） |
| 证据脚本 C1 把头部说明中的 `0x3FF10` 误判为残留 | ✅已修 | 只匹配 `trap cfx_hmon, 0x3FF10` 指令行 + `set.zw rd16` + `__CHECK_RD` | C1 PASS `semihosting_removed=True` |

收尾复跑门控（写完完成区后）：`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-inst-macro-scope`/`check-knowledge-refs` 均 rc=0。
