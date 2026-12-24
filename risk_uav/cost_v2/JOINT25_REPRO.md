# 补充 I 复现说明

[研究结果](JOINT25.md) · [数学附录及证明](JOINT25_THEORY.md) · [结果目录](results/joint25/)

从 `4af546c` 所含历史数据开始，所有命令在 `risk_uav/cost_v2` 下执行。原始严格标记与封存分数只读。Python 3.13.5，主求解和公开核算只使用标准库。图使用 Matplotlib，本地历史文本读取沿用项目环境。新文件由脚本另建，已有输出目录会触发停止。

## 1　只用公开材料

```powershell
python -W error joint25_audit.py
python -W error joint25_residual.py
python -W error -m unittest -v test_joint25
python -W error joint25_plot.py --out rerun/25i-figure
```

前三条不写研究结果。最后一条可选，须指向尚不存在的目录。公开核算从每段非支配表开始，核对分段预测总损失与预算、整体失败数、两类目标、历史容量端点、原固定数量解及全体整数名额。另核对各批 23 项主分析配置和 41 个历史自动策略的行数，并对固定两帧、简单排序、最大数量与主方案的原自动数和严格未通过数进行比对。其余对照沿用历史文件，没有重跑。公开汇总无法还原逐边拓扑、可行解的全部端点或原始严格身份。

## 2　持有原封存文本时的独立核对

设置 `CAPACITY_LOCAL_ROOT` 为既有 `node24` 和 `node25` 两个封存目录的共同上级。沿用[补充 A 的只读入口](capacity_build.py)核对 roster、spans、calibrated 和 SORT 文本的 SHA-256，以及既有参考文本长度、CRC 与清单。只取这 13 个已揭盲编号的预测与跟踪文本、参考标注文本。没有读取视频帧、人工答卷或个人计时。没有执行训练、检测、跟踪或历史分配。逐层核对边数、严格及直接支持数，保留无候选和零断点视频。

```powershell
python -W error joint25_local.py --base "$env:CAPACITY_LOCAL_ROOT"
python -W error joint25_residual.py --base "$env:CAPACITY_LOCAL_ROOT"
```

这两条默认比对逐字段结果。若要在新目录保留一份，可分别附加 `--new rerun/25i-local` 及 `--new rerun/25i-floor`，按以上顺序执行。敏感性程序读取已发布主表核对零下限解。每个新目录只能写入一次。归档数值采用 `capacity.UNIT = 10**20`，等号按整数判定。临界值用精确分数，百分数仅显示。

## 3　程序分工与公开表的证据范围

- [joint25.py](joint25.py) 实现极大匹配、扩展松弛、名额递推、固定保留集及三次标量费用优化。[joint25_tree.py](joint25_tree.py) 以占用状态独立处理森林，未使用极大匹配划分。
- [joint25_local.py](joint25_local.py) 生成局部最优值、两批目标构造和指定集合的名额表。两种算法共享同一图和标记以及最终的支配判断。另有直接穷举检验，不能代替独立视频验证。
- [joint25_audit.py](joint25_audit.py) 用已发布局部表核算全批结果。[joint25_residual.py](joint25_residual.py) 按合并排序和部分降损模型另算全部指定档位。[joint25_plot.py](joint25_plot.py) 使用该表绘图。

| 公开文件 | 解释 |
|---|---|
| [graphs.csv](results/joint25/graphs.csv) | 每段边数、叶边数、极大匹配个数、最大匹配大小、树递推末态数及两套局部数量表是否相同。空图有一个空的极大匹配 |
| [local.csv](results/joint25/local.csv) | 3,598 行。`joint` 是冻结图精确表，`relaxed` 忽略能否补足但保留严格名额，`eligible_lb` 为全部合格图分两类放松得到的下界。`t,j,d` 为数量、所需名额和最少改动。前沿外的行可能被支配或超过整批最大名额 |
| [witness.csv](results/joint25/witness.csv) | 78 行逐目标和逐段构造汇总。`lower_j` 是下界状态所需名额，`kept_fail` 与 `fill_fail` 为实际构造中原价及改动部分的未通过数。保留损失和与预算均为整数刻度。端点互斥仅能在本地独立核对 |
| [retention.csv](results/joint25/retention.csv) | 602 行，固定每段目标和指定保留集，列出每个能达到的精确未通过数及最少漏掉的指定边数。`old_counts` 从原数量重建最低原价集合，`relaxed` 为本轮松弛解的一个具体集合 |
| [repair.csv](results/joint25/repair.csv) | 8 种保留集合，含指定集内未通过数、三次流优化计算的 $m,h,z$ 和原风险名额下的最少漏边数 |
| [quotas.csv](results/joint25/quotas.csv) | 925 行，独立合并局部保留表并与公式逐个比对。名额从 0 到该批目标，空白为不可行，仅第 $\lfloor T/10\rfloor$ 档对应原风险 |
| [frontier.csv](results/joint25/frontier.csv) | 431 行严格可行的正数量。`gap` 为冻结图联合数减扩展松弛数，`at_least` 和 `first_best` 表示至少该数量的最少改动及首次达到位置。`eligible_lb` 只是下界 |
| [goals.csv](results/joint25/goals.csv) | 两批、三档、两层共 12 行，下界和可行构造相等。`manual_saved` 为目标对应的断点数差，不计作已实测节省 |
| [comparison.csv](results/joint25/comparison.csv) | 分开记录最低原价代表集、锁定逐段数量及改动数、只锁定逐段数量、完全重选四种情形 |
| [sensitivity/states.csv](results/joint25/sensitivity/states.csv) | 固定合并前的局部决策表，保留各档不同时被支配的点。`c_num/c_den` 对应刻度单位的临界值，`d0,d1,d5,d10` 为各残余损失下限的改动数，可能由不同的局部匹配实现 |
| [sensitivity/summary.csv](results/joint25/sensitivity/summary.csv) | 恰取六档目标。`critical_num/critical_den` 是单位区间内的临界值。`critical_pct` 是百分数 |
| [PNG](results/joint25/figure/minimum.png) · [SVG](results/joint25/figure/minimum.svg) | 可由敏感性汇总重绘，左右面板纵轴量程不同 |

## 4　验证覆盖

[11 项测试](test_joint25.py)包括以下核对。

- 对每条边允许不存在，或在两类标记与三档费用中选择，穷举全部 $7^4=2401$ 个两侧各两个顶点的实例，直接枚举所选和原价保留子集。对每个数量和名额上限核对外层精确值和松弛值。
- 对两侧分别有二、三个顶点的 $3^6=729$ 个有无及标记实例，遍历所有指定叶边子匹配、合法目标与名额，逐一与定理 3 对照。
- 检查内部边、带环图保护、固定数量与至少目标的差异、两倍损失及三段累计取等、局部正损失但全局差为零。
- 对四条边、六档损失的 $6^4=1296$ 个费用组合核对部分降损与临界点。另对有冲突的五条边穷举 32 种标记，同时枚举选择和改动，检查各档与临界点的相邻刻度。
- 从汇总表重建前沿与敏感性结果，测试程序故意扰动**内存副本**的预算以确认核验能发现异常。不修改历史表。

这些图是数学反例和程序测试，没有构造或模拟人的答案。没有以已知标记指导真实放行。原始人工结果、历史失败和独立验证结论全部保留。
