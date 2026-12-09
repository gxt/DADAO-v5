# m20-testcases-073: inst 用例「同源寄存器」覆盖检测器（先建检测，不改用例）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：1.5–2 h
**档位**：小改
**状态**：待开始
**执行环境**：本地

## 背景（用户 2026-12-09 复核）

`tests/inst` 里很多**带两个源寄存器**的指令缺少「两个源寄存器相同」的用例（如 `add.so rd5, rd6, rd7, rd7`）。现有覆盖里，同源（c==d）只有零星几个，无法系统判断缺口有多大。

本任务只建**检测与清单**，不改任何 `.S`；后续按清单分片补用例（另立任务）。

## 范围

1. 新增 `tools/testcases/check_inst_same_source.py`：
   - 解析 `.macro` 定义（`tests/inst/macros/inst_test.inc` + `tests/inst/*/*.inc`），识别「两个（或以上）寄存器值源」的参数位置；
   - 已知宏的参数约定（须在工具里显式声明，并对未登记宏 fail-closed 报错）：
     - `TEST_AR_ORRR`/`TEST_AR_BBD`/`TEST_AR_DBB`/`TEST_AR_DUAL`：源 = `c`,`d`
     - `TEST_AR_DIVREM_REL`：源 = `a`,`b`
     - `TEST_AR_CS1`：源 = `tc`,`td`；`TEST_AR_CS2`：源 = `a`,`b`
     - `TEST_BR2`：源 = `a`,`b`；`TEST_FP3`：源 = `a`,`b`；`TEST_FP4`：源 = `a`,`b`,`c`
     - 故障宏（`TEST_FAULT_*`）与只读/装载宏（`__CHECK_*`、`__SET_*`、`set.*`）显式豁免；
   - 扫描每个 `.S` 的调用：判断是否存在**至少一处**两个源寄存器为同一寄存器（且对应数值参数相同）；
   - 输出 TSV：`file<TAB>macro<TAB>both_same<TAB>points`（points 为命中的点号，逗号分隔）；
2. 提供 `--report`（打印汇总：缺同源的文件数/按册/按宏）与 `--check`（有缺口 ⇒ rc=1）；
3. **本任务不把 `--check` 接进 L1**（此时主树必然红），也不改用例；
4. 自测：用临时假 `.S`/`.inc` 覆盖 ①同源命中 ②不同源 ③宏别名（rd0 等）④未登记宏 fail-closed。

## 验收

- 工具 `--report` 输出**真实清单**（运行期证据目录保存 `same-source.tsv` 与按册汇总）；
- 抽样人工核对 ≥5 个文件（2 个判定有同源、3 个判定缺失），与人工阅读一致；
- `--check` 在现状下 rc=1（证明门控可达），在注入「给某缺失文件补一条同源」后该文件转绿；
- 自测 rc=0；不改 `.S`、`spec/`、契约、版本号；主工作树 0 行；不提交 git。

## 约束

不改 `tests/inst/**/*.S`；只新增工具 + 任务书；日志 `<任务ID>-<purpose>.log`；禁 `pkill -f`。
