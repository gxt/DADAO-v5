# m20-testcases-066: wyde 家族补齐「最小非零立即数」语义例（3 条）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-065` 合入（`tests/inst` 单写者，且 065 的 worktree 正在改同一批文件）
**派发**：由 **M20 会话**派发（用户 2026-12-07）；本任务书只登记，其它会话不要代派。
**可并行分片**：否（三个文件同属 `tests/inst/03-wyde-imm/`，且都要重生成签名数据）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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
