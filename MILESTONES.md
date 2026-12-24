# 研究进度与版本入口

时间按北京时间（UTC+8）记录。下列时间对应原仓库的提交或本轮实际运行节点。GitHub 的上传时间以提交记录为准。

| 时间 | 节点 | 可直接调用的内容 |
|---|---|---|
| 2026-12-22 15:35 | ICSI 2026 会议稿及 UAVDT 预实验归档 | [7d0648c](https://github.com/rui-zhou-ops/paper/commit/7d0648c8bad739bcc5e58343a667a6e25350b4c9) · [原稿](paper-original/) · [预实验](uavdt_pilot/) |
| 2026-12-22 16:28–16:29 | 重建 20 段 UAVDT 序列，整理 30、90 帧缺口和两套跟踪输出 | [特征与样本统计](risk_uav/data/) · [候选提取](risk_uav/prepare.py) |
| 2026-12-22 16:30–16:32 | 第一轮三动作决策与六种策略对照 | [主表](risk_uav/results/SORT30_result.csv) · [决策算法](risk_uav/policy.py) · [逐折结果](risk_uav/results/SORT30_result_folds.csv) |
| 2026-12-22 16:33–16:36 | 70 个复核事件与固定候选敏感性分析 | [复核页](risk_uav/UAVDT_review_online.html) · [标签口径对照](risk_uav/results/SORT30_fixed_pair_sensitivity.csv) |
| 2026-12-22 16:37 | Mathematics 投稿模板 | [ea52e73](https://github.com/rui-zhou-ops/paper/commit/ea52e73bd12e8f36306e58000f934f5ca1b044a2) · [使用说明](submission/mathematics/README.md) |
| 2026-12-22 16:41 | 第一轮研究记录和复现检查 | [研究报告](risk_uav/REPORT.md) · [环境和命令](risk_uav/README.md) · [对照图](risk_uav/results/evidence.png) |
| 2026-12-22 16:50 | 第一轮提交与联网复核工具 | [5bebf14 完整快照](https://github.com/rui-zhou-ops/paper/tree/5bebf14f2dce3b37a2b2fc0f75a1a1441358ca0c/risk_uav) · [下载该版本仓库](https://github.com/rui-zhou-ops/paper/archive/5bebf14f2dce3b37a2b2fc0f75a1a1441358ca0c.zip) |
| 2026-12-22 16:51–16:52 | 两个跟踪器交叉核对，分开建模可判定性与身份 | [特征](risk_uav/cost_v2/context.py) · [对照](risk_uav/cost_v2/study.py) · [折外排序](risk_uav/cost_v2/screen.py) |
| 2026-12-22 16:54–16:56 | 先复核最不确定处，模拟减少重复检查 | [轨迹链算法](risk_uav/cost_v2/chains.py) · [参数扫描](risk_uav/cost_v2/results/SORT30_chains.csv) |
| 2026-12-22 16:57–16:59 | 同视频答案复用、人工分歧模拟、工作台和回放测试 | [第二轮报告](risk_uav/cost_v2/README.md) · [工作台](risk_uav/cost_v2/review_chains.html) · [成对统计](risk_uav/cost_v2/results/extended_paired.csv) · [压力测试](risk_uav/cost_v2/results/extended_stress.csv) |
| 2026-12-22 17:00 | 第二轮实验和复核工作台归档 | [3e83f30 完整快照](https://github.com/rui-zhou-ops/paper/tree/3e83f30ab9197dc49dec58a8ce8121442315ecea/risk_uav/cost_v2) · [下载该版本仓库](https://github.com/rui-zhou-ops/paper/archive/3e83f30ab9197dc49dec58a8ce8121442315ecea.zip) · [下载轨迹链工作台](https://raw.githubusercontent.com/rui52866/paper/3e83f30ab9197dc49dec58a8ce8121442315ecea/risk_uav/cost_v2/review_chains.html) |
| 2026-12-22 17:43–17:51 | 首次实际回答回放和风险诊断 | [研究工作日志](WORKLOG.md) · 原始答卷和图像保留在本地 |
| 2026-12-22 20:09–20:11 | [首版工作日志 45718ab](https://github.com/rui-zhou-ops/paper/commit/45718ab5d4b53e9230caef6f9d6f73462684590b)与本地回放测试 | [运行说明](risk_uav/cost_v2/REPLAY.md) · [后续实验方案](risk_uav/cost_v2/ENDPOINT_PLAN.md) |
| 2026-12-22 20:12–20:14 | [端点方案 d624235](https://github.com/rui-zhou-ops/paper/commit/d6242356bc850407b34f497f6771862825f9a636)与负结果 | [实验结论与命令](risk_uav/cost_v2/ENDPOINT_RESULTS.md) · [五折分数](risk_uav/cost_v2/results/endpoint_scores.csv) |
| 2026-12-22 20:15–20:18 | [盲查方案 0536e5b](https://github.com/rui-zhou-ops/paper/commit/0536e5be4ba151d59e11f7914e71a1f251e60f8c)与离线测试 | [随机抽查](risk_uav/cost_v2/blind_audit.py) · [工作日志与接续说明](WORKLOG.md) |
| 2026-12-22 20:43–20:54 | 首批交接、盲查期望成本与英文方法稿 | [成本分析](risk_uav/cost_v2/AUDIT_COST.md) · [计算器](risk_uav/cost_v2/audit_cost.html) · [方法 PDF](risk_uav/cost_v2/results/audit_draft.pdf) · [工时表](risk_uav/cost_v2/results/timing_template.csv) |
| 2026-12-22 21:18–21:22 | 第一组独立复核完成，按规则首轮停止 | [核验结果](risk_uav/cost_v2/AUDIT_OBSERVED.md) · [论文更新](risk_uav/cost_v2/results/audit_draft.pdf) · [计算程序](risk_uav/cost_v2/audit_outcome.py) |
| 2026-12-22 22:03–22:10 | 创新性核查与人工答案对相邻断点的作用 | [文献与实验](risk_uav/cost_v2/FEEDBACK_CHECK.md) · [对照程序](risk_uav/cost_v2/feedback_ablation.py) · [汇总](risk_uav/cost_v2/results/feedback_ablation.csv) |
| 2026-12-23 11:18–11:27 | 节点 11 · 真实回答没有稳定改善直接邻边预测 | [拟合前方案 33a7bff](https://github.com/rui-zhou-ops/paper/commit/33a7bff5e39c1824e9f2f0efd1a0aed500e35e50) · [研究结论与复算](risk_uav/cost_v2/NEIGHBOR_VALUE.md) · [程序](risk_uav/cost_v2/neighbor_value.py) · [汇总](risk_uav/cost_v2/results/neighbor_value.csv) · [测试](risk_uav/cost_v2/test_neighbor_value.py) |
| 2026-12-23 11:30–11:41 | 节点 12 · 直接核验的优先顺序与逐视频分配上限 | [拟合前方案 988d244](https://github.com/rui-zhou-ops/paper/commit/988d244d3dc1158ede6b513f01a0b085a60af4d8) · [研究结论与复算](risk_uav/cost_v2/ALLOCATION.md) · [整数规划](risk_uav/cost_v2/allocation.py) · [抽查计算](risk_uav/cost_v2/allocation_audit.py) · [主表](risk_uav/cost_v2/results/allocation_summary.csv) |
| 2026-12-23 11:52–12:13 | 节点 13 · 身份风险与证据不足分离，七段新场景留出验证 | [预设方案 6e402b9](https://github.com/rui-zhou-ops/paper/commit/6e402b970a5c2ca7e698a453f17a50376e3b1651) · [评分前锁定 fbf4ee7](https://github.com/rui-zhou-ops/paper/commit/fbf4ee7176b5306b90d2628fabf207aef39a4958) · [报告与复算](risk_uav/cost_v2/SEPARATION.md) · [新场景主表](risk_uav/cost_v2/results/separation/held_automatic.csv) · [分配结果](risk_uav/cost_v2/results/separation/held_priority.csv) |
| 2026-12-23 12:27–12:45 | 节点 14 · 十二段新视频的分层复核分配与工时试验设计 | [预设方案 19a8808](https://github.com/rui-zhou-ops/paper/commit/19a8808ec28a11bdbd98e0814c00d62c54a2f190) · [评分前锁定 50ab88a](https://github.com/rui-zhou-ops/paper/commit/50ab88a80764d65ae53a1945793afd84e71b93a1) · [研究报告](risk_uav/cost_v2/STRATA.md) · [分配汇总](risk_uav/cost_v2/results/strata/priority.csv) · [计时工具](risk_uav/cost_v2/strata_timing.py) |
| 2026-12-23 12:49–13:00 | 节点 14 续 · 36 题真实计时与优先队列成本外推 | [补充方案 13c6b78](https://github.com/rui-zhou-ops/paper/commit/13c6b7828d686e9cf9241b26bf4395105c480478) · [报告与复算](risk_uav/cost_v2/STRATA_TIME.md) · [实测与外推汇总](risk_uav/cost_v2/results/strata/timing/) · [程序](risk_uav/cost_v2/strata_time_analysis.py) |
| 2026-12-23 13:02–13:07 | 节点 14 勘误 · 两个候选均属原车的选项和独立补录 | [勘误与复算](risk_uav/cost_v2/STRATA_TIME.md#choice-fix) · [参考统计](risk_uav/cost_v2/results/strata/timing/posthoc_conflict_choices.csv) · [校验程序](risk_uav/cost_v2/strata_timing.py) |
| 2026-12-23 13:10–13:15 | 节点 14 补录 · 核对双匹配与旧版计时敏感性 | [研究报告与复算](risk_uav/cost_v2/STRATA_CORRECTIONS.md) · [程序](risk_uav/cost_v2/strata_corrections.py) · [汇总](risk_uav/cost_v2/results/strata/corrections/) · [测试](risk_uav/cost_v2/test_strata_corrections.py) |
| 2026-12-23 13:19–13:36 | 节点 15 · 身份与直接接续分离、六段验证与真实单价下的任务分配 | [预设方案 6e94921](https://github.com/rui-zhou-ops/paper/commit/6e9492106279c9ba56b67d4828ee16366ec5e9ef) · [评分前锁定 4bb1414](https://github.com/rui-zhou-ops/paper/commit/4bb14147afd33eedf6e4e6e10c70c88f54063792) · [报告与复算](risk_uav/cost_v2/PATHS.md) · [汇总](risk_uav/cost_v2/results/paths/) · [补充计时](risk_uav/cost_v2/PATHS_TRIAL.md) |
| 2026-12-23 14:14–14:22 | 节点 15 续 · 合题真实计时、原框误检及颜色一致性核查 | [报告](risk_uav/cost_v2/PATHS_OBSERVED.md) · [计时](risk_uav/cost_v2/paths_observed.py) · [颜色诊断](risk_uav/cost_v2/paths_colour.py) · [汇总](risk_uav/cost_v2/results/paths/observed/) |
| 2026-12-23 14:25–14:44 | 节点 16 · 三段车辆目标核验与多属性复接，冻结 24 题盲查 | [预设 36d8c01](https://github.com/rui-zhou-ops/paper/commit/36d8c01e180ea14bf709de94cd7e2f4c0a25147b) · [评分前锁定 2c759cd](https://github.com/rui-zhou-ops/paper/commit/2c759cd6a3ff63d2d8f8e0380da995dfd8332678) · [报告与复算](risk_uav/cost_v2/ATTRIBUTES.md) · [汇总](risk_uav/cost_v2/results/attributes/) · [盲查程序](risk_uav/cost_v2/attributes_review.py) |
| 2026-12-23 14:46–14:59 | 节点 16 续 · 十段道路几何事后试算和 24 题真实核验 | [道路试算方案 93dbdcc](https://github.com/rui-zhou-ops/paper/commit/93dbdcc6280f2004d5236b8c20bb8df4e46a245a) · [停车与车道约束](risk_uav/cost_v2/ROAD.md) · [道路汇总](risk_uav/cost_v2/results/attributes/road/) · [车辆盲查结果](risk_uav/cost_v2/ATTRIBUTES_OBSERVED.md) · [计时](risk_uav/cost_v2/results/attributes/observed/) |
| 2026-12-23 15:01–15:21 | 节点 17 · 道路与车辆身份联合复接，两段新序列评分，五对人工计时待回收 | [预设 cbe88cd](https://github.com/rui-zhou-ops/paper/commit/cbe88cd2b5150391633b99ce2bbe99d78b91320b) · [锁定 e2554fa](https://github.com/rui-zhou-ops/paper/commit/e2554fac3f206c1f3590e6fa0e77a1430fb5e2fe) · [结果与复算](risk_uav/cost_v2/JOINT.md) · [汇总](risk_uav/cost_v2/results/joint/) · [人工复核](risk_uav/cost_v2/joint_review.py) |
| 2026-12-23 15:27–15:34 | 节点 17 续 · 10 题真实复核，折叠组全部展开，多用 23.239 秒，14 条可判定关系均一致 | [结果与复算](risk_uav/cost_v2/JOINT_OBSERVED.md) · [计时与质量](risk_uav/cost_v2/results/joint/observed/) · [真实回答回放](risk_uav/cost_v2/joint_observed.py) · [轨迹结构与参考覆盖](risk_uav/cost_v2/joint_postreview.py) |
| 2026-12-23 15:58–16:19 | 节点 18 · VisDrone 七段外部验证、重复轨迹融合与身份统一，锁定八对共享端点核验 | [预设 90f7443](https://github.com/rui-zhou-ops/paper/commit/90f74436414b9199638c522fdc4b870771943e1c) · [锁定 ae993fa](https://github.com/rui-zhou-ops/paper/commit/ae993fa2eb9f783a04cb3a0cf8d64aa01c7b9245) · [报告与复算](risk_uav/cost_v2/UNIFY.md) · [汇总](risk_uav/cost_v2/results/unify/) · [计时设计](risk_uav/cost_v2/unify_trial.py) |
| 2026-12-23 16:19–16:24 | 节点 18 续 · 共享端点实测多用 37.190 秒，11 对人工认可的重叠关系回放 | [人工实测](risk_uav/cost_v2/UNIFY_OBSERVED.md) · [质量与时间](risk_uav/cost_v2/results/unify/observed/) · [实际答卷回放](risk_uav/cost_v2/unify_observed.py) · [整帧复算](risk_uav/cost_v2/unify_feedback.py) |
| 2026-12-23 16:29–16:46 | 节点 19 · 新拍摄编号 8 段，身份和定位分离、风险校准与自适应融合 | [预设 6f70d82](https://github.com/rui-zhou-ops/paper/commit/6f70d828b36d5fc0f38a1e573b2233b676aa7ad3) · [锁定 36eb3c6](https://github.com/rui-zhou-ops/paper/commit/36eb3c6e3b3411d9a8b0844c47976fe8505cf2c4) · [报告与复算](risk_uav/cost_v2/RELIABILITY.md) · [汇总](risk_uav/cost_v2/results/reliability/) |
| 2026-12-23 16:46–16:53 | 节点 19 续 · 黄框有效性复用实测少用 17.891 秒，异车证据不足，按真实耗时重估分配 | [计时与质量](risk_uav/cost_v2/RELIABILITY_OBSERVED.md) · [分组结果](risk_uav/cost_v2/results/reliability/observed/) · [答卷回放](risk_uav/cost_v2/reliability_observed.py) · [事后检查](risk_uav/cost_v2/reliability_feedback.py) |
| 2026-12-23 16:55–17:11 | 节点 20 · 多帧身份补证、分层复核及 8 段留出验证，锁定 12 对配平试验 | [预设 0694784](https://github.com/rui-zhou-ops/paper/commit/06947845fda8edf787c7881eaa6ba3716cbf1c18) · [预测 4c1cf9e](https://github.com/rui-zhou-ops/paper/commit/4c1cf9e7249be7695fcbf2c96db01d245bbeaecf) · [题单 79349c6](https://github.com/rui-zhou-ops/paper/commit/79349c6865a6271344af01869161d4cf6d7035bd) · [报告与复算](risk_uav/cost_v2/MULTIFRAME.md) · [汇总](risk_uav/cost_v2/results/multiframe/) |
| 2026-12-23 17:13–17:16 | 节点 20 续 · 黄框复用组实测少 61.069 秒，首题差异与实际成本重估 | [主评测 3c5e0e7](https://github.com/rui-zhou-ops/paper/commit/3c5e0e798af626fd8ada831ff9638792b09a416b) · [人工报告](risk_uav/cost_v2/MULTIFRAME_OBSERVED.md) · [质量和成本](risk_uav/cost_v2/results/multiframe/observed/) · [答卷回放](risk_uav/cost_v2/multiframe_observed.py) |
| 2026-12-23 17:23–17:36 | 节点 21 · 七节点规划、逐题真实时间预测及首题后随机复核 | [规划 0e8d751](https://github.com/rui-zhou-ops/paper/commit/0e8d7514fe1a5d039b3f406a6dc3eba6b32092f6) · [预测 53cfa7b](https://github.com/rui-zhou-ops/paper/commit/53cfa7bcd7dc572c4bc8f6eeea321ac9a880a2a7) · [试验 e700025](https://github.com/rui-zhou-ops/paper/commit/e7000254b510864a51d5d9909b3caa1dccd8394f) · [报告与复算](risk_uav/cost_v2/EFFORT.md) |
| 2026-12-23 17:39–17:43 | 节点 21 续 · 真实逐题计时、首题信息消融与黄框复用随机验证 | [分析基线 6ad0744](https://github.com/rui-zhou-ops/paper/commit/6ad0744bb7dc4667bdf5a0b14e4d17eca2c99015) · [报告与复算](risk_uav/cost_v2/EFFORT_OBSERVED.md) · [汇总](risk_uav/cost_v2/results/effort/observed/) |
| 2026-12-23 17:57–18:08 | 仓库迁移 · 节点 21 及以前的公开资料和提交历史核验完成 | [新仓库](https://github.com/rui-zhou-ops/paper) · [迁移基线 0f1f020](https://github.com/rui-zhou-ops/paper/commit/0f1f020dccd56b07317b9fab7ad0791bb1dc7e47) · [工作日志](WORKLOG.md) |
| 2026-12-23 18:09–18:11 | 节点 21 专题调研 · 归档人工任务降幅上界与全流程工时验证设计 | [调研报告](risk_uav/cost_v2/EFFORT_FEASIBILITY.md) · [复算程序](risk_uav/cost_v2/effort_feasibility.py) · [四批汇总](risk_uav/cost_v2/results/effort/feasibility.csv) · [测试](risk_uav/cost_v2/test_effort_feasibility.py) |
| 2026-12-23 18:20–18:32 | 节点 22 · 近端目标、单帧和多车竞争的预设及决策锁定 | [设计](risk_uav/cost_v2/PROXIMAL_PLAN.md) · [锁定](risk_uav/cost_v2/PROXIMAL_LOCK.md) · [历史计时题单](risk_uav/cost_v2/PROXIMAL_TRIAL.md) |
| 2026-12-23 18:32–18:46 | 节点 22 续 · 多车竞争改善首选，主方案未过风险和人工判据，真实试点用时增加 | [报告与复算](risk_uav/cost_v2/PROXIMAL.md) · [真实计时](risk_uav/cost_v2/PROXIMAL_OBSERVED.md) · [汇总图](risk_uav/cost_v2/results/proximal/summary.png) |
| 2026-12-23 18:48–18:52 | 节点 23 · 校准、选择性初审、换序验收及返工预设 | [研究设计](risk_uav/cost_v2/NETCOST_PLAN.md) · [抽样程序](risk_uav/cost_v2/netcost_trial.py) |
| 2026-12-23 18:52–19:05 | 节点 23 续 · 四批校准与分配，合并严格风险 7/86，人工多 178 项，当前试点待回收 | [结果与复算](risk_uav/cost_v2/NETCOST.md) · [净收益及对照](risk_uav/cost_v2/results/netcost/analysis/summary.csv) |
| 2026-12-23 19:32–19:40 | 节点 23 收尾 · 真实配对试点累计少用 34.13%，4/10 对更快，5 条拟复接缺少严格确认 | [人工报告与复算](risk_uav/cost_v2/NETCOST_OBSERVED.md) · [计时与质量](risk_uav/cost_v2/results/netcost/observed/) |
| 2026-12-23 19:47–19:52 | 节点 24 · 开封前锁定最终模型、风险判据与四臂人工试验 | [协议](risk_uav/cost_v2/HOLDOUT_PLAN.md) · [拟合摘要](risk_uav/cost_v2/results/holdout/model.json) |
| 2026-12-23 19:52–20:00 | 节点 24 续 · [五段预测与四臂分配封存](risk_uav/cost_v2/HOLDOUT_LOCK.md) | 649 个断点，8 个区组共 32 组、92 条。提取参考前重算预测和分配一致。 |
| 2026-12-23 20:01–20:07 | 节点 24 续 · [五段独立评分](risk_uav/cost_v2/HOLDOUT.md) | 冻结方案未通过 3/14，留人工 635。原风险和人工量联合目标未达，真实四臂工时待导出。 |
| 2026-12-23 20:11–20:17 | 节点 24 完成 · [四臂实测与质量验收](risk_uav/cost_v2/HOLDOUT_OBSERVED.md) | 32 个断点 542.494 秒含 3 次返工。排序 +0.66 秒，早停 −4.45 秒，两项校正后均不显著。15 个连接中 14 个直接支持、1 个缺参考。 |
| 2026-12-23 20:19–20:22 | 节点 25 · [扩大试验预设](risk_uav/cost_v2/EXPANDED_PLAN.md) | 8 个新编号，拟将随机任务由 32 个扩大到 96 个。复用冻结模型及原风险口径。 |
| 2026-12-23 20:22–20:38 | 节点 25 续 · [独立预测与复核分配封存](risk_uav/cost_v2/EXPANDED_LOCK.md) | 5,167 帧、1,371 断点。96 组真人试验共 248 条，三份离线页复算一致。 |
| 2026-12-23 20:38–20:43 | 节点 25 续 · [独立验证与覆盖增强](risk_uav/cost_v2/EXPANDED.md) | 冻结方案未通过 3/19。候选身份参考覆盖从 50.15% 到 58.33%，三份复核任务等待真实导出。 |
| 2026-12-24 10:54–11:05 | 节点 25 续 · [八种流程实测与复接质量](risk_uav/cost_v2/EXPANDED_OBSERVED.md) · [工时图](risk_uav/cost_v2/results/expanded/observed/arms.png) | 96 组共 1,627.743 秒。早停净增 0.412 秒/组，未记录批量操作，均未证实降本。28/30 组命中直接前驱，13 组优先核查。 |
| 2026-12-24 11:08–11:11 | 节点 25 后 · [研究总结与交接](NODE25_SUMMARY.md) | 汇总节点 01–25 的成果与局限、关键阴性结果、原计划和接续材料。节点 26 未启动。 |
| 2026-12-24 11:42–11:57 | 节点 25 补充 A · [自动复接可行性与数量边界](risk_uav/cost_v2/CAPACITY.md) · [证明](risk_uav/cost_v2/CAPACITY_THEORY.md) · [核算表](risk_uav/cost_v2/results/capacity/analysis/) | 节点 24、25 事后分析。预测容量 14、19，叠加原严格 10% 实测后最多 13、17，少做一项人工需要 73、87。未启用新视频或启动节点 26。 |
| 2026-12-24 12:19 | 节点 25 补充 B · [独立人工盲审协议](risk_uav/cost_v2/BLIND25.md) · [制包](risk_uav/cost_v2/blind25.py) · [封存摘要](risk_uav/cost_v2/results/blind25/lock.json) · [回收校验](risk_uav/cost_v2/blind25_check.py) | 13 组优先核查和另 23 条待补证连接，合计 36 组、92 条候选、35 条原选连接。使用原 5 段已揭盲材料。正式离线包已核验，待独立真人作答。原严格 10% 和全部对照保留，节点 26 未启动。 |
| 2026-12-24 15:05–15:06 | 节点 25 补充 B · [多份答卷技术核验](risk_uav/cost_v2/blind25_intake.py) · [原方案](risk_uav/cost_v2/BLIND25.md) | 三份不同导出分别本地封存。每份 36 组、92 条候选、2,165 个应显示帧位通过技术校验，仍为同一组材料。按单人方案先核实来源与偏离，暂未比较。 |
| 2026-12-24 15:16–15:24 | 节点 25 补充 B · [独立复核及原判断者复判](risk_uav/cost_v2/BLIND25_OBSERVED.md) · [分层表](risk_uav/cost_v2/results/blind25/aggregate.csv) · [配对表](risk_uav/cost_v2/results/blind25/paired.csv) | 两名独立复核员保留原连接 27/35、21/35，共同保留 21 条。原判断者复判 26/35，单列。独立转交并集 23/36 组。保留分歧及回收偏离记录，无裁决。原严格 10% 与全部对照不变，节点 26 未启动。 |
| 2026-12-24 15:41–15:59 | 节点 25 补充 C · [跨领域组合方案](risk_uav/cost_v2/TRANSFER25.md) · [33 项文献](risk_uav/cost_v2/TRANSFER25_SOURCES.md) · [证明](risk_uav/cost_v2/TRANSFER25_THEORY.md) · [核算表](risk_uav/cost_v2/results/transfer25/) | 事后推导替换下界、跨视频容量界、中间段概率界与抽查退回成本。节点 25 至少需 87 条自动、79 条严格确认才可能少做 1 项人工。少做 5% 需至少 151 条，原图仅一段突破时至多 137 条。7 项测试通过。保留原严格 10% 和全部对照，未用新视频，未启动节点 26。 |
| 2026-12-24 16:39–16:54 | 节点 25 补充 D · [容量命题 4、5 文献对照](risk_uav/cost_v2/CAPACITY_NOVELTY.md) | 核对 Top-k 完美匹配、升级分配与指定颜色计数的加权匹配。区分预测改动数与严格标签事后容量。无新实验，未启动节点 26。 |
| 2026-12-24 17:01–17:15 | 节点 25 补充 E · [匹配结构与颜色计数查新](risk_uav/cost_v2/CAPACITY_STRUCTURE.md) | 核查极大匹配大小、度一端点交换、预算匹配和有界树宽动态规划，标明两个冻结批次的图结构及结论范围。仅文献与理论核对，未运行实验，节点 26 未启动。 |
| 2026-12-24 17:22–17:39 | 节点 25 补充 F · [联合误差界与匹配保留问题查新](risk_uav/cost_v2/CAPACITY_HR.md) | 对照加性近似、多预算匹配、可恢复分配与鲁棒匹配。补充两篇受限原文的摘要和出版入口，区分预测改动、严格名额与指定边保留代价。仅查新及推导审查，未启动节点 26。 |
| 2026-12-24 17:54–18:09 | 节点 25 补充 G · [指定叶边保留与双目标匹配查新](risk_uav/cost_v2/CAPACITY_LEAF.md) | 核对 2026 年双目标匹配方法与单侧归约，复核取等范围和双倍损失反例。原分配与计时不变，未运行实验，节点 26 未启动。 |
| 2026-12-24 19:00–19:21 | 节点 25 补充 H · [双侧指定叶边修复与交换理论查新](risk_uav/cost_v2/CAPACITY_EXACT.md) | 核对整数流分解、跳跃系统聚合与交换，复核算法、反例及非平凡两倍损失条件。仅文献与证明审查，未启动节点 26。 |
| 2026-12-24 19:30–19:48 | 节点 25 补充 I · [联合改动与修复](risk_uav/cost_v2/JOINT25.md) · [数学证明](risk_uav/cost_v2/JOINT25_THEORY.md) · [复现](risk_uav/cost_v2/JOINT25_REPRO.md) · [结果](risk_uav/cost_v2/results/joint25/) | 保留双重 10% 约束和全部对照。节点 24、25 达最低数量时，理想联合最少改动 26、23 条。固定旧最低价代表集修复需放弃 3、2 个原价位置。两种求解核对 13 段，11 项测试通过。仅事后诊断，历史未达标结论不变，未用新视频，未启动节点 26。 |
| 2026-12-24 20:10–20:29 | 节点 25 补充 J · [方案](risk_uav/cost_v2/MOTION25_PLAN.md) · [开发实验](risk_uav/cost_v2/MOTION25.md) · [推导与复现](risk_uav/cost_v2/MOTION25_REPRO.md) · [汇总](risk_uav/cost_v2/results/motion25/) | 仅节点 19–22 的 24 段开发数据，23 个新增组合。主方案 12/75，探索性 scene_RT 为 8/101，仍比固定两帧多留 163 项人工。达 265 条的理想最少改动分别为 77、69。原 10% 和全部对照保留，联合目标未过，10 项测试通过。未用新视频或启动节点 26。 |
| 2026-12-24 20:45–21:03 | 节点 25 补充 K · [约定](risk_uav/cost_v2/SCENE25_PLAN.md) · [场景、端点和校准](risk_uav/cost_v2/SCENE25.md) · [数量分配与证明](risk_uav/cost_v2/SCENE25_THEORY.md) · [复现](risk_uav/cost_v2/SCENE25_REPRO.md) · [汇总](risk_uav/cost_v2/results/scene25/) | 仅原四批开发数据。17 个配置，主方案 45/216，多留 48 项人工。逐段数量固定时最少也有 22 条未通过，允许 21 条。原分数下事后联合容量 202，达 265 条至少理想修正 26 条。原 10% 及全部对照不变，联合目标未过。公开复算及 12 项测试通过，节点 26 未启动。 |
| 2026-12-24 21:19–21:35 | 节点 25 补充 L · [约定](risk_uav/cost_v2/SELECT25_PLAN.md) · [高分误判与选择后校准](risk_uav/cost_v2/SELECT25.md) · [理论及反例](risk_uav/cost_v2/SELECT25_THEORY.md) · [复现](risk_uav/cost_v2/SELECT25_REPRO.md) · [汇总](risk_uav/cost_v2/results/select25/) | 仅开发四批，16 项消融加两个对照。RS 初选 2/43，RSPG 仅剩 1 条，S 为 5/79。排序与整体位移分开验证，联合容量下界筛查不保证可实现。保留原 10% 及全部对照，无新视频，未启动节点 26。16 项测试及公开复算通过。 |
| 2026-12-24 21:49–22:04 | 节点 25 补充 M · [约定](risk_uav/cost_v2/NEST25_PLAN.md) · [嵌套风险和匹配](risk_uav/cost_v2/NEST25.md) · [证明与反例](risk_uav/cost_v2/NEST25_THEORY.md) · [复算](risk_uav/cost_v2/NEST25_REPRO.md) · [汇总](risk_uav/cost_v2/results/nest25/) | 原四批开发数据，12 种配置。主方案 CST 仅自动 1 条，P 为 7/112，仍多留 152 项人工。保序消除矛盾，未改善同量选择。原 10% 和全部对照不变，联合目标未通过。公开核验及 15 项测试通过。无新验证，节点 26 未启动。 |

## 从仓库根目录运行

```bash
cd risk_uav
python -m pip install -r requirements.txt
python -m unittest -v
python experiment.py --cases SORT30 --out rerun
cd cost_v2
python -m unittest -v
python compare.py
```

原始素材按发布方条款从来源取得。复核页下载后可按需联网加载原图，另有生成离线版的脚本。人工复核记录留在本机。不要将答案表发给复核者。
