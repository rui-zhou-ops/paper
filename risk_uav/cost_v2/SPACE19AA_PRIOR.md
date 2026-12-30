# 19AA-B　最近先例能推出哪些结论

北京时间 2026-12-30。接续 [19Z 的比对](SPACE19Z_SOURCES.md)，本轮只用公开题名和一般学术关键词查询。检索词包括 relative Hoffman constant、polyhedral weak sharp minima、separable Fenchel–Young duality gap、primal-dual error identities、weighted second-order shape constraints、reverse Chebyshev approximation、smoothest discrete average 及 Brannigan 两文题名。以下是核实范围内的判断，不构成穷尽检索或优先权证明。

## 1　误差界和对偶分解

- [Hoffman 的原定理](https://nvlpubs.nist.gov/nistpubs/jres/049/4/V49.N04.A05.pdf#page=1)、[Burke 与 Ferris 推论 3.6](https://sites.math.washington.edu/~burke/papers/reprints/19-WSM-burke-ferris.pdf#page=12) 按既有理论处理。给正部引入上图变量，并以最优值作额外不等式，可直接获得固定问题的一般误差控制。不能将这种存在性计为贡献。
- Peña、Vera、Zuluaga，[预印本摘要及第 1 节](https://arxiv.org/pdf/1905.02894#page=1)，[正式出版](https://doi.org/10.1007/s10107-020-01473-6)，稿内 [84]。其相对 Hoffman 常数容许可行域中事先固定某些约束，并能讨论最小的统一常数，因而仅仅强调单纯形约束或追求最优常数仍不足以和先例区分。对固定 $L,\beta$ 可将原始可行性纳入参考多面体，对费用上界取右端。所测距离却是到相交多面体的距离。本文度量为负部相对给定函数且逐格扣除带宽后的偏差。即使偏差为零，权也未必最优。取 $K$ 严格大于已有保证所需的常数，最优集是概率单纯形相对内部的非空紧凸子集，并非整个单纯形。在其相对边界点的任意邻域均有非最优可行点。连续性保证这些点仍在放宽后的带内。本文的系数不是该线性系统的最佳 Hoffman 常数。
- Bach，[作者版本第 276 页式 (8.3)](https://www.di.ens.fr/~fbach/2200000039-Bach-Vol6-MAL-039.pdf#page=136)，[正式出版](https://doi.org/10.1561/2200000039)，稿内 [85]。分离目标的对偶差可分成非负项。本文 $r_+-\gamma r$ 就是正部函数和区间 $[0,1]$ 示性函数的 Fenchel–Young 差。用一个对偶最优解控制不同原可行解的费用也属标准原理。这里没有把轨迹问题认作次模问题。另一背景为 [Bartels 与 Kaltenbach 的变分误差表示](https://arxiv.org/abs/2307.04022)，本轮只用其摘要确认方向。
- 回查一般原理后，仍须计算本构造的两处角行、同一组活动系数在每列的已选和未选权、漂移依赖及端列逆矩阵的列和，才能从费用读出 [负部轮廓误差](SPACE19AA_GAP.md) 和 [端点修正](SPACE19AA_EDGE.md)。未在上述查见条文中见到这一同模型、同量纲和同参数范围的完整结论。一般分位数和正部最小化已有[文献 81 定理 10](https://sites.math.washington.edu/~rtr/papers/rtr187-CVaR2.pdf#page=14)，也不列为创新。两项新增正式书目已对照 Crossref 出版元数据。

## 2　定理 3 的逆向构造

- [Durfee 等人的第 2 页](https://arxiv.org/pdf/1905.02149#page=2)允许非负权，明确包含零。第一、二阶差分的分母与后一步时长相符。因此预定保留坐标、求受限标量拟合值直接归入它的模型。不能从这个区别声称更一般的拟合算法。
- [Gordon 与 Petrov 第 4 页定理 3](https://arxiv.org/pdf/1608.06848#page=4)涉及指定紧边包含在可容许图内。指定外边同时严格松弛，要对未列边统一留余量。若未留余量，只取单跳且 $c=2V$，两个速度必同时贴速度界，故仅仅能取等并不够。[一般投影](https://www.andrew.cmu.edu/user/gc0v/webpub/ExtFor-Feb2010.pdf#page=10)和[冗余行反例](SPACE19Z_CHECKS.md)同样说明不能用一条满支撑组合代替整个刻面检验。
- [Hoffmann 与 Reinhardt 1994 年预印本第 1、5 页](https://www.researchgate.net/profile/Armin-Hoffmann-2/publication/2709775_On_Reverse_Chebyshev_Approximation_Problems/links/5492ceef0cf209fc7e9f8101/On-Reverse-Chebyshev-Approximation-Problems.pdf#page=5)的 reverse 问题固定误差范围、寻找最大定义域。其定理 2.2 涉及给定最优交替点的离散化。论文参考文献 [1] 为 Golstejn，不能因题名和搜索结果邻近误作 Brannigan 的施引证据。[Krivulin 的离散消元问题第 2 节](https://www.mdpi.com/2227-7390/8/12/2210)求给定离散线性拟合的最优参数。两者均不足以直接认定已给出指定下标成为极小观测支撑的路径判据。
- [Brannigan 1981 出版页](https://academic.oup.com/imajna/article-abstract/1/2/169/720135)此次直连未成功，查询可见题录与摘要片段。[1985 年摘要](https://epubs.siam.org/doi/abs/10.1137/0722001)说明考虑非 Haar 的线性约束与 H 集。沿用原有证据等级，未取得可查全文。保守假定固定数据的完整刻画已经存在，不声称率先发现固定数据证书。
- 对平滑核继续使用 [Kravitz 与 Steinerberger](https://doi.org/10.1112/blms.12543) 的已有对照。三角核相同不保证范数、接触修正或允许的乘子相同。没有因未检出完全相同的先例而扩大贡献。

审定意见为保留可逐步核实的路径判据、反向构造、最大规模递推和特定目标的费用界。若后续原文覆盖相同量词及约束，应据实调整贡献归属。
