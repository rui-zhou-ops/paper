# 19H-D　逐项复核最接近的结果

2026-12-28 北京时间。接续 [19B](SPACE19_SOURCES.md)、[19E](SPACE19E_SOURCES.md)、[19F](SPACE19F_SOURCES.md)。这次按精确取等、最少约束、全点反例和可验证求解查缺口。下列是内部原文或摘要对读，无外部审稿和优先权鉴定。

## 检索和局限

- [Crossref 脚本](space19h_search.py) 列出 12 个查询，各取前 20 项，[公开命中表](results/space19h/discovery.tsv) 记录序号、DOI 和重复标识。240 条记录共 239 个 DOI。相对 18、19B、19E、19F 的四张候选表，189 个 DOI 未出现过。这个数包括低相关和无关项，排除重复 DOI 也不会自动合并不同版本。没有把它当成精读篇数。
- 网页和 arXiv 学术检索另查 `sharp finiteness principle Lipschitz selections constant 1`、`second order shape constrained fitting`、`convex uniform approximation three points`、`essential sets sparsest dual solution`、`smallest MUS minimal hitting set`、`gap safe sphere`、`d-intervals`、`vector valued minimax bounded second differences`、`Whitney extension minimal Lipschitz 1-field` 等。按命题回原文，摘要级条目另标。OpenAlex 曾限流，不用其结果做覆盖率统计。未系统覆盖 MathSciNet、zbMATH、付费全文或非英文全部文献，经典最优控制和向量逼近的引用链仍需专人复查。

## 结论对照

1. **最小保值集合和稀疏乘子。** [Geng、Xie、Modarresi，第 5 定理及备注 3–4](https://arxiv.org/pdf/1910.07672#page=6) 在场景优化中讨论不可删约束、最稀疏最优对偶及非退化性。文中的强对偶补零论证与[本文第 2 节](SPACE19H_MATH.md)高度相关。本项目直接证明给定 $S$ 保值的充要条件，不假定所有最优对偶有相同支撑。把充要条件写成非负系数可行性、删点试验、用乘子排序提议，均不宜作为独立首创。
2. **标量拟合。** [Durfee、Gao、Rao、Wild，定义 1.1 和定理 1.2](https://arxiv.org/pdf/1905.02149#page=4) 含一、二阶差分区间和正比例因子。非等距标量速度差可乘一个边长化到该形式。其线性判定和加性近似算法已经覆盖重要特例。二维欧氏球不能拆成两次标量判定。求值也不等同于求最少保值约束及其最短包络。
3. **三接触点。** [Zwick，Best Approximation by Convex Functions，1987，摘要及页面](https://www.researchgate.net/publication/260555565_Best_Approximation_by_Convex_Functions) 的连续标量凸逼近已有线性段上的三点交替条件，[DOI](https://doi.org/10.2307/2322845)。19G 单向凸特例应联系该传统。19H 的限定问题为不同时间步下向量二阶差分球，速度严格松弛时，检验三点是否足够等价于检验解析下界。该证明由两矩平衡及帐篷积分短推得，宜作结构引理。速度活跃反例限制了外推。
4. **有限性。** [Fefferman–Shvartsman，定理 1.1 起](https://arxiv.org/pdf/1801.00325#page=2) 的选择结论允许 Lipschitz 半范数按因子变化。[Fefferman、Israel、Luli](https://arxiv.org/pdf/1511.04804#page=2) 的光滑选择问题涉及连续函数空间与整体范数控制。[Le Gruyer、Phan，摘要](https://arxiv.org/abs/1402.4276) 讨论一阶场的最小 Lipschitz 延伸。这里原格二阶约束不等价于给出连续轨迹及其导数。不能略去离散和连续问题之间的转换证明。
5. **反例的先例。** [Fefferman–Klartag，猜想 1.2 及第 425 页反例](https://ems.press/content/serial-article-files/38271?nt=1#page=3) 已否定若干连续二维自变量 $C^2$ 几乎最小范数的统一有限性。不能把“局部不保证整体近优”笼统列为发现。H-A2 是一维原时间、二维输出、固定运动上限、固定位置场地、误差半径可变。用四个旋转方向证明精确需要全部 $n$ 点，并由原始扰动和对偶重赋权把 $E-P_{n-1}$ 两侧夹至 $n^{-2}$。这是本阶段最值得进一步检验的命题。只说明这一族，不替代 19A 的最坏支撑数量界。
6. **近似 Helly。** [Adiprasito、Bárány、Mustafa、Terpai，定理 1.2](https://arxiv.org/pdf/1806.08725#page=2) 在统一球和小族有交条件下控制点到各凸集的距离。把运动集并入每一个位置集合后，可将所得共同近似点投影到运动集，再以三角不等式控制残差，但须跟踪全轨迹空间中共同球的半径及 $1/\sqrt k$。这不自动给固定场地支撑数量 $O(1/\eta)$。论文应保留尺度比较。
7. **组合证据。** [Ignatiev 等，命题 1](https://alexeyignatiev.github.io/assets/pdf/iplms-cp15-preprint.pdf#page=2) 已有不可满足子集和修正子集的命中对偶。[Aharoni、Kaiser、Zerbib，摘要](https://arxiv.org/abs/1402.2064) 研究多区间刺穿与匹配。以固定半径的运动行为背景约束，残差球为可选约束，按必要点、区间、单调性分支属于这些思路的应用。19H 的价值在有序几何、精确误差证据与真实运行成本的结合，不宜声称提出通用最小冲突算法。
8. **间隙定位。** [Ndiaye 等，定理 6](https://arxiv.org/pdf/1611.05780#page=6) 以梯度光滑等条件构造安全对偶球。本项目在运动约束下的原始路径可以不唯一。逐行以球弦径控制所有限制最优路径，再按时间插值并保守验证接缝。二者共享间隙控制思想，具体对象与证明条件有别。逐行范数估计本身也属标准不等式。

**论文取舍。** 主线仍以 [19A 修正证明](SPACE19_SUPPORT.md)、[场地条件](SPACE19_FIELD.md) 和 [19G 复审](SPACE19G_REVIEW.md) 为准。用 H-A2 区分精确保值与允许误差的增长规律，用 H-A1 和包络证据解释实算。快速证明和附档冲突作验证。尚未核实有无经等价变换直接覆盖 H-A2 的向量逼近或离散最优控制先例。投稿前需独立证明复核、相邻定理的等价性比对、说明数据可用性和复现实验入口，不能据检索空白承诺原创或录用。
