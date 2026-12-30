# 19U2　原文追查、直接等价部分与风险

北京时间 2026-12-30。承接 [19T2](SPACE19T2_SOURCES.md) 和 [19U](SPACE19U_SOURCES.md)。使用出版社页面、开放教材、检索索引和机构检索。仅查公开的文献与数学术语，未外传内部文件。下列结论以可读内容为限。

## 两篇目标文献

1. **1985**　Michael Brannigan, Discrete Chebyshev Approximation with Linear Constraints，SIAM J. Numer. Anal. 22(1), 1–15。[SIAM](https://epubs.siam.org/doi/abs/10.1137/0722001?journalCode=sjnaam) 的摘要明确覆盖一般线性限制、无 Haar 假设、H 集刻画，文献表列出 1981 一文。此次 PDF 入口回到摘要，电子阅读入口未取得正文。[JSTOR](https://www.jstor.org/stable/2156916) 记录可见，未读到 PDF。[法国 PASCAL](https://pascal-francis.inist.fr/vibad/index.php?action=getRecordDetail&idt=9193237) 核对卷期页、DOI，给出美国 Georgia 大学 Athens 单位线索。[Netlib 的 Grosse 目录](https://www.netlib.org/a/catalog.html) 条目 b85licon 再确认题录。按单位和作者追查报告、机构库与相引记录，未取得可核对定理的版本。
2. **1981**　M. Brannigan, Theory and Computation of Best Strict Constrained Chebyshev Approximation of Discrete Data，IMA J. Numer. Anal. 1(2), 169–184。[OUP 期次目录](https://academic.oup.com/imajna/issue/1/2) 和[出版摘要](https://academic.oup.com/imajna/article-abstract/1/2/169/720135)的可检索文字支持线性约束、病态或秩亏、交换算法及 strict 解扩展。作者单位为南非 Pretoria 的 CSIR 数学研究机构。追查 CSIR、机构库、历史报告及 [OUP 文件入口](https://academic.oup.com/imajna/article-pdf/1/2/169/5091723/1-2-169.pdf)，未获可读期刊全文。strict 解不能直接解释为所有未用行均严格松弛。

**未闭合的问题。** 给定标量评价子集用选行矩阵、运动约束用正负线性行，已属经典约束逼近问题。对照 [19S2 的三位置例](SPACE19S2.md)，一个混合极小正依赖去掉运动行后可能不再极小。还需区分另一种消元，即在给定观测集合上允许更换整组活动运动行，再问投影后的极小性。先查 1985 的定义、允许矩阵和最小性，再核 1981 的交换与 strict 解是否给出同一充要条件。最终须核任意时距、指定观测集合与存在性逆构造三个量词。没有用摘要断言定理 3 首创或已被覆盖。

## 式（S14）与定理 16

* [Grinstead 与 Snell，第 11 章，印刷页 418–419，定理 11.4](https://chance.dartmouth.edu/teaching_aids/books_articles/probability_book/Chapter11.pdf#page=14) 的暂态基本矩阵为 $(I-Q)^{-1}$，表示期望访问次数。本文零边界带偏差分逆矩阵正是其转置的一半，列和为一半的期望吸收时间。该部分可直接归约。与端点调和插值和正部线性规划合用，可得[本次放宽问题的精确极小值](SPACE19U2_DENSE.md)。归一化列的凸组合来自非负质量，不能据此跳过原目标的逐项符号检验。
* [NIST DLMF 4.39.1](https://dlmf.nist.gov/4.39#E1) 给出双曲正切连分式，分母依次为 1、3、5、7 等。采用的上下截断另用级数核实。检索 biased gambler's ruin、duration、Green matrix、inverse norm、discrete second differences、total variation、nonnegative weights、spline、Specht ratio 和 asymmetric perturbation。已有 Green 逆、吸收时间、对数最大化及分段线性解解释多项中间结构。一般样条表示理论如 [Unser 等](https://doi.org/10.1137/16M1061199) 是比较线索，未用作本文等号条件的依据。
* 未找到同时匹配共同概率权、所有平移、两端接触费用、仿射乘子面以及逐位置正部的奇偶定理。最有可能重合的是固定漂移后的放宽问题和零漂移三角形。保留非零斜率严格差、奇数长度唯一和偶数收益阶的证明，未作全球优先权结论。
* 定理 16 仍按 [19U 的比较](SPACE19U_SOURCES.md) 处理，区分经典最短路与受限跨度的等号分类。[Goswami 2025 的出版页](https://link.springer.com/article/10.1007/s10998-025-00646-0) 给出的条件允许对每对正整数 $i<j$ 取 $n=i+1$。故增量只取 0 和 $\varepsilon$ 的 $z_i=\varepsilon\min(i,4)$ 满足字面条件，在 0、4、8 的中点弦差却是 $2\varepsilon$。该条件不能直接替代本文弦界，正文不依赖其分解结论。未检出澄清此量词的勘误，仍建议由同行核对正式版本。
