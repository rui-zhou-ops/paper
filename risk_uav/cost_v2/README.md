# 先检查一处断点，再处理同一辆车的相邻断点

**2026-12-22 · 第二轮 · UAVDT 离线探索**

[复核工作台](review_chains.html)　[同一事件的成对比较](results/extended_paired.csv)　[逐事件台账](results/SORT30_d2_extended.csv.gz)　[模拟人工分歧](results/extended_stress.csv)　[回到第一轮](../REPORT.md)

后续进展见 [工作日志](../../WORKLOG.md)。[本地回放实际回答](REPLAY.md) · [轨迹首尾证据实验方案](ENDPOINT_PLAN.md) · [实验结果](ENDPOINT_RESULTS.md) · [随机盲查](AUDIT_PLAN.md)

[第一组盲查已完成](AUDIT_OBSERVED.md) · [两阶段抽查成本分析](AUDIT_COST.md) · [离线计算器](audit_cost.html) · [英文论文小节](results/audit_draft.pdf)

[节点 15 · 同车关系、直接接续与按秒分配](PATHS.md) · [六段验证汇总](results/paths/) · [合题与单查的配对计时](PATHS_TRIAL.md) · [真实计时、误检与颜色分析](PATHS_OBSERVED.md)

[节点 16 · 车辆目标有效性与多属性断点复接](ATTRIBUTES.md) · [评分前方案](ATTRIBUTES_PLAN.md) · [三段验证汇总](results/attributes/) · [目标盲查程序](attributes_review.py)

[节点 16 续 · 道路几何与停车位置](ROAD.md) · [十段汇总](results/attributes/road/) · [真实车辆核验与工时](ATTRIBUTES_OBSERVED.md)

[节点 17 · 道路约束与身份概率联合复接](JOINT.md) · [验证方案](JOINT_PLAN.md) · [评分前锁定](JOINT_LOCK.md) · [两段汇总](results/joint/) · [配对计时页面生成器](joint_review.py)

[节点 17 续 · 候选折叠的真实耗时、标注质量与轨迹重叠](JOINT_OBSERVED.md) · [八张分组汇总](results/joint/observed/) · [原始回答回放程序](joint_observed.py) · [事后检查](joint_postreview.py)

[节点 18 · 重叠轨迹融合、身份统一与共享核验](UNIFY.md) · [预设](UNIFY_PLAN.md) · [外部评分前锁定](UNIFY_LOCK.md) · [七段汇总](results/unify/) · [配对复核生成器](unify_review.py)

[节点 18 续 · 真实共享核验耗时与人工认可的重叠融合](UNIFY_OBSERVED.md) · [计时与质量汇总](results/unify/observed/) · [回放程序](unify_observed.py)

[节点 19 · 身份与定位分离、跨域校准和重叠融合](RELIABILITY.md) · [预设](RELIABILITY_PLAN.md) · [评分前锁定](RELIABILITY_LOCK.md) · [八段汇总](results/reliability/) · [测试](test_reliability.py)

[节点 19 续 · 黄框有效性复用的真实计时与分配](RELIABILITY_OBSERVED.md) · [分组汇总](results/reliability/observed/) · [答卷回放](reliability_observed.py) · [事后复算](reliability_feedback.py)

[节点 20 · 短轨迹多帧补证与分层复核](MULTIFRAME.md) · [预设](MULTIFRAME_PLAN.md) · [锁定](MULTIFRAME_LOCK.md) · [计时设计](MULTIFRAME_TRIAL.md) · [八段汇总](results/multiframe/)

[节点 20 续 · 配平试验真实耗时与补证核对](MULTIFRAME_OBSERVED.md) · [分组汇总](results/multiframe/observed/) · [答卷回放](multiframe_observed.py) · [成本再计价](multiframe_feedback.py)

[节点 21 · 首题后随机分配与任务耗时预测](EFFORT.md) · [七节点计划与预设](EFFORT_PLAN.md) · [自动评分前锁定](EFFORT_LOCK.md) · [题单](EFFORT_TRIAL.md) · [汇总](results/effort/)

[节点 21 续 · 真实逐题耗时、复用效应与质量](EFFORT_OBSERVED.md) · [相同训练样本消融](effort_ablation.py) · [随机化区间](effort_interval.py) · [观察汇总](results/effort/observed/)

[节点 21 专题调研 · 人工任务降幅上界与全流程工时验证](EFFORT_FEASIBILITY.md) · [四批汇总](results/effort/feasibility.csv) · [复算程序](effort_feasibility.py) · [测试](test_effort_feasibility.py)

[节点 22 · 近端证据及多车竞争](PROXIMAL_PLAN.md) · [决策锁定](PROXIMAL_LOCK.md) · [计时预设](PROXIMAL_TRIAL.md)

[节点 22 续 · 新视频结果与复算](PROXIMAL.md) · [真实人工计时](PROXIMAL_OBSERVED.md) · [汇总图](results/proximal/summary.png)。联合首选直接支持从 96 增至 113，但自动建议严格未通过 5/32，人工增加 19 项。历史视频试点自适应每组平均多用 10.271 秒。

[节点 23 · 风险校准与净工时预设](NETCOST_PLAN.md) · [试点题单摘要](results/netcost/trial/lock.json)。只用节点 19–22。

[节点 23 续 · 跨场景校准与净成本分配](NETCOST.md) · [汇总图](results/netcost/summary.png)。开发回放 7/86 严格未通过，人工 2,095 项，比固定两帧多 178 项。选择性初审需另计验收和返工。

[节点 23 收尾 · 真实验收、返工和最终质量](NETCOST_OBSERVED.md) · [试点图](results/netcost/observed/pilot.png)。实测累计工时少 34.13%，配对检验 p = 0.40。未证明稳定降本或质量等效。

[节点 24 · 独立验证预设](HOLDOUT_PLAN.md) · [模型摘要](results/holdout/model.json)。先拟合、冻结评价及四种人工流程，再开封预留视频。

[节点 24 续 · 独立预测与复核分配](HOLDOUT_LOCK.md)记录五段样本、两次封存的顺序、四臂计时与复算方法。

[节点 24 续 · 独立验证](HOLDOUT.md)报告冻结主方案、历史对照、分场景风险和人工池排序。另见[汇总图](results/holdout/summary.png)。

[节点 24 完成 · 四种人工复核流程实测](HOLDOUT_OBSERVED.md)报告真实初审、验收、返工及未决处理时间，分开检验排序与允许早停的效果。附[结果图](results/holdout/observed/arms.png)。

[节点 25 · 扩大试验预设](EXPANDED_PLAN.md)保留原四种流程，增加可批量确认的全量验收，预设两项主检验和补充身份参考。

[节点 25 续 · 独立预测与试验分配](EXPANDED_LOCK.md)记录新样本构成、旧数据补证检查、统计方法与复算步骤。

[节点 25 续 · 新增长视频独立验证](EXPANDED.md)保留原自动对照、四层身份参考、分离窗口检查和扩大试验的证据范围。见[结果图](results/expanded/summary.png)。

[节点 25 续 · 96 组真实工时与复接质量](EXPANDED_OBSERVED.md)按原分配核算初审、验收、返工及未决处理。早停初审少用 1.96 秒/组，总用时多 0.41 秒/组。未记录批量确认。见[工时图](results/expanded/observed/arms.png)。

[节点 25 补充 A · 风险约束下的自动复接数量边界](CAPACITY.md) · [推导与证明](CAPACITY_THEORY.md) · [汇总表](results/capacity/analysis/) · [边界图](results/capacity/figure/bounds.svg)。仅用已揭盲资料事后分析。节点 24、25 冻结预测容量为 14、19，叠加原严格实测约束的事后容量为 13、17。

[节点 25 补充 B · 独立人工盲审协议与组织者操作说明](BLIND25.md) · [制包程序](blind25.py) · [公开空模板](blind25.html) · [封存摘要](results/blind25/lock.json) · [接收程序](blind25_check.py)。36 组、92 条候选，正式离线材料仅在本机。待真人复核，原严格风险结果不变。

## 先看能省多少

在 3,356 个 SORT 候选事件上，复用人工审核的扩展方案模拟需要 **2,692 次复核**，比旧版自适应等待少 313 次，比固定两帧少 167 次。这里用官方标注模拟人工回答。每检查一个断点都计费，包括决定一条链能否继续的首个断点，未找到可用候选同样计入人工。数据来自之前多次查看的 UAVDT 20 段视频，时间窗口和规则在探索后选取。尚无新视频、独立人工复核或真实计时的验证。

| 策略 | 复核 | 自动连接 | 严格确认正确 | 异 ID | 未确认 | 保守未通过比例 |
|---|---:|---:|---:|---:|---:|---:|
| 第一轮自适应 | 3,005 | 351 | 296 | 2 | 53 | 15.67% |
| 第一轮固定两帧 | 2,859 | 497 | 416 | 4 | 77 | 16.30% |
| 先问每段链的第一处，观察两帧 | 2,828 | 528 | 471 | 3 | 54 | 10.80% |
| 先问最不确定处，观察两帧 | 2,816 | 540 | 496 | 1 | 43 | 8.15% |
| 同视频扩展，观察两帧 | **2,692** | **664** | **607** | **2** | **55** | **8.58%** |
| 同视频扩展，观察五帧 | 2,672 | 684 | 625 | 3 | 56 | 8.63% |
| 同视频扩展，观察十帧 | 2,670 | 686 | 630 | 2 | 54 | 8.16% |

表中保守未通过比例 = 1 − 严格确认正确数 / 自动连接数。所有列出的自动连接中旧 ID 返回数均为零。未确认不能当作正确，也不能断言全部接错。它们全部计入保守指标。正式论文必须把人工参与的离线批处理与纯模型的时序决策分开报告。即便都标作两帧，新方案的局部特征只多看两帧，但需等整段视频的候选齐备后分链，可以利用后续断点和人工回答。两帧不代表整个离线流程的时延。

**为何优先试两帧。** 五帧、十帧相比两帧只再减少 20、22 个任务。相同两帧下，扩展方案从固定策略的队列移出 385 个、又新增 218 个，净减少 167 个（5.84%）。对照旧版自适应，减少 10.42%。这不是同风险下的节省估计，基线的实际保守未通过比例也与新方案不同。

## 成本和误差边界

- 2,692 次包括 453 次决定链能否接回的重点复核及 2,239 次单独处理。设普通复核平均 t 秒，重点复核平均 kt 秒，忽略额外界面、返工与切换开销，则新成本为 (2239 + 453k)t，基线为 2859t。只有 k < 620/453 ≈ 1.369 才节省时间。例如重点复核耗时是普通任务的 1.2 倍，理论工时只下降约 2.67%。没有实测工时。
- 20 段中有 6 段的保守比例超过 10%。按 9 个视频前缀组做 5,000 次成对有放回重抽样，复核量降幅的 2.5%–97.5% 分位数为 −6.13% 至 12.42%，保守未通过比例为 5.97% 至 12.44%。这只描述现有视频组构成的影响，未计入模型重训或探索选参的不确定性。不能声称可靠控制在 10% 内。
- 严格标注模拟中，只有被询问的断点能读取核验结果，确认同一真实 ID 才视为同意。其余候选的标签在事后评分时使用。真实人工可能把无法确认的连接判为同车。假设人对正确、未确认、明确错误分别以 95%、10%、2% 的概率同意，500 次模拟中平均保守比例为 9.92%，第 95 百分位为 11.19%，同时满足少于 2,859 次复核和保守比例不超过 10% 的只有 56.2%。若未确认也有一半被认可，平均比例升至 15.43%。这些只是独立随机应答的假设，没有测过人的准确率。
- 比例以自动建议为分母，未含人自身误判和同一条链上错误合并的下游损失。模拟强依赖人工识别未确认项的能力。ByteTrack 30 帧作为主跟踪器时没有形成可自动处理的链，2,725 个事件全部进入复核。当前证据仅支持在 SORT 输出上试用。

## 如何得到决策

1. 从第一轮保留全部候选和真值协议。在 0、2、5、10 帧检查点提取几何特征，加入 Faster R-CNN 分数和另一个跟踪器的逐帧互为最大 IoU 匹配。两个跟踪器同源，证据存在相关性。模型看不到后续帧和人工结论。
2. 继续按第一轮的五组视频划分。每组用其他四组训练预测模型，分别估计候选能获得清晰判定的概率及在可判定样本中同 ID 的概率，再相乘排序。这里“可判定”只包括原规则的 correct 和 wrong 两类。乘积分数供排序和筛选，未证明为校准概率。
3. **先记录失败的对照。** 仅改为双模型、统一阈值或持续等待没有解决跨视频差异。对训练内留一组预测做统一 10% 目标校准时，双模型固定两帧仅自动接纳 71 个，其中 29 个未确认。其余四个外层组没有合格阈值。这组实验改变了训练和校准折数，不能归因于单一特征。[双模型](results/SORT30_split_summary.csv) · [单模型](results/SORT30_combined_summary.csv) · [仅几何](results/SORT30_geometry_summary.csv)
4. **离线分链。** 每个新 ID 选该时刻最高分的前段。低于 0.25 不成链，同一前段竞争时留最高分，其余仍收费转人工。按同一个中间 ID 把相邻连接串起来。只含一条边的链单独保留。每轮询问最低分连接。若确认同车，向两侧各最多走 3 步，遇到分数低于 0.40 即停。否则从此处拆开。未处理片段递归重复，孤立项按一次复核收费。0.25 与 0.40 是探索阈值。完整扫描含不同下限、半径和先问第一处的对照。[SORT](results/SORT30_chains.csv) · [ByteTrack](results/ByteTrack30_chains.csv)
5. **同视频扩展，默认关闭。** 复用该视频已经问过且仍在有效路径上的回答。完成该视频的多断点链、至少问过 10 处且同意比例达到 70%，才把原先单独成链且分数至少 0.70 的候选列作额外建议。只看同一段视频，不能把自动建议当人工票，不包含拆开后新增的孤立项。此规则增加 124 个建议，其中 111 个确认正确、1 个异 ID、12 个未确认。此批单独未通过比例为 13/124 ≈ 10.48%，高于 10%。[所有探索阈值](results/extended_grid.csv)

## 实际试用与后续验证

从 GitHub 打开 review_chains.html 后点 Download raw file，用桌面浏览器打开下载的 HTML。图片按需从 Hugging Face 公开镜像获取。记录只保存在当前浏览器中，关闭前请导出 CSV。程序没有改写任何原始标注。界面不包含真值。浏览器经模拟回答回放，3,356 行的分流结果与 Python 逐项一致。

- 初始有 382 条多断点链。先回答当前最难的一处，同一辆车才会给出相邻建议，不确定时拆开。重点复核总数会随答案变化。单独事件仍需常规处理。修改旧回答会重算依赖关系。CSV 中历史作答耗时可以保留，以当前 status 为准。
- queried 表示已人工看过，pending 与 pending_chain 表示尚未完成。suggested 是链内建议，scene_suggested 是选中扩展时新增的同视频建议。individual 仍需逐条复核。old 为 −1 表示当前时刻无可用前段。建议结果不能当作已核准标注。
- 页面计时只记录图像加载完成后的前台浏览，未记录下载、切换与全部普通事件的成本。实际对照应按完整视频分配任务、交叉平衡复核者与方法顺序，避免同一人重复看同一车辆。应记录完整工时、纠错与返工，另由独立人员盲查自动建议，按视频分层报告。冻结规则后再在未参与选参的新序列及 VisDrone-MOT 验证。不要用第一轮特挑的 70 例估算总体节省。
- 初次验证建议关闭扩展。只有在实际抽查表明新增的独立建议同样可靠时，才考虑扩大复用范围。最值得新增的证据是复核者能否稳定识别需要保留判断的车辆。

## 复现

在本目录运行。环境与上层 [第一轮说明](../README.md) 一致。压缩包特征和结果齐全，默认命令会将同名输出写回 results。若只复算复核决策，跳过 study.py 与 screen.py 即可。

```bash
python -m pip install -r ../requirements.txt
python -m unittest -v
python study.py
python screen.py
python chains.py
python local_gate.py
python compare.py
```

需要从原始数据重新提取时，工具包额外需要 RES_DET/det_FRCNN 目录。以下沿用原仓库路径，先跑 context.py，再跑上方研究命令。bench.py 会从 SORT 框和排序表重新生成不含图片的工作台。

```bash
toolkit=../../uavdt_pilot/data/official_toolkit
python context.py --toolkit "$toolkit"
python bench.py --toolkit "$toolkit"
```

逐候选输入在 data，逐事件输出在 results。d2、d5、d10 是相对首帧的额外观测帧数。ledger 是链内模拟，extended 是复用同视频答案的模拟。没有人工个人信息、原始 RGB 或模型权重。
