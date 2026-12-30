# 19X-B　从施引文献反查可能的等价结论

北京时间 2026-12-30。延续[19W 的条文核对](SPACE19W_SOURCES.md)。本轮没有两篇 Brannigan 全文。只讨论看得到的文字和可以自己证明的推论。以下编号若未特别说明均为各篇自己的文献号。

## 反向追踪方法

分别从 DOI 出发，查 Crossref 记录、OpenAlex 作品及 cites 过滤结果、Semantic Scholar Graph 的 citations 字段。对候选逐一回查 Crossref reference、期刊参考文献表和可读的施引段落。两文顺序取 1985、1981。快照中 Crossref 的 is-referenced-by-count 分别是 5、3，OpenAlex 报 7、4，Semantic Scholar 报 5、4。数据库覆盖、版本及连边有差异，不能相加或当作检全证明。由共同施引文献继续查一层，并用 strict Chebyshev、minimal H-sets、linear constraints、critical sets、minimal infeasible subsystems 等术语交叉检索。

- [1985，SIAM 摘要](https://epubs.siam.org/doi/abs/10.1137/0722001)，[Crossref](https://api.crossref.org/works/10.1137/0722001)。涉及一般线性约束，无需 Haar 假设，给出 H 集刻画、交换及不可行情形。其 R7 连到 1981。
- [1981，OUP 摘要](https://academic.oup.com/imajna/article-abstract/1/2/169/720135)，[Crossref](https://api.crossref.org/works/10.1093/imanum/1.2.169)。带线性限制的严格最佳逼近与交换，允许秩亏。strict 选解的含义与跳表上其余行须严格松弛分开。

## 最有用的共同施引文章

Thiran 与 Thiry (1987)，[期刊摘要及书目](https://link.springer.com/article/10.1007/BF01400176)，[哥廷根州立暨大学图书馆数字馆藏，卷 51，LOG_0046](https://gdz.sub.uni-goettingen.de/download/pdf/PPN362160546_0051/LOG_0046.pdf)，[馆藏目录](https://gdz.sub.uni-goettingen.de/id/PPN362160546_0051)。核对印刷页 701–704、724–725。馆藏自带一页使用说明。仅作研究核对，不转载扫描件。

- 第 701 页式 (1) 是一般线性方程组残差的最大范数，允许秩亏。第 702 页开头把 [3] 和处理线性约束的 [4]、[5] 联系起来。第 724 页核实 [3] 是 1982 的另一篇，[4] 是 1981，[5] 是 1985。文中的算法叙述不能用来重新判定发表先后。
- 第 702 页定义 1、2 及性质 1(i) 把极小 H 集写成有符号行依赖，行数比秩多一，唯一依赖方向上各项非零。第 703 页给极值行中存在同号型极小 H 集的判据、归一化等式 (4) 和性质 2 的共同残差。第 703–704 页开始约化剩余系统。可直接用作先例的有秩、符号、共同残差和递进选解思想。
- 这些页中的线性方程组定理与该文对带约束工作的简短归述是不同证据。前者没有自动规定运动行的乘子方向，更不能由这些页推出两篇 Brannigan 的逐条定理。对约束方向及投影极小性均按最不利假设处理，见[本轮逆问题复推](SPACE19X_GRID.md)。
- 继续从该文查 OpenAlex 的施引记录，得到 Grosse 目录及 [Baptista 学位论文](https://doi.org/10.11606/D.55.2018.tde-17082018-111901)。后者书目 [12] 连到该文，仅作线索。

## 其他边的证据等级

| 施引来源 | 查到的证据 | 可作何用 |
|---|---|---|
| [Gould 1988](https://www.numerical.rl.ac.uk/media/people/nick-gould/Goul88_jota.pdf#page=23) | PDF 第 23 页第 5.1 节前及第 37 页 [25]，另核 [CR25](https://api.crossref.org/works/10.1007/BF00938528) | 把 1985 用作线性极小极大算法综述入口，未在该段给出逆刻画。 |
| [Grosse 1990](https://api.crossref.org/works/10.1007/978-1-4899-3442-0_41) | 41_CR83 连到 1985。[Netlib 目录](https://www.netlib.org/a/catalog.html) 的 b85licon、tt87li | 仅支持书目、算法分类。 |
| [Armstrong 与 Beck 1986](https://api.crossref.org/works/10.1080/03610918608812504) | e_1_2_1_6_1 连到 1985 | 按题名是回归参数子集。行的删除与列的删除须分开。 |
| [Chau 等 2009](https://api.crossref.org/works/10.1109/ISPACS.2009.4806772) | 第 12 项连到 1985 | 数字频率合成应用，仅书目。 |
| [Brannigan 1983](https://api.crossref.org/works/10.1007/978-1-4612-5545-1_25) | 25_CR7 连到 1981 | 作者后续章节，仅书目。 |
| [Ripamonti 2013](https://api.crossref.org/works/10.1590/S1519-70772013000100006) | ref13 有 1981 题名，但卷字段异常 | 不凭金融应用和疑似再版转述数学定理。 |

没有核准到施引语句的其他索引命中不作定理证据。当前最稳妥的主张是给出指定网格的显式判据和构造，并把一般极小依赖与固定数据识别当作先例。暂未核到同一组量词和同一跳表判据的条文。尚不能排除可由早期理论直接专门化得到。取得原文后优先核查有向限制、极小化所及的行、投影后是否允许换行、是否存在指定观测下标的逆构造。

## 其余三项的相似结果

- 定理 12。检索带 Bernoulli 核卷积、平移变差、差分范数与极值多项式。投影、峰值界、几何级数和线性对偶均为通用工具。奇长度可直接由平均得到。偶长度需在全部实投影系数、零延拓共同权及最优运动证书的可实现性下比较，参见[亏量恒等式](SPACE19X_PROOFS.md)。概率距离常含额外的二分之一。
- 定理 16。[Goswami 的近似凸序列](https://link.springer.com/article/10.1007/s10998-025-00646-0) 中的全域近似凸条件与本题限索引跨度的弦族有别。凹包距离、鞅包络与随机最短路不作优先权主张。需逐项对照有限格、条件均值、动作跨度、中央加性常数及等号集合。参见[已有对照](SPACE19V2_SOURCES.md)。
- 式（S14）。[Kravitz 与 Steinerberger，定理 2](https://arxiv.org/abs/2007.13700) 已有同形三角核。[Richardson](https://arxiv.org/abs/2310.09713) 与 [Gaitán、Garzón、Madrid 预印本前 3 页](https://arxiv.org/pdf/2604.25074) 提醒还须考虑去掉傅里叶非负限制及换差分阶数的文献。核心区别是目标。中心对称三点权 $(1/8,3/4,1/8)$ 的零延拓二阶差分绝对和为 $5/2$，卷积二阶差分的二范数算子范数为 2。后者无法直接替换前者，原费用还带接触项、逐行正部和漂移优化。吸收链逆、分数填充、二阶差分和延拓均不是本项目独有方法。
- 对这些方向进行的是有目标的查重与反例复核。未发现逐项等价的定理不构成首创性证明。
