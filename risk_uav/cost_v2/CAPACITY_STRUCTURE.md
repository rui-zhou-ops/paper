# 节点 25 补充 E　匹配可扩展性、结构误差与颜色计数的文献核对

**2026-12-24，北京时间。** 以 [8d76e93](https://github.com/rui-zhou-ops/paper/tree/8d76e93dcaa225f35f244b36c565d9322d1b942b) 的公开材料为基准，接续[补充 D](CAPACITY_NOVELTY.md)。本次仅做文献和推导审查，无新实验。原口径见[补充 A](CAPACITY.md)、[数学附录](CAPACITY_THEORY.md)及[工作日志](../../WORKLOG.md)。

## 1　应当分别说明的三个问题

1. 给定一个部分匹配，能否在**不删除其中任何一条边**的条件下补到指定数量？只保证覆盖原来的一组顶点，不一定保留原来的边。
2. 按指定数量选满时，预测损失预算能否满足？理想化改动条数只计选中边的预测费用改变。
3. 若还用事后参考限制严格未通过数，同一个选择能否同时通过？未确认也算未通过。逐视频预测预算与全批严格分母沿用原规则。

## 2　直接相关文献

| 文献与位置 | 已有结论及边界 |
|---|---|
| [Deniz 等，Discrete Optimization，2017](https://doi.org/10.1016/j.disopt.2017.08.002) · [作者稿引理 1.1、推论 1.2](https://arxiv.org/pdf/1612.08531) | 极大匹配大小覆盖从最小极大匹配数到最大匹配数的整数区间。增广时可以保留原顶点的覆盖，原边可能改变。经典 matching gap 计量匹配大小差。 |
| [Ducoffe 与 Popa，作者稿第 2 页](https://arxiv.org/pdf/1804.09407) · [Karp 与 Sipser，1981](https://doi.org/10.1109/SFCS.1981.21) | 在普通最大匹配中，度一端点与唯一邻居配对可由交换实现。边具有费用或颜色后，替换时还要核对费用和名额。 |
| [Yannakakis 与 Gavril，1980](https://doi.org/10.1137/0138030) · [Demange 与 Ekim，2008](https://doi.org/10.1007/978-3-540-79228-4_32) | 最小极大匹配与边支配问题的复杂度。不能将这类困难性直接归给给定费用下的复接优化。 |
| [El Maalouly 与 Lakis，SOFSEM 2026](https://doi.org/10.1007/978-3-032-17801-5_21) · [作者版第 3 节](https://arxiv.org/pdf/2510.12552) | 匹配可扩展性可用邻域类型处理。只提出部分低费用匹配可能补不满，不能独立构成一般方法贡献。 |
| [Armbruster 等，ICALP 2026，第 5.2–5.3 节](https://doi.org/10.4230/LIPIcs.ICALP.2026.13) | 普通与升级的边副本、非完全图和额外计数已有讨论。乘法成本下的强多项式结论有特殊前提。 |
| [Büsing 与 Comis，预算颜色匹配](https://doi.org/10.1016/j.endm.2018.01.026) · [多预算匹配](https://doi.org/10.1002/net.21802) | 前者核到题录和下行文献备注 11 的转述，后者出版摘要明确讨论固定预算维数、有界树宽上的伪多项式算法。本次均未取得全文。 |
| [Vardi 与 Zhang，作者稿 v3，备注 11、第 5.3 节](https://arxiv.org/pdf/2209.13063) | 定理 23 和推论 27 涉及有界树宽图的颜色计数动态规划。其存在性判定与原项目的最低预测费用表不完全相同。 |
| [Aprile 与 Di Summa，Discrete Optimization，2026](https://doi.org/10.1016/j.disopt.2026.100956) · [作者版定理 3](https://arxiv.org/pdf/2603.18754) | 以线性规划松弛为基准，控制红边、蓝边数量和总匹配大小的加性误差。蓝边数容许少 1。不能直接当作严格约束下的费用改动数证明。 |
| [Fischer 等，IPEC 2021，第 4 节](https://doi.org/10.4230/LIPIcs.IPEC.2021.19) | 已有研究固定初始完美匹配，要求后续选择保留一定交集。本项目原补充 A 允许重新选择匹配，保留费用与保留原选择含义不同。 |

## 3　后续写作时的核查项

- 区分固定图和可新增边。用已有下界分配数量时，若想在固定图上构造可行解，每段数量不能超过最大匹配大小。
- 同时报告固定数量和“至少达到目标”的量词。只有逐视频预测均值时可删除最大费用边。附加全批严格比例后，减少总量也可能减少可用的未通过名额。
- 现有[逐视频图统计](results/capacity/profiles/graphs.csv)中，冻结层每段的 edges 与 heads 之差最多为 1。按[建图代码](capacity_build.py)，heads 是非孤立入端数。简单二分图的环至少需要两个入端各有两条关联边，所以两批逐段冻结图均为森林。应保留原分量枚举和树形动态规划的对照。此观察不推广到全部合格候选图。
- [原改动表](results/capacity/distance/bounds.csv)的 25、23 条仅涉及预测预算与理想降零。[原联合表](results/capacity/analysis/joint.csv)的 13、17 条是未改分数时事后叠加严格参考的容量。二者不能拼接为已经求出的联合最少改动数，更不证明实际工时降低。

## 4　检索范围

使用 Crossref、OpenAlex、arXiv 和引文追踪。关键词包括 matching gap、minimum maximal matching、pendant vertex、equimatchable、matching extension、recoverable assignment、budgeted colored matching、treewidth、assignment with upgrades。按图结构、改变对象、比较基准、精确与近似条件筛选。部分接口限流，部分出版页面仅取得题录或摘要。没有做全库查新认证或首创断言。未复跑历史程序或改动任何数据。节点 26 未启动。
