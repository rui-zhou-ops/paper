# 19Z　等价理论与优先权核查

北京时间 2026-12-30。沿用 [19X 原始引文比对](SPACE19X_SOURCES.md)与 [19Y 投影和分位理论核查](SPACE19Y_SOURCES.md)。本次主要检索 polyhedral error bound、weak sharp minima、quantile loss、projection cone、discrete second differences、shape-constrained fitting、smoothest average 及早期两文原题名。只用公开问题词检索。下列“能推出”均限定于实际查见的条文或明确列出的初等推论。

## 1　最接近本次费用误差界的两条经典结果

- Hoffman (1952)，[NIST 原文第 2 节主定理](https://nvlpubs.nist.gov/nistpubs/jres/049/4/V49.N04.A05.pdf#page=1)，[DOI](https://doi.org/10.6028/jres.049.027)，稿内 [82]。对于一个相容的线性不等式系统，用正部违约量控制到可行集的距离。可引入每项正部的上图变量，再加费用最优值不等式。其余各行均满足时，违约仅有费用超额。该路线本身没有给出本题随 $L,\beta$ 变化时所需的统一量级。
- Burke 与 Ferris (1993)，[作者原文第 12–13 页定理 3.5 和推论 3.6](https://sites.math.washington.edu/~burke/papers/reprints/19-WSM-burke-ferris.pdf#page=12)，[DOI](https://doi.org/10.1137/0331063)，稿内 [83]。对有解的线性规划及适当的多面体凸函数给出弱尖锐极小性质。固定 $L,\beta$，把概率单纯形的示性函数加到原目标就是这种情形。因此存在常数使解集距离受费用差线性控制，这个事实按已有结果处理。以上两文均经出版元数据核对。
- 对本题，任选最近最优权，运用 $T_\beta$ 及负部的 Lipschitz 性可把上述距离界传给源，常数仍随问题变。两篇文献的指定条文没有直接给出本构造的显式主形状、$O_B(\beta^2/L^2)$ 每格容许量、带外偏差的统一系数或端点取等。反过来，(Z1) 允许一条非零宽度的误差带，只控制负部轮廓。不能把它称为原线性规划的最优 Hoffman 常数、权重距离界或所有参数下的弱尖锐常数。
- [81] [Rockafellar 与 Uryasev 定理 10](https://sites.math.washington.edu/~rtr/papers/rtr187-CVaR2.pdf#page=14) 给普通固定阈值的分位原理。[有限最大值的次梯度法则](https://web.stanford.edu/class/ee364b/lectures/subgradients_notes.pdf)也属于标准工具。[19Z 的另一条证明](SPACE19Z_TESTS.md)自证其所用的活动梯度结论。主要待复核部分是移动 $D$ 与归一化的损耗、端行数量、计数平局及接触项。

## 2　定理 3 的最强已有解释

- [扩展表述综述第 10 页定理 4.1](https://www.andrew.cmu.edu/user/gc0v/webpub/ExtFor-Feb2010.pdf#page=10) 给投影锥极射线的外部描述。[Balas 与 Oosten](https://doi.org/10.1016/S0166-218X(98)00096-1) 讨论投影维数。不能把每条生成不等式当成刻面，见[冗余满支撑行反例](SPACE19Z_CHECKS.md)。
- [Gordon 与 Petrov 预印本第 4 页定理 3](https://arxiv.org/pdf/1608.06848#page=4) 讨论指定紧边的可容许性。给未指定边预留统一正余量再做区间传播，可以导出严格跳表可行性检验。已知某组边可以同时取等，不等于找到了全部可能的极小观测集。
- [Durfee 等人预印本第 2 页及定理 1.4](https://arxiv.org/pdf/1905.02149#page=2) 的权重容许零，有一阶和二阶差分限制。因此固定保留集合时的标量拟合可归入已有模型。稿内已引用此文。附加的逆问题要求判定哪些下标可同时不可缺少，并优化这些集合的规模。
- [Kravitz 与 Steinerberger](https://doi.org/10.1112/blms.12543) 对照继续沿用。相同三角核的出现不能证明两项目标相同。已有傅里叶或平滑研究需要逐项核对范数、正部与接触项、乘子和零延拓，不以核的外形判断优先权。
- 复查 [Brannigan 1981](https://academic.oup.com/imajna/article-abstract/1/2/169/720135) 和 [1985](https://epubs.siam.org/doi/abs/10.1137/0722001) 及后续题录，仍未取得可核全文。保留原有直接摘要与二次施引的证据等级。未见足以认定完整等价的条文，也没有证明不存在早期等价结果。

## 3　可以和不可以声称什么

可陈述在指定路径模型内证明了判据、构造及算法，以及在特定密集网格中证明了显式误差带和端点例子。一般投影、极小依赖、分位数、固定问题的线性误差控制均不单列为创新。进一步的先例若给出同一模型上的同一结论，应修改贡献归属，保留可复核推导。
