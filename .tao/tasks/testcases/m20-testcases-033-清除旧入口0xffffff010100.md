# m20-testcases-033: 清除残留的旧入口 `0xffffff010100`（Vast 探针与 harness）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-chipyard-004`（已删 `WumingVastAddressMap.appEntry`）、`m20-testcases-029`（arch 载体已按模式落位）、`m20-integ-005`（三方探针已迁 hmon 窗口）
**可并行分片**：否（同改 `tools/chipyard/**` 与 `tests/arch/**`）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 现象

`0xffffff010100` 是 M19 之前 Tiny 的**旧应用入口**，`m20-chipyard-004` 已从 RTL 删除（现入口按运行模式为 `umon/smon/hmon` 的 `base+0x2000`）。但全仓仍有 **15 个文件**引用它：

```
tools/testcases/lib/verify_harness_dump.py
tools/chipyard/cfx/{moderows-vast.lds,m20cfx.lds}
tools/chipyard/excp/{app.lds,prevcfx.lds,causeid.lds,app.S}
tools/chipyard/{icache/vasticache.lds,dcache/vastdcache.lds,swym/swym.lds}
tools/integ/cfx3/{run_probe.py,gen_probe.py}
tests/arch/{hart/check_hart_rtl.py,pmem/check_pmem_rtl.py}
tests/arch/ptw/ptw_sig.lds
```

它们要么把旧值当**链接入口**，要么把它当**期望值**——在新几何下都会失效：轻则 loader 拒绝（`is not a fixed entry of this machine`），重则探针按错地址读签名而**假绿/假红**。

## 目标

1. 逐文件判定用途（链接入口 / 默认参数 / 期望值 / 注释），替换为**当前几何**的量：
   - RTL Vast 载体入口 = 运行模式对应 SRAM 的 `base+0x2000`（H 态默认 hmon `0x0FFF_0000_2000`）；
   - 签名/退出块按该 SRAM 内部布局（`+0x1000` 签名、栈顶 `base+0x10000`）；
   - QEMU/gem5 的 PA 落点按 `machine.yaml`（1 GiB 内）。
2. **不得写死成第二份真源**：优先从 `tools/testcases/lib/machine_profile.py` / `sram.entry()` / `contracts/machine.yaml` 派生；保留字面量时必须注释「派生自 X」。
3. 注释里的历史提及（说明「旧值已废弃」）可保留，但**行为路径一律不留旧值**。

## 验收（逐条贴真实 rc）

1. `grep -rn "ffffff010100\|ffff_ff01_0100" tools/ tests/` 在**行为路径**（非注释）为 0；注释级残留逐条列出并说明；
2. `tools/chipyard/**` 每个用到入口的探针/载体至少跑一条端到端（Vast RTL）⇒ PASS；
3. `tests/arch` 的 `check_hart_rtl.py`/`check_pmem_rtl.py`/`ptw_sig.lds` 相关用例跑通（`run_arch --platforms chipyard` 代表集）；
4. 注入：把某处改回 `0xffffff010100` ⇒ 该探针/用例红（loader 拒绝或槽错位）；`cp`+md5 还原 ⇒ 回绿；
5. `run_arch --self-test`、`check-tests-index`、`check-knowledge-refs` rc=0；`gen_probe --self-check` rc=0；
6. 证据 `run.sh`。

## 约束

独立 worktree（分支 = `m20-testcases-033`）；不提交 git；不改 spec/契约/RTL/引擎；不改 `tests/arch` 的期望值语义（只改载体地址/默认参数）；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径。
