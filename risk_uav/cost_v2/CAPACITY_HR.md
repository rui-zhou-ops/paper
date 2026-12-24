# 节点 25 补充 F　联合误差界与匹配保留问题的文献核对

**2026-12-24，北京时间。** 以 [97e347f](https://github.com/rui-zhou-ops/paper/tree/97e347f703b7b4cab5b5288679921eb8dfe81fc4) 为基准，接续[补充 E](CAPACITY_STRUCTURE.md)。本次核查相关定理、取等条件与适用范围。没有新实验。项目的预测费用、严格判据和历史数据见[补充 A](CAPACITY.md)、[原数学附录](CAPACITY_THEORY.md)及[工作日志](../../WORKLOG.md)。

## 1　先区分比较基准

- 固定每段的目标数量时，预测预算按各段最终目标计算。整批严格未通过名额以全批最终数量为分母，未确认计入未通过。允许把预测费用降为零也不会改变严格标记。
- 仅考虑预测费用时的最少理想改动数，与同时限制整批严格未通过数时的最少改动数，需要分别定义。若要单独衡量忽略“能否补足”产生的误差，放宽前后都应保留严格名额。
- 匹配条数的加性近似、指定匹配能保留多少原边、最低费用改动数的绝对差是三个不同的比较量。应核对是否容许少选、超预算或改变指定颜色计数。每个特定保留集的修复代价也可能高于允许更换保留集后的最优差。

## 2　近邻定理与已知技巧

| 论文与核查位置 | 已有结果 | 适用边界 |
|---|---|---|
| [Yuster，Algorithmica，2012](https://doi.org/10.1007/s00453-011-9519-0) · [后续作者稿定理 1](https://arxiv.org/pdf/2603.18754) | 出版摘要及后文转引给出指定红边数的加性保证。可正确排除有该红边数的最大匹配，或给出红边数准确且大小至少为最大匹配数减 1 的解。 | 允许总条数减少。期刊版 DOI 与会议版不同。 |
| [Aprile 与 Di Summa，Discrete Optimization，2026](https://doi.org/10.1016/j.disopt.2026.100956) · [作者稿定理 3](https://arxiv.org/pdf/2603.18754) | 红边数精确，蓝边数容许少 1，匹配大小至少为线性松弛最优值下取整减 3。 | 以线性松弛为基准，允许所选数量改变。 |
| [Chekuri、Vondrák 与 Zenklusen，SODA 2011](https://doi.org/10.1137/1.9781611973082.82) · [作者稿定理 5.1](https://theory.stanford.edu/~jvondrak/data/matching-chernoff.pdf) | 对固定总数的线性预算和需求，可行时以高概率满足预算，需求达到至少原值的 1 − ε 倍。匹配合并利用交替路与交替圈。 | 支持多预算建模，需求的乘法保证不直接给出精确数量下的差。 |
| [Fischer 等，IPEC 2021，第 4 节](https://doi.org/10.4230/LIPIcs.IPEC.2021.19) · [多阶段匹配作者稿](https://arxiv.org/pdf/2002.06887) | 给定初始完美匹配时，可约束第二个完美匹配与其交集。多阶段问题也使用交集目标。 | 需区分固定初始解与自由选择部分保留集。 |
| [Dourado 等，Networks，2015](https://doi.org/10.1002/net.21624) | 出版摘要讨论边故障后用较小对称差恢复完美匹配。 | 项目中降零改变预测费用，候选边没有失效。 |
| [Hassin 与 Rubinstein，2002](https://doi.org/10.1137/S0895480198332156) · [Matuschke 等，Mathematics of Operations Research，2018](https://doi.org/10.1287/moor.2017.0878) · [后者作者稿图 1、定理 2、7](https://arxiv.org/pdf/1705.06631) | 比较既定匹配最重的若干条边与同规模最优权重，包含随机策略和交换系统分析。四点路径上中间边与两条外边的冲突已有先例。 | 权重比值与条数差的方向、分母和量纲都不同。 |
| [Armbruster 等，ICALP 2026，第 5.2 节](https://doi.org/10.4230/LIPIcs.ICALP.2026.13) | 同一分配可提供原价和升级副本，附加费用函数及计数。 | 两种费用选项及增加计数维度已有先例。 |
| [Ducoffe 与 Popa，第 2 页](https://arxiv.org/pdf/1804.09407) · [Abreu 等，定理 1.1、1.2](https://arxiv.org/pdf/1701.06210) | 前者回顾叶端匹配规则。后者转述普通匹配多面体邻接的对称差判据。 | 使用叶边交换、交替路与圈时，还需逐段核查数量、保留边及全批名额。 |

## 3　补充 E 未取得全文的两篇论文

| 文献及原文入口 | 这次补充核实的内容 |
|---|---|
| Büsing 与 Comis，[Budgeted Colored Matching Problems](https://doi.org/10.1016/j.endm.2018.01.026)，Electronic Notes in Discrete Mathematics 64 (2018), 245–254 · [ScienceDirect](https://www.sciencedirect.com/science/article/pii/S157106531830026X) · [zbMATH 摘要](https://zbmath.org/6858362) | INOC 2017 论文集。按同色边累计费用设置预算。摘要报告统一权重、费用与预算下二分图的强 NP 难性及固定预算数时串并图、树的伪多项式算法。 |
| Büsing 与 Comis，[Multi-budgeted matching problems](https://doi.org/10.1002/net.21802)，Networks 72(1) (2018), 25–41 · [Wiley PDF 入口](https://onlinelibrary.wiley.com/doi/pdf/10.1002/net.21802) · [zbMATH 摘要](https://zbmath.org/6951572) | 每条边可有多种费用，分别累加。摘要报告路径上的强 NP 难性及固定预算维数时有界树宽图的伪多项式算法。与联合费用的关系更近，应优先核对全文。 |

两个出版社 PDF 请求均返回 403。已核对 zbMATH 和 OpenAIRE 收录的摘要、Crossref 题录，以及 [Vardi 与 Zhang 的备注 11](https://arxiv.org/pdf/2209.13063)。摘要没有列完原文所有引理。获取原文后应检查是否有关于指定数量、补足、保留、交换及紧性的独立结果，不能从摘要缺少某个用语推断全文没有等价定理。

## 4　证据范围和复核入口

以 Crossref、OpenAlex 题录及引文、arXiv、zbMATH、OpenAIRE、公开作者稿和出版页进行定向检索。重点检索 multi-budgeted matching、almost exact matchings、red-blue-yellow matching、robust randomized matchings、recoverable assignment、pendant edges、matching extension、matching polytope 及 symmetric difference。部分接口限流。已核材料中未定位到同时具有相同比较基准和误差参数的原文定理，不能据此声称首创。

本次仅核对既有[分配表](results/capacity/distance/extension.csv)、[逐视频汇总](results/capacity/analysis/video.csv)和[图统计](results/capacity/profiles/graphs.csv)所支持的论断。节点 24、25 的 25、23 条仍指预测端理想改动数。节点 25 原分配的可补足性没有给出带严格名额的最优保留条数。已揭盲分析无法证明新视频风险达标或全流程人时减少。参见[原计时结果](EXPANDED_OBSERVED.md)及同类[有限总体核验论文第 6 节](https://www.mdpi.com/2227-7390/14/18/3427)。

本阶段没有实验复现命令。按上表原文位置可逐项核对。未执行新实验，未变更原始数据、程序、阈值及失败对照，节点 26 未启动。
