# m24-infra-025: 修复 install-root llvm-lit 启动器缺 main() 调用

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（Makefile install-host 生成launcher）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m24-llvm-004` engineer 发现：`Makefile` 的 `install-host` 生成共享安装根 `$HOST_TOOLCHAIN_BIN/llvm-lit` 启动器时，`if __name__ == "__main__":` 块写的是 `    main`（只引用函数对象、没有调用），直接执行该 launcher 会静默退出 rc=0 而不运行 lit（实测共享 `.dadao/cross-toolchain/bin/llvm-lit` 末行 `    main`）。这会让调用 install-root llvm-lit 的工具/门控静默空转/假绿；应修为 `    main()` 并补可达 FAIL 回归。

## 目标 / 范围

1. 修 `Makefile` 中 `install-host` 生成 `$(HOST_TOOLCHAIN_BIN)/llvm-lit` 的 heredoc/printf 片段，使 `if __name__ == "__main__":` 调用 `main()`；检查是否有其它 install launcher 同类漏括号（只修同类实证项，不扩大）。
2. 补/更新回归或自测：能证明旧 launcher（`main` 无括号）会假绿/不执行 lit，修复后 launcher 正确执行（例如 `--version`/`--help` 或运行一个必然失败的 lit 输入得到非零、或检测 `main()` 调用）；用 `cp`+md5 还原注入证明测试可达 FAIL→回绿（禁 git checkout/restore/stash）。
3. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；跑 `make check`/相关 L1 门控（既有基线红逐行归因；注意 gate.lock/并发占用按事实记录，勿用裸 flock 包 make 防自死锁）。注意共享安装根重装由主会话收尾处理或按任务授权最小验证，不写其它组件源/构建树；如临时生成 launcher 用隔离临时路径验证。
4. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；口径不明写「待裁定」。

## 验收标准

1. `Makefile` install-root `llvm-lit` launcher 正确调用 `main()`；无同类漏调。
2. 回归/证据证明修复前假绿/不执行可复现、修复后正确执行且可达 FAIL 注入还原回绿；主工作树拒绝 rc=2、变更集仅声明文件。
3. 门控通过（基线红逐行归因）；完成区/审阅记录格式合规。

## 约束

- 允许改：`Makefile`、必要测试/本任务书；不改 spec/contracts/其它组件实现；不升版本号；不 commit/push；临时目录按 `AGENTS.md §8`；不写共享安装根（除任务书中明确允许的最小安装验证/由主会话收尾），注释遵循 `AGENTS.md §9`；日志命名规则。

## 完成区

（待填写）

## 审阅记录

（待填写）
