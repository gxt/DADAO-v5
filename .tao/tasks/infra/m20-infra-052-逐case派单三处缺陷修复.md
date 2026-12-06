# m20-infra-052: 逐 case 派单暴露的 3 处缺陷（inst 载体根 / 套件 work-dir / verdict 归一）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-049`（逐 case 分发已合入）
**可并行分片**：否（同一套 `_case_command`/`collect_cases_doc`/聚合逻辑）
**预估**：3–4 h
**档位**：大改（调度派单 + 报告聚合，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景（第三轮真实长跑 2026-12-06 22:49–2026-12-07 00:20 暴露）

总墙钟 5465 s（91 min），27 成员，报告 `.dadao/tests/longrace/2026-12-06-22/`。表面「19/27 红」，逐项核查后是三处**派单/聚合缺陷**，不是 27 个成员真坏：

1. **`inst` 载体根错**：逐 case 命令由 base（无 `--vectors/--books-root`）加 `--id <case>` 生成，落到驱动默认册 `tests/inst/01-load-store`；目录外的 case 直接 `ERROR: 0 个载体`。
   实测：`tiny-qemu-system:inst` 237/275 item `rc=2`；`tiny-gem5-fs:inst`、`tiny-chipyard:inst` 同形。
2. **套件缺 `--work-dir`**：`_rewrite_outputs` 只重写**已存在**的 `--json-out/--work-dir`；libc-test / llvm-ts / picolibc 的 base 命令不带 `--work-dir`，于是同一成员的 116 个并发 item **共用**默认目录。
   实测：`tiny-qemu-system:picolibc` 135/235 `rc=2`，日志 `picolibc-tests: ERROR: meson setup failed rc=1`（并发 meson 互踩）。
3. **verdict 词表不统一**：`collect_cases_doc` 对 libc/llvm 取 `rec["klass"]`，值是小写 `pass/fail/blocked`；成员聚合与 `cases.tsv` 只认大写 `PASS`，于是「全 pass 的成员」被判红。
   实测：`user-qemu-user:llvm-ts` 208/214 item `rc=0`、`user-qemu-user:libc-test` 320/337 `rc=0`，但成员仍红。

## 范围

1. `_case_command`：`inst` 逐 case 命令补 `--books-root tests/inst`（或按 catalog 派生的册目录）；其它 schema 若选择器依赖册根，一并补。
2. `_case_command`/`_rewrite_outputs`：**无条件**为每个 item 追加/覆盖 `--work-dir .longrace/logs/sched/work-<item>`（不再依赖 base 里有没有），`--json-out` 保持逐 item。
3. `collect_cases_doc` + 成员聚合：统一 verdict 词表（`pass/ok/PASS` ⇒ `PASS`；`fail/FAIL` ⇒ `FAIL`；`blocked` ⇒ `BLOCKED`；`excluded/skipped` 单列），成员判定：全 PASS ⇒ PASS；有 FAIL ⇒ FAIL；只有 BLOCKED/EXCLUDED ⇒ 单独状态（不算红，但必须在报告里点名）。
4. 报告：`cases.tsv` 增加规范化后的 `verdict_norm` 列；`members.tsv` 输出 `pass/fail/blocked/timeout` 计数。

## 验收

1. 取第三轮同一批 case 重跑（可缩小到 2 个 inst 册 + picolibc + llvm 代表成员）：
   - `inst` 目录外 case（如 `add.si_riii_rb`）不再 `0 个载体`；
   - 并发 picolibc/llvm/libc 无 `meson setup failed`、无共享 work-dir 互踩（日志显示逐 item work-dir）；
   - 全 pass 成员判 PASS（附 cases.tsv 计数）。
2. 注入：把某个 case 的 verdict 改成小写 `pass` ⇒ 规范化后仍判 PASS；把一条改 `fail` ⇒ 成员红并指名。
3. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL；`longrace --self-test`、`longrace_sched --self-test` 全绿。

## 约束

不改 `spec/`、`.tao/contracts/`、版本号；不改测试语义；日志 `<任务ID>-<purpose>.log`；不提交 git。
