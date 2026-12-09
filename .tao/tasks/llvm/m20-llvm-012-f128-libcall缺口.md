# m20-llvm-012: DADAO 后端 f128 libcall 缺口（`CEIL_F128`/`NEARBYINT_F128` 未注册）

**模块**：llvm
**项目里程碑**：M20
**依赖**：`m20-testcases-072`（发现与最小复现）
**可并行分片**：否
**预估**：2–4 h
**档位**：中改
**状态**：待开始
**执行环境**：本地

## 背景（m20-testcases-072 实测）

带 `-D_TEST_LONG_DOUBLE` 编译 picolibc 的 `test-ceil.c`、`test-math-funcs`、`test-long-double` 时，clang DADAO 后端直接 fatal：

```
fatal error: error in backend: unsupported library call operation
  栈帧：llvm::SelectionDAG::LegalizeTypes()
```

`DADAOSubtarget.cpp` 中 f128 的 `CEIL_F128`/`NEARBYINT_F128` 注册数为 0；去掉 `-D_TEST_LONG_DOUBLE` 则 rc=0。
因此 longrace 现以 `CASE_EXCLUDE` 声明这 3 例（有最小复现）。这是**真实工具链能力缺口**，不是测试资产问题。

## 范围

1. 盘清 DADAO 后端缺失的 f128 libcall/legalize 项（至少 `ceil`、`nearbyint`，同族 `floor`/`round`/`trunc`/`rint`/`sqrt`/`fma` 一并核）；
2. 按 LLVM 既有机制注册/实现（`setLibcallName`/`setOperationAction`/软浮点库调用或 legalize 展开），不得用「静默降级成 f64」冒充；
3. 生成最小 lit/IR 用例覆盖每个新增项；`ninja check-dadao`（或等价）通过。

## 验收

- 3 个 picolibc 用例（`test-ceil`、`test-math-funcs`、`test-long-double`）在 tiny 三平台/至少 qemu 与 chipyard 能编译并 PASS；
- 能力恢复后**删掉** `longrace_matrix.CASE_EXCLUDE` 中对应 3 条（同任务内完成，不得留着）；
- 新增 lit 用例可达 FAIL（把注册去掉 ⇒ 复现 `unsupported library call operation`）；
- `make check` 与 llvm 侧门控 rc=0。

## 约束

不改 `spec/`、契约、版本号；必要版本号升级须用户认可；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。
