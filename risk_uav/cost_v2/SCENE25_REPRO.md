# 补充 K　实现与复核说明

[执行前约定](SCENE25_PLAN.md) · [开发报告](SCENE25.md) · [数学推导](SCENE25_THEORY.md) · [公开汇总](results/scene25/)

## 公开复算

在 `risk_uav/cost_v2` 运行。前两条只需 Python 3.12 以上标准库，第三条需下述研究环境。

```powershell
python -S -W error scene25_audit.py
python -S -W error -m unittest -v test_scene25.Allocation
python -W error -m unittest -v test_scene25
```

[复核程序](scene25_audit.py)检查历史对照、数量、原风险定义、零放行、预测预算、逐段与合并一致性，重算价格曲线到分配的映射、各组压力配置、联合目标、转移与修正前沿、因子对比、固定预测剔除诊断及图。公开表支持从聚合曲线向后复算。不能仅凭这些表重建原始匹配、逐边身份或拟合模型。

[12 项测试](test_scene25.py)含 7 项标准库数学检查及 5 项本地特征、权重和输入隔离检查。分配与穷举比对使用 125 组小曲线、3 个偏差值。双目标算法与固定种子的 40 个小型有限表穷举对比。测试构造只检查数学性质，不计入开发样本，也不代替人工判断。

## 授权本地环境

本轮 Windows、Python 3.13.5、NumPy 2.1.3、SciPy 1.15.3、pandas 2.2.3、scikit-learn 1.6.1、OpenCV 4.12.0。复用 J 的 Python 环境和[历史依赖](MOTION25_REPRO.md)。`$root` 是含节点 19–22 原目录的本地开发根，`$j` 是 J 的特征及预测缓存根。此处的 `$run` 须是新建输出位置。上游要求原训练集标记、检测及跟踪文本和已锁定的开发表。没有把节点 24、25 的图像、标签、盲审或作答文件列为输入。

```powershell
$env:OMP_NUM_THREADS = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:PYTHONHASHSEED = "0"
$root = "../../private_review/2026-12-23"
$j = "../../private_review/2026-12-24/j25"
$run = "../../private_review/2026-12-24/k25-reproduction"
$env:PYTHONPATH = (Resolve-Path "$root/node13/packages").Path
python -W error scene25_evidence.py --root $root --j $j --out "$run/input"
python -W error scene25_fit.py --src "$run/input" --out "$run/pred"
python -W error scene25_eval.py --root $root --j $j --cache $run --out "$run/report"
python -W error scene25_allocate.py --cache $run --report "$run/report"
python -W error scene25_joint.py --cache $run --report "$run/report"
python -W error scene25_diagnose.py --report "$run/report"
python -W error scene25_pareto.py --report "$run/report"
python -W error scene25_plot.py --report "$run/report"
python -S -W error scene25_audit.py --report "$run/report"
```

这些是复现入口，本次没有二次训练旧方法。开发数据加载器沿用 `cohorts`，其参数中的 `node23` 只用于定位父目录，读取 19–22。逐边输入、量化前的预测、冻结布尔掩码及端点表均留在本地。只发布 `report` 下的聚合表和图。逐段编号沿用已有公开数据标识。相同环境生成的本地 SHA-256 摘要如下，跨平台浮点或版本差异可能改变最后几位和并列决策。

| 文件 | 摘要 |
|---|---|
| J evidence/features.csv | `151743fa13736ba19429c05c402100a5006f1ebc57c963f481e8eac7381fbf94` |
| J pred/scores.csv | `aa616be752c6f836f906811baac420f645793085812cd93e4c773facca83b7fd` |
| K input/endpoints.csv | `1fbe791a710ed57f6aca2f103a2c7d4683fd897c638d7c311a8acfc6efe52981` |
| K input/edges.csv | `13d44eee82c4756e0da7cc05839400a48cca3ab5d13dfbb9f05b2b362d7dbdf6` |
| K pred/scores.csv | `c29dd88358e39c30a66c808cffff1608824d55aaaff3fcf60d5d22c75ba425b3` |

## 观测与标记

[特征程序](scene25_evidence.py)校验原 SORT、ByteTrack 文本摘要和参考校验值。对长度至少三次的轨迹，首尾各取离缺口最近的至多五次真实观测。端点键为拍摄编号、轨迹编号和首尾方向。原一对一匹配以 IoU 0.5 为门槛，非空身份至少三次且只有同一个编号方可确认。逐条核对 5,510 个严格参考结果。各端点按以下顺序唯一分组。

1. 有多个已分配的身份记 `mixed`，即使总次数不足三次也先归此类。
2. 单一身份至少三次为 `ok`。
3. 其余若至少三次有任意有效参考框 IoU ≥0.5，记 `assignment`。只说明可能的重叠没有形成足够一对一匹配。
4. 其余若至少三次达到 0.3，记 `below50`。该低值只用于描述几何接近程度。
5. 其余有正重叠记 `sparse`，完全没有正重叠记 `disjoint`。后者包括没有适用参考框的情形。

`endpoints.csv` 的 `all` 含未用于合格连接的轨迹端点。`used` 只统计被引用的不同端点。`causes.csv` 的前端、后端、双端三列互斥，最后五列按“至少有一端属于该原因”统计，允许交叠。参考身份、匹配数、这些分组和逐段错误率均不作预测特征。

## 四个开关和拟合

[训练代码](scene25_fit.py)将四批依次整体留出。跨批拍摄编号互斥。内层用余下三批中的两批拟合，在第三批上生成校准输入。外层用三批重拟合基模型，在留出批生成最终分数。缓存六个二批组合和四个三批组合。J 已有 `scene_RT` 等分数仅在**评价阶段**读入，避免把其他留出轮次所见的标签带回当前校准器。沿用锁定的历史特征，开发研究已见过原结果。

- 基底使用原 44 个量与 J 的 R、T 共 62 个输入。直接支持树对同一断点的每个合格候选赋予候选数倒数的权重，再归一到平均一。训练目标是同车且没有跳过中间同车段。两种树均为直方图梯度提升，100 轮、学习率 0.075、最多 9 叶、叶至少 15 个样本、L2 为 2、种子 2201，关闭早停。
- E 对训练视频全部符合长度的首尾端点各计一次，预测端点身份能否确认。16 个输入为方向、对数尺度、锚点中心归一坐标两维、边界距离、宽高比、尺度波动、单位尺度速度、全轨长度变换、观测密度、次数、检测第三高 IoU、ByteTrack 第三高 IoU、同一 ByteTrack 编号获匹配次数最大值、历史定位质量第三高预测及平均检测 IoU。两端的预测和较小值经 logit 输入校准层。
- S 增加八项无标签整段摘要，依次为端点对数尺度中位数、边界距离小于 0.25 倍尺度的比例、平均对数尺度波动、不足三次的轨迹占比、定位质量第三高预测均值、ByteTrack 第三高重叠均值、观测密度均值及绝对对数宽高比的中位数。使用完整录像，只适用于离线复接。原有八项校准背景量在所有配置中保留。
- A 在训练侧按视频对这八项摘要计算总体标准差，零标准差用 1 替换。目标 $v$ 和训练段 $s$ 的标准化平方差的维度平均记为 $d_{sv}^2$。训练段有 $n_s$ 个合格候选，单条校准样本权重正比于 $(0.1+0.9\exp(-d_{sv}^2/2))/n_s$，归一到均值一。每个目标视频单独估计校准器。无 A 时每边等权，附加 `equal_ESM` 仅用 $1/n_s$。S 关闭时 A 仍需摘要计算距离。
- M 查询两段之间严格居中的所有 SORT 轨迹，要求首末时刻都在开区间内。用两端中心的时间线性插值，取居中段首末中心偏差的较大值，除以两端面积平方根的几何均值。新五项为总条数、长度至少三次的条数、其中偏差不超过一倍尺度的条数、全体与长度至少三次两组的最小偏差，后两者截到 5，空集取 5。M 加在直接支持树上，未使用中间段真实身份。
- 对概率截至 $[10^{-5},1-10^{-5}]$ 后取 logit。按相同权重标准化，分别拟合严格同车及直接支持两个逻辑回归，`C=0.2`、迭代上限 2,000，输出取小。预定主方案为 ESAM。样本权重均衡会改变学习分布，不提供外推保证。

## 选择和评价

[放行](scene25_eval.py)沿用 J 决策器。只传编号、时间、轨迹跨度和概率。按 $p\ge0.5$ 筛选，若存在两条子边都达到 0.5 的桥接路径则去掉跨越边。逐段数量优先、同量总损失最小，按 $10^{-15}$ 四舍五入精度映射到 $10^{20}$ 的整数单位，模型浮点解再用整数费用曲线核对。未通过计未确认、异车和旧编号返回，跳段单列。`vs_fixed` 为自动量减固定两帧自动量，正值才表示少留人工。等量排序仅保留合格边和出入互斥，按旧逐段数量取尽可能多，取消概率门槛、桥接与预测预算，只作诊断。

`calibration.csv` 评价直接支持，`reliability.csv` 评价不同端点的确认。Brier 为平方误差均值，ECE 用十个等宽箱的绝对校准差按样本数加权，AUC 只在两类均存在时定义。空区间或零自动时无相应比率。`high` 为分数至少 0.9，`mid` 为 0.5 至不足 0.9。检测和跟踪 IoU 是排序参照，没有概率含义。因子主效应取 8 对开关差的平均，二阶效应取 4 个差中差的平均，额外等权臂不混入。剔除只从固定决策中减去相应计数，不重训。除预定主要比较外，相关系数、至少 50 边的子集、精确转移前沿与误差下界分解均为事后诊断。
