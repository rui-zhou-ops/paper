# 补充 N　复现、证书和公开边界

[结果](EVID25.md) · [执行前设计](EVID25_PLAN.md) · [数学附录](EVID25_THEORY.md) · [汇总目录](results/evid25/)

## 仅使用公开仓库

从 `risk_uav/cost_v2` 目录运行。前两条使用标准库，第三条另需研究环境。三条均不训练模型、不打开任何研究原始材料。

```powershell
python -S -W error evid25_audit.py
python -S -W error -m unittest -v test_evid25.Math
python -W error -m unittest -v test_evid25.Study
```

[核验程序](evid25_audit.py)逐项检查历史基准、实际结果分解、视频与批次合计、整数费用曲线和最大可行数量、训练侧分层及权重、名单增减、高分分组和配对、阈值穿越、预测界、事后卷积与独立排序界之间的关系，再生成派生表与 SVG 内容作比对。程序显示通过联合目标的配置与批次列表，本次为空。

[测试](test_evid25.py)共 13 项。标准库 7 项覆盖有理数投影不等式、路径过线、反例、100 个小图的上下界以及 120 个小图的条件最优值穷举。另 6 项覆盖 120 个小例的费用排序穷举、卷积、排序偏移、配对数量失衡、禁止输入字段与端点相对量。构造例仅检验算法，不进入研究统计。

公开表允许复算汇总、比较界和检查端点不等式。逐边图、真值、名单及预测没有发布，仅凭汇总无法重新证明最小费用曲线来自哪些边，也不能从头重训。SHA-256 用于核对文件版本，不能单独证明分析时间顺序或数据正确性。

## 在原授权开发环境重建

Windows，Python 3.13.5、NumPy 2.1.3、pandas 2.2.3、SciPy 1.15.3、scikit-learn 1.6.1，沿用 [K 的环境](SCENE25_REPRO.md)。`select25_fit.source` 固定核对 K 的 `input/edges.csv`、`input/endpoints.csv` 和配套摘要。输入只含原有开发批次。特征白名单排除参考结果和身份有效性字段，身份原因只用于结果核对。`evid25_eval.inputs` 在封存之后才加载 [M](NEST25_REPRO.md) 的 `fit/scores.csv` 和 `sealed/decisions.csv` 及配套摘要，用于构造固定集合。此次直接复用这两份已有产物，不需要重做 M。

以下是授权复现说明。本次研究各模型只运行一轮，以下示例另取未使用的输出目录，原目录不覆盖。只发布 `report` 内的表和图。

```powershell
$env:OMP_NUM_THREADS = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:PYTHONHASHSEED = "0"
$env:PYTHONPATH = (Resolve-Path "../../private_review/2026-12-23/node13/packages").Path
$k = "../../private_review/2026-12-24/k25"
$m = "../../private_review/2026-12-24/m25"
$run = "../../private_review/2026-12-24/n25-reproduction"
if (Test-Path -LiteralPath $run) { throw "Choose a fresh directory" }
python -W error evid25_fit.py --k $k --run $run
python -W error evid25_freeze.py --run $run
python -W error evid25_eval.py --k $k --m $m --run $run
python -W error evid25_bias.py --k $k --m $m --run $run
python -W error evid25_bound.py --run $run
python -W error evid25_menu.py --run $run
python -W error evid25_oracle.py --k $k --run $run
python -W error evid25_credit.py --k $k --run $run
python -S -W error evid25_tables.py --report "$run/report"
python -S -W error evid25_plot.py --report "$run/report"
python -S -W error evid25_audit.py --report "$run/report"
```

本地文件 SHA-256 如下。不同版本和平台可能产生浮点差异。

| 文件 | SHA-256 |
|---|---|
| `fit/scores.csv` | `73aae790ee6c8c459797f3b1d76802650fd14292e1bc3f2789316873af9c85f2` |
| `fit/latent.csv` | `9490f5674f65b405abd1b3f81c91dcdbc8fb23bd41502aa688faa946dc65f24b` |
| `sealed/decisions.csv` | `b0b8de2512dbd253ca0dcd3187d65ee86869a3814aa980c4ab3cca963fa0ba98` |

## 模型、顺序及字段

- [拟合](evid25_fit.py)按 104 项和 140 项两套输入分别缓存 6 个两批训练集和 4 个三批训练集，每套每个训练集三项边际，共 60 次新基础拟合。不同开关共享这些预测。树模型与 M 的参数不同，使用 120 轮、学习率 0.06、最多 10 叶、最小叶 16、L2 为 4、无早停、种子 2514。
- E 用 `REL` 十项的端点分位量和差异，另用 `score`、`motion_error`、`T_worst` 的两种竞争差。R 用 C、Y、D、截到 [−1,2] 的较小边缘量、较低第三高定位质量、较小唯一支持数除以 5、较小密度、两侧度数的对数、`log1p(m_near)`。训练侧标准差下限 0.05。边缘和弱定位阈值分别为 0.25 和 0.5。W 使用原始折外误差，R 后进行 [三项投影](evid25_core.py)。
- [封存](evid25_freeze.py)只收键、分数和公开名册。[正式评价](evid25_eval.py)与[分组分析](evid25_bias.py)再读开发参考结果。同视频和同断点只比较直接与非直接正负对，差值绝对值不超过 $10^{-10}$ 计半分，无配对留空。
- [正权界](evid25_bound.py)和[逐边选择界](evid25_menu.py)只读封存产物及名册。[条件最少失败](evid25_oracle.py)和[严格通过容量](evid25_credit.py)使用开发真值，只能事后分析。后两者与极端取最大分数的试算均未进入正式方案选择。

## 24 张公开 CSV 和一幅图

| 目录 | 文件名（省略 .csv） | 口径 |
|---|---|---|
| [根目录](results/evid25/) | summary、video、curves | 分批和逐段放行、逐量最小费用，整数单位为 $10^{-20}$ |
| 同上 | diagnostics、ranking、equal、changes | 固定范围、配对、去除预算的同量排序和进出，signed 为预计减观测的**数量**，转成率需除以组大小 |
| 同上 | weights、rankers | 内层误差、权重、适用数和排序系数，held 为外层留出批次 |
| [bias](results/evid25/bias/) | sources、strata、cross | 缺证端点出现次数、分层和分数×名单。high 是最终高分，raw_high 用 R 与投影前的 D，budget_in 为低于 0.9 仍入选 |
| [bounds](results/evid25/bounds/) | envelope、certificates、crossings | 单组正权图界、逐量费用、两道阈值穿越。repriced 固定等权图只改费用 |
| [menu](results/evid25/menu/) | menu、endpoints | 四套原分数及逐边任选的上下界，各最大可行量和下一名额。下一费用为空表示图上无此大小匹配 |
| [posthoc](results/evid25/posthoc/) | oracle、batch、extreme | 视频条件最少失败、分批卷积、逐边最高分按原流程试算。attainable_in_relaxation 只表示放宽问题满足两项要求 |
| [credit](results/evid25/credit/) | credit | 放开互斥等约束的排序界、预算余额与下一增量 |
| [analysis](results/evid25/analysis/) | factorial、influence、limits | [组合差分和去组汇总](evid25_tables.py)，差分取开启减关闭，去组不重训，limits 报预测容量和实际严格约束的事后上界 |

[生成图的代码](evid25_plot.py)从分批表与事后卷积表生成[总览图](results/evid25/overview.svg)。原始人工回答、计时、视频帧、逐边键、参考标记和逐边预测均不在发布范围。
