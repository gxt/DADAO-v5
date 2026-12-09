# m23-infra-001: A7 异步源门控补 BLK=33

**模块**：infra
**项目里程碑**：M23
**依赖**：`m23-spec-003`（contract-see 已含 `BLK`=33）
**可并行分片**：否（单门控脚本）
**预估**：0.5–1 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`tools/infra/check_contract_spec_facts.py` 的 A7 `ext_async_pairs` 只识别 `TIMER|PMEM_DMA|UART`；`m23-spec-003` 已把 `BLK`=33 写进 `contract-see`（§3/§6.1/§6.3/§6.4/附录 A），但该异步源**没有永久门控**覆盖，未来漂移不会被抓。

## 目标

1. 扩展 A7 的异步源对表/regex：加入 `BLK`=33（源 `cfx_blk`，子事件 bit0；handler 回读 `cfx_blk cg15 rc6/rc7`），与 `contract-see`/`DADAO-12 §4.12` 一致。
2. 保持现有 `TIMER`/`PMEM_DMA`/`UART` 行为不变；A7 输出仍为「一致/不一致」可判。
3. 自检：`--self-test` 增加一条「BLK 缺失 ⇒ 红」的注入；不改变默认通过面。

## 接口规范

- 输入：`contract-see`（已含 BLK）、`spec/DADAO-12 §4.12`、现有 A7 实现。
- 输出：`tools/infra/check_contract_spec_facts.py` 的 A7 扩展 + 自检注入。
- 约束：只改该门控脚本（必要时其数据表）；不改 spec/契约/实现。

## 验收标准

1. `check-contract-spec-facts` rc=0（A7 覆盖 4 个异步源：TIMER/PMEM_DMA/BLK/UART）。
2. `--self-test` 含「删 BLK 对 ⇒ 红」的注入且通过；旧 3 源注入仍通过。
3. **可达 FAIL**：把 `contract-see` 中 `BLK`=33 的某处删掉 ⇒ A7 红并指名；`cp`+md5 还原后回绿。
4. `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tools/infra/check_contract_spec_facts.py`；不 commit/push。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
