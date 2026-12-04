# m19-chipyard-027: RAS 读口收敛——`ra` 回到 1 读 1 写（ISS-m19-003）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-023`（已验证）、`ISS-m19-003`
**可并行分片**：否（chipyard 组件单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**派发条件**：`m19-chipyard-024` 合入（同组件单写者），且先于 `m19-chipyard-026`

## 背景（用户 2026-12-04 裁定：实现缺陷，必须做）

规范（`spec/SimRISC-00` §2.4）：`ra0` = `RACNT`/`MRPTR` 指针对；`ra1–ra63` = RegRAS（63 槽），`ra63` 恒为栈顶 ⇒ 架构上 `ra` **1 个操作数读口 + 1 个写口**。

现 RTL 额外做了 **2 个专用 tap**：`rf.io.raTopData := ra(io.raTopIdx)`、`rf.io.raOldestData := ra(io.raOldestIdx)`，使 `ra` 变成 **3 读口 = 3 棵 64 位 64:1 mux**。100 MHz routed 实测代价：

- `core/rf/_ras_io_topIdx[0]`、`core/rf/_ras_io_oldestIdx[1]`：**各 1025 负载**（单网 0.797 ns）
- 约 **2×1024 LUT**（约 3% 全设计），并加剧布线拥塞
- 模 63 折叠（`sum >= 63 ? sum-63 : sum`）与 `64 - racnt` 减法直接挂在读 mux 选择端

## 目标

1. **去掉两个 tap**，`ra` 只保留操作数读口；`top`/`oldest` 用寄存器维护：
   - `topReg`：PUSH/FOLD/DEC/REFILL/SPILL 的写入值已知；软件写逻辑 `ra63` 时按物理索引比较做写透传
   - `prevTop`（一格影子）：POP 时恢复新栈顶，避免同拍组合读
   - `oldestReg`：只在填满回绕/POP 时变化；仅 spill 路径（`memData := ras.oldest`）使用
2. 索引折算（模 63）不再位于读数据路径；`raTopIdx`/`raOldestIdx` 端口从 `WumingRegFile` 移除。
3. **语义不变**：`call`/`ret`/`FOLD`/`DEC`/`SPILL`/`REFILL`/`CONSUME` 行为与周期不变；`RASOF`/`RASUF` 精确异常（失败时 RA 与内存保持原状）。

## 验收（逐条贴真实 rc/输出）

1. `ra` 读口数 = 1（RTL 与综合后端口核对）；`raTopData`/`raOldestData` 不再存在；两根 1025 网消失（routed 后 `fo` 复查）。
2. 功能：45 图 + 零号 + `11-cfx` + 窄 `lr` 全 PASS；`arith/fma/mul/fpcvt/div` 计数不变；`check_tiny_hmon` 全绿。
3. **例外语义**：RASOF/RASUF 精确异常用例（压栈/弹栈失败 ⇒ RA 与内存不变，IP 指向 call/ret）逐条 PASS；软件写 `ra_i`（含 `ra63`/`ra0`）后读回正确。
4. **周期**：21 类周期与 023 终值一致（本刀不允许 +1）；`cs.eq` 不变。
5. **可达 FAIL ≥2**：① 去掉 `prevTop` ⇒ POP 后栈顶错（功能红）；② `oldestReg` 不更新 ⇒ spill 路径读错（红）；均 `cp`+md5 还原回绿。
6. 面积：LUT 减少量记录（预期 −2000 左右）；50 MHz WNS 不退化。
7. 补丁以**当前 master** 为 base 导出；`check-patch-tree`/`--source-state`/`check-component-changelog`/`check-index-blobs` rc=0。
8. 不改 spec；不升版本号；不接板；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用私有源树；同组件单写者（与 024/026 串行）。

## 完成区

**测试结果**：功能 58/58 PASS（55 图 + 零号 + cfx + 新增 RAS 探针）；周期 21/21 **+0**；`arith/fma/mul/fpcvt/div` = 11237/630/968/31856/784 全 PASS；`check_tiny_hmon` 306 项 PASS；static 13/13；`patched` 578 blobs；注入 2/2 可达 FAIL 后 `cp`+md5 还原回绿；综合 50 MHz **WNS +0.924**（改前同 flow 同节点 **+1.489**）/ LUT **67876（−1606）**、100 MHz **WNS −4.526**（只报数，交 026）。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/{WumingCore,WumingRegFile}.scala.patch`、`components/chipyard/changelog.md`、本任务书。
**验收结果**：
- 读口/网表：`WumingRegFile` 的 `ra` 只剩 `raRIdx/raRData` + 写口（`raTopData/raOldestData` 端口与网表名 0）；重开 routed dcp（`census/`）实测 `_ras_io_topIdx`/`_ras_io_oldestIdx` 的 `FLAT_PIN_COUNT` 改前 **1025** → 改后**无此网**（0），`ras_tap_nets` 386→0；三个影子 **192 个 FF**。
- 功能：58/58（`logs/func.log`）；新增 RAS 探针覆盖 4 连弹、手建栈 pop/pop/D2（第三项计数 2）、二次 spill（最旧 `ra1→ra2`）、软写 `ra63`/`ra62` 后 fold/pop、`ra0` 重选最旧、RASOF/RASUF 后 RA 不变；探针签名与改前 **逐字节相同**（md5 `e2bbc4fe…`）。
- 周期：21 类全 +0（`logs/cyc-compare.log`），无 +1；`cs.eq` 不在新增类内。
- 例外：RASOF/RASUF 由 `06-control-flow/call_iiii_ra.S`(点19)、`ret_riii_ra.S`(点21/22/23) 与 RAS 探针覆盖，签名逐字节一致；软写 `ra_i` 读回由两本书 + 探针覆盖。
- 注入：① 去 `prevTop` → static 红 + ras 探针 300001 拍 **timeout**；② `oldestReg` 不刷新 → static 红 + 二次 spill 槽 11 = `0005dddd`（应为 `0006eeee`）；均 `cp`+md5+`touch` 还原、重建后 sim md5 回 `529ee00d…`、功能回绿。
- 综合：50 MHz `+0.924`（base `+1.489`；worst 路径同为 `qHead→memData`，logic 3.468→**3.176** ns、route 15.129→15.950 ns；base 复跑与首跑**逐位相同** ⇒ flow 确定、差值来自新网表的放置）。100 MHz `−4.526`（TNS −15960，LUT 69911/FF 37659；top 路径同为 `qBeat→memData`）。
- 门控：`check-patch-tree`（`DADAO_SOURCE_ROOT`=私有树）rc=0、`--source-state` chipyard OK（HEAD=9d27d83 base+1 clean）、`patched` 578 blobs、`check-component-changelog`/`check-index-blobs`/`check-no-residue` rc=0；未改 spec/契约、未升版本、不接板、未提交 git。
**新发现/坑**：① `tools/chipyard/fma/tiny_probe.py` 与 `tools/chipyard/div/gen_div_probe.py` 的探针尾部仍是 `trap cfx0, 0x3FF18`；024 起 semihosting 短路要求 `cfxha==3` ⇒ 这些 helper 的镜像在 master 上**永不退出**（pre-024 sim 可退、master RTL 跑到 max-cycles）。证据脚本用临时拷贝把尾部改成 `cfx_hmon` 才跑出五个计数。② `FANOUT` 在 routed checkpoint 上为空，`FLAT_PIN_COUNT` 才有效；且 `*prevTop_reg*` 会匹配到同名 LUT，须加 `REF_NAME =~ FD*`（否则 841 而非 64）。③ `place_design -seed` 在 Vivado 2025.1 不存在（023 flow 的该分支从未被执行）。
**遗留问题**：**50 MHz WNS 未达「不退化」**：0.924 < 改前 1.489（同一条锥、logic 更短、route 更长；两档均 MET/TNS 0）——属放置主导，需 026 的放置/流程刀或其后续处理；100 MHz −4.526 未达 ≥0（026 接）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 单格 `prevTop` 不能覆盖「连弹 ≥2 次」（push A/B/C 后连弹两次，第二次会恢复陈旧顶） | ✅已修 | POP 提交拍在操作数读口上重读新的 `ra62` 并寄存；`ra62` 软写按物理索引写透传 | RAS 探针 4 连弹 + 手建栈 pop/pop/D2 与改前逐字节相同；注入去 `prevTop` ⇒ 探针 300001 拍 timeout |
| F2 `oldestReg` 在 POP 时也变化，但同一拍只能读一个地址（已被 prevTop 占用） | ✅已修 | 只在「62→63 的 PUSH」「SPILL」「`ra0` 软写改变 RACNT」三处重读；spill 只能从 racnt==63 进入 ⇒ 每次 spill 前必经其中之一 | 两连 spill 探针槽 10/11 = `{5,dddd}`/`{6,eeee}`；注入不刷新 ⇒ 槽 11 变 `{5,dddd}` |
| F3 软写 `ra62` 若发生在 RACNT=0 时（先写寄存器再写 `ra0`），按 RACNT 门控会漏写透传 | ✅已修 | `topReg`/`prevTop` 的写透传不设 RACNT 门控（槽位固定），只有最旧槽按 RACNT 门控 | 探针「RACNT=0 时写 ra62 → 设 RACNT=2 → ret」得 `{1,pv_b}` |
| F4 探针骨架尾部 `trap cfx0` 在 024 之后不再是 semihosting 短路 | ✅已处置 | 证据脚本内置本地骨架（`cfx_hmon`）；五个 regress 检查器用临时拷贝修同一处 | `arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784` 全 PASS |
| F5 流内 `FANOUT` 为空、`*prevTop_reg*` 命中 LUT | ✅已处置 | 普查改成重开 dcp + `FLAT_PIN_COUNT` + `REF_NAME =~ FD*` | 1025→无此网；shadow 192 FF |
| F6 50 MHz WNS 0.924 < base 1.489 | ⏸延后（属放置主导，非本刀 RTL 结构） | 无（同一锥、logic 更短、route 更长；base 复跑逐位相同） | 见完成区「遗留问题」，交 026/后续流程刀 |

**判决**：F1–F5 已修/已处置并有复验；F6 为真实测量缺口，已披露并留 026 处置；状态置 `待验收`。

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑**（仓库根执行运行期证据目录内 `run.sh`，逐条真实 rc）：`self` rc=0；`static` 13/13 PASS rc=0；`func` rc=0（`check: 0 FAIL`，55 图+零号+cfx+ras=58 PASS；ras 探针签名 md5 `e2bbc4fecb04…` 与改前 pin-base 逐字节相同）；`cyc` 21/21 PASS rc=0；`regress` rc=0（arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784，均 0 FAIL）；`patched` rc=0（578 blobs 一致）；`hmon` rc=0（306 checks）；`check` **rc=1**——21 项唯一红 `criterion 50MHz WNS not degraded expected>=1.489 actual=0.924`，其余（LUT −1606、FF +205、网 1025→0、影子 192 FF、census 五项）全 PASS；`inject-prevtop`/`inject-oldest` 重跑 verdict rc=0（static 红 + ras 探针无 SYS_EXIT 超时 / ras_probe 签名不符 → cp+md5 还原、sim md5 回 `529ee00d…`、回绿）；主工作树执行 `run.sh static` 拒绝 rc=2（仓库根判据在位）。
**独立注入（第 3 路）**：删 `WumingRas` 的 `when(io.physWrOut === topPhys){topNext := …}`（软写 ra63 不再透传 topReg）⇒ `static` 红（forwarded 1→0，rc=1）+ `func` 红（`call_iiii_ra.S: SYS_EXIT code=8`，callFold 失效致 FOLD 变 PUSH）；`cp`+md5（`58959df3…`）还原、重建后 sim md5 回 `529ee00d…`，static 13/13、func 0 FAIL 回绿。（首跑 cwd 未进任务树被根判据拒 rc=2，修正后如上。）
**约束核验**：RTL `WumingRegFile` 仅 `raRIdx/raRData`+写口，`raTop*/raOldest*` grep 0 命中；综合侧 `RAS_TAP_NETS/RAS_IDX_NETS=0`、routed census `ras_tap_nets 386→0`、`FLAT_PIN_COUNT 1025→0`、`shadow_ffs=192`；改动 = 4 文件与完成区一致（`git show --stat 51beec4f9`）、两树 `git status --porcelain -uall` 空、未动 spec/版本号、不接板；`check-patch-tree`（`DADAO_SOURCE_ROOT`=私有源树，485 patches OK）、`--source-state`（chipyard `HEAD=9d27d83` base+1 clean）、`check-component-changelog`、`check-index-blobs`、`check-no-residue` 全 rc=0；`git merge-tree` 对当前 master 干净（lock 的 chipyard base 与 master 一致）。
**语义推演**：PUSH(空/满环)/FOLD/DEC/SPILL/REFILL/POP/CONSUME 的 `topReg`/`prevTop`/`oldestReg` 更新时机与 ra63/ra62/最旧槽写透传逐条核对成立；oldest fold `(b−1+64−(racnt−1)) ≡ (b+64−racnt)` ⇒ **POP 不改变最旧槽**——完成区/changelog「POP 后陈旧、由 62→63 PUSH 刷新」叙述有误而实现恰好正确（文档级，不阻断）；刷新读与 RAS 写不同槽、数组读前写同拍安全；commit 拍 = `sWb`、`rEn` 无 `sWb` 项且 `wbValid`↔`sWb` 成对断言 ⇒ 刷新读不劫持操作数读；RASOF/RASUF 走 `enterHmon(ip,…)` 不置 rasOp、不发访存 ⇒ RA+内存不变、IP=call/ret（用例断言 cause onehot + RA 回读，**未直接断言 cause_ip**——建议补，非本刀回归）。
**周期**：21 类 +0 我重跑复现；cs.eq 不在 21 类内，另核 **58/58 镜像总周期改前/改后逐字节一致**（cs.eq 45700==45700）。
**综合判定（50 MHz +0.924 vs 改前 +1.489）**：报告实测 base `18.597 = logic 3.468 + route 15.129`、新 `19.126 = 3.176 + 15.950`，skew 0.088→0.051 ⇒ 0.565 = 路径 0.529 + skew 0.036 分解闭合；同 flow（两版 flow.tcl 仅差 2 行报告过滤）、同节点 server208、同默认 place/route 指令、base 复跑仅 Date 行不同（流确定）；同一锥 `qHead→memData`，路径 Location 显示该锥细胞由 X48–54 聚簇散至 X18…X82（fo=1 网 0.921、fo=6 网 1.269 ns）⇒ **placement/route 主导的归因证据充分**；两档 MET（50 TNS 0 / 100 −15960）⇒ 判可接受：已如实披露为遗留并交 `m19-chipyard-026`（依赖本刀、拥有该锥）收敛，不因该条打回。
**坑复核**：`tools/chipyard/fma/tiny_probe.py:107`、`tools/chipyard/div/gen_div_probe.py:115` 尾部仍 `trap cfx0, 0x3FF18`，024 起短路要求 `cfxha==3`（WumingDecoder 已核）⇒ master 上 helper 镜像不退出——**事实确认，建议转小任务改尾**（reviewer 不修）。
**快照对账**：任务树 `git status --porcelain -uall` 起点/收尾均空；主树起点 2 个 untracked census 副本（与证据目录内文件 md5 相同）→ 收尾已空（期间他方清理，reviewer 未动主树其它文件）；完成区「修改文件」4 项 = 提交 `51beec4f9` 的 4 项。
**判决：Accepted**——唯一红项为 50 MHz WNS 不退化，归因证据充分、已披露留 026；其余验收命令在我自己的重跑下全绿；architect 终审可对该条单独裁定。
