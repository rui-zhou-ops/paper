# 19S　等价先例与主张界限

北京时间 2026-12-30。承接 [19O](SPACE19O_SOURCES.md)、[19Q](SPACE19Q_SOURCES.md) 和 [19R2](SPACE19R2_SOURCES.md)。本轮追问哪些结论在换元、固定活动行或选取权向量后已经成立。以下“未见”仅指核到的部分。既不依据题名判定首创，也不把符号差异当成实质差异。

## 与指定支撑的关系

1. [Durfee、Gao、Rao、Wild 原文第 2 页](https://arxiv.org/pdf/1905.02149#page=2) 给出加权最大误差、斜率及曲率界。其曲率是相邻斜率差除以后一个时距。取相应界 $\pm c_j/h_j$，保留点权一、其余零，即覆盖给定标量子集的拟合。可行性测试若按权除，省略点可用某保留点及速度界推出冗余区间。不能以保留所有时刻为由声称这个优化模型新颖。给定一个集合**求值**，与决定它能否对某组数据成为极小保值集，仍需不同论证。定理 3 的反向构造和命题 4 的最坏基数问题值得保留。
2. [Kamalov、Protasov 正式版定义 5.1、定理 5.2、注 5.4](https://journalofconvexanalysis.com/articles/jca34025/) 与 [arXiv v3 第 6 节定理 6](https://arxiv.org/pdf/2403.16330v3#page=16)。正式版用卷期年份 2027。带符号评价对等式约束的可行方向作正交投影，凸包含零是既有判据。注 5.4 还讨论凸不等式。依照 [19O 已记录的问题](SPACE19O_SOURCES.md)，只看紧行张成的线性空间会丢掉方向。取两点观测均零，候选为 $(-Vh/2,Vh/2)$，一条正向速度限制活跃。带符号评价向量 $-e_0,e_1$ 投影到平移直线后相反，候选对该等式确为最优，却非不等式最优，因为取零路径即可。因而若按纯线性投影来读不等式充分性，缺少符号限制。本文用非负乘子。这不反驳等式定理，也不对整篇文章作判断。
3. [Gordon 与 Petrov 原文引理 1](https://arxiv.org/pdf/1608.06848#page=4) 用连通分量计面维数，涉及对偶多面体。紧边给出的方向关系有先例。对速度的一维链加入零顶点，将速度界视为通往该点的边，取最短路闭包不改变可行集。证明不能直接把分量数代入投影后的秩。需再算带时间权的分段位移映射，排除零水平并从暴露面得到非相邻、交替及严格余量，且须反向构造观测。不能把一般图论部分列为新结论。

## 与窗口和评分的关系

- [Lindner 与 Schmidt 第 2 页](https://arxiv.org/pdf/1606.03941#page=2) 明确用短支撑向量近似下范数。[Chandler-Wilde、Chonchaiya、Lindner 原文 §3.2，第 35 页起](https://arxiv.org/pdf/2401.03984#page=35) 直接对权向量优化谱包含误差，使用平方和比值及特征值。不能主张首次使用带状结构、平移截断、正弦权或首次在局部化中优化权。本文分子按非负权精确拆分，分母是每个位置和每个平移的欧氏模之和。它与谱界的二次型不同。优化合计比值和挑一个最优平移也不同。[19S 的两族构造](SPACE19S_RATIO.md) 给出可核的数值与渐近分离，后者只在本例的缩步极限成立。未从上述段落得到相同运动约束下的锐奇偶常数或本例中的单片取等与合计退化。
- [2023 年的相关综述性论文](https://arxiv.org/pdf/2306.11138) 及[无界算子预印本](https://arxiv.org/pdf/2611.34335) 只按引言和问题作范围对比，未把后者视作已发表结果。不能据此排除更一般的算子估计。定理 12 还有一个值得直接检索的等价对象，即非负有限列与两点分布卷积后补零总变差的极小值。变差大于等于两倍峰值和等权取等属于基本事实，单列不算贡献。
- [Tominaga 原文第 114 页](https://files.ele-math.com/articles/mia-07-13.pdf#page=2) 中 Specht 比值已知。令比率参数为 $\exp(2t)$ 后取对数，得到 19R2 证明中的双曲函数式。此工具及 Hoeffding 估计、吸收边界递推均按已有方法引用。对本例可行斜率和常数的推论保留。没有把式（S14）的有限夹界写成精确有限最小值。

## 检索记录与未闭合项

检索包括作者、题名、DOI 及以下关键词组合。网页及 arXiv 另查带状局部化、极小 H 集、两点卷积和有限差分不等式。Crossref 和 OpenAlex 按下列四组分别申请前 20、10 项。第三组 Crossref 超时。其余返回 60+40 条，按统一小写 DOI 得 97 个不同 DOI，另两条缺 DOI。返回包含大量无关题录，只作发现用途。另查 10 条明确的 Crossref DOI 记录，即下述三条、Brannigan 1983、Tominaga、Kamalov 与 Protasov、Durfee 等、JST/514、Gordon 与 Petrov、Lindner 与 Schmidt。没有把这些数量相加当作全文阅读量。投稿要求按 [Mathematics 作者指南](https://www.mdpi.com/journal/mathematics/instructions) 核对，作者确认、数据与代码许可、生成式 AI 用途、重合及既往投稿仍待处理。

- Lipschitz second order shape constrained function fitting minimax
- discrete Chebyshev approximation constraints H sets Remez linear restrictions
- band operators localization lower norm sharp tridiagonal matrices error
- discrete convolution variation Bernoulli two point extremal discrete uniform distribution

[Chalmers 1976](https://doi.org/10.1090/S0002-9947-1976-0440868-7)、Brannigan [1981](https://doi.org/10.1093/imanum/1.2.169)、[1985](https://doi.org/10.1137/0722001) 的完整正文仍未核实。各自证据层级沿用 19R2。尤其 1985 的 H 集与一般线性限制并不因 Haar 条件而自然排除。后续应直接比对三带差分行、消去运动乘子后剩余的观察点、存在性量词和严格反构造。现有材料只允许谨慎提出问题特定贡献，无法宣称穷尽等价理论或确立优先权。
