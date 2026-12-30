# 19R 复核修订版　早期来源与等价性审查

北京时间 2026-12-30。承接 [19P](SPACE19P_SOURCES.md) 和 [19Q](SPACE19Q_SOURCES.md)。优先追索三篇早期论文，并按实际使用到的定理、假设、变量及量词核对。没有把题录、摘要、后续转述或目录中的可下载标记当成原文。

## 三篇早期文献

### Chalmers 1976

[期刊 DOI](https://doi.org/10.1090/S0002-9947-1976-0440868-7)、[Crossref 记录与摘要](https://api.crossref.org/works/10.1090/S0002-9947-1976-0440868-7)、[JSTOR 条目](https://www.jstor.org/stable/1997519)及 [OpenAlex](https://openalex.org/W1975109480)。原题 The Remez Exchange Algorithm for Approximation with Linear Restrictions，Trans. Amer. Math. Soc. 223，103–131。OpenAlex、OpenAIRE 和 Semantic Scholar 指回 AMS，未找到另一个可核正文。AMS 原文访问返回 403，JSTOR 页面没有返回正文，OpenAlex 正文下载要求 API 密钥。核到原作摘要及作者后续综述。

新增证据来自 [Chalmers 与 Taylor 1979 整期扫描](https://www.math.uni-bielefeld.de/jb_dmv/JB_DMV_081_2.pdf)。逐页核对印刷页 73–77、80。第 80 页文献 [20] 题名及页码对应 1976 年论文，卷号印为 222，与 DOI 记录的 223 不同。书目采用 DOI 记录。以下编号属于该综述。

- 页 73 定理 4.1.3 是无需 Haar 条件的凸包判据，归于一般最优性理论。不能把紧运动行和观测共同参与的正依赖作为原创。
- 页 74–75 的 4.1.4、4.1.5 引用 [20]，分别论及 Haar 情形的交换收敛和近 Haar 多项式情形的非奇异离散化。有限标量全格取全部位置函数，任取相邻两个评价及其速度行即线性相关。$n\ge3$ 时补成 $n$ 个不同泛函即违反 Haar。对这个有限泛函族，相关元组也不能在离散拓扑下成为无处稠密集。此判断只针对直接套用的表示。
- 页 76 定理 4.1.6 同样引自 [20]，是在金字塔型导数限制及适定 Birkhoff 插值下的交替模式。页 77 还说明近 Haar 情形的限制。在固定网格上，给定差分泛函一般不能直接等同于在预先指定点取多项式导数。通过插值换基、推广泛函族或正依赖消元是否能导出同样的指定支撑刻画，仍未排除。

### Brannigan 1981

[OUP 摘要](https://academic.oup.com/imajna/article-abstract/1/2/169/720135)、[DOI](https://doi.org/10.1093/imanum/1.2.169)、[OpenAlex](https://openalex.org/W2167555113)。IMA J. Numer. Anal. 1(2)，169–184。摘要明确涉及受线性约束的离散切比雪夫逼近、交换法、秩亏及病态矩阵。不能从题名中的 strict 推出本项目的严格速度余量条件。按作者机构在南非 CSIR 公开仓储以 Brannigan 检索，返回的命中与该文无关。未获全文。

### Brannigan 1985

[SIAM 摘要](https://epubs.siam.org/doi/abs/10.1137/0722001)、[DOI](https://doi.org/10.1137/0722001)、[Crossref 参考文献](https://api.crossref.org/works/10.1137/0722001)、[OpenAlex](https://openalex.org/W2018975689)。SIAM J. Numer. Anal. 22(1)，1–15。摘要明示一般线性限制、无 Haar 假设、H 集刻画与上升交换。参考文献记录回指 1981 年论文。该文与标量问题最接近，尤其需要核对是否对带状差分限制给出特殊消元定理。文献目录未提供可核全文，不能据此排除等价结论。

后两篇同时用 Crossref、OpenAIRE、OpenAlex 和 Semantic Scholar 核对来源线索。未找到可核对的公开全文。未登录外部账户，未上传稿件或私有数据。

## 其他可重复使用的理论

1. [Schaback，H-Sets for Kernel-Based Spaces](https://arxiv.org/pdf/2107.10040) 定义 1 和第 3 节说明 H 集与线性优化的联系，文末 [1]、[2] 是 Brannigan 1977、1983。注意不是本轮缺全文的两项。[Gordon 与 Petrov](https://arxiv.org/pdf/1608.06848#page=4) 引理 1 用连通分量计数极面维数。速度块描述及正依赖是已有结构。定理 3 仍须在按时距积分并投影到指定位置之后证明秩、非相邻、严格见证及反向构造。不能仅用连通分量公式替代投影秩。
2. 定理 12 的加权平均下界是有限线性优化中的对偶见证，与生成多项式消元恒等式等价。需要单独核查的命题包括在所有实投影参数下的奇偶最优系数、对称限制、全部最优乘子取遍后是否仍可达。检索 Bernoulli convolution、shift total variation、finite support extremizer、sharp second difference inequality 等组合，未核得完全相同的运动实现。不得把对偶或多项式代入技巧表述为创新。
3. [Hoeffding 1963](https://doi.org/10.1080/01621459.1963.10500830) 的二阶导估计仍适用于原下界。对新增指数矩推导，$1-w+w e^{2t}$ 除以 $e^{2tw}$ 后对 $w$ 取最大，恰为经典 Specht 比值。已核 [Tominaga 2004 原文第 114 页](https://files.ele-math.com/articles/mia-07-13.pdf#page=2)，卷 7 第 1 期第 113–125 页及 [DOI](https://doi.org/10.7153/mia-07-13)。新文稿给出推导，引用该文作工具来源。另核对 [Furuichi 的综述性引述，式（2）](https://arxiv.org/pdf/1004.0581#page=1)。这里还需结合四个接触的斜率限制、两端补零、正负部分的指数矩及有限区间估计，才能得到[本例的有限下界](SPACE19R2_DENSE.md)。

**证据边界。** 无法据此证明首创。三篇早期原文待核，尤其 1985 年文献的定理、推论和例子。若以后取得原文，应逐条对照假设、量词以及是否可以直接推出本项目结论。
