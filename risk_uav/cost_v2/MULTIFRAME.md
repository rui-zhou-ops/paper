# 节点 20　短轨迹的多帧身份补证与分层复核

[配平复核的真实计时、质量与成本重估](MULTIFRAME_OBSERVED.md) · [七张分组汇总](results/multiframe/observed/)

2026-12-23 北京时间 · [预设 0694784](https://github.com/rui-zhou-ops/paper/commit/06947845fda8edf787c7881eaa6ba3716cbf1c18) · [自动评测锁定 4c1cf9e](https://github.com/rui-zhou-ops/paper/commit/4c1cf9e7249be7695fcbf2c96db01d245bbeaecf) · [定向复核锁定 79349c6](https://github.com/rui-zhou-ops/paper/commit/79349c6865a6271344af01869161d4cf6d7035bd) · [汇总](results/multiframe/)

**主要发现**　原两次观测的 135 条候选关系，额外获得 42 条身份支持，涉及 15 个短轨迹起点。原证据不足的单次观测仍然全部未决。分层预算有助于覆盖异质任务，但原目标函数忽略了两次观测可以从辅助轨迹获益的机会。没有一种主方法同时满足原 10% 风险目标并减少人工事件。

## 评测边界

[VisDrone2019-MOT](https://github.com/VisDrone/VisDrone-Dataset) 的[训练包](https://huggingface.co/datasets/vanthanh/VisDrone2019-MOT/blob/main/VisDrone2019-MOT-train.zip)中排除节点 18、19 拍摄编号，从剩余 21 个合格编号按[预设](MULTIFRAME_PLAN.md)抽取 8 段。取完整原序列，在锁定前只提取原图及 ZIP 目录信息。分段读取，逐成员核对 CRC 和长度，完整包摘要沿用镜像提供值。17:02:43 提交预测和调度并推送后提取 8 份标注。原图和跟踪输出留在私有目录。对全部 16 张预测表、5 张排程表、1 张人工题单做独立重建，摘要一致。

- [来源统计](results/multiframe/sources.csv)共 2,248 帧、60,060 个有效参考框、36,013 个跟踪框、31,915 次一对一匹配。575 个断点中 566 个有候选，9 个缺候选仍计人工。1,688 条接续关系、35 对重叠，其中 22 对疑似重复。与此前 UAVDT 开发和节点 18 的 VisDrone 校准视频分离，沿用节点 19 所有模型参数。本次检验新视频迁移，目标数据集仍为 VisDrone。
- 自动评测使用新视频全部断点。定向人工试验在读取参考后构造，特意增加异车、偏移和疑似非车，试验样本比例不能估计总体错误率。事后回放旧视频单列。
- [主判据](MULTIFRAME_LOCK.md)不变。原严格身份判断沿用首尾五次至少三次同一 ID 的一对一匹配。风险为一减去严格确认同车占自动建议的比例，未决、异车、返回均未通过。要求非空选择、严格未通过 ≤10% 且人工少于固定两帧。保留原冲突保护、跳段损失、单边预测损失上限 20% 和逐视频平均上限 10%。不以追加证据改写原参考。所有身份与位置处理均只读回放。

## 一　多帧证据能增加多少覆盖

[补证程序](multiframe_reference.py)先沿用节点 19 向内扩窗至最多 15 次。对仍未判的短段，要求 2–4 次原观测每次均指向唯一参考和同一辅助轨迹，在原片段外还要紧接三帧由该辅助轨迹命中同一参考。排除比较另一端出现的帧、冲突和单帧孤证。较长的定位偏移段另查至少 5 次共同唯一支持。ByteTrack 与 SORT 共享检测源，扩展证据使用同一份参考。它们可用于诊断覆盖，不能承担独立真值的作用。

| 按较短片段观测数分组 | 关系 | 原可判定 | 旧扩窗后 | 新增同车 | 新增异车 | 仍未决 |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 262 | 0 | 0 | 0 | 0 | 262 |
| 2 | 135 | 0 | 0 | 8 | 34 | 93 |
| 3–4 | 202 | 101 | 105 | 0 | 0 | 97 |
| ≥5 | 1,089 | 670 | 755 | 0 | 0 | 334 |
| **合计** | **1,688** | **771** | **860** | **8** | **34** | **786** |

[分视频与长度](results/multiframe/enhancement.csv) · [独立端点计数](results/multiframe/short_endpoints.csv)。全体接续覆盖从 45.68% 到 50.95%，再到 **53.44%**。新方法增量 2.49 个百分点。两次观测层从 0 到 31.11%。49 个不同两次观测头段中 27 个两次均有位置命中，16 个自身满足外帧支持，15 个与另一端一起产生了新证据。42 条关系跨 5 段视频，其中 23 条集中于一段，不能按 42 个独立车辆计数。80 个单次观测头段中只有 41 个有位置命中，仍不足以推断跨帧身份。较长偏移段新增为零。重叠对的原覆盖为 4/35，沿用旧规则补到 11/35，本次外帧规则仅用于接续。

**交叉检查及其局限**

- [隐藏长段其余观测](results/multiframe/masked.csv)后，只给两次原观测及相邻辅助帧。用同一轨迹第 6–15 次至少三个一致匹配作时间上分离的核对。468 个端点可核对，243 个给出结论，未见分歧，225 个未给出。自然短段可能更难，不能将此结果当作 42 条新增关系零误差的证明。
- [节点 19 事后回放](results/multiframe/transfer.csv)中，206 条两次观测关系获得 55 条额外支持，含同车 16、异车 39，涉及 29 个头段。旧视频已经用于研究问题形成，未计入节点 20 独立验证。两次观测以外均无新增。

## 二　风险、校准和重叠融合

| 方法 | 自动 | 严格同车 | 未决 | 严格未通过 | 人工 |
|---|---:|---:|---:|---:|---:|
| 固定两帧 | 35 | 15 | 20 | 57.14% | 540 |
| 简单分数 | 75 | 39 | 36 | 48.00% | 500 |
| 节点 12 | 20 | 12 | 8 | 40.00% | 555 |
| 节点 13 | 19 | 12 | 7 | 36.84% | 556 |
| 节点 14 | 14 | 9 | 5 | 35.71% | 561 |
| 节点 15 路径 | 5 | 5 | 0 | 0/5 | 570 |
| 节点 16、17 无道路先验各自 | 6 | 2 | 4 | 66.67% | 569 |
| 节点 18 | 5 | 1 | 4 | 80.00% | 570 |
| 节点 19 三种校准各自 | 0 | 0 | 0 | 未定义 | 575 |

[41 个方法与诊断](results/multiframe/automatic.csv) · [逐视频](results/multiframe/by_video.csv) · [自动建议的补证缺口](results/multiframe/support.csv)。表中失败均为未决。固定两帧的 20 条、简单排序的 36 条未决均未获得扩展支持。节点 15 所选 5 条虽全同车，其中两条跳过中间片段，且多留 30 个事件给人工。历史等效时间列保留作兼容，不是本轮实测。

[严格同车 Brier](results/multiframe/calibration.csv)从节点 18 的 0.05904 降至直接校准 0.04817、分离模型 0.04395、加定位 0.04517。分离模型再度优于加定位版。[定位 Brier](results/multiframe/localization.csv)从 0.10262 降至 0.08212。加定位版可选边的[最低预测损失](results/multiframe/risk_floor.csv)为 0.14941，无法组成符合均值 0.10 的非空选择。整体校准改善没有带来自动放行。

[自适应融合](results/multiframe/fusion.csv)在 228 次共同出现中仅择框 2 次，均处于身份未决层。首批 18 对、76 个完整画面从 1,199 次匹配降到 1,198 次。全部取平均框损失 28 次，按连续性择框损失 19 次。[事后追查](results/multiframe/changed.csv)显示本次两次操作中，原框均指向不同检测却共享一个辅助匹配，框间 IoU 均至少 0.65。其中一次原本有两个不同参考身份。节点 19 的无损现象未复现。应保留两框并核对独立身份，不能仅以辅助轨迹相同授权删除。

## 三　分层人工调度

[全量比较](results/multiframe/workload.csv)有 1,688 条接续和 22 对疑似重叠。首轮任务池每个有候选断点只取加定位版首选，另加 22 对重叠，合计 588 项。按节点 19 的[真实逐页重问均价](results/reliability/observed/rates.csv)，接续每项约 5.017 秒，重叠每项约 2.945 秒。重叠均价仅有两次观测。所有未选项继续保留，首选池也不包含无候选的 9 个断点。

[分层优化](multiframe_freeze.py)为每项设二元选择变量。每个片段最多使用一次，各视频单独限制预算。按重叠、短段、弱定位、身份不确定、其余的顺序互斥归类，分别有 22、194、215、87 和 70 项。对前四层先最大化已满足的预留名额数，再在同样名额下最大化各项的严格事件不确定性加四分之一的可判定性加权条件方差，另加每项 0.001。预留规则及单价见[锁定说明](MULTIFRAME_LOCK.md)。10%、20%、30% 预算下分别完成 15/15、53/53、75/79 个[预留名额](results/multiframe/quotas.csv)，小样本视频部分名额向下取整为零。

| 20% 预算 | 查 / 延后 | 重叠 | 预计秒 | 严格同车 | 严格异车 | 未决 |
|---|---:|---:|---:|---:|---:|---:|
| 低分优先 | 114 / 474 | 4 | 563.70 | 1 | 16 | 97 |
| 严格风险优先 | 119 / 469 | 15 | 565.98 | 2 | 7 | 110 |
| 不确定性优先 | 114 / 474 | 4 | 563.70 | 70 | 9 | 35 |
| 条件方差加权 | 115 / 473 | 9 | 558.35 | 34 | 32 | 49 |
| 单位时间价值 | 117 / 471 | 12 | 562.16 | 35 | 30 | 52 |
| 分层整数规划 | 117 / 471 | 12 | 562.16 | 63 | 12 | 42 |

[六种方案](results/multiframe/allocation.csv) · [分层构成](results/multiframe/layers.csv)。严格可判定数最多的是不确定性优先。分层少覆盖 4 条严格可判定关系，多查 8 对重叠，覆盖异车多 3 条。若优先发现异车，条件方差加权找到 32 条。已知身份的可核验数不等于新增人工标签或省去的工时。

**不利结果与事后试算**　分层主方案查 16 条短段，但没有两次观测的候选。该层因原时间图限制，严格同车概率为零，按不确定性排序时处于劣势。另从跟踪输出中找到 32 个有辅助轨迹外帧延续的两次观测任务，事后加入独立名额。[同预算试算](results/multiframe/exploration.csv)仍用 117 项、562.164 秒，覆盖 14 条两次观测关系，从外帧获得 1 条同车和 4 条异车支持。但严格可核验从 75 降至 65，含补证总量从 81 降至 76。该方案适合定向补充研究样本，尚无总体增益证据。未改动主方案或放行规则。

## 四　复算

延续[节点 19 环境](RELIABILITY.md)。在 `risk_uav/cost_v2` 执行，使用全新私有目录及同级节点 13–19 缓存。原图处理使用前端的 PyTorch、OpenCV 和 YOLO 权重，评分用标准分析环境，查看无匹配图时须能导入前端的 OpenCV。原始 ZIP 的核对摘要、参考映射及序列列表见[数据入口](multiframe_source.py)。先处理图像，再封存无标签决策，之后提取参考。

```powershell
$b = $env:VISDRONE_NODE20_ROOT
python multiframe_source.py --zip "$env:VISDRONE_TRAIN_ZIP" --base "$b"
python multiframe_source.py --base "$b" --weights "$env:YOLO11S_WEIGHTS"
python -W error multiframe_freeze.py --base "$b"
python multiframe_source.py --zip "$env:VISDRONE_TRAIN_ZIP" --base "$b" --references
python -W error multiframe_eval.py --base "$b" --out "$b/results"
python -W error multiframe_diagnosis.py --base "$b" --out "$b/diagnosis"
python -W error multiframe_routing.py --base "$b" --out "$b/explore"
python -W error multiframe_trial.py --base "$b"
python -W error multiframe_trial.py --base "$b" --screen "$b/screen.txt"
python -W error multiframe_review.py --base "$b" --out "$b/node20-review.html"
python -W error -m unittest -v test_multiframe
```

[评分](multiframe_eval.py) · [历史回放](multiframe_diagnosis.py) · [事后分配](multiframe_routing.py) · [复核设计](MULTIFRAME_TRIAL.md) · [原答卷核验](multiframe_observed.py) · [测试](test_multiframe.py)。定向抽样另需私有图像筛查列表，重建须与封存摘要相同。公开测试可不设置私有路径。逐题信息、带图页面和原始数据不进入公开结果。
