# m19-chipyard-036: rearm 恢复复位态（RF/cfx），使 one-bitstream + rearm 达到 275/275

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-fpga-015`（12 例 ENV 现场）、`m19-chipyard-035`（rearm 链修复）
**可并行分片**：否（RTL/固件 + 板级）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：无

## 背景（用户 2026-12-05 裁定 B）

`m19-fpga-015` 全量 275 例在 **one-bitstream + `--rearm`** 协议下为 **PASS 263 / ENV 12 / FAIL 0**。用户裁定：**要求 rearm 协议也达到 275/275**，不接受「逐例重烧推得」的口径。

12 例 ENV（`ISS-m19-007`）根因：rearm 只清 mailbox/RACNT，不恢复复位态，导致下一例读到上一例残留：

- 窄写依赖入口零态（10 例）：`ld.t_rrii_rf`、`ldm.t_rrri_rf`、`lr.b.{ar,nn}`、`lr.t.{an,ar,nn}`、`lr.w.{an,ar,nn}`
- cfx 控制寄存器残留（2 例）：`cfxreg_deny_cfxperm`、`cfxtrap_deny_cfxperm`（影响 `escape_ciii_cfx`）
- 每例单独全新烧录全 PASS；两例链稳定复现第 2 例失败

## 复位态定义（rearm 的语义契约）

用户裁定 B 要求 `--rearm` 与「逐例重烧」等价。硬件复位不可软件复制，故把 rearm
定义为「**恢复软件可写的程序员可见复位态**」，范围与依据如下（spec/Kaiwu §5.5、
§6.2.1；spec/SimRISC-00 §2；DADAO-12 §3.4/§3.6）：

- **RF/RD/RB/RA**：`rd1–63`、`rb1–63`、`rf1–63` 全零；`rf0` 写 0（舍入 RNE、异常状态
  清零；只读 NaN 位由硬件固定）；`rd0` 恒 0、`rb0` 读出即 IP（只读）；`ra0` 的
  RACNT=0、MRPTR=0（`ra1–63` 在 RACNT 之外未定义，不写）。
- **cfx 寄存器**（Tiny 实现的 `cfx_power`/`cfx_hmon`，hypv 行）：`cg3 rc0–3` 同步来源
  mask 回复位值（hmon 自身 `0x7FFF_FFFF_FFFF_FFF7`，其余 `0xFFFF_FFFF_FFFF_FFF7`）、
  `cg3 rc12` deleg 全 1、`rc14` switch=3、`rc15` 向量=各自 base、`cg5 rc0–3` 出口意图
  复位；`cfx0–cfx3` 的 `cg15 rc2` 异步掩码全 1（Tiny 的 `cfx_power` 不实现该行，写它
  ⇒ CFXREG，硬件复位也无该状态可复位）。
- **不复位（显式口径）**：SRAM/BootROM/hmon SRAM 内容保持（宿主负责载荷、
  MAILBOX/EXIT_BLOCK/tohost/fromhost）；`cg7` 的 trap/sync/async/escape_num 只读计数器
  与 `cg4` 入口记录为 HW/RO，软件无法写回，测试按入口基线/相对值取值（不伪造）。
- **写入者**：power 只能写自己的 cfx（自 cfx 绕过 cfx 轴）；上一例可能置位 hmon 的
  cfxtrap/cfxreg 掩码使 power→hmon 的 `cfx2rc` 被拒，故 hmon 的寄存器由 hmon 自己
  复位：power 在数据页 `+0x78` 置请求字，hmon 入口钩子在分派前复位自身寄存器。

## 目标

1. **定义 rearm 的复位语义**：明确 `--rearm` 应恢复哪些架构状态（RF `rd/rb/rf/ra`、cfx 控制/权限寄存器、CSR/fcsr、RAS 等）；与 spec（若有）或用户口径对齐，写入任务书。
2. **最小修复**（二选一或组合，按证据定）：
   - **固件/power 路径**：re-arm 分支在跳 ENTRY 前把上述状态清零/恢复复位值（可利用现有块写指令，给出周期代价）；
   - **RTL**：re-arm 触发一个局部复位脉冲，只复位 RF/cfx/CSR 状态，不动 SRAM/BootROM；
   - 若某些状态不应由 rearm 恢复，则改对应测试在入口显式初始化（需逐例说明理由，不能静默放宽）。
3. **验证**：one-bitstream + rearm 下 **275/275 PASS**（含新增例；12 例 ENV 必须转 PASS），并跑 ≥40 例链与 13 例慢例回归。
4. 若改 RTL/固件：重出 BootROM canonical、重建共享 sim、重出 50 MHz bitstream（含 030/026/035/036），记录 md5/WNS。
5. 更新 `ISS-m19-007`（关闭或说明剩余）；周期表若变化按实测回填。

## 验收（逐条贴真实 rc/输出）

1. 修复前后对照：12 例 ENV 在 rearm 协议下 **12/12 转 PASS**；全量 **275 = PASS 275/FAIL 0**。
2. **可达 FAIL**：去掉修复/注入旧行为 ⇒ 12 例 ENV 重现；还原回绿。
3. 40 例链 + 13 例慢例（600/300 s 预算）无退化；单例语义不变。
4. 若改 RTL/固件：`check-patch-tree`（私有源根）、`--source-state`、`check-tiny-hmon`、`check-idl`、`check-chipyard-decode` 全绿；新 bitstream 记录 md5/WNS。
5. 不改 spec 正文/不升版本号/不提交 git；板上不上下电、`--max-reburn 3`；完成区 ≤30 行。

## 约束

独立 `git worktree` + 私有源树；板级单通道；证据脚本固定「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash` 还原、`git add -A`、`pkill -f`；临时件放任务目录。

## 完成区

**测试结果**：证据 `run.sh`（运行期证据目录内）**rc=0**（75 项 PASS / 0 FAIL；主工作树执行 **rc=2**）。板级 one-bitstream + `--rearm`：新 bit 下 12 例 ENV **12/12 转 PASS**，51 例复现链 **51/51**、40 例链 **40/40**（各 1 次烧录）；全量 **275/275 PASS / FAIL 0**（7 批各 1 次烧录、rearm；274 基线子集 **274/274**）；13 例慢例（300/600 s）**12 PASS + fread TIMEOUT 601.6 s**（与 035 同口径，DESYNC 0）。IDL 模型（真实 power/hmon 固件）17/17 + 40 放核链 40/40。
**可达 FAIL**：同协议下 035 旧 bit（无复位态恢复）复现 **12/12 ENV 全红**（`repro51-old`，51 例中另 1 例窄写 `lr.b.an` 也因同类入口残留红）；去掉 190 条清零指令重出 canonical ⇒ md5 变，`cp`+md5 还原 ⇒ 与存储镜像逐字节回绿。
**修改文件**：`tests/ee-tiny/cfx_power_tiny.S`（re-arm 清零 RD/RB/RF、ra0、cfx_power cg3/cg5、hmon 请求字）、`tests/ee-tiny/cfx_hmon_tiny.S`（入口钩子自复位 hmon cg3/cg15）、`tools/testcases/arch/build_tiny_bootrom.py`（数据页 +0x78 槽）、`components/chipyard/patches/.../bootrom.tiny.hex.patch`（私有树 `make_patch` 重导）、`components/chipyard/changelog.md`、`tests/unit/gem5/tiny_hmon/expected.yaml`（md5）、`.tao/knowledge/issues-m19.yaml`（ISS-m19-007）、本任务书；及运行期证据目录。
**验收结果**：私有源根 `check-patch-tree` **486 patches OK**、`--source-state` chipyard `content=OK`；主树 `check-idl` **275/275 PASS**、`check-tiny-hmon` **306 checks**、`check-chipyard-decode`/`check-index-blobs`/`check-component-changelog`/`check-tests-index`/`check-knowledge-refs`/`check-dirs` 全 rc=0（主树 `check-patch-tree` 为共享源树未 replay 的已知漂移，合并动作 replay 后回绿）。综合 50 MHz：`EXIT=0`、`FLOW_OK freq=50`、WNS **+1.509 / TNS 0**、LUT 71941 / FF 38502 / BRAM 68 / DSP 38；新 bit **`bdbf49413acb974a3285d8d699089575`**、BootROM **`b7bbee6ee42e2533bb53289667ead0e7`**（power 1304 B / hmon 1564 B）、私有 Verilator sim **`09aa0b8314…`**（内嵌 ROM `diff_in_window=0`）。
**新发现/坑**：① re-arm 清零若在 `set.zw rd31,1` 之后会连 rd31 一起清掉 ⇒ 撤销边沿失效、同一例被反复放核（模型复现后已把置位移到清零段之后）。② `cfx_power` 不实现 `cg15 rc2`（那是 cfx0–cfx3 monitor 行），写它 ⇒ CFXREG 并进入 hmon；复位列表只写 cfx_power 的 cg3/cg5。③ 默认返回地址用 `rb2rd`+固定布局（rb2rd/add/st/trap 四条）⇒ 新指令必须放在该序列之前，否则 trap+4 计算错位。④ 共享 `.dadao` bootrom 与共享 chipyard 源树是跨 worktree 运行期产物，收尾需由合并动作 replay 后重建；⑤ 组件补丁必须由私有树导出：hex 改动在私有树 `git commit --amend` 成 base+1 后 `make_patch`（项目 worktree 不提交），否则 E1 断言拒绝导出。
**遗留问题**：共享 chipyard 源树/BootROM 需合并动作 `replay_source` + `make build-bootrom` 后重建共享 sim（本任务私有树已重建并验证）；`ISS-m19-007` 已关闭；`ISS-m19-006` 仍按 035 的 fread 预算口径保持 open。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-05）

- 逐行审查 `cfx_power_tiny.S`：清零只覆盖 rd1–63/rb1–63/rf0–63（rd0/rb0 只读跳过），`rd2ra {ra0},{rd0}` 清 RACNT/MRPTR；`rd31` 在清零**之后**置 1（否则撤销边沿失效，模型首版即此坑）；hmon 请求字用 rd12（不参与移交后 scratch 校验）且入口前清零；`rd2ra`/清零/cfx 复位均在 `power_start` 之前，表校验与握手顺序未动。
- 逐行审查 `cfx_hmon_tiny.S`：钩子在 bootstrap 保存 rd63/rd8、rb63 生效之后、cause 读取与 semihosting 分派之前；只用已保存的 rd63/rd8，不清 cg5（逃逸四元组由本次异常入口复制，复位它会破坏返回）；只写 profile 实现且 RW 的行（cg3 rc0–3/rc12/rc14/rc15、cg15 rc2），不碰 cg7/cg4 只读面；请求字 0 时只多 3 条比较指令。
- 审查构建器：`HMON_SLOT_REARM=0x78` 进入 `allowed_slots` 与槽位校验；未加入 `required`（钩子路径按需执行）；数据页仍在 hmon 源段之外（hmon 1564 B < 0xC00）。
- 数据面复核：新旧 8192 B 镜像差异只在 power 段（0x0000–0x0517）与 hmon 段（0x0800–0x0E1B）内，保留区/表逐字节相同；gen-collateral `TLROM.sv` 内嵌 md5==canonical，Verilator sim 内嵌一致。
- 板级数据：`repro51-old` 12/12 ENV 全红（另 1 例 `lr.b.an` 同类残留）、`repro51-new` 51/51 PASS；full 275×7 批全 PASS、每批 programs=1；chain40 40/40、programs=1；pico13 12 PASS + fread TIMEOUT 601.6 s、DESYNC 0（与 035 逐项同口径）。
- finding 与处置：① rd31 被清零 ⇒ ✅已修（移到清零段后；模型 17/17 回绿）；② `cfx_power cg15 rc2` 写入触发 CFXREG ⇒ ✅已修（删除该写，只保留 cfx0–cfx3 hmon 的 cg15）；③ 请求字插入破坏 rb2rd 固定布局 ⇒ ✅已修（移到 rb2rd 序列之前）；④ 主树 `check-patch-tree` 红（共享源树未 replay）⇒ ⏸延后（单写者规则，合并动作 replay 后重建）；⑤ 证据里的 lr.b.an 额外红属同类入口残留（非误报）⇒ ❌不修（正是本 bug 类，已在完成区说明）。
- 判决：finding ①–③ 已修并复验，④按流程延后、⑤为真实现象；`run.sh` rc=0、主工作树 rc=2、注入红/还原绿闭环；任务置「待验收」。

### 第 1 轮 reviewer 验收（2026-12-05）

**重跑（均本人执行，输出为实测）**
- 仓库根执行运行期证据目录内 `run.sh`：**rc=0，75 PASS / 0 FAIL**（canonical `b7bbee6e…`＝重出镜像＝checked-in hex＝TLROM/仿真器内嵌；契约计数 rd63/rb63/rf64/ra0 1/power cfx 11/hmon 8/rd31 后置；模型 17/17＋40 链；`check-idl` 275/275、`check-tiny-hmon` 306、`check-chipyard-decode`；WNS +1.509/TNS 0；板级 verifier 26/26）。**在主工作树执行实跑 rc=2 拒绝**。
- 独立注入（删 `cfx2rc cfx_power, cg5, rc3` 一行）重跑同一 `run.sh`：**rc=1，8 FAIL**（canonical md5 变、power 段 1304→1300 B、hex 不一致、11 writes→10、共享 bootrom md5、`check-tiny-hmon` rc=2）。`cp`＋md5 还原（`cfbc1f61…` 与注入前逐字节相同）后重跑：**rc=0，75 PASS / 0 FAIL**。
- 板上复跑（单通道、未上下电、`--max-reburn 3`、各 1 次烧录）：新 bit `bdbf4941…` ⇒ 51 链 **51/51（ENV 12/12 PASS）**、40 链 **40/40**、全量抽 1 批 **40/40**、慢例抽 `test-raise`＋`test-memset` **2/2 PASS**；旧 035 bit `92116653…`＋旧 bootrom `42a98624…` 同 51 链 **13 FAIL＝12 ENV＋`lr.b.an`（rc=1）** ⇒ 可达 FAIL 成立。
- 存储板级数据独立复算（不跑 `verify.py`）：7 批 40×6+35＝**275**、各 `bitstream_programs=1`、全 PASS；274 基线子集 274/274；chain40 40/40；priority13 12 PASS＋fread TIMEOUT 601.6 s、DESYNC 0；repro51-new 51/51、repro51-old 38/51。
- 门控重跑：私有源根 `check-patch-tree` **486 patches OK** rc=0、`--source-state chipyard … content=OK` rc=0；任务树 `check-index-blobs`/`check-component-changelog`/`check-tests-index`/`check-dirs`/`check-knowledge-refs` 全 rc=0；主树 `check-milestones-fresh` rc=0。主树 `check-knowledge-refs` rc=2，红因＝并行会话未提交的 `m20-infra-042` 任务书 2 处具体运行期路径引用，与本任务无关（任务树同门控 rc=0）。

**约束核验**
- 复位值逐条对 spec：cg3 rc0–3 `0xFFFF…F7`（hmon `0x7FFF…F7`）、rc12 全 1、rc14=3、rc15＝各自 base（power `cfx_power_hypv_excp_vector`=`0xffff_ffff_0000`、hmon `0x0fff_0000_0000`）、cg5 rc0/1/2/3=0/0/全1/0、`cfx0–cfx3` 的 `cg15 rc2` 全 1 —— 与 DADAO-12 §3.4/§3.6、DADAO-23、Kaiwu §1.1/§6.2.1、SimRISC-00 §2（rd0/rb0 只读、rf0 写只落 [33:32]+[4:0]、ra 复位全 0）一致；SRAM/BootROM/宿主通道不复位，口径已写入任务书。
- 范围：`git status` 仅 8 文件、与完成区逐条对齐；未动 RTL/WumingCore/Gewu，与 029（linux Kconfig＋initramfs）无交集；HEAD 仍为派单提交 `63157944e`（未提交 git）；未改 spec 正文、未升版本号；板上不上下电、`--max-reburn 3`。

**发现（不阻断）**
1. 证据脚本的 `make build-bootrom` 写共享 `.dadao`，注入阶段会把未修复镜像写进共享产物；并行会话同期用主树固件覆盖共享 bootrom ⇒ 我方回绿后共享 bootrom 又被改回 `42a98624…`。共享产物竞争按完成区「合并动作 replay＋重建」处置，建议脚本改私有输出目录。
2. `ISS-m19-007` 在 issues 册中为本任务新建即 closed（HEAD 无此条），历史写在 title 内 —— 记录性差异。
3. 自审写「请求字 0 时多 3 条比较指令」，实为 4 条（ld/set/cmp/br）—— 文档小错。

**判决：Accepted**（大改档；重跑、独立注入→FAIL→还原→回绿、板上新旧 bit 对照均在本审查内完成）。
