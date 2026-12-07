# m19-chipyard-050: cfx 寄存器字段宽度归一（窄字段按自然位宽存储，读写边界扩展/截断）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：无（base = master，048 已暂停、不入基线）
**可并行分片**：是（与 047 的 `WumingCore` 文件不相交）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：无（048 已暂停；本任务先行，其效果决定 048 是否续做）

## 背景（046 实测 + RTL 现状）

用户 2026-12-07 裁定：cfx 寄存器绝大部分不是满 64 位，不应按 64 位存 0 填充，应在**读写边界**做扩展/截断。

现状事实：

- `WumingCore` 侧已是「自然宽度存储 + 读路径 `.pad`/`Cat(0.U,…)` 零扩展」的模式（`ptbr` 40、`asid` 16、`addrStart` 42/56、`timerCmp`、`asyncPrevCfx` 6、`dmaSize` 30 等）；**`GewuFile` 的 cg4/cg5 帧与部分 cg3/cg6/cg16 字段仍是 64 位满宽**。
- 046 top-100 中 **54/100 条**落在 `entryPrevCfxR_reg[6..63]/R`：该寄存器 64 位，实际只有 `[5:0]` 承载 cfx 编号，高 58 位恒 0，却因 `when(io.excp.valid)` 的清零被映射成同步清零网络。048 的实测（暂停前）已让该族归 0，但整体 −1.473 反而更差（`qHead→memData` 涨到 54 条）；本任务按自然位宽处理该影子（**只改宽度，不引入 048 的无条件捕获/escLegalLat 方案**）。
- 其余超宽字段（Tiny 只有 2 个 cfx 实例：`cfx_hmon`、`cfx_power`；Vast 有 10 个）：

| 字段 | 现宽 | 应按 | spec 依据 |
| --- | --- | --- | --- |
| `prevCfx` / `escapeCfx` | 64 | 6（cfxha） | `DADAO-12` cg4 rc1 / cg5 rc1 |
| `prevIp` / `escapeIp` | 64 | 地址宽（VA 48） | `DADAO-12` cg5 rc3 |
| `causeId` | 64 | 16（`[15:0]` 同步 one-hot，其余保留） | `DADAO-12` cg4 rc4 |
| `vector`（cg3 rc15 及各模式行 rc15） | 64 | 地址宽（VA 48） | `DADAO-12` cg0–cg3 rc15 |
| `asyncCauseIp` / `asyncVector` | 64 | 地址宽 | `DADAO-12` cg15 |
| `dmaSrc` / `dmaDst` | 64 | PA 宽（按 spec，当前实现 56） | `DADAO-12` cg16 |
| `entryCauseR` / `entryPrevIpR` / `entryPrevCfxR` | 64 | 16 / 地址宽 / 6 | 041 入口影子 |

估算收益（**估算，非实测**）：Tiny 约 0.6k FF（≈1.5%）、Vast 约 3k FF；读 mux 每个字段宽度按比例下降。Tiny 的时序收益主要在 048 已处理的那一个影子寄存器上，本任务以「架构口径统一 + Vast 面积」为主，不承诺总账。

## 目标

1. 在 `GewuFile` 建立**单一字段宽度来源**（从 spec 行定义派生：cfx 编号 6、运行模式 2、VA 48、PA 56、cause id 16、mask/scratch/描述符 64），存储用自然位宽；读路径零扩展，写路径按位宽截断；不改 ISA/ABI。
2. 覆盖上表字段。`entryPulse`/`entryIdxR` 与 041 的 `when(io.excp.valid)` 捕获结构**不动**（无条件捕获属于 048 的方案，不在本任务）。
3. **已裁定（用户 2026-12-07 07:45）**：RW 窄字段写入超宽值按**截断**处理，读回时高位补 0（与 spec「保留位写忽略、读回 0」及现有 `vector` 写忽略低 2 位一致）；**不引入 `CFXREG`**。若发现某寄存器 spec 明写「写超宽 ⇒ 异常」，停下写「待裁定」。
4. 100/50 标准 AltSpread 各跑一次（**100M 先跑**，其结果是「048 是否续做」的判据），记录 WNS/TNS、worst、族表与资源；不承诺总账。
   - 判据：048 的 V1（无条件捕获、影子仍 64 位）已把该族压到 0，说明打掉该族的是「去掉 `io.excp.valid` 使能/清零」，不是宽度。本任务只改宽度、保留 `when(io.excp.valid)`，所以要**专门记录** 100M 里是否仍有 `entryPrevCfxR_reg[*]`（CE/清零）路径及其 slack；若有 ⇒ 宽度非关键，汇总时交回主会话裁定 048 的 B 是否并入。

## 验收（逐条贴真实 rc/输出）

1. 宽度表逐项列出 spec 出处；`git diff` 只动存储宽度与读写边界，不夹带行为改动。
2. 功能 58/58（`cfxtrap_deny_cfxperm` known-red）、周期 21/21 delta 0、semihost 5/8、arch 4、`check-tiny-hmon` 306、`check-idl` 275/275。
3. **新增边界向量**（独立 oracle，不从 RTL 反推）：`escape_cfx_code` 写 0xFFFF 读回、`escape_ip` 非对齐写、`causeId` 只读、`vector` 高位写；断言必须可失败。
4. `check-patch-tree` 486 / `--source-state` OK / index-blobs / changelog / wuming-cycles / knowledge-refs。
5. **可达 FAIL**：把任一字段宽度改回 64（或去掉读扩展）⇒ 对应边界向量红；`cp`+md5 还原后回绿。
6. 不接板、不提交 git；完成区 ≤30 行；无运行期路径。

## 约束

独立 worktree + 私有源树；与 048 合并串行；证据脚本「运行期证据目录内 `run.sh`」，主工作树执行 rc=2；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。
