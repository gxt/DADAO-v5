# m20-infra-067: `check-run-artifacts` A1 口径对齐（`--json-out` 运行期守卫）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-049`（把三个 user 驱动改成 `required=False` 以支持 `--list-cases` 枚举）
**可并行分片**：否
**预估**：1–1.5 h
**档位**：小改
**状态**：待开始
**执行环境**：本地

## 背景

`m20-infra-049` 为了给 longrace 做逐 case 枚举，给三个 user 驱动加了 `--list-cases`（发现模式不需要 `--json-out`），于是把 argparse 的 `--json-out` 从 `required=True` 改成 `required=False`，并在**运行路径**上加了显式守卫：

```
if not args.json_out:
    sys.stderr.write("ERROR: --json-out is required for a run\n")
    return 2
```

但 L1 门控 `check-run-artifacts` 的 A1 仍按 `required=True` 断言，因此现在对三个驱动全部报红（`--json-out is not required=True`），`make check` 长期红。

## 范围

1. `tools/infra/check_run_artifacts.py` A1：接受两种等价形态之一——
   a) `required=True`；或
   b) `required=False` **且**存在运行期守卫（AST 检出 `if not args.json_out:` 分支内同时有「写 stderr」与「非零返回」）；
   两者皆无 ⇒ 仍 FAIL（fail-closed），不得退化成「见到 `required=False` 就放行」；
2. `docs/Process-08-测试运行产物与日志组织规范.md` 的 A1 措辞同步（写明「发现模式可以用 `--list-cases`，运行路径必须有守卫」）；
3. self-test：① 守卫被删除 ⇒ FAIL；② `required=True` 形态 ⇒ PASS；③ `required=False` + 守卫 ⇒ PASS。

## 验收

- `python3 tools/infra/check_run_artifacts.py` 在主工作树 **rc=0**（A2/A3 仍按原口径，不得放宽）；
- `--self-test` 三组注入逐条可达 FAIL/PASS；
- 三个驱动源码**零改动**（口径跟实现走，不倒过来改驱动）；
- `make check` 中该门控转绿；其余既有红（若仍有）逐条列出并证明非本任务引入。

## 约束

不改 `spec/`、契约、版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。
