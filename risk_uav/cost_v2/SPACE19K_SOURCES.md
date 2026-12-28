# 19K 核心定理等价性复审

2026-12-28 北京时间。接续 [19J](SPACE19J_SOURCES.md)。此次按同一个数学命题能否由旧结论直接推出审阅，不把题名匹配数当原创性证据。公开来源通过网页、arXiv 全文检索和出版元数据复核。英文修订稿 20 个 DOI 另查 Crossref，元数据核对不等于全文审读。下面用条目给出检索线索、证据层级与差别。

## 定理 3 与命题 4

- 搜索 discrete Chebyshev linear constraints H-sets、restricted derivatives alternation、bounded second differences、essential sets、minimal infeasible subsystem、support subsample。**拟合模型已有直接先例。** [Brannigan 1985](https://doi.org/10.1137/0722001) 的出版摘要明确覆盖一般线性约束与 H 集，不要求 Haar 条件。未取得可核的完整正文，不能排除其中已有更强的专门推论。[Durfee 等](https://arxiv.org/pdf/1905.02149#page=2) 式 (1) 及相邻定义对标量给定子集可直接使用零一权和相应速度、斜率差限制，时间归一化可以吸收到逐行上下界。单个子集求值、给定误差下可行性、标量二阶约束模型均不作本稿创新。
- [Geng 等预印本](https://arxiv.org/pdf/1910.07672#page=6) 定理 5 在非退化条件下研究稀疏最优对偶与必要场景。本文依靠强对偶得到保值证书的部分属通用推论，不能仅以允许并列就认定创新。[Margellos 等](https://arxiv.org/pdf/1403.0950#page=3) 第 2 节的学习压缩还要求假设与整批标记一致。本题只保留最优值，不要求从支撑拟合出的每条路径保持全部原始约束的残差上界。场景保证及泛化误差不随之成立。
- 搜索 Lipschitz polytope tight directed graph、Kantorovich Rubinstein face、symmetric edge polytope、difference-bound matrices、alcoved polytopes。**给定跳变表的可行性有实质等价。** 将速度节点接到零节点，边长 $V$，相邻速度边长 $c_j$。取最短路度量。[Gordon 与 Petrov](https://amj.math.stonybrook.edu/pdf-Springer-final/017-0063.pdf#page=4) 引理 1 和定理 3 涉及分量数及指定有向边共同取等的循环条件。对任一固定符号表，把非选边及速度边都缩短同一足够小的正数。所选边必须仍为最短路，否则不可达原边长。再用其定理 3 检查取等。有限边严格余量的最小值保证反向也成立。这个归约包括严格情形，因此不能把检查某个固定表、用连通块描述面或式中的连续段求和条件单列为新理论。
- [D’Alì、Delucchi、Michałek](https://emis.de/ft/30576#page=8) 定理 11 转引的单位边图判据用饱和边连通确定对称边多面体的面法向。这里先对速度按正时间权求和，再对指定位置投影，残差立方体的法向没有零项才可能使每个位置必要。这一步把投影面维数变成块方程的秩。图上取等判定本身不给出投影后哪些位置集能成为唯一最小支撑。
- 打开 [Adzkiya 等](https://www.cs.ox.ac.uk/people/alessandro.abate/publications/cDA18.pdf#page=2) 第 II.B 节定义 1 核对含严格不等式及零节点的标准差分约束。递推某一固定序列的速度区间及最短路核验均有标准方法。值得送审的是对所有同计数交替非相邻表，由删除末次选中行、前段平移与反号得到区间包含，使两分支合并后仍可仅存端点。没有最优复杂度下界。
- 尚未在上述核对范围内找到同时涵盖正时间积分、指定位置集双向实现、最坏精确值及合并递推的现成结论。将图取等当黑箱仍需证明投影和构造两向。若日后找到相同投影的面分类，须重新评估定理 3，不能以道路场景或记号不同抗辩。

## 定理 8 与定理 10

- 搜索 selection finiteness sharp constant、shape fields、Whitney near-optimal、bounded acceleration discrete interpolation、approximate Helly。 [Fefferman、Shvartsman](https://arxiv.org/pdf/1801.00325#page=2) 定理 1.1 允许 Lipschitz 半范数乘因子。[Jiang、Luli、O’Neill](https://arxiv.org/pdf/2010.09827#page=2) 定理 1.2、1.3 涉及向量值光滑选择的有限性数，结论的范数界带常数。这个连续版本比单个速度上限更接近二阶模型，但连续函数范数与两项离散运动界并不相同。即便能嵌入，放大范数也不能直接推出在两界固定时只扩张观测球的损失。
- [Shvartsman 长版摘要](https://arxiv.org/abs/2503.19094v2) 对半平面返回 $3\lambda$ 级别选择或排除 $\lambda$，另核到[期刊版](https://doi.org/10.1016/j.jat.2025.106277)。[Fefferman 与 Klartag](https://ems.press/content/serial-article-files/38271?nt=1#page=3) 已有近最优连续延拓的有限性反例，故不主张首先发现局部与整体存在差距。[Braverman 等](https://arxiv.org/pdf/2209.01901#page=2) 讨论的聚类核心集对所有候选中心控制代价，本稿的子集只需逼近一次最优值，不能移用核心集的泛化含义。
- 搜索 lower norms banded operators、tridiagonal localization sine weights、discrete IMS localization、pseudospectral inclusion、finite sections。[Lindner 与 Schmidt](https://arxiv.org/pdf/1606.03941#page=2) 式 (2) 前后及 [Chandler-Wilde、Chonchaiya、Lindner](https://ems.press/content/serial-article-files/47828?nt=1#page=3) 第 1.1 节和[长文预印本](https://arxiv.org/pdf/2401.03984#page=37) 第 3 节用了局部截断、带宽和正弦型常数。分割权、三角函数、平方范数展开和离散谱估计本身已有大量先例。这里行惩罚必须精确可加，残差用逐点欧氏长度之和。分割后净质量的增加按位置在一次与二次估计间取小，需处理净质量为零和窗外贡献。$C_k<2$ 是该证明的具体改进，不能称最佳常数。
- 最值得保留的组合为固定两项运动上限下，任意一份具有统一抵消控制的最优证书推出平方倒数窗口损失，且一个有界平面族对所有真子集同时给出同阶下界。一般有界场地反例仍是一次倒数。现有查阅未给出直接相同量词的结论。旋转族的特定角度、均匀格和比例都要保留。未证明一般平面数据有相同下界或普遍具有抵消控制。

## 仍未消除的风险

未取得 Brannigan 正文，没有系统覆盖 MathSciNet、zbMATH、付费全文、非英文极值样条和带限差分控制的全部文献。检索无命中不能作全球首创证明。下一次应先核对这篇全文、向约束逼近及多面体方向同行核实投影等价性，再决定论文中各命题的定位。

[期刊范围](https://www.mdpi.com/journal/mathematics/about) 含优化与控制。[作者说明](https://www.mdpi.com/journal/mathematics/instructions) 接受自由格式初投，仍需真实作者资料、贡献、资助、利益冲突、伦理与数据声明、AI 用途及作者责任。公开材料能核验合成构造与汇总一致性。受限输入无法从公开包恢复，需向编辑如实说明。未投稿。
