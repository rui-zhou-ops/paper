# 补充 M　复算、复现与结果边界

[研究报告](NEST25.md) · [设计](NEST25_PLAN.md) · [理论](NEST25_THEORY.md) · [结果](results/nest25/)

## 公开复算

在仓库的 `risk_uav/cost_v2` 目录运行。前两条只用 Python 标准库，第三条使用下述研究环境。

```powershell
python -S -W error nest25_audit.py
python -S -W error -m unittest -v test_nest25.Math
python -W error -m unittest -v test_nest25
```

[公开核验](nest25_audit.py)检查历史对照、预算、整数逐量曲线、各批数量、选择进出、内外层训练人群、投影误差界、固定数量表、条件分母、消融、敏感性、目标临界值两侧名额和图。标准库测试 10 项，全部测试 15 项。[算法测试](test_nest25.py)用有理网格验证保序投影，150 个小图逐一穷举匹配求每个名额的精确阈值，100 组小表穷举跨段配额。另检验桥接反例、原本达标的并列匹配、条件样本、输入字段与隔离。构造例不进入开发评价。

公开文件没有逐边键、参考标记和预测，不能凭汇总重训模型、复原入选边或重新生成最小费用。图和表可复算不等于全流程可由公开资料独立重建。

## 授权开发环境

Windows，Python 3.13.5，NumPy 2.1.3，pandas 2.2.3，SciPy 1.15.3，scikit-learn 1.6.1。沿用 [K 环境](SCENE25_REPRO.md)。只需 K 的 `input/edges.csv`、`input/endpoints.csv` 和对应摘要。通过 [L 的输入函数](select25_fit.py)固定校验两表，不读取旧模型私有预测。开发名单来自 K 公开表，原配额来自历史开发汇总。输出选新目录，已存在的拟合、封存和报告目录会拒绝覆盖。

```powershell
$env:OMP_NUM_THREADS = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:PYTHONHASHSEED = "0"
$env:PYTHONPATH = (Resolve-Path "../../private_review/2026-12-23/node13/packages").Path
$k = "../../private_review/2026-12-24/k25"
$run = "../../private_review/2026-12-24/m25-reproduction"
python -W error nest25_fit.py --k $k --run $run
python -W error nest25_freeze.py --run $run
python -W error nest25_bound.py --run $run
python -W error nest25_eval.py --k $k --run $run
python -W error nest25_checkpoints.py --run $run
python -S -W error nest25_tables.py --report "$run/report"
python -S -W error nest25_plot.py --report "$run/report"
Copy-Item -LiteralPath "$run/bounds" -Destination "$run/report/bounds" -Recurse
Copy-Item -LiteralPath "$run/checks" -Destination "$run/report/checks" -Recurse
python -S -W error nest25_audit.py --report "$run/report"
```

本次 `fit/scores.csv` 的 SHA-256 为 `7a93e144d33da9a08826579165a5fb83a4ecbb812824ae8f30d6b4f42829b2d3`，`sealed/decisions.csv` 为 `a2b2c07095bde94681f99cf4e0985a17e0214f7abf477cfb174272343bcae95a`。软件版本差异可能引起浮点差异。仅公开 report 中的 17 张汇总表及 SVG，fit 与 sealed 均留本地。

## 计算程序

1. [拟合](nest25_fit.py)按候选等权。无 S 时共用 L 的 104 项输入，有 S 时共用 116 项。包含预先可得的车辆几何、外观、运动、定位、两端观测与竞争信息，S 增加 8 项整段摘要与 4 项相对量，适用于离线任务。批次、拍摄编号、轨迹编号、参考身份、未确认原因均不进特征。每种输入拟合五个任务，q 在所有边上预测双端可确认，y 和 p 在全体预测严格同车与直接支持，r 只在两端可确认者中预测严格同车，d 只在严格同车者中预测直接支持。两类方法共用 q，P 不另训。树参数见[执行前约定](NEST25_PLAN.md)。
2. 外留一批，三批训练。T 的逻辑校准使用各任务相应人群的单一折外 logit，概率裁至 [0.0000001, 0.9999999] 后转换，正则参数 0.25，最多 1,500 次迭代。以外留第 19 批为例，20 批的校准输入仅用 21、22 批训练，循环生成三批输入。额外的 CST 训练侧初选以 20 批为例，使用 21、22 训练，校准输入由 21 和 22 互相预测生成。该初选仅用于诊断。四轮训练有重叠，不把它们作独立重复。
3. [封存](nest25_freeze.py)只接收连接键、预测及公开开发名单。分别检查次序、概率乘积、拍摄批次及内层排除。逐段执行[整数匹配](nest25_core.py)。沿用 L 的代价表示，成功概率乘 $10^{15}$ 后四舍六入五成双取整，损失单位放大至 $10^{20}$。检验取整不改变 0.5 筛选。逐段最低费用由 [A 的费用曲线](capacity.py)计算，匹配由 [L 的交替路径](select25_opt.py)核对。零断点段单列，合并只加计数。
4. [结果核验](nest25_eval.py)在封存后连接严格参考，所有逐边键须相同。固定数量分析每段保持原配额，最大化概率和，费用并列沿用 L 确定性顺序。[派生表](nest25_tables.py)采用原预测去掉一个拍摄或批次，未重训。
5. [单层修正](nest25_bound.py)只读封存摘要核验后的 CST 分数与名单。固定图，整数端点、有理阈值，公开小数近似和 0%、25%、50%、75%、100% 五个位置的最优量。[事后交叉检查](nest25_checkpoints.py)另用最小费用曲线核对每个可达目标临界值两侧相邻的万分位，并将 P 的代价放回对应 A 的原图。上述诊断均不改变实验名单。

## 读表

- [summary](results/nest25/summary.csv)、[video](results/nest25/video.csv)、[curves](results/nest25/curves.csv) 分别是分批总计、按段结果和每个数量的成本。passes 仅用于对应行，合并不代替分批。风险分母为自动量。observed_loss 还计入跳段。
- [diagnostics](results/nest25/diagnostics.csv) 的 all、high、selected、anchor 表示全部、直接预测至少 0.90、各自放行、固定 AST 放行。该表与 [equal](results/nest25/equal.csv) 的 auto 指相应分析子集大小。inverted 为相邻任一边际次序违反，above_known 为直接分数超过双端分数。mean_three_se 是三边际平方误差和除以三倍样本量。
- [conditional](results/nest25/conditional.csv) 的 group、mean_all、max_all 和 above90 使用整个子集。n、positive、forecast、error2 只使用参考条件成立的样本。条件分母不同，不能用三个全体平均分的乘积冒充逐边联合平均值。[calibration](results/nest25/calibration.csv) 为折外逻辑校准参数，[transfer](results/nest25/transfer.csv) 为内外初选。
- [projection](results/nest25/projection.csv) 中 gain3、gain_direct 分别为投影前三项总平方误差、直接项平方误差减投影后对应值。move 为三个分数改动平方和。[changes](results/nest25/changes.csv) 中 old_direct 是换分前直接预测之和，其余预测列基于换分后模型。
- [analysis](results/nest25/analysis/) 含配对差、剔除诊断及按互斥事件分解的预测数量。[bounds](results/nest25/bounds/) 中 required 留空说明该层单独修正无解。[checks](results/nest25/checks/) 中 basis_points 为修正比例乘一万，graph 表的 same_graph 保留 A 原图仅替换代价。
