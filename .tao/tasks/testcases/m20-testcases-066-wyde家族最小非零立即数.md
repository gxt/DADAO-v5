# m20-testcases-066: wyde 家族补齐「最小非零立即数」语义例（3 条）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-065` 合入（`tests/inst` 单写者，且 065 的 worktree 正在改同一批文件）
**派发**：由 **M20 会话**派发（用户 2026-12-07）；本任务书只登记，其它会话不要代派。
**可并行分片**：否（三个文件同属 `tests/inst/03-wyde-imm/`，且都要重生成签名数据）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：待验收
**执行环境**：本地（`check-inst-asm` 单平台 QEMU；IDL/四方签名数据同步）

## 背景（2026-12-07 用户提问触发）

用户问「`set.ow` 是否需要补一个最小非零 `0x0001` 的测试用例」，扫描结果：

- `set.ow_rwii_rd.S`：`0x0001` **只出现在编码用例**（第 2 例 `.dd.t32 0x4DFF0001`，wp3）；语义区用的是 `0x1234/0x8000/0xFFFF/0x0000/0x7FFF/0xABCD`，**没有 wp0 + 0x0001**。
- 同族 5 条指令里，**3 条缺**「wp0 + 0x0001 的语义例」：
  - 缺：`set.ow`（仅编码例 wp3）、`set.w`（仅编码例 wp3）、`andn.w`（仅故障例 `rd0 ⇒ ILLI`）；
  - 有：`set.zw`（第 12 例）、`or.w`（第 11 例，rd/rb 两个变体）。
- 相邻类已核，无缺口：移位量 0/1/2/63（`shl.o_orrr_rd` 等）、`ctlz`/`cttz` 全 0 输入定值 64、`ldm` 最大计数 63（`ldm.o/ub/ut/uw` 四变体）、`swym N` 0/1/42/7/4095。

**为什么这条值得补**：`0x0001` 单独占 bit0。若实现里写成 `imm | 0xFFFE`、或对 imm 做了符号扩展，现有用例（`0x0000` 清零、`0x7FFF` 最大正 15 位）**都抓不到**，只有「wp0 + 0x0001 + 其余位全 1/全 0」这一形态能抓到。

## 范围（逐条，共 3 个文件各加 1 例）

1. `tests/inst/03-wyde-imm/set.ow_rwii_rd.S`（rd 变体）：
   `set.ow rdX, wp0, 0x0001`，初值 `0x0000000000000000` ⇒ 期望 `0xFFFFFFFFFFFF0001`（其余 48 位置 1）。
2. `tests/inst/03-wyde-imm/set.w_rwii_rf.S`（rf 变体）：
   `set.w rfX, wp0, 0x0001`，初值用现有语义例同款（如 `0x0123456789ABCDEF`），按 `SimRISC-03 §1` 的「只改该 wyde、其余保持」推导期望；**期望必须从 spec 独立推导，不得从任一引擎实测反推**。
3. `tests/inst/03-wyde-imm/andn.w_rwii_rd.S`（若无 rd 变体则改 rb 变体，按实际文件）：
   `andn.w rdX, wp0, 0x0001`，初值 `0xFFFFFFFFFFFFFFFF` ⇒ 该 wyde 的 bit0 被清、其余不变。

约束：

- **不修改**已有用例的期望值、不改宏、不重排编号（新用例接在该文件 `__TEST_END` 前，编号顺延）；
- 三个文件各自是独立镜像 ⇒ 需 `make inst-signature-data` 重生成签名数据，并同步 `tests/data/inst-signature/*`；
- 镜像指令流变了 ⇒ 该镜像的「实测总拍数」记录作废（周期表按指令类不受影响），完成区写明需重测清单。

## 验收（逐条贴真实 rc）

1. `make check-inst-asm` rc=0（`.S` 全量执行，含新增 3 例）；
2. `make check-idl` rc=0（四方签名槽；新增槽的期望与既有口径一致）；
3. `make inst-signature-data` 后 `git status` 只出现预期文件（签名数据 + 3 个 `.S`），无其它镜像漂移；
4. `check-tests-index` / `check-case-ledger` / `check-inst-macro-scope` / `check-knowledge-refs` rc=0；
5. **可达 FAIL**：把其中一例的期望改错（`cp` 备份 + md5 对账）⇒ `check-inst-asm` 必红且点名该例；还原（`cp`，禁用 `git checkout`）⇒ 回绿；
6. 完成区逐条对齐、≤30 行，写明「新增 3 例的编号与所在文件」「需重测拍数的镜像清单」「未动的用例」。

## 不做

- 不补其它指令的边界例（本次只做上述 3 条；相邻类已核无缺口）；
- 不改 `tests/inst.yaml` 的 profiles/level（新例沿用所在文件的现有声明）；
- 不动 `m20-testcases-065` 的 triage 结论。

## 完成区

**测试结果**：验收 6/6 通过；无失败。`check-inst-asm` 275/275 镜像（链例+故障链 646 例）；`check-idl` 275/275 四方一致。
**修改文件**：
- `tests/inst/03-wyde-imm/set.ow_rwii_rd.S`（新增例 15；故障例 15→16，仅点号顺延）
- `tests/inst/03-wyde-imm/set.w_rwii_rf.S`（新增例 18）
- `tests/inst/03-wyde-imm/andn.w_rwii_rd.S`（新增例 15；故障例 15→16，仅点号顺延）
- `tests/data/inst-signature/expected.tsv`、`inputs.sha256`（`make inst-signature-data` 重生成，仅 3 槽/3 哈希变化）
- `tests/case-ledger.tsv`（`check_case_ledger.py --write` 重生成）
**验收结果**（逐条 rc）：
1. `make check-inst-asm` rc=0（275/275）
2. `make check-idl` rc=0（275/275）
3. `make inst-signature-data` rc=0；`git status` 仅上述 6 个预期文件，无其它镜像漂移
4. `check-tests-index` / `check-case-ledger` / `check-inst-macro-scope` / `check-knowledge-refs` 均 rc=0
5. 可达 FAIL：`set.ow` 例 15 期望改为 `0xFFFFFFFFFFFF0000` ⇒ 274/275、rc=1，点名 `[FAIL] set.ow_rwii_rd.S`（检查点 15/rc=15）；`cp` 还原后 md5 `d8dea1eb…` 与备份一致 ⇒ 275/275 回绿
6. 证据脚本 `run.sh`（运行期证据目录）：默认 PASS、`--inject` PASS（均 rc=0；注入段独立 tag `-inj`，还原用 `cp`+md5）
**新增 3 例**：
- `set.ow_rwii_rd.S` 例 15 `set.ow rd19, wp0, 0x0001`，初值 0 ⇒ `0xFFFFFFFFFFFF0001`
- `set.w_rwii_rf.S` 例 18 `set.w rf19, wp0, 0x0001`，初值 `0x0123456789ABCDEF` ⇒ `0x0123456789AB0001`
- `andn.w_rwii_rd.S` 例 15 `andn.w rd19, wp0, 0x0001`，初值全 1 ⇒ `0xFFFFFFFFFFFFFFFE`（仅 bit0 清）
**需重测拍数的镜像**：上述 3 个 `.S` 对应镜像（指令流已变）；周期表按指令类不受影响。
**未动的用例**：其余 272 镜像与全部既有期望值；未改宏、未改 `tests/inst.yaml`。
**新发现/坑**：沿用 059 先例——末端插入新例后，故障例点号须顺延以满足 `pts_ok`（链例 1..N、故障例 N+1..）。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审
- 逐行核对 3 例期望均按 `SimRISC-03 §1` 推导（set.ow 其余 48 位置 1 / set.w 其余 48 位保持 / andn.w 旧值 & ~imm），非实测反推。✅
- 点号不变式由 `check-inst-asm` 现场 `scan_source` 校验通过（1..15 链例 + 16 故障）。✅
- 签名与台账仅 3 槽新增/故障点号位移，无其它镜像漂移。✅
- 证据脚本默认/注入双模式 PASS；注入段独立 tag，还原 `cp`+md5，无 `git checkout/restore`。✅
- 判决：无未修 finding。

### 第 1 轮 reviewer 验收（2026-12-07 20:09）
- 独立临时树复核（`git worktree add --detach` + 应用分支未提交补丁，共享软链与分支树一致）；未改分支、未提交、主树 0 行。
- 期望按 `SimRISC-03 §1` 独立推导（未看工程师结论）：`set.ow` 其余 48 位置 1 ⇒ `0xFFFFFFFFFFFF0001`；`set.w` 只写该 wyde、其余 48 位保持（与文件内例 3/9/10 同口径，无符号扩展）⇒ `0x0123456789AB0001`；`andn.w` 旧值 & ~imm ⇒ `0xFFFFFFFFFFFFFFFE`。三条均与文件一致。
- `make check-inst-asm` rc=0：`275/275 镜像通过（275 个 id；链例 + 故障链 646 例）`；三文件 `检查点 15/18/15` 全 PASS。
- `make check-idl` rc=0（`275/275 例四方一致`）；`check-tests-index`（515 条）/`check-case-ledger`/`check-inst-macro-scope`/`check-knowledge-refs` 均 rc=0。
- `make inst-signature-data` rc=0，重生成后 `git status` 仅 7 行（任务书 + 3 个 `.S` + `expected.tsv`/`inputs.sha256`/`case-ledger.tsv`），重生成前后 md5 逐项 MATCH、无漂移；`tests/inst.yaml` 与宏未动，已有例期望无改动（diff 仅新增 + 故障例点号顺延 15→16）。
- 独立注入（`cp` 备份 + md5）：`set.ow` 例 15 期望改 `…0000` ⇒ `274/275`、`[FAIL] set.ow_rwii_rd.S 检查点 15`；`cp` 还原 md5 `d8dea1eb…` 相等 ⇒ 回绿 rc=0；全程无 `git checkout/restore`。
- 证据脚本（运行期证据目录内的 `run.sh`）：`--default` rc=0 PASS、`--inject` rc=0 PASS（注入段独立 `-inj` 标识）；主工作树执行两模式均 rc=2 拒跑。
- 判决：**Accepted**（0 finding）。
