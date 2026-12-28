# 19J　把相同数学问题从不同术语下找出来

2026-12-28 北京时间。[19I 的核查](SPACE19I_SOURCES.md) · [本轮查询](space19j_search.py) · [DOI 记录](results/space19j/discovery.tsv) · [新命题](SPACE19J_GRID.md)

## 查了什么

将问题改写为带权离散一致逼近、保值子族、最稀疏对偶、固定背景的 Helly 数、图度量 Lipschitz 多面体、差分立方体的 Minkowski 和、带状算子局部化和连续选择。Crossref 12 组题名查询各 20 条，240 个不同 DOI。按小写并去除 doi.org 前缀，与第 18、19、19E、19F、19H、19I 的六张历史表对比，182 个未出现在六表中。该数是题录发现量，含大量低相关项，绝非精读数。排名随数据库而变。

另通过论文和出版社页面追查关键词与引文，包括 discrete Chebyshev linear constraints H-sets、minimal cardinality essential sets、Lipschitz polytope admissible graph、alternating saturated edges、Minkowski sum normal fans、lower norm localization tridiagonal、Lipschitz selection almost minimal、interval reachability dynamic programming。既有英文稿的 DOI 复核和本轮新增引文元数据核对与题名统计分开。下表区分核到公式、定理、摘要和仅查到历史背景。未逐篇取得订阅全文，未系统检索 MathSciNet、zbMATH、各语种离散逼近及最优控制资料。不能从未命中推出首创。

## 最可能被审稿人质疑的等价关系

1. **标量子问题已存在。** [Brannigan，SIAM 1985，摘要](https://epubs.siam.org/doi/10.1137/0722001) 涉及一般线性约束的离散 Chebyshev 逼近及 H-集。不能将接触集刻画本身据为新结论。更直接的是 [Durfee 等，WADS 2019，预印本第 2 页式 (1)](https://arxiv.org/pdf/1905.02149#page=2)。取横轴为时间，斜率区间为 $[-V,V]$，二阶差分的界按其定义取 $\pm c_j/h_j$，其中 $h_j$ 是后一个间隔。选中位置权重一，其余零。这样恰为给定集合 $S$ 的标量 $E(S)$。已改写相关工作，取消对标量建模和子问题算法的原创主张。原文快速判定不能直接给 $\max_y\min\{|S|:E(S)=E\}$。

2. **保值集与稀疏乘子是已有概念。** [Geng、Xie、Modarresi，预印本第 6 页定理 5](https://arxiv.org/pdf/1910.07672#page=6) 在非退化场景规划中联系最稀疏对偶与必要情景集，[正式版](https://doi.org/10.1109/TCNS.2021.3100404)。应区别单删必需、包含极小、基数最小。四点退化例有多个不同最少解。本文直接从严格可行性证明在指定子集上可取零外系数的充要条件，未假定每个最小集都唯一。[Müller 与 Regensburger](https://doi.org/10.3389/fgene.2016.00090) 讨论同符号分解与初等向量。秩和符号不变的消元属于现有工具，单列入射数上界的独创性风险较高。

3. **速度多面体本身有精确等价的图模型。** 在每个速度顶点和固定零点之间加长度 $V$ 的边，相邻速度之间加长度 $c_j$ 的边。速度可行当且仅当其在最短路度量下是固定零点的 1-Lipschitz 函数。[Gordon 与 Petrov，2017，第 3–5 页引理 1、定理 3](https://amj.math.stonybrook.edu/pdf-Springer-final/017-0063.pdf#page=4) 给出极多面体的紧边图、维数与给定有向边同取等的条件。他们的一般兼容性检验允许有额外紧边。这里要从速度经离散积分回到位置，考察位置证据 $\Delta^\top q$ 的非零数，并且只在指定差分行取等。严格条件和允许额外等号在七点例中给不同极值。不能仅用“图不一样”主张创新。尚应请熟悉 H-集或图多面体的同行检查是否可由更一般的对偶回路定理直接推出本稿的两向公式。

4. **多面体面运算也有先例。** [Mukhi、Loho、Abate，预印本定义 1 及注 1](https://arxiv.org/pdf/2503.23458#page=3)，[期刊版](https://doi.org/10.1109/TSG.2026.3659513) 中逐期与前缀约束、聚合和法扇公共细分与第二条核查路线相关。前缀限制和相邻速度差限制不可混写。我们把位移可行域写成 $D_hP+t\Delta[-1,1]^n$，用余维一面的法向直接求最坏点数，作为交叉检查。开区间传播本身也属常见技巧。新增算法的具体步骤在于删末跳变后微移前缀，证明两个来源不会留下区间空洞，故每层只需线性空间。尚无算法下界或最快性证明。

5. **局部到整体并非新概念。** [Hoffman 1979](https://doi.org/10.1111/j.1749-6632.1979.tb32803.x) 的约束和 Helly 背景见[综述](https://www.csun.edu/~ctoth/Handbook/chap4.pdf#page=13)，此处仅作历史定位。[Adiprasito 等](https://doi.org/10.1007/s00454-020-00172-5) 的近似 Helly 结论需要把到集合的距离转换为固定运动约束下的位置代价。[Fefferman、Shvartsman，定理 1.2](https://arxiv.org/pdf/1801.00325#page=3) 允许 Lipschitz 常数因子变化，[Shvartsman，半平面算法摘要](https://arxiv.org/abs/2503.19094v2) 的判断亦留有因子差。[Fefferman、Klartag](https://ems.press/content/serial-article-files/38271?nt=1#page=3) 已给连续 Whitney 延拓的近最优有限性反例。本文始终保留全部原运动行，误差只加在离散观测的最优半径上。这一差别需写进每个定理的适用范围。

6. **加窗阶数不能孤立主张原创。** [Lindner 与 Schmidt，第 2 页式 (3)–(4)](https://arxiv.org/pdf/1606.03941#page=2) 回顾带状算子的连续列局部化及三对角情形的倒数阶估计。该处为算子下范数，本文有行运动罚项及向量块范数之和。值得检验的内容是保留两上限时对偶抵消量 $H$、一致的窗口上界和即使任意选点也达到相同阶的例子。不能把旋转例平方倒数推广到全部平面轨迹。

7. **计算证书属于组合应用。** [凸优化教材第 5 章](https://web.stanford.edu/~boyd/cvxbook/)、[Krawczyk](https://doi.org/10.1007/BF02234767)、[Clarabel](https://doi.org/10.1007/s12532-026-00320-7) 是先例或工具。新应用是将局部活跃系统和完整严格延伸连到最小支撑唯一性，并保留不成功时的未知状态。已知参考开发样本只能说明该充分条件在这一批解析数据上的覆盖率。

## 投稿判断

[Mathematics 范围](https://www.mdpi.com/journal/mathematics/about) 含 Optimization and Control。按[作者说明](https://www.mdpi.com/journal/mathematics/instructions) 准备自由格式英文 Article 复审稿、可重编译源文件、图、补充核查程序、说明和投稿信草稿。主要论点建议依次为给定时间格的极值与算法、精确和近似的维度差异、可验证的实际例子。尚无外部数学审稿或正式优先权认定。若发现覆盖同一量词和固定约束的等价定理，应引用并降级相应贡献，不能只换符号。署名、贡献、授权、披露和重合情况须由真实作者核实。
