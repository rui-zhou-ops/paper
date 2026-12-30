# 19AB-C　等价理论复查与贡献边界

北京时间 2026-12-30。接续 [19AA 文献记录](SPACE19AA_PRIOR.md)。本轮用公开来源复查定理 3、12、16 和本次端点计算。查询包括 constrained discrete Chebyshev H-sets、second-order shape constraints、smoothest average convolution、minimum maximal atom Bernoulli convolution、almost convex functions、martingale absorption bounded span、complementary slackness、relative Hoffman constant 和 inverse tridiagonal Toeplitz。以下标出所见条文以及仍不能排除的重合。没有上传未刊稿。

## 定理 3　哪些坐标可同时不可缺少

- Brannigan [1981 摘要](https://academic.oup.com/imajna/article-abstract/1/2/169/720135)涉及有秩亏或病态矩阵时的约束交换法，[1985 摘要](https://epubs.siam.org/doi/abs/10.1137/0722001)明确涉及非 Haar 的一般线性约束和 H 集刻画。仍未取得可核全文。继续作最不利假定，给定数据的证书及极小性均为经典结果。不声称其原文排除了指定下标问题。
- [Durfee 等第 2 页](https://www.wild-inter.net/publications/durfee-gao-rao-wild-2019.pdf#page=2)的非负权允许取零，故把保留集权设为 1，其余设为 0 即覆盖给定标量子集的目标。这里指模型包含，不能据此承诺每个实现正确处理除零。
- [Gordon 和 Petrov 第 4 页定理 3](https://arxiv.org/pdf/1608.06848#page=4)使用指定紧边的包含关系。检验紧边能出现，仍需额外验证其他边严格松弛。取 $c_1=2V$ 时差分取等强制两速度贴边，第三个位置可成为冗余。见补充 S1。
- [Kamalov 和 Protasov 第 5 节](https://journalofconvexanalysis.com/articles/jca34025/)定理 5.2 考虑给定等式，注 5.4 涉及不等式。若只投影到活动等式的零空间就忽略单侧法向方向，两点零观测、速度取正界的例子已排除这种直接套用。没有据此断言其定理 5.2 错误。
- 保留的判据为固定网格、先给下标、再问是否存在数据使这些位置成为极小精确支撑。删去两端后，内下标须是可严格实现的交替非相邻跳变。还须证明逆向构造和最大规模递推。一般投影、法向分解及线性可行性不列为新理论。

## 定理 12　相同系数能否由卷积结果直接得到

[Kravitz 和 Steinerberger 第 2–3 页定理 1、2](https://arxiv.org/pdf/2007.13700#page=2)给对称平均核的二范数算子界，二阶情形另有 Fourier 符号条件。令奇数 $k=2n+1$。其一阶数值 $2/(2n+1)$ 与本稿非对称最优值 $2/(k+1)$ 不同。可直接解释这种差异，本文在投影后对长 $k+1$ 的 $p_s=u\theta_s+(1-u)\theta_{s-1}$ 取含外端点的总变差，且要对 $u$ 优化。固定原核居中二范数与此目标不同。奇数情形下 $p$ 均匀时的变差界是基本事实。

偶数长度还须满足二点滤波的分解约束。例如 $k=2$ 时，若 $p$ 三点均匀，则 $1+x+x^2$ 能分成两个实线性因子，与判别式 $-3$ 矛盾。对称极值、非对称几何和、可实现的四点等号例须分别核对。对 $u$ 超出 $[0,1]$ 的情况不能把 $p$ 当概率分布。未检出可直接替代整个有限长结论的条文。

## 定理 16　与一般 Bellman 或近凸包络的关系

[Dilworth、Howard 和 Roberts 的原文首页](https://people.math.sc.edu/howard/Reprints/almostfcn.pdf#page=1)用事先给定的权重族，在凸域中取点。本文允许的两端由下标跨度限制。例如等距格上 $L=2$ 时 $(1,2,3)$ 的中点弦允许，$(0,2,4)$ 的中点弦不允许，二者具有相同权重甚至同一中心。仅限定插值比例无法区分。非等距时限制物理距离与限制下标也有差别。

一般随机最短路、条件期望和鞅递推均可覆盖值函数原理。赌博问题的终点胜率也不能直接替代最小期望步数，参见 [Rosenthal 与 Schwartz 的问题设定](https://www.probability.ca/jeff/ftpdir/bold.pdf#page=1)。本文还需把值函数实现为合规轨迹并核证中央锐余项与等号情形。在等距 $L=4,m=6$ 时，考察中心的 $K-J=1/4$ 即可排除普遍零余项。没有主张首次给出 Bellman 方程或一般近凸理论。

## S8.9　对偶差、端列和误差界

- [线性规划互补松弛](https://courses.csail.mit.edu/6.854/19/Notes/n12-duality.html)直接给出 (AB1)。即使不使用 19AA 的活动梯度，仍属标准理论。[Peña、Vera、Zuluaga 第 1 页](https://arxiv.org/pdf/1905.02894#page=1)的参考多面体容许预置约束。本稿的带外量不测到最优权集合的距离，不能把系数 4 解释为通常的最优 Hoffman 常数。
- 三对角求逆有通式。[Sugimoto 2012 第 465 页](https://files.ele-math.com/articles/oam-06-30.pdf#page=1)列出 Usmani 公式。[Dow 2003](https://journal.austms.org.au/ojs/index.php/ANZIAMJ/article/download/493/357#page=1)还讨论带状 Toeplitz 与边界变化。本轮在稿中增加 [86]，其题名、作者、页码与 DOI 同 Crossref，卷号 6 见原刊首页。公式 (AB4) 可由二阶齐次递推直接验证，无新求逆算法。
- 仍需具体计算的是两处端列已选和未选权、带宽扣除的分母、端列一范数以及漂移反射。这些步骤共同给出 (AB6)。没有在所查来源中发现相同目标、归一化和量词的完整公式。此判断不具有穷尽性。

复核入口为 [单纯形对偶](SPACE19AB_LP.md) 与 [端列计算](SPACE19AB_EDGE.md)。如新原文已有等价结果，按原文修订优先权和贡献范围。
