# m19-integ-006: `tools/` 侧 semihosting 调用点收口（`cfx0` → `cfx_hmon`）

**模块**：integ
**项目里程碑**：M19
**依赖**：`m19-spec-007`（semihosting 限定 `cfxha==3`）、`m19-chipyard-024`（RTL 已收紧）
**可并行分片**：是（只动 `tools/`，与 components 写者不相交）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：无（`tools/` 与 `tests/`、`components/` 不相交）

## 背景（`m19-chipyard-027` 实测暴露）

024 合入后 semihosting 必须是 `trap cfx_hmon, 0x3FFxx`（`cfxha==3`）。但 `tools/` 侧仍有旧写法：

- `tools/chipyard/fma/tiny_probe.py`、`tools/chipyard/div/gen_div_probe.py` 的探针尾部仍是 `trap cfx0, 0x3FF18` ⇒ **这两个 helper 生成的镜像在 master 上永不退出**（024 的证据脚本靠临时 sed 改 `cfx_hmon` 才跑出计数，属掩盖）
- 全仓 `tools/` 统计（含 `__pycache__` 二进制命中）：文本 `cfx0, 0x3FF` 10 处、Python API `trap(0, …)` 22 处

## 目标

1. **逐条分类**（不是全局替换）：对每处 `trap(0, …)` / `cfx0, 0x3FF` 判定「semihosting（immu18[17:8]==0x3FF）」还是「一般 trap」；只改 semihosting 的，一般 trap 保留并说明。
2. 输出「文件 + 行 + 原 cfxha + 判定」完整表；`tools/` 内 semihosting 调用点 0 残留（给 grep 模式与输出）。
3. 修完后 `tools/chipyard/fma/tiny_probe.py`、`tools/chipyard/div/gen_div_probe.py` 生成的镜像**能正常退出**：跑一次 `check_fma`/`check_div`（或它们的最小 helper）证明计数恢复。
4. 清理 `__pycache__` 误命中：给「排除 pyc 的统计口径」。

## 验收（逐条贴真实 rc/输出）

1. 分类表 + 0 残留 grep。
2. 两个 helper 的镜像在 master 上正常退出（给退出码/计数）。
3. **可达 FAIL**：把一处改回 `cfx0` ⇒ grep 断言红 / helper 超时；还原回绿。
4. 门控：`check-tests-index`/`check-case-ledger`/`validate-vectors`/`check-knowledge-refs` rc=0。
5. 不改 components/RTL/spec；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；与 `m19-integ-004`（components 侧）分开，不重复其范围。
