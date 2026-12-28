# 19F-D　先例复审及论文定理取舍

2026-12-28 北京时间。[19B 对照](SPACE19_SOURCES.md) · [19E 对照](SPACE19E_SOURCES.md) · [题名查询词](space19f_search.py) · [逐项 DOI 与去重](results/space19f/discovery.tsv)

## 检索边界

12 组 Crossref 题名检索各 20 个。第六组首次 TLS 中断，重用缓存补齐，240 条含 234 个不同 DOI。去掉 18、19B、19E 三份发现表已有标识后余 194 个。按 DOI 小写并去掉网址前缀，未做预印本与正式版的全文合并。这是检索覆盖记录，包括同词异义的远邻，不能等同于精读数。OpenAlex 限流，未计入。另查 arXiv、出版社、作者稿与公开学位论文。补充组合有 bounded double integrator、prescribed endpoint velocities、Lipschitz extension prescribed integral、interval piercing、implicit hitting set、critical constraint、smallest MUS、minimum span infeasible subsystem、exchange Chebyshev approximation 和 swap steps。无订阅库完整覆盖。少数旧链接本轮未能直接打开，沿用上轮书目，未以此排除其可能含有等价结果。

## 逐项归约和风险

|本项目环节|核阅位置|对候选贡献的影响|
|---|---|---|
|一、二阶差分及最大误差|[Durfee 等，定义 1.1 及定理 1.2](https://arxiv.org/pdf/1905.02149#page=4)给出标量拟合与形状限制算法|原始标量问题已有强先例。二维欧氏球不能靠逐坐标判断。该文的求最优值问题也未要求只通过最少几个观测确定该值|
|运动规划和端状态|[Tate，1991，第四章](https://srtate.github.io/old/papers/thesis.pdf#page=50)讨论欧氏速度加速度限制及近似规划。[Ardakani 等，摘要及模型](https://lucris.lub.lu.se/ws/portalfiles/portal/5422599/8053861.pdf#page=3)研究固定时长连续轨迹及二次代价。另见 [Hauser 与 Ng-Thow-Hing](https://doi.org/10.1109/ROBOT.2010.5509683)，本轮题录第 2 组第 1 条，旧全文链接未重新打开|端状态衔接、梯形速度、降低峰值的运动学思想均不宜独占。待核的是非均匀边中点、位移按边时长求和、两个独立速度球的全称量词、任意欧氏维数下恰由一维反向包络决定半径的合并结论|
|一维上下包络|[Petrakis，定义 2.1 和定理 2.3](https://arxiv.org/pdf/1804.06757#page=9)给出 McShane–Whitney 极端延拓|标量指定端速公式可直接用该工具，截到速度区间再作凸组合即可。向量充分性须再证明一个共同中心能够实现所有方向，同时满足净位移约束|
|小集到全局|[Fefferman 与 Shvartsman，定理 1.2](https://arxiv.org/pdf/1801.00325#page=3)和 [Shvartsman，2022，定理 1.2](https://ems.press/content/serial-article-files/39094#page=2)给出 Lipschitz 选择有限性原理和常数|要逐项核对放大的是 Lipschitz 常数还是观测球半径。此处固定两道运动上限并保留所有时间格。不能拿一般有限性结果直接声称这里也有绝对常数个点，也不能仅凭措辞差异认定新颖|
|冲突与命中|[Ignatiev 等，命题 1](https://alexeyignatiev.github.io/assets/pdf/iplms-cp15-preprint.pdf#page=2)给出最小不可满足集和极小修正集的命中对偶。[Bendík 等，定义 2](https://arxiv.org/pdf/1708.00400#page=4)明确关键约束属于每个不可满足子集|在固定 $q$ 下运动行是背景，位置球是可选约束组。删除可修复的区间必须被任何冲突命中，保护单点属于直接应用。这部分不作为新定理|
|锥系统及证据|[Kellner、Pfetsch 与 Theobald，摘要、引言](https://www.math.uni-frankfurt.de/~theobald/publications/infeasible-subsystems.pdf)讨论不可约半正定系统和极点支撑的方向性限制。[Basu 等，证据框架](https://arxiv.org/pdf/2111.05225)讨论优化中的 Helly 系统|不能将一个最优对偶向量的非零组直接当成最少数。程序仍须逐组验证、枚举或给独立下界。不能将别的系统的困难性直接搬来|
|区间计数|[Aharoni、Holzman、Zerbib，定理 1.1(a)](https://arxiv.org/pdf/1605.01942#page=2)回顾 Gallai 区间定理|正反向贪心、最大不交数等于最少命中数均属经典结果。利用隐式补集查询仅是实现。可考察的数学问题是这个松弛在运动模型内究竟会差多远|
|位置更换|[SIAM 多点交换论文摘要](https://epubs.siam.org/doi/10.1137/0712004)已有线性规划的切比雪夫交换算法。[Lacoste-Julien 与 Jaggi，第 6 页](https://arxiv.org/pdf/1511.05932#page=6)讨论活跃原子的移除与交换|本轮直接更换观测约束的索引集合，每次用上下界验收，目标按数量和包络排序。交换思想非新，不能移用这些方法的收敛率|

## 论文取舍

1. **建议主定理群**为[经勘误的支撑数量阶](SPACE19.md)。写清固定容差与缩小容差的两个渐近过程，分别列场地、时间、维数和常数依赖。重点复核不等间隔下保矩分组和大圆下界。若论文篇幅有限，主文优先保留固定正容差、正间隔上下界、$d\ge2$ 的匹配上下界。
2. **局部性副定理**选[精确衔接和自由端推论](SPACE19F_MATH.md)。逐项证明必要性和向量充分性。旧统一常数、离散精确预算和实际端速度不可混作一个最优性结论。与已有运动学构造近，单独作为主贡献风险较高。
3. **边界反例**选[连续修正区间的下界可以只有 1](SPACE19F_ORDER.md)和[远对与短窗分离](SPACE19E_SPAN.md)。前者复用了大圆下界，宜作推论。任意加密四点例可说明为什么只删观测不删运动格。定理与例子不应拆成多项首创。
4. **计算支撑**用 F2 与 F3 的失败、证据和成本。全体开发段 $W=J$ 是带分母的有限数据结论，理论反例同时保留。F3 最坏可能指数级，代码与核验适合附录。没有测量人工节约、无参考异常识别、定位改进或独立泛化。

未核到同时覆盖全部假设与结论的直接等价定理。现有技术足以推出若干单独步骤。仍需外部专家独立审查连续控制、向量值延拓或逼近论下的等价推论，以及原增长阶证明。不能据此声称首创或达到录用要求。
