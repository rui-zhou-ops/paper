# 补充 L　复现、输入隔离与表格口径

[执行前约定](SELECT25_PLAN.md) · [开发报告](SELECT25.md) · [理论与反例](SELECT25_THEORY.md) · [公开结果](results/select25/)

## 公开复算

在 `risk_uav/cost_v2` 下执行。前两条仅需 Python 3.12 以上标准库。

```powershell
python -S -W error select25_audit.py
python -S -W error -m unittest -v test_select25.Exact
python -W error -m unittest -v test_select25
```

[公开核验](select25_audit.py)检查历史对照、分批数量和严格判据，使用公开价格曲线重新优化各段量、检查对偶与条件下界顺序、复算各批容量、验证集合进出、位移不变性、消融、敏感性及图。公开曲线不含逐边位置、标签或预测。无法仅靠聚合表复原匹配见证、拟合模型和从单条记录生成的条件最小值。最后一条还需要本地研究环境。

[16 项测试](test_select25.py)包含 10 项标准库精确计算及反例和 6 项分层、输入、分解及空样本测试。覆盖全部 512 种三乘三二分图边集，100 组联合匹配小图、100 组四视频配额小表的独立穷举对照。构造数据只用于算法测试，未进入任何开发评价。

## 有授权的开发缓存

环境沿用 [K](SCENE25_REPRO.md)，Windows、Python 3.13.5、NumPy 2.1.3、SciPy 1.15.3、pandas 2.2.3、scikit-learn 1.6.1、OpenCV 4.12.0。本次只读 K 的 `input/edges.csv` 和 `input/endpoints.csv` 生成模型输入，评估时才读 K 的 `pred/scores.csv`。读取前核对 K 三项 SHA-256。旧方法结果直接查归档。无需重算 K，无需答卷、个人计时或视频帧。下面是复现命令，输出必须使用新位置以防覆盖。

```powershell
$env:OMP_NUM_THREADS = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:PYTHONHASHSEED = "0"
$env:PYTHONPATH = (Resolve-Path "../../private_review/2026-12-23/node13/packages").Path
$k = "../../private_review/2026-12-24/k25"
$run = "../../private_review/2026-12-24/l25-reproduction"
python -W error select25_fit.py --k $k --out "$run/fit"
python -W error select25_freeze.py --run $run
python -W error select25_eval.py --k $k --run $run
python -W error select25_rank.py --k $k --run $run
python -W error select25_joint.py --run $run
python -W error select25_diagnose.py --k $k --run $run
python -S -W error select25_plot.py --report "$run/report"
python -S -W error select25_audit.py --report "$run/report"
```

同环境本次 `fit/scores.csv` 摘要为 `289d14ac939dd7ab25d23610fa1bbad488cfd349687aa435f2f06c966b1ce1d4`，`sealed/decisions.csv` 为 `c5e1d4ddffed1e31de8a99b06a3fad61b28cfa2e4e9d2f2b1f0f7ef41001683d`。不同版本可能产生浮点差异。`fit` 和 `sealed` 保留本地，仅公开 `report` 的汇总。

## 三层按批隔离

[拟合脚本](select25_fit.py)缓存四个单批、六个双批和四个三批的基模型组合。以第 19 批外留为例：

1. 在 20、21、22 批拟合基模型，给 19 批预测。初始逻辑校准所需的训练输入分别用其余两批交叉生成。例如 20 批的校准输入来自 21、22 批拟合的树。
2. 为拟合选择后校准器，还需要训练侧未见本批答案的初选。例如 20 批由 21、22 批拟合的树预测，逻辑校准器的训练输入由 21、22 互相单批预测生成。此过程不使用 19、20 的标签。对 20 初选结束后，才使用其直接支持标记作为后校准的监督。对 21、22 相同处理。
3. 三批训练侧的初选集合联合拟合后校准，应用于 19 的全部合格边，再做一次完整筛选。其他外层留出轮次同理。不同外层共用相同训练子集的基模型缓存，输入索引逐批核验。不同折外层预测不能拼起来再训练。整个开发阶段已知历史结果，不是新的独立验证。

## 分数和决策细节

- 用旧端尾部和新端头部的原始观测量，按拍摄编号、轨迹编号、方向连接。严格未确认来源字段只作标记核对。两种直接支持树的基础输入为 J 的原 44 项及 R、T 共 62 项，K 的五项居中轨迹、两端各 15 项观测和七项组合量，共 104 项。组合量为较近边界、较低定位质量、较小观测密度、两端 ByteTrack 一致次数较小值、入度、出度及速度差。场景树额外使用 K 八项整段摘要和边界、定位质量、大小与密度相对场景的四项差，共 116 项。整段摘要适用于离线工作。双端确认树用 48 个观测及候选特征，以双端有稳定身份为正例，异车但双端可确认也属正例。
- 三种树均为直方图梯度提升，110 轮、7 叶、学习率 0.065、叶至少 18 个样本、L2 为 3、种子 2512，关闭早停。按边等权。树概率截至 $[10^{-7},1-10^{-7}]$ 后转为 logit。每种直接支持树与确认树的折外 logit 一同进入直接支持逻辑校准。确认分数用确认树和基础直接支持树的折外 logit 校准。三项逻辑回归 `C=0.25`，最多 1,500 次迭代，未在留出批调参。
- R、S 是两项校准后 logit 的段内中心化变化、视频平均变化。`RS` 是含场景模型，`base` 是无新增场景模型。K 的分解单独基于旧 EAM 和 ESAM，诊断表 `K_base` 指 EAM，`K_RS` 指 ESAM。不可与原 K 的 `base` 混淆。
- P 使用初选训练边拟合带单位平方惩罚的残差。设计项依次为常数、$z-2$ 截至 $[-3,3]$、$3(q-0.9)$、同断点其他直接预测概率之和截至 $[0,1]$、较近边界小于 0.25 倍尺度标志。只改截距的 RSI 是附加对照。`calibrators.csv` 中的 `held` 表示外留批，行内系数只由训练侧产生。
- [封存程序](select25_freeze.py)不接收 K 私有目录，从公开历史表只取原开发名单、断点数和固定数量。输入只允许批次、连接键和预测。原图 $p\ge0.5$，两条连续子边均达到 0.5 时排除跨段直连。以直接失败损失计价，概率取至小数点后 15 位，用 $10^{20}$ 整数单位核验。无额外筛查逐段取最大数量。G 在每个留出批上加最小未确认预测损失筛查，H 用实际确定匹配对应的预测总损失。四批分别优化后只合并计数，零断点视频保留。
- [同量排序](select25_rank.py)使用全部合格边和端点互斥，取消概率门槛、桥接及预测预算。配额 `orig`、`fixed` 来自原数量优先及固定两帧各视频自动量。分别最大化概率总和与 logit 总和。后者用各段最大 logit 减各边 logit，放大 $10^9$ 后取整。K 的等量概率目标已归档，L 只新增 K 的 logit 诊断。同段、同断点 AUC 分别合并组内直接支持与非直接支持的所有正负对，差绝对值不超过 $10^{-10}$ 按半对计。不同视频的样本规模并不相等。
- [标签连接](select25_eval.py)在封存后进行。`calibration.csv` 的 Brier 和十等宽箱 ECE 以直接支持作目标。`transitions.csv` 将高分线固定为 0.90。`strata.csv` 按近边界、较弱第三高定位质量低于 0.5、同断点多候选、双端确认预测低于 0.9 各自分层，不能相加。`diagnostics/coherence.csv` 记录 $p>q$ 次数及正向差额总和。全因子反差与剔除诊断复用 K 的统计口径，两个附加对照不进入主效应。事后对偶、同一匹配条件最小值、概率次序倒置和分数越线分解仅用于解释，不向拟合反馈。
