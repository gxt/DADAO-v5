# m21-testcases-008: 随机差分生成器——规则派生与骨架

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-001`（调研，已归档结论见 `.tao/knowledge/m21-random-diff-research.md`）
**可并行分片**：否（`tests/fuzz/rules.py`/`gen.py` 单写者）
**预估**：6–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

调研（`m21-random-diff-research.md`）定的 18 条 legality 规则 + 44 种字段表达式形态，需要从 `contracts/opcodes.yaml`、`contracts/machine.yaml` **现场派生**，不能手抄规则表。落点已定：`tests/fuzz/`（套件目录），生成物不落库。

## 范围

1. `tests/fuzz/rules.py`：从 `contracts/opcodes.yaml` 派生 263 条指令的字段/合法值/legality 约束；覆盖调研 §4.2–§4.3 的 18 条规则（含 `encode_sbz`/`encode_onehot`/`encode_cfx_reserved`/`mreg_range_addr_overlap` 等）。
2. `tests/fuzz/gen.py`：最小生成器骨架——给定种子，从规则约束生成一条合法指令字流（先不含布局/数据区，只出 32 位字序列 + 每字的 `id`）。
3. 自检：263 id 全覆盖、`decode(encode(x))==x`、每条规则至少一个可生成样例与一个反例；`tests/fuzz/test_rules.py` 单测。
4. 不写 `.S`、不写 `tests/inst/`；不建 `tests/fuzz.yaml`。

## 验收

1. `tests/fuzz/test_rules.py` 全绿（>=20 断言），现场打印 263/18 的覆盖计数。
2. 随机种子生成 1000 条指令字，逐条经 `contracts/opcodes.yaml` 反查 id 成功；非法模板反查失败。
3. 注入：把某条规则（如 `encode_onehot` 的 k 集合）改错 ⇒ 单测 FAIL；`cp`+md5 还原回绿。
4. 入门口径：`python3 tests/fuzz/gen.py --seed N --count K` 输出稳定（同种子同结果）。
5. 不改 `spec/`/`contracts/`；不提交/不 push；完成区 ≤30、无运行期路径。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
