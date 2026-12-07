# m20-infra-057: Linux 套件 initramfs 路径与 049 落点不一致

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-049`
**可并行分片**：否
**预估**：1–2 h
**档位**：中改
**状态**：待开始
**执行环境**：本地 + 节点

## 背景（第六轮 2026-12-07 实测）

`vast:qemu-system:ltp` 31 FAIL（另 63 例在无源树节点记 NA）、`vast:qemu-system:kselftest` 10 FAIL，日志统一为：

```
[WARN] no K6 initramfs archive to restore (.work/build/linux/initramfs/initramfs.cpio)
run_suite: SETUP ERROR: .work/build/linux/initramfs/initramfs.cpio not found — run 'make linux-initramfs'
```

`m20-infra-049` 已把 Linux 套件落点改到 `.dadao/tests/linux-suite`（`image/initramfs.cpio` 等），但 `run_suite.py` 的初始化镜像路径仍指向旧的 `.work/build/linux/initramfs/`；节点上只有新落点的产物，于是全红。

## 范围

1. 统一 Linux 套件引导镜像路径：`run_suite.py`（及 `tools/linux/suite/suite_paths.py`）按 049 的落点解析（`.dadao/tests/linux-suite/image/initramfs.cpio`），不再看 `.work/build/linux/initramfs/`；
2. `sync_node_artifacts.sh` 的同步清单与之一致（确认 image 目录已同步、md5 校验）；
3. 找不到时给出可执行提示（`make linux-initramfs` 或 049 的构建目标），错误信息指名期望路径；
4. 不改测试语义、不改 spec。

## 验收

1. 在 ics150（有 LTP 源树）实跑 `ltp-msgctl03` 等 3 例 ⇒ rc=0；
2. 无源树节点仍按 054 口径 `NOT-APPLICABLE（缺源树）`；
3. 7 节点同步后 `preflight` 的 product md5 仍 PASS；
4. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL（把镜像改名 ⇒ 指名路径报错）。

## 约束

日志 `<任务ID>-<purpose>.log`；不提交 git。
