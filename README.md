# 车辆标注与无人机轨迹复接研究资料

本仓库归档 ICSI 2026 会议稿及相关资料，并记录基于 UAVDT 和 VisDrone 的车辆轨迹复接、风险控制与人工复核成本研究。

**接续研究请先读 [工作日志](WORKLOG.md)**，再看[节点 01–25 总结与新对话交接](NODE25_SUMMARY.md)及[时间线与固定版本](MILESTONES.md)。

| 内容 | 入口 |
| --- | --- |
| 小论文 | [Word、PDF、Camera-ready 和 LaTeX 源稿](paper-original/manuscript/) |
| 汇报与图表 | [汇报 PPT、讲稿和逐页解读](paper-original/presentation/) · [原始制图 PDF](paper-original/figures/) |
| 原小论文代码 | [CenterPoint 自定义推理脚本及依赖](paper-original/README.md) |
| UAVDT 实验 | [错误归因](uavdt_pilot/README.md) · [轨迹复接和外观实验报告](uavdt_pilot/TRACKLET_PILOT.md) · [逐事件与分组结果](uavdt_pilot/results/) |
| 复现 | [输入获取、帧清单和运行命令](uavdt_pilot/REPRODUCE.md) |
| 新论文 | [预实验结论、待做实验和期刊评估](RESEARCH_NOTES.md) |
| 风险感知轨迹标注 | [时间线与版本入口](MILESTONES.md) · [研究报告](risk_uav/REPORT.md) · [复现代码](risk_uav/README.md) · [复核工具](risk_uav/UAVDT_review_online.html) |
| 人工标注成本 | [第二轮实验](risk_uav/cost_v2/README.md) · [轨迹链工作台](risk_uav/cost_v2/review_chains.html) · [成对比较](risk_uav/cost_v2/results/extended_paired.csv) |
| 实际回答与独立盲查 | [本地回放](risk_uav/cost_v2/REPLAY.md) · [端点实验结果](risk_uav/cost_v2/ENDPOINT_RESULTS.md) · [抽样和停止规则](risk_uav/cost_v2/AUDIT_PLAN.md) |
| 首轮盲查结果 | [停止决定、风险与任务量](risk_uav/cost_v2/AUDIT_OBSERVED.md) · [汇总数据](risk_uav/cost_v2/results/audit_observed.json) |
| 抽查成本分析 | [研究结论](risk_uav/cost_v2/AUDIT_COST.md) · [离线计算器](risk_uav/cost_v2/audit_cost.html) · [英文小节预览](risk_uav/cost_v2/results/audit_draft.pdf) |
| 人工回答的增量价值 | [节点 10 等任务量排序对照](risk_uav/cost_v2/FEEDBACK_CHECK.md) · [节点 11 相邻断点预测](risk_uav/cost_v2/NEIGHBOR_VALUE.md) · [汇总](risk_uav/cost_v2/results/neighbor_value.csv) |
| 直接人工核验与任务分配 | [节点 12 研究报告](risk_uav/cost_v2/ALLOCATION.md) · [主表](risk_uav/cost_v2/results/allocation_summary.csv) · [复核优先级](risk_uav/cost_v2/results/allocation_human.csv) · [抽查成本](risk_uav/cost_v2/results/allocation_checks.csv) |
| 身份核验与补证 | [节点 13 七段新场景验证](risk_uav/cost_v2/SEPARATION.md) · [评分前方案](risk_uav/cost_v2/SEPARATION_PLAN.md) · [任务分配](risk_uav/cost_v2/separation.py) · [结果汇总](risk_uav/cost_v2/results/separation/) |
| 分层复核与人工计时 | [节点 14 十二段新视频验证](risk_uav/cost_v2/STRATA.md) · [预设方案](risk_uav/cost_v2/STRATA_PLAN.md) · [优化代码](risk_uav/cost_v2/strata.py) · [汇总](risk_uav/cost_v2/results/strata/) · [配对计时](risk_uav/cost_v2/strata_timing.py) |
| 真实复核成本 | [节点 14 人工计时与质量](risk_uav/cost_v2/STRATA_TIME.md) · [配对结果](risk_uav/cost_v2/results/strata/timing/paired.csv) · [队列成本估算](risk_uav/cost_v2/results/strata/timing/projections.csv) |
| 冲突题补录 | [节点 14 双匹配与质量核对](risk_uav/cost_v2/STRATA_CORRECTIONS.md) · [原计时敏感性](risk_uav/cost_v2/results/strata/corrections/v1_sensitivity.csv) |
| 复核降本专题调研 | [节点 21 风险约束与全流程工时验证](risk_uav/cost_v2/EFFORT_FEASIBILITY.md) · [四批汇总](risk_uav/cost_v2/results/effort/feasibility.csv) · [复算程序](risk_uav/cost_v2/effort_feasibility.py) |
| 节点 22 | [近端验证与多车竞争](risk_uav/cost_v2/PROXIMAL.md) · [实际人工成本](risk_uav/cost_v2/PROXIMAL_OBSERVED.md) · [图表](risk_uav/cost_v2/results/proximal/summary.png) |
| 节点 23 | [跨场景校准与净工时](risk_uav/cost_v2/NETCOST.md) · [初审、验收和差异返工预设](risk_uav/cost_v2/NETCOST_PLAN.md) · [真实工时与最终质量](risk_uav/cost_v2/NETCOST_OBSERVED.md) · [试点图](risk_uav/cost_v2/results/netcost/observed/pilot.png) |
| 节点 24 | [最终模型与四臂协议](risk_uav/cost_v2/HOLDOUT_PLAN.md) · [预测与分配封存](risk_uav/cost_v2/HOLDOUT_LOCK.md) · [五段新视频独立验证](risk_uav/cost_v2/HOLDOUT.md) · [验证图](risk_uav/cost_v2/results/holdout/summary.png) · [四种流程实测与最终质量](risk_uav/cost_v2/HOLDOUT_OBSERVED.md) · [工时图](risk_uav/cost_v2/results/holdout/observed/arms.png) |
| 节点 25 | [早停与验收扩大协议](risk_uav/cost_v2/EXPANDED_PLAN.md) · [八种流程与预测封存](risk_uav/cost_v2/EXPANDED_LOCK.md) · [长视频独立评分与身份补证](risk_uav/cost_v2/EXPANDED.md) · [汇总图](risk_uav/cost_v2/results/expanded/summary.png) · [八种流程实测与最终质量](risk_uav/cost_v2/EXPANDED_OBSERVED.md) · [工时图](risk_uav/cost_v2/results/expanded/observed/arms.png) |
| Mathematics 投稿 | [LaTeX 写作骨架、编译和打包说明](submission/mathematics/README.md) |

UAVDT 与 nuScenes 原始数据、模型权重和缓存通过复现说明中的来源获取。结果目录保存研究产生的逐候选 CSV、汇总表和 ByteTrack 预测。原始数据的使用条件见 [UAVDT](https://sites.google.com/view/grli-uavdt) 和 [nuScenes](https://www.nuscenes.org/terms-of-use)。
