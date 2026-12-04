# m19-chipyard-024: FPGA 形态 semihosting——RTL 开关 + hmon 转发

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-spec-007`（spec 收紧与交付机制）、`m19-fpga-005`（tohost 客户端）
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：已验证

## 背景（用户 2026-12-04 裁定 A）

- **语义**：semihosting = `trap cfx_hmon` 且 `immu18[17:8] == 0x3FF`（spec 收紧）。
- **仿真**：保持现状（译码短路 → DPI 应答者）。
- **FPGA**：**不短路**，正常进 hmon 向量；hmon 判 `immu18[17:8] == 0x3FF` ⇒ 走 `tohost` 与宿主通信；否则按正常 trap 流程。

RTL 现状已具备两条分支：`d.isSemi := imm18(17,8)===0x3FF`（**不查 cfxha**）→ `sSemi`（宿主应答）；`state === sTrap && !semiIsHost` → CFXTRAP 进向量。本任务把「短路/转发」变成**构建期选择**并收紧 cfxha。

## 目标

1. **RTL**（`WumingCore`/`WumingParams`）：
   - 新增参数（如 `semiHostShortCircuit: Boolean = true`），`d.isSemi` 受其门控；`WumingTinyFPGAConfig` 置 **false**，仿真配置保持 true。
   - 收紧 cfxha：semihosting 判定加 `cfxha == 3`（hmon）；`trap` 到其它 cfxha 且落 `0x3FFxx` ⇒ 非 semihosting（Tiny 上为未实现 cfx ⇒ ILLI）。
2. **hmon 固件**（`tests/ee-tiny/cfx_hmon_tiny.S`）：入口判 `immu18[17:8] == 0x3FF`：
   - 是 ⇒ 取服务号 `rd16`、参数指针 `rb16`，调用 tohost 客户端（复用 `tests/shared/asm/semihost_tohost.inc` 的协议；hmon 侧可直接内联实现）；
   - 等 `fromhost` → 结果写 **`rd8`** → `escape` 回 **`trap+4`**；
   - 否 ⇒ 现有正常 trap 流程**逐字不变**。
   - 空间：8 KiB BootROM（power 400 B + hmon 1352 B），新增 handler 后仍须满足 §6.2 的几何约束。
3. **BootROM hex 重生成** + chipyard 补丁重导出（`bootrom.tiny.hex`），`check-index-blobs` 过。
4. **验证**：
   - 仿真：现有 45 例 + arith/fma/mul/fpcvt/div 全绿（短路路径不变，hmon 新分支在仿真中是死代码，但必须不破坏正常 trap）。
   - **FPGA 形态的仿真**（如可行）：加一个 `semiHostShortCircuit=false` 的 chipyard 配置，跑一条 semihosting 用例 + 宿主（可用 mock）——若无宿主通道，至少验证「进 hmon、hmon 识别 0x3FF、发出 tohost 请求」的行为（用 mock SRAM 或单测）。
   - 板级：等 `m19-testcases-015` 的新用例与 bitstream 重建后做端到端（另立任务）。
5. 时序：50/100 MHz 各一档（用 `ExtraTimingOpt`+Explore，见 `m19-integ-003`）；hmon 改动不改 core 关键路径，但要实测确认。

## 验收（逐条贴真实 rc/输出）

1. RTL 参数与 cfxha 收紧：源码可 grep；**仿真配置行为不变**（45 例逐字节）；FPGA 配置下 `trap cfx_hmon,0x3FFxx` 进 hmon（给 trace/波形或单测证据）。
2. hmon：`0x3FF` 服务经 tohost 往返（服务号/参数/返回寄存器 `rd8`/`escape` 到 `trap+4`）有可失败断言；非 semihosting trap 行为逐字不变。
3. hex 与补丁：`check-index-blobs`、私有树 `check-patch-tree`、`--source-state`、`check-component-changelog` rc=0。
4. 两档综合：`EXIT=0`+`FLOW_OK`，WNS 与 018 同量级（不得明显退化）。
5. **可达 FAIL ≥3**：① 开关恒 true（FPGA 仍短路）⇒ 板上语义不可达（用配置断言红）；② hmon 不判 `0x3FF` ⇒ 服务走正常 trap 路径（单测红）；③ 返回点用 `trap` 而非 `+4` ⇒ 用例重入。
6. 不改 spec/契约语义（本任务只实现）、不升版本号、不接板、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有树（`private_source.sh chipyard m19-chipyard-024`），共享树只读；综合按 §5c。

## 待裁定

- 是否新增「FPGA 语义的 chipyard 配置」作为常驻回归（本任务至少给一个可跑的最小验证）。

## 完成区

**测试结果**：静态/范围 13/13；固件重出逐字节相等；hostless FPGA 探针 11/11；func 45+零号 46/46；regress arith 11237/fma 630/mul 968/fpcvt 31856/div 784；check_tiny_hmon 306 项；patched rc=0；inject 3/3；综合 50/100 `EXIT=0`+`FLOW_OK`。
**修改文件**：`tests/ee-tiny/cfx_hmon_tiny.S`、`tests/ee-tiny/cfx_hmon_tiny.lds`、`tools/testcases/arch/build_tiny_bootrom.py`、`tests/unit/gem5/tiny_hmon/expected.yaml`、`components/chipyard/changelog.md`、`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/{WumingCore,WumingDecoder,WumingParams}.scala.patch`、`components/chipyard/patches/generators/chipyard/src/main/scala/config/DadaoConfigs.scala.patch`、`components/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.tiny.hex.patch`、本任务书。
**验收结果**：
- RTL：`semiHostShortCircuit` 默认 true；decode = `cfxha==3 && immu18[17:8]==0x3FF && switch`；`WumingTinyFPGAConfig` 传 false；`WumingTinyConfig` 保留无参构造（`CONFIG=` 反射）。
- 固件：hmon 1488 B（<0xC00），entry 0x0/client 0x100/body 0x500；`build_tiny_bootrom.py --self-test` PASS；重出 hex 与私有树逐字节相等（镜像 md5 `d89f7267…`，表 `size 0x5d0`）。
- FPGA 探针（hostless，`+max-cycles=200000` 超时属预期）：semihost `trap cfx_hmon,0x3FF00` 进 hmon 向量 → tohost `0xff00ffffff000140` → `escape target=trap+4`；普通 `trap cfx_hmon,0` 用框架返回槽（target≠trap/trap+4）且 `rd8` 保留；客户端寄存器恢复、成功 magic `0x600d…`。
- 仿真：45 例 + 零号 46/46 逐字节（基线 oracle 由任务 worktree 的未迁移测试 + `m19-chipyard-024-base` 镜像钉住）；regress 全绿；`check_tiny_hmon` PASS。
- 补丁：私有树 `--source-state` OK；verify 树 replay tree == private tree；`make_patch` 0 written；`check-index-blobs`/`check-component-changelog` rc=0。
- 综合：50 MHz **WNS +0.309 / TNS 0**（LUT 69165、FF 36951、BRAM tile 68、DSP 38）；100 MHz **WNS -6.922 / TNS -60397.906**（LUT 71028、FF 37029、BRAM tile 68、DSP 38；中间摘要 -6.405）；两档 `EXIT=0`+`FLOW_OK`。
- 可达 FAIL：① switch=true ⇒ static 红；② hmon mask=0 ⇒ 探针红（10 次 semihost trap、无 tohost/trap+4）；③ `add.si 0` ⇒ 探针红（2 次 trap）；均 `cp`+md5 还原后探针回绿。
**新发现/坑**：① `WumingTinyConfig` 加构造参数会破坏 chipyard `CONFIG=` 的 `Class.newInstance()`，必须保留无参辅助构造；② hmon 的 tag 判定用 `rd8` 作 scratch 会污染正常 trap，必须在数据页保存/恢复 `rd8`（+0x70）；③ 共享 tohost 客户端在 hmon 内用 rb4/rb16 访存，原 `build_tiny_bootrom.py` 只允许 rb0/rb63，已改为槽白名单 + 允许 rb4/rb16；④ 50 MHz ExtraTimingOpt+Explore 放置从 2538 overlaps 收敛到 0（32 min）；100 MHz 同刀多轮 Explore，138 min 收敛，终值 -6.922；⑤ `cfx0→cfx_hmon` 是 testcases-014 的范围，仿真证据只在 worktree 副本临时叠加并恢复。
**遗留问题**：板级端到端待 `m19-testcases-015` 与 bitstream 重建（另立任务）；hostless FPGA 探针是否常驻回归由主会话定（任务书「待裁定」）；100 MHz WNS -6.922（比 018 的 -7.702 好 0.78 ns；仍为负，属 018/023 同一遗留锥，不是本刀引入）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `WumingTinyConfig` 构造参数破坏 chipyard `CONFIG=` 的反射加载（`NoSuchMethodException`） | ✅已修 | 保留 `def this() = this(true)`；FPGA 用 `WumingTinyConfig(semiHostShortCircuit = false)` | Tiny/FPGA sim 均 rc=0，`CONFIG=` 反射成功 |
| F2 hmon tag 判定用 `rd8` 作 scratch，污染正常 trap 的 `rd8` | ✅已修 | 数据页 +0x70 保存 `rd8`；正常路径恢复，semihost 路径由结果覆盖 | FPGA 探针新增普通 trap 用例（返回槽 target≠trap/trap+4、`rd8` 保留）；func 46/46 |
| F3 原 BootROM 静态检查只允许 rb0/rb63 且精确 multiset，装不下共享客户端 | ✅已修 | 允许 rb4/rb16；rb63 槽白名单 + 必需访问集；entry target 固定 0x500；保留 last rb63 restore / escape 末指令 | 正常构建 + `--self-test` PASS；重出 hex 逐字节相等 |
| F4 客户端/处理体布局会破坏 entry=0 与 escape 末指令 | ✅已修 | `.text.entry` @0、client @0x100、body @0x500；lds ASSERT | 重出 hex 逐字节相等；`llvm-nm` 符号地址符合布局 |
| F5 `check_tiny_hmon` 的 BootROM md5 随固件变化 | ✅已修 | `expected.yaml:shared_bootrom_md5 = d89f7267…` | `check_tiny_hmon` 306 项 PASS |
| F6 仿真测试仍写 `trap cfx0`，与 cfxha 收紧冲突 | ✅已处置 | 证据脚本只在 worktree 副本临时改 `inst_test.inc`/`signature.inc`/`tiny_probe.py`/`gen_div_probe.py`，跑完 `cp`+md5 还原；正式迁移归 testcases-014 | 45+零号 46/46；worktree 宏 md5 与 master 一致 |
| F7 50 MHz ExtraTimingOpt 放置产生 2538 overlaps | ✅已验证 | 保持任务指定 `ExtraTimingOpt`+`Explore`；路由收敛到 0 | 50 MHz EXIT=0/FLOW_OK/WNS +0.309 |

**判决**：实现与证据一致；F1–F7 均处置，无未修 finding；状态置 `待验收`。

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑**（均在任务 worktree 执行「运行期证据目录内的 `run.sh <phase>`」；同命令在主工作树执行 → `rc=2` 拒绝）：
- `static`：11 项 STATIC + 2 项 SCOPE 全 rc=0 —— `RESULT PASS (0 failing checks)`、`SCOPE only allowed files changed PASS`、`SCOPE spec/contracts untouched PASS`
- `bootrom`：`tiny-bootrom: PASS`、`self-test: PASS`、`bootrom: regenerated hex == checked-in hex PASS`、rc=0；重出镜像 md5 `7745c9d87fa31a002cf849afe7d30b60`（合并 master 前；合并后见返工记录 `d89f7267…`），表 `offset 0x800 / size 0x5d0` = hmon 1488 B
- `fpga`：11/11 `FPGA-CHECK … rc=0` + `RESULT PASS`、rc=0 —— semihost 进 hmon 1 次 → tohost `0xff00ffffff000140` 恰 1 次 → `target 0xffffff0020a4` = trap+4；普通 trap 走返回槽 `0xffffff0021a0` 且 `rd8` 保留；成功 magic 1 次、无失败 magic
- `func`：`check: 0 FAIL (45 images + zero probe)`（46 PASS/0 FAIL）+ `check_func self-test: PASS`、rc=0；oracle `sim_md5 024ad1c1…`（base 镜像）≠ 本次 `30ecf12e…`，非同源自比
- `regress`：arith 11237 / fma 630 / mul 968 / fpcvt 31856 / div 784 全 0 FAIL + 5 个 self-test、rc=0（与完成区逐一同值）
- `patched`：replay tree == private tree PASS、`--source-state chipyard: OK HEAD=63122f49a13b count=1 clean=True`、`check-index-blobs OK`、`check-component-changelog: PASS`、`make-patch 0 written/35 unchanged`、rc=0
- `make check-tiny-hmon`：`check_tiny_hmon: PASS (306 checks, 64 records)` rc=0
- **可达 FAIL（reviewer 执行）**：`inject` 三路 —— switch→static 红；hmon mask=0→探针 `RESULT FAIL (2 failing checks)`（semihost 10 次、无 tohost）；`add.si 0`→探针 `RESULT FAIL`；两次还原探针均 `RESULT PASS`，`inject: rc=0`；另自做 **switch=true 探针级注入**：改 FPGA 配置→重建→`semihosting trap entered hmon vector actual=0`、`RESULT FAIL (2 failing checks)` rc=1 → `cp`+md5 还原（md5 相等）→重建→`RESULT PASS (0 failing checks)` rc=0
- 综合只核报告未重跑：原始 `timing_route.rpt` 50 MHz `WNS 0.309/TNS 0.000`、100 MHz `WNS -6.922/TNS -60397.906`；两档 `vivado.EXIT=0`、`FLOW_OK freq=50/100`；LUT 69165/71028、FF 36951/37029、BRAM tile 68、DSP 38（与完成区一致）

**约束核验**：
- 合同 §1 / Kaiwu §5.1：decode `d.isSemi := (ha === 3.U) && (imm18(17,8) === 0x3FF.U) && semiHostShortCircuit.B`；参数默认 `true`、`WumingTinyFPGAConfig` 传 `false`、`def this() = this(true)` 保 `CONFIG=` 反射；`semiIsHost := d.isSemi`，sTrap 仅 `semiIsHost` 进 sSemi ⇒ 仿真短路未改（46/46 逐字节）
- hmon 四步（反汇编）：`cfx2rd cause_id/cause_ip/cause_info` → `cause_id==1<<0` 与 `0x0003_FF00` 掩码 → `jump __semi_tohost`(0x100，服务号 rd16/参数 rb16) → `add.si rd63,4` + `escape cfx_hmon`；normal 存 cg15 掩码 +0x30、恢复 `rd8`(+0x70)、按 +0x18 返回槽；entry 0x0/client 0x100/body 0x500、代码 1500 B ≤ 0xC00
- 范围：`e6594b325..HEAD` 仅 11 个允许文件（任务书/changelog/6 补丁/固件 2/expected.yaml/构建脚本）；无 `spec/`、`.tao/contracts/` 改动，无版本号升（契约仍 0.8.4）；结束时任务 worktree `git status` 空（临时迁移 4 文件 cp+md5 还原、探针残留符号链接已删），主树中本任务范围文件无改动（残留为并行会话产物）
- 证据脚本：主树执行拒绝 rc=2；各断言均有可达 FAIL（4 路注入红→还原绿），计数现场派生

**判决**：Accepted —— 验收项在我方重跑下全绿、硬约束无违反；板级端到端与探针常驻回归仍属任务书遗留/待裁定，由 architect 终审。

**返工记录（2026-12-04 合入前 merge master）**：`git merge master` 唯一冲突 `WumingCore.scala.patch`；按 023 做法在私有源树以 master 补丁集重建（`private_source.sh`，base `0acc1e1`）→ 重放 024 语义（RTL 三处 + BootROM 重出）→ `make_patch` 重导出 5 个补丁。`git diff master..HEAD --name-only` = 11 个允许文件；5 个补丁的删除行未命中 `loopData`/`csCLat`/`lrOld`/`fpSlow`/`outPackedQ`/`midAR`；私有源树仍含 master 的 023/ m20 标记。`run.sh static` rc=0（13/13）、`patched` rc=0（`--source-state` 0 problem）、`func` rc=0（46/46）。hmon **源文件** md5 `09676649…` 不变；BootROM 镜像 md5 因 master `semihost_tohost.inc`（m19-fpga-009）改为 `d89f7267…`（hmon 1488 B / 表 size 0x5d0），`expected.yaml` 已同步。另重跑 `fpga` 11/11（master 新客户端下 hmon 转发仍 PASS）。`run.sh` 临时测试迁移改为独立 `git worktree` 副本，中断不留脏。
