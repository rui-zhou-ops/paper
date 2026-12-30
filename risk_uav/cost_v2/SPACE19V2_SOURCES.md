# 19V2　早期文献与式（S14）的等价理论核查

北京时间 2026-12-30。接续 [19U2](SPACE19U2_SOURCES.md) 和 [19V](SPACE19V_SOURCES.md)。以下区分出版题录、摘要、可阅读的定理与自己的推论。没有把本轮未检出等价理论当作原创性保证。

## 1　Brannigan 两篇期刊文献

- Michael Brannigan, *Discrete Chebyshev Approximation with Linear Constraints*, SIAM J. Numer. Anal. **22** (1985), 1–15。[出版摘要和参考文献](https://epubs.siam.org/doi/abs/10.1137/0722001?journalCode=sjnaam)、[JSTOR](https://www.jstor.org/stable/2156916)、[Crossref](https://api.crossref.org/works/10.1137/0722001)、[OpenAlex](https://api.openalex.org/works/https://doi.org/10.1137/0722001)。SIAM 所列范围含一般线性约束、取消 Haar 假设、H 集刻画与交换。参考文献列有 1981 一文。此次 PDF 入口返回摘要，电子阅读及 JSTOR 未取得完整论文。
- M. Brannigan, *Theory and Computation of Best Strict Constrained Chebyshev Approximation of Discrete Data*, IMA J. Numer. Anal. **1** (1981), 169–184。[OUP 摘要](https://academic.oup.com/imajna/article-abstract/1/2/169/720135)、[期次](https://academic.oup.com/imajna/issue/1/2)、[Crossref](https://api.crossref.org/works/10.1093/imanum/1.2.169)、[OpenAlex](https://api.openalex.org/works/https://doi.org/10.1093/imanum/1.2.169)。可查文字支持交换算法、线性约束、病态与秩亏的处理。题名中的 strict 不足以推出未列出的运动行全都严格松弛。[期刊 PDF 入口](https://academic.oup.com/imajna/article-pdf/1/2/169/5091723/1-2-169.pdf) 未返回可核正文。

按两篇完整题名、DOI、作者、H-set、minimal、strict、linear constraints 查出版站、CSIR 和 Georgia 机构线索、历史报告及卷期目录。两 DOI 的 OpenAlex 和 Semantic Scholar 记录均标为 closed，未列出开放 PDF。Crossref 文件地址只证明存在登记入口。另有检索服务返回访问限制，不计作否定证据。仍须通过合法馆藏或作者稿逐页复核，未核实的定理编号和量词不写入正文。

**可直接归约的部分。** 固定观测子集时用单位矩阵的行和成对的正负运动行，即离散线性约束一致逼近。还可固定一个全局最优解，收集所有仅在给定观测集合内赋质量的归一证书。该集合按包含关系极小，当且仅当证书族非空且其中每个证书都在集合中每一点有正质量。若有缺项，剩余观测已保值。反向若某真子集保值，同一最优路径也是子集的最优路径，可从其取证书。这个直接检验允许更换活动运动行。单个混合极小正依赖做不到这一点，见 [19S2 的三位置例](SPACE19S2.md)。

**尚待对照的范围。** 先查 1985 的 H 集定义与极小性是对观测和限制的混合集合，还是允许替换所有运动行后考察观测投影。再查 1981 的交换和 strict 解是否等价于上述证书族条件。即使二者覆盖固定实例，还需核实是否刻画任意给定时间格、指定观测集合、允许数据变化的存在性，并且给出严格可实现的交替跳跃表及逆构造。定理 3 只就这些具体内容陈述，未声称首次解决约束逼近或最小依赖问题。

**合并稿的编号。** 核对 [Rice 1963 定理 5](https://homepage.divms.uiowa.edu/~atkinson/papers/Multivariate%20polynomial%20approximation/john%20rice%201963.pdf#page=10) 的检索文字、[Schaback 作者版定理 2](https://num.math.uni-goettingen.de/schaback/research/papers/HSfKBS.pdf#page=3) 的带符号行和 [Müller、Regensburger 预印本定理 3](https://arxiv.org/pdf/1512.00267#page=6) 的保号分解。19V 中 mueller 和 muller 是[同一篇论文](https://doi.org/10.3389/fgene.2016.00090)，保留原第 43 条。原 74、75 顺序不变。合并稿第 76、77 条依次为下文的 Lieb 与 Loss、Kravitz 与 Steinerberger。

## 2　分开核对三个已知工具

1. [Grinstead 和 Snell 第 11 章，定理 11.4](https://chance.dartmouth.edu/teaching_aids/books_articles/probability_book/Chapter11.pdf#page=14)。零边界逆矩阵是吸收链基本矩阵转置的一半。归一化列的混合来自正质量分配。转置、列和及非零漂移下原目标的等号障碍另见[推导](SPACE19V2_DENSE.md)。仅求 Green 矩阵或线性分配的原创性风险高。
2. Lieb 和 Loss，[Analysis 第 2 版](https://doi.org/10.1090/gsm/014)，2001 年，[第 1 章第 28 页定理 1.14](https://www.math.utoronto.ca/almut/MAT1000/LL-1.pdf#page=28)，以及[作者勘误第 1 页](https://loss.math.gatech.edu/other/2ndedition/errata161118.pdf#page=1)。在有限原子上取质量 $B_i$，按 $q_i/B_i$ 或其负数顺序填满，就是浴盆原理。有限测度、有限目标满足相关条件。总量为零时直接取零，证明也无需一般唯一性。有限填充这一步是经典方法。
3. Kravitz 和 Steinerberger，[出版题录](https://doi.org/10.1112/blms.12543)，Bull. Lond. Math. Soc. **53** (2021), 1801–1815，[预印本第 3 页定理 2](https://arxiv.org/pdf/2007.13700#page=3)。对 $k=2n+1$，共同最优三角形平移后恰为 $(n+1-|j|)/(n+1)^2$。该定理要求对称和 Fourier 变换非负，目标是卷积后二阶差分的 $\ell^2$ 算子范数。它也给这类核的二阶差分 $\ell^1$ 范数提供下界，因为 Fourier 乘子的上确界不超过绝对和。故在此受限子类中连下界和等号形状都有先例。

   两个目标一般不同。取居中核 $(1/8,3/4,1/8)$，两侧补零至任意奇数 $k\ge5$。其 Fourier 变换为 $(3+\cos t)/4>0$。二阶差分为 $(1/8,1/2,-5/4,1/2,1/8)$，绝对和 $5/2$。乘子模最大值是 $\max_{-1\le x\le1}2(1-x)(3+x)/4=2$。在本文还要计入接触位置并优化漂移。不能从三角形重合推出原目标等价。

## 3　可主张的范围

围绕离散二阶差分、平滑核、最小总变差、吸收游走、Green 矩阵、正部线性规划、有限填充及奇偶修正检索。现有材料已覆盖多个基础工具、三角核及某些受限极小值。此次可读资料中尚未找到同时含一个共有概率列、仿射乘子优化、全部平移、内接触费用和逐位置正部，并给出同一小漂移差额与偶数首项的结论。本轮给出的 $8/15$ 是两倍费用差的系数，$20/27$ 是自由相对对称的改善系数。均限式（S14）的饱和全窗例，勿外推到定位精度或标注节时。
