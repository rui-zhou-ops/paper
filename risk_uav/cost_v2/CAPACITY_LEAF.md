# 节点 25 补充 G　指定叶边保留、双目标匹配与上界最优性查新

**2026-12-24，北京时间。** 以 [9c69d00](https://github.com/rui-zhou-ops/paper/tree/9c69d00e3270726ca0461d886e187f5f0cec0941) 为基准，接续[补充 F](CAPACITY_HR.md)。本次进行文献和数学论证核对。没有新实验。项目原定义见[补充 A](CAPACITY.md)与[原数学附录](CAPACITY_THEORY.md)。

## 1　关键近邻

Fukuda、Iwata 与 Nakagawa 的 [Biobjective optimization with M-convex functions](https://doi.org/10.1007/s10107-026-02393-7) 于 2026 年在 *Mathematical Programming* 在线发表。核对了[出版社全文](https://link.springer.com/content/pdf/10.1007/s10107-026-02393-7.pdf)第 4 节命题 4.1、算法 2、二分图匹配应用及图 3。另见[作者稿](https://arxiv.org/abs/2507.23423)。

- 其二分匹配应用覆盖一侧全部顶点，同时最小化边费用与另一侧已覆盖顶点的二元费用。作者以横截拟阵、M 凸函数及最短路求解两目标的有效前沿。
- 在固定候选图中，度一端点被匹配等价于它的唯一邻边入选。当所关注的度一端点可统一放在一侧时，应优先检查向这一模型的归约。指定匹配数量可以通过补虚拟顶点处理，单凭这一数量条件不能判断模型独立。
- 若两侧均有指定端点，需核对单次交换能改变几条指定边，以及中间的整数计数是否一定能达到。用已有模型的双目标结论时，应写明哪一目标充当二元计数、对应的对象是边还是端点，以及哪一侧必须全部覆盖。

## 2　其他直接相关的结果

| 文献与核查位置 | 已有工作与边界 |
|---|---|
| [Gorski、Klamroth 与 Sudhoff，Optimization 72 (2023), 1931–1960](https://doi.org/10.1080/02331934.2022.2044479) · [作者稿定理 4.7、4.8、引理 5.2](https://arxiv.org/pdf/2108.00709) | 拟阵基上有二元目标的交换序列、有效前沿及支持解。普通图匹配的边集一般不满足拟阵增广公理，不能直接按边套用。 |
| [Berger 等，Mathematical Programming 128 (2011), 355–372](https://doi.org/10.1007/s10107-009-0307-4) · [全文第 3 节引理 4](https://ir.cwi.nl/pub/14736/14736.pdf) | 预算匹配的权重至少为最优值减两倍最大边权。相同的数字 2 出现在另一种量纲下。该文的对称差交换是重要先例。 |
| [Holzhauser 等，有预算的最小费用流](https://doi.org/10.1016/j.ipl.2017.06.003) · [作者稿式 (1)](https://arxiv.org/pdf/1607.02282) · [网络单纯形作者稿推论 1](https://arxiv.org/pdf/1607.02284) | 一般有预算网络流允许分数流。证明指定目标的最优值可以由整数解达到与证明整个多面体为整数多面体，强度不同。 |
| [Turner，最大优先级匹配，作者稿第 1–2 页](https://arxiv.org/pdf/1512.09349) | 按优先级比较匹配覆盖的顶点数量。覆盖优先级、固定初始匹配的重合数和指定叶边损失需分别定义。 |
| [Fischer 等，IPEC 2021，第 4 节](https://doi.org/10.4230/LIPIcs.IPEC.2021.19) · [Yoshida 与 Zhou，ITCS 2021](https://doi.org/10.4230/LIPIcs.ITCS.2021.58) | 前者要求与初始完美匹配至少有指定交集。后者研究图的边或顶点变化后算法输出的敏感性。需要区别图不变、仅改变整批未通过名额的情形。 |
| [Onn 与 Rozenblit，作者稿定理 2.3](https://arxiv.org/pdf/1208.5639) | 整数集合低维投影的顶点枚举。找出凸包顶点之后，仍须核对中间整数层是否存在对应的匹配。 |
| [Mastrolilli 与 Stamoulis，ISCO 2012，出版摘要](https://doi.org/10.1007/978-3-642-32147-4_31) | 每种颜色有边数上限，讨论可违反颜色限制的双准则近似。应与同时保留固定数量和严格上限的结论区分。 |

## 3　对项目论证的约束

1. 说明上界取等时要交代可变化的参数。视频段数可变、单段费用精度可变、固定费用范围及固定目标向量是不同的数学类。各段的费用余额不能未经证明就合并。
2. 指定边集的修复代价与允许重新选择保留集后的全局最优差需要分别求证。局部反例要同时证明松弛值与最终最优值，才足以用作全局差的反例。
3. 交替路的奇偶性按边数计算。若每段数量已指定，奇数长度的路径只能在同段配对交换。给叶边的证明不能直接移到所有内部边。
4. 依据[原分配表](results/capacity/distance/extension.csv)、[逐视频结果](results/capacity/analysis/video.csv)和[图统计](results/capacity/profiles/graphs.csv)，节点 24 原分配的入端无多前驱，节点 25 原分配的严格通过匹配容量足够补足。两者均不能作为双倍损失的实证。25、23 条仍为原预测端理想改动数。已揭盲结果和[原计时](EXPANDED_OBSERVED.md)未证明稳定降低全流程工时。

## 4　范围与复核入口

本轮定向核查 Crossref、OpenAlex、zbMATH、arXiv、出版页、作者稿和引文。重点检索 biobjective optimization with M-convex functions、bipartite matching with edge and vertex costs、binary costs、priority matchings、budgeted matching、recoverable assignment、sensitivity、jump systems、budget-constrained minimum cost flows、matching extension、pendant edges 和 symmetric difference。部分接口限流。补充 F 中两篇 Büsing 与 Comis 的全文仍缺，见[两项出版记录及摘要](CAPACITY_HR.md)。已核材料尚未定位到具有同一双侧叶边条件与同一代价表述的定理。未知是否有更一般结果可直接推出，不作首创声明。

复核按上述定理与作者稿位置进行，无研究实验命令。原有程序、数据、阈值、计时、失败对照均保留。节点 26 未启动。
