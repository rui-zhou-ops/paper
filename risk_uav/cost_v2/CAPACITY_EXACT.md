# 节点 25 补充 H　双侧指定叶边修复、离散凸性与交换理论查新

**2026-12-24，北京时间。** 以 [5880f1c](https://github.com/rui-zhou-ops/paper/tree/5880f1c3ff9452a0eb60222f8b967217145d1a3d) 为基准，接续[补充 G](CAPACITY_LEAF.md)。本次只查阅文献、复核纸面证明与既有结论。原项目定义见[补充 A](CAPACITY.md)与[数学附录](CAPACITY_THEORY.md)。本页归档可公开的文献对照和证据边界。

## 1　与问题最接近的三个结果

| 文献与核查位置 | 已有结论 | 对本题的影响 |
|---|---|---|
| Könen、Schmidt 与 Spisla，[Finding all minimum cost flows and a faster algorithm for the K best flow problem](https://doi.org/10.1016/j.dam.2022.07.007)，Discrete Applied Mathematics，2022。[作者稿](https://arxiv.org/pdf/2105.10225)性质 2.2、2.4、2.5、3.1，引理 3.2、定理 3.3 | 等供需整数流的差可用残量环分解。最优流间的变化可用零费用环分析。 | 逐段固定数量的二分匹配可用整数流表示。分解本身及最优流的零环判别已有理论依据。 |
| Murota，[A note on M-convex functions on jump systems](https://doi.org/10.1016/j.dam.2020.09.019)，Discrete Applied Mathematics，2021。[作者稿](https://arxiv.org/pdf/1907.06209)第 2 节、式 (3.6)、定理 4.6、4.7、4.12 | 允许一步或两步的同时交换，距离为三时的交换不等式，聚合、下确界卷积与网络变换的封闭性质。 | 按左右两侧分别计数与按各条边身份记录是不同的函数。先验证交换公理，再说明究竟对哪些变量作聚合。 |
| Fukuda、Iwata 与 Nakagawa，[Biobjective optimization with M-convex functions](https://doi.org/10.1007/s10107-026-02393-7)，Mathematical Programming，2026。[正式全文](https://link.springer.com/content/pdf/10.1007/s10107-026-02393-7.pdf)第 4 节命题 4.1、算法 2 和图 3，另见[作者稿](https://arxiv.org/pdf/2507.23423) | 二分匹配上同时处理边费用和单侧已覆盖顶点的二元费用。 | 可将指定度一端统一放在一侧时已有双目标求解方法。固定数量本身不足以说明独立性。 |

这三项需要同时讨论。没有在已核正文中定位到条件和结论完全一致的双侧指定叶边定理。现有理论提供的推导路径较短，不能将题名、符号或应用场景不同作为首创证据。特别应区分原公式、从公式直接得到的数值等号条件，以及用最优匹配结构给出的可检查判据。

## 2　其他近邻及其适用前提

| 原文 | 需要区分的内容 |
|---|---|
| Murota，[多重交换](https://doi.org/10.1287/moor.2017.0882)，[作者稿定理 2.1、2.3、2.6](https://arxiv.org/pdf/1608.07021) · Shioura，[距离约束优化](https://doi.org/10.1287/moor.2021.1180)，[作者稿定理 4.1](https://arxiv.org/pdf/1809.03126) | 集合函数的多重交换与普通 M 凸函数的距离层最优性都有前提。按身份记录保留集合与仅按数量分层不能互换。 |
| Kobayashi，[Optimal general factor problem and jump system intersection](https://doi.org/10.1007/s10107-024-02098-9)，[作者稿例 1.3 和加权情形](https://arxiv.org/pdf/2209.00779) · Lassota 与 Ligthart，[ICALP 2025](https://doi.org/10.4230/LIPIcs.ICALP.2025.112)，[全文定义 8、9 和引理 18](https://drops.dagstuhl.de/storage/00lipics/lipics-vol334-icalp2025/LIPIcs.ICALP.2025.112/LIPIcs.ICALP.2025.112.pdf) | 交替路分解、度序列、可同时使用的交换与分奇偶类的凸性。固定每段数量时必须另核对交换是否保持可行。 |
| Eisenbrand 等，[作者稿定义 5 与命题 6](https://arxiv.org/pdf/1904.01361) · Onn，[作者稿引理 3.2](https://arxiv.org/pdf/0911.4191) | Graver 基给出符号相容的分解。要从分解推出精确的损失变化，仍需限定每一步对计数的影响。 |
| Könen 与 Stiglmayr，[整数多目标网络流](https://doi.org/10.1007/s10878-025-01376-2)，[作者稿定理 3.16](https://arxiv.org/pdf/2312.01786)及[支持解枚举](https://doi.org/10.1016/j.dam.2025.06.001)，[作者稿第 4 节](https://arxiv.org/pdf/2305.12867) | 知道加权支持解不自动保证中间整数预算有相应见证。一般整数流模型的复杂性不能直接移给受限的叶边问题。 |
| Tassa，[可出现在最大匹配中的边](https://doi.org/10.1016/j.tcs.2011.12.071)，[作者稿定理 2.2、算法 2](https://arxiv.org/pdf/1107.4711)及[补遗](https://doi.org/10.1016/j.tcs.2013.03.015) · Claus 等，[约化费用](https://doi.org/10.1016/j.artint.2025.104438)，[作者稿定理 2 与推论 1](https://arxiv.org/pdf/2207.10325) | 强连通分量、约化费用和解除单个约束时的代价均有先例。使用加权流时应检查解锁后的完整残量网络。 |

## 3　证明与项目解释的边界

- 需区分名额不足导致不可行、可行但有正超额、全留已可行三种情况。零损失下的等号没有区分作用。某一步恰损失两条与全部正超额都产生累计两倍损失是不同命题。
- 证明中应给出每个整数名额的匹配见证。不能将一个环任意截半。某一目标的线性松弛值准确不足以证明增加名额约束后的整个多面体为整数多面体。
- 固定保留集的最小漏边数与允许另选保留集的联合最优差分别定义。局部结果不能代替带原价预算的外层优化。
- [原分配](results/capacity/distance/extension.csv)、[逐视频汇总](results/capacity/analysis/video.csv)与[图统计](results/capacity/profiles/graphs.csv)仍不能作为出现双倍损失的实证。[原计时](EXPANDED_OBSERVED.md)和失败对照均保留。未证明稳定降低全流程工时。

## 4　范围与后续核查

按题名、作者和引文查阅 arXiv、Crossref、zbMATH、出版社及 LIPIcs。检索词包括 jump M-convex、multiple exchange、strongly base orderable、optimal general factor、Graver basis、biobjective integer network flow、all minimum cost flows、maximally-matchable edges 和 reduced costs。部分接口受限，未覆盖 Web of Science 或 Scopus 全库。两篇 Büsing 与 Comis 论文仍限于摘要，见[补充 F 的原始入口](CAPACITY_HR.md)。定理位置以链接版本为准。

下一步可继续查核更一般的指定顶点覆盖、局部交换与全局最优条件。仅凭已审查的精确公式及其数值推论，不宜作独立首创声明。无研究实验命令，未修改程序、数据、原 10% 判据或失败记录，节点 26 未启动。
