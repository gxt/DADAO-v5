# m19-fpga-011: 通用板级 app runner（任意 Tiny 程序 + 期望对标）

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-fpga-009`（inst 批量 runner 的经验）、`m19-testcases-010`（tohost 客户端）
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：待开始

## 背景

`tests/inst` 的板级批量 runner（`board_inst_run.py`）只服务 inst 用例（从 `.S` + 宏构建）。用户 2026-12-04 要求：M19 除指令向量外，**`tests/ee-tiny` 上能跑的程序也都要上板**——Embench、ansibench、picolibc 自测、探针。它们的产物是 ELF/平铺镜像，不走 inst 宏层，需要**通用 runner**。

## 目标

1. 新增 `tests/unit/host/board_app_run.py`（或扩展既有 runner 的公共层）：
   - 输入：**平铺镜像**（`objcopy -O binary`，加载到 `SRAM+0x2000`）+ 可选的「期望退出码 / 期望控制台 / 期望签名（偏移+长度）」；
   - 每例流程：**重烧复位** → 清 `tohost/fromhost` → `--load=<img>@0x2000` → 收控制台与退出码 → （可选）`--read=0x1000@N` 取签名；
   - 分类：`PASS` / `FAIL`（值不符）/ `DESYNC`（链路失步，自动重烧 ≤3 次）/ `TIMEOUT`；
   - 批量清单文件（每行：名字、镜像路径、期望），逐例输出与汇总。
2. 把 `board_inst_run.py` 与它**共享**每例协议（重烧、清 tohost、load/read 分调、DESYNC 判定），避免两套实现漂移（重构时保持 inst runner 行为不变）。
3. 提供「从 sim oracle 生成期望」的小工具或文档：各套件在 chipyard 上的控制台/签名如何转成期望文件。

## 验收（逐条贴真实 rc/输出）

1. 用 3 个已知程序验证：一条 inst 例、一条 Embench 例、一条 picolibc 小程序；三者都 PASS 且与 sim 逐字节一致。
2. DESYNC 分流：故意错波特率 ⇒ 判 `DESYNC`（不计 FAIL）；可达 FAIL：改期望签名一字节 ⇒ 判 `FAIL`。
3. 逐例重烧复位可复核（日志有 `PROGRAM OK` 与每例 attempt 计数）。
4. 不回归 `board_inst_run.py`（跑 3 例 inst 验证）。
5. 板级按 §5d；不改 RTL/spec/契约、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；板子是独占资源——**等 `m19-fpga-009` 结束**再做板上验证，代码与离线测试先做。
