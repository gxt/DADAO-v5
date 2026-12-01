# m19-integ-002: 合并后 canonical 综合与节点就绪（50/100 MHz）

**模块**：integ
**项目里程碑**：M19
**依赖**：`m19-chipyard-013`、`m19-chipyard-014`、`m19-chipyard-012`
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：待开始

## 背景

`docs/Process-07 §5c`：综合载荷与节点仓库分离——合并前的任务数字是 `candidate`，只有合并后的 `canonical` 载荷才算官方数字；节点仓库只在合并后同步。

当前 master 已含 `012`（转换切段）、`014`（整数乘流水）；`013`（bank 专用端口）返工中。合并后需要一次**合并态**的综合与节点就绪核对，作为 M19 收口与后续 shell 的基线。

## 目标

1. **canonical 载荷**：从 master 的补丁集生成（共享树由主会话 `replay_source.sh chipyard` 后使用，或按 §5c 在专用私有树生成并记录 payload manifest），产出 `payload.manifest`（文件 + md5）。
2. **节点就绪**：三台 `server207/208/zzx` 执行 `sync-node-repo` 到 master 并做一次冒烟（`make check` 的 L1 子集或节点就绪脚本），证明节点仓库与 master 内容一致。
3. **canonical 综合**：50 MHz @ server207、100 MHz @ server208（zzx 备用）；证据必须 `vivado.EXIT=0` + `FLOW_OK` + `route_design completed successfully`；给 LUT/FF/BRAM/DSP/WNS 与关键路径。
4. **与 candidate 对账**：把任务期的 candidate（如 013 合并后 −15.128、014 −14.682）与 canonical 对比，说明差异来源（布局/seed/补丁集）。
5. **清理**：节点 `~/m19/<payload-id>/` 全删，核对无残留 Vivado；杀进程只按自己的进程组（禁 `pkill -f` 通用名）。

## 验收（逐条贴真实 rc）

1. canonical payload manifest 与节点侧 `md5sum -c` 通过。
2. 三节点 `sync-node-repo` + 就绪冒烟 rc=0（判据是内容一致，不是 HEAD 相等）。
3. 两档综合 `EXIT=0`/`FLOW_OK`，WNS/资源表与关键路径归属；100 MHz WNS ≥ 0 是否达成如实记录。
4. candidate vs canonical 差异说明。
5. 节点目录已清、无残留进程；`check-patch-tree`（合并态）chipyard 段 0。
6. 不改 spec/契约、版本未升、不接板。

## 约束

独立 `git worktree`；**不提交 git**；综合载荷生成遵守 `Process-07 §5c`（私有树/共享树只由主会话 replay）；节点目录 `~/m19/<payload-id>/<freq>/`，用完即清；完成区不写具体 `.work/**` 路径。
