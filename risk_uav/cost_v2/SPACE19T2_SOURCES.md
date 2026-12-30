# 19T2　原文复查、等价归约与证据边界

北京时间 2026-12-30。接续 [19S2](SPACE19S2_SOURCES.md) 和 [19T](SPACE19T_SOURCES.md)。按作者、精确题名、DOI、机构、报告与相引文献检索。此次直接查询出版社及公开索引，没有使用未获授权的馆藏，也没有上传稿件、购买内容或发布第三方全文。

## Brannigan 两篇仍未取得可核正文

* **1985**　M. Brannigan, Discrete Chebyshev Approximation with Linear Constraints, SIAM Journal on Numerical Analysis 22(1), 1–15。[SIAM 摘要和参考文献](https://epubs.siam.org/doi/abs/10.1137/0722001?journalCode=sjnaam) · [JSTOR 记录](https://www.jstor.org/stable/2156916) · [Crossref](https://api.crossref.org/works/10.1137/0722001) · [OpenAlex](https://api.openalex.org/works/https://doi.org/10.1137/0722001)。SIAM 的 PDF 入口返回摘要，电子阅读入口和 JSTOR 未给出可核正文。摘要明示一般线性限制、无 Haar 假设的 H 集刻画及交换法。参考文献确实包含 1981 论文及作者较早的 H 集论文。不能据此列出正文定理号、断言算法覆盖指定支撑的逆问题或排除这种可能。
* **1981**　M. Brannigan, Theory and Computation of Best Strict Constrained Chebyshev Approximation of Discrete Data, IMA Journal of Numerical Analysis 1(2), 169–184。[OUP 出版摘要](https://academic.oup.com/imajna/article-abstract/1/2/169/720135) · [Crossref](https://api.crossref.org/works/10.1093/imanum/1.2.169) · [OpenAlex](https://api.openalex.org/works/https://doi.org/10.1093/imanum/1.2.169)。出版社摘要可检索，期刊版 PDF 未读到。确认线性限制、秩亏和病态的交换求解、扩展到 strict 解。没有把 strict 解等同于非活动速度行严格松弛或极小支撑唯一。
* 两篇在 OpenAlex 均只有 DOI 落地页，未列开放全文位置。Semantic Scholar 以 DOI 查询时两个开放 PDF 字段均为空，状态 CLOSED。Crossref 的文件地址仅能指认出版文件。追查南非 CSIR、大学库、瑞典报告和其他公开来源，未核到等同于这两篇期刊版的公开稿。此结论限于本轮访问条件。后续优先核 1985，再核 1981，取得合法全文后逐页对照定义、适用矩阵、最小性、是否容许换用另一组运动限制，以及是否含逆向构造。
* [Brannigan 1977 的公开扫描识别文本](https://www.academia.edu/99060710/Uniform_approximation_by_generalised_polynomials) 在第 262–263 页讨论非 Haar 空间与 H 集的极小性。部分数学符号识别不清，作为追索线索。另核 [Schaback 作者稿第 3 页定理 2](https://num.math.uni-goettingen.de/schaback/research/papers/HSfKBS.pdf#page=3)，固定带符号评价矩阵的 H 集条件与存在非零非负左零向量相联系。这些都不能代替两篇目标原文。

给定标量拟合用选行矩阵和正负运动行便属于一般离散线性限制逼近。若表述要求超定，重复评价行可以保留目标值，但未必保留极小依赖或 strict 解的定义。普通正依赖与最优性判据已有先例。三点反例只排除从任一混合极小集直接删去运动行就得到极小观测支撑的推断，见 [19S2](SPACE19S2.md)。不能因此排除消元、投影或限制到活动面后已有等价定理。

## 式（S14）的等价部分和剩余问题

1. **传统工具直接给出的部分。** 零斜率时，$T$ 为零边值负二阶差分。其逆的列为折线帐篷，见[一维 Poisson 的离散 Green 函数公式（3.2），PDF 第 18 页](https://staff.univ-batna2.dz/sites/default/files/hanachi_adalet/files/numerical_methods_for_ode_and_pde_26.pdf?m=1772318651#page=18)，去掉其中的 $h^2$ 缩放即可。$T^{-1}$ 非负，每列和为 $c(L-c)/2$，诱导一范数为 $M/2$。所以 $\|T\theta\|_1\ge2/M$、最优列的位置和奇偶差异具有直接经典解释。具体说 $\|T\theta\|_1=2m-a$，从 $a\le m$ 可得 $2m-a\le2m$。仅用此粗界无法保留接触费用。完整的曲率分布与接触项另见[本轮证明](SPACE19T2_DENSE.md)。不把三角形、二次测试函数或反射凸性单列为原创贡献。
2. **有漂移。** 零边值的带偏随机游走吸收时间、指数齐次解、Specht 型对数极大化都是已知工具。双曲函数的两个有理界来自 [NIST DLMF 4.39.1](https://dlmf.nist.gov/4.39)，取分母到 5 和 7 的相邻截断，文内也给出直接的幂级数复核。经典工具不能再单列为首创。将两个不同接触费用写成端点测试值并控制全部内点，才能推出带漂移时的严格超额。
3. **相似但未证等价。** 检索 Dirichlet Green matrix、sharp discrete Lyapunov inequality、second differences、inverse norm、biased ruin duration、band operator localization、optimal weight sequence 和 asymmetric perturbation。离散 Lyapunov 文献也借助 Green 函数，参见 [Cheng 等 1990 第 3 节](https://www.math.sci.hokudai.ac.jp/hmj/page/19-2/pdf/HMJ_19_2_1990_229-239.pdf#page=4)。对核的点值极大化、对列和极大化，以及本问题把平移后的逐项净系数取绝对值再相加，是不同运算。既有[带状算子局部化](https://arxiv.org/pdf/2401.03984#page=35)的二次型比值也不能仅由同为优化权序列断定等价。
4. **仍需独立查重的精确命题。** 在规定的非负概率权、全部平移、双接触费用与整张仿射乘子面下，奇数长度无收益且自由最优对唯一，偶数长度的收益恰为三次倒数阶。检索范围内未核到全部条件相符的定理。尚未排除用一般 Green 矩阵比较、不对称差分算子不等式或凸规划对偶推回同一结论。不给出国际优先权判断。
