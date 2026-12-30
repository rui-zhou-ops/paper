# 19Y　已有结果与本轮推导的分界

北京时间 2026-12-30。沿用 [19X 逐篇反向追踪](SPACE19X_SOURCES.md)。本轮按新增证明的具体步骤查一般投影、紧边及正部最小化，区分原文、二次引述、题录和独立推论。无私有观测参与检索。

## 1　定理 3 的一般部分

- Balas 与 Oosten (1998)，[On the dimension of projected polyhedra](https://www.sciencedirect.com/science/article/pii/S0166218X98000961)，[Crossref](https://api.crossref.org/works/10.1016/S0166-218X(98)00096-1)。出版页摘要明确涉及投影维数、面何时投影为面及刻面。[后续投影文献第 2.1 定理](https://www3.diism.unisi.it/~agnetis/projlift.pdf#page=6) 给消元维数公式。没有把后者的定理号归给原文。稿件 [80] 只作一般投影背景，实际使用的直积与秩结论在文中自证。
- [Gordon 与 Petrov，预印本第 4 页定理 3](https://arxiv.org/pdf/1608.06848#page=4) 把有向紧边的可容许性与存在对应 Lipschitz 函数联系起来。版本差异以预印本页码标识。已知边相等、其余可松的条件与还需所有其余行严格松弛有差异。通过缩短未指定边并逐项核对最短路可以连接两者。该步骤尚未决定哪些边恰好对应投影观测的内部下标。
- [Gleeson 与 Ryan](https://doi.org/10.1287/ijoc.2.1.61) 的替代多面体和 [Thiran 与 Thiry](https://link.springer.com/article/10.1007/BF01400176) 的极小 H 集仍作为先例。投影到观测后需要再极小化。更直接地，满维多面体的指定极小支撑存在性等价于坐标投影中存在所有分量非零的刻面法向，见[逐步证明](SPACE19Y_GRID.md)。一般部分仅用分离、法锥和相对内点，不主张方法首创。
- 检索使用 projected polyhedra facet rank、polyhedral Chebyshev projections、minimal support signed dependence、admissible graph Lipschitz polytope、bounded divided differences。在可核文字中没有确认完全相同的网格跳表判据，仍可能已有等价专门化。

## 2　式（S14）的正部与分位数

Rockafellar 与 Uryasev (2002)，[期刊 DOI](https://doi.org/10.1016/S0378-4266(02)00271-6)，[作者版 PDF 第 14–15 页定理 10、式 (28)–(30) 及证明](https://sites.math.washington.edu/~rtr/papers/rtr187-CVaR2.pdf#page=14)。核对了含原子分布的正部最小化、最小区间端点和左右导数。期刊元数据通过 [Crossref](https://api.crossref.org/works/10.1016/S0378-4266(02)00271-6) 核对。

固定阈值 $b_i$ 和权 $B_i$ 时，$\sum B_i(z-b_i)_+-Pz$ 等价于一个分位数问题。令 $X_i=-b_i,\zeta=-z$，取概率 $B_i/\sum B_i$。在 $0<P<\sum B_i$ 时除以 $P$ 即得该文的辅助目标，分位水平为 $1-P/\sum B_i$。$P=0$ 直接取单侧导数。原问题中各阈值依赖同一个未知权，且有归一化条件、边界接触和漂移。故不能直接独立逐列取分位数。[本轮证明](SPACE19Y_SOURCE_MASS.md)先控制补偿列和全部阈值变化，得近似加权计数，再从未全激活推出边界上界。稿件 [81] 只支持一般分位原理。

检索含 empirical positive-part minimization、weighted quantile loss、discrete jumps 和 minimizer interval。已有三角核、平滑卷积与差分目标的对照继续见[19X](SPACE19X_SOURCES.md)。不能凭本构造得出新的普适最优平滑核。

## 3　19Y-G 判断及证据缺口

按原题名、作者、期刊和 DOI 重新查 [Brannigan 1981](https://academic.oup.com/imajna/article-abstract/1/2/169/720135) 及 [1985](https://epubs.siam.org/doi/abs/10.1137/0722001)。本轮没有取得可阅读全文，也没有出现新的本地原文。保留 19X 对 1987 共同施引论文及 1988 引用语境的核查。未触发两篇原文的逐条复核。不得以检索未命中为原创性结论，亦不据此推迟其他工作。若取得原文，按[19X 列表](SPACE19X_SOURCES.md)核对后再定优先权。
