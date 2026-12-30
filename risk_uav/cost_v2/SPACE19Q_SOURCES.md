# 19Q　等价理论排查与引用边界

2026-12-30 北京时间。按[原计划](SPACE19Q_PLAN.md)核对证明使用的工具和相近结论。接续 [19O](SPACE19O_SOURCES.md) 和 [19P](SPACE19P_SOURCES.md)。旧条目按当时的证据等级保留。所列检索线索并非全部新增正文引用。

## 从经典理论能得到什么

- [Laurent 1967 定理 3](https://www.numdam.org/item/M2AN_1967__1_5_81_0.pdf) 的归约沿用 19P。一般最优性和方向投影是已有工具。Chalmers 与 Taylor 1979 定理 4.1.3 也适用于标量。Brannigan [1983 年论文](https://doi.org/10.1016/0021-9045(83)90092-8) 中极小 H 集与正依赖的唯一性尤其接近。不能把消去系数前的证书或极小性本身列为创新。
- [Gordon 与 Petrov](https://arxiv.org/abs/1608.06848) 的 Lipschitz 多面体面结构给出连通分量与面维数的相关线索。速度上限可用固定零点的边表示，差上限是相邻边。连通块描述面方向有标准解释。19Q 需进一步在给定时距的分段积分投影后证明维数、排除零水平、给出严格见证并反向构造所有超集。须比较这些步骤是否已有直接推论。这里没有套用一般位置假设下的面数公式。
- [Krivulin 2020](https://www.mdpi.com/2227-7390/8/12/2210) 的摘要与问题设定给定离散数据后按参数消元求解。单次求值与给定索引能否成为某组观测的全部必要位置，量词不同。该差别不足以证明后者新颖。
- [带状矩阵谱包围](https://arxiv.org/pdf/2306.11138)和[一类无界算子的局部化](https://arxiv.org/pdf/2611.34335)按摘要、引言与研究对象比对。以短支撑向量和窗口获取局部信息有先例。这里比较的是所有平移共用一列权、向量范数求和、允许同一最优面上择证书的分拆超额。还需比较有限长奇偶系数、取等运动构造及随网格变化的一致假设。没有完成对两文所有推论的排除。

## 19Q 补充证明直接依赖的工具

- [双吸收边界随机游走的期望时长，§3.3](https://mpaldridge.github.io/math2750/S03-gamblers-ruin.html)。向右概率取 $(1-\beta)/2$，两端吸收，期望时长的一半恰满足[此处测试函数](SPACE19Q_DENSE.md)的递推。正文材料直接代入检验，不主张方程或其解新颖。
- Wassily Hoeffding，[Probability Inequalities for Sums of Bounded Random Variables](https://doi.org/10.1080/01621459.1963.10500830)，JASA 58 (301)，1963，13–30。[原文印刷页 22，式 (4.13)–(4.16)](https://userpages.cs.umbc.edu/lomonaco/f08/643/hwk643/Hoeffding.pdf#page=10) 用二阶导上界得到伯努利对数矩估计。19Q 使用同一估计并给出推导，无需引入随机观测假设。
- 需独立核查的环节为对全部内部位置先求和、把最优乘子斜率化为小漂移、保留两个外部下标以便用零和减去半个界、和三角权上界配对。这给出特定反例在自由共同权下的极限。并未证明其是首个用此法求得的常数。

## 仍有实质缺口

对 [Chalmers 1976](https://doi.org/10.1090/S0002-9947-1976-0440868-7)、Brannigan [1981](https://doi.org/10.1093/imanum/1.2.169) 与 [1985](https://doi.org/10.1137/0722001) 回查书目信息、摘要及可访问版本，未能取得可核正文。前者涉及带线性限制的 Remez 交换，后两者涉及离散受限严格逼近及一般线性限制的 H 集刻画。逐项核查应追问是否已在三列非零行、路径差分或带状约束下完成消元，是否同时处理存在性、反向构造和严格余量。仅有目标或记号不同不能排除等价。

补充检索覆盖 discrete restricted Chebyshev approximation、minimal H-sets、linear constraints、bounded second differences、convolution variation、localization of band operators 等词组及作者题名。Crossref 四组返回各取前 15 条，共 60 个不同 DOI，含大量不同问题，作为题录筛查。另用出版方、公开原文和网页检索。OpenAlex 关键词请求受到限流。未把 60 条计作全文核查，也未将检索不命中写成优先权证据。
