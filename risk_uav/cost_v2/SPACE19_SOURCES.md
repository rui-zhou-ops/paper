# 19B · 按命题核查先例和可主张范围

检索日期为北京时间 2026-12-28。先对照 [18 来源](SPACE18_SOURCES.md)，相同来源只核对关键条款。将直接同题、可直接移用的工具、相似结论分开。以下是本次能核对的范围。检索记录不能证明全世界没有更早的等价定理。

## 1　检索和局限

- [16 组题名查询](space19_search.py) 经 Crossref 每组前 20 条，保留 [查询序号、排名及 DOI](results/space19/discovery.tsv)。320 行按 DOI 去空格、转小写得 319 个，与 [18 题录](results/space18/literature.tsv) 交 37 个，相对该表增加 282 个。没有把预印本和期刊版重复算成两份独立支持。题录按排名和术语筛选，未逐篇读完 319 篇。部分命中为数值差分、机器人最短时间等远邻问题。
- 另以公开网页、arXiv、作者及期刊全文定向核查。主要追加词组包括 “nearly optimal Whitney finiteness counterexample”, “Favard trace norm divided differences”, “sharp Lipschitz selections exact constant”, “lower norm localization band operators”, “quantitative Helly sparse approximation”, “randomized reduction support discrete measure”, “Carathéodory Steinitz pruning”, “unbiased sparsification”, “bounded second differences uniform approximation”, “time series cleaning acceleration constraints”。从 Crossref 第 16 组首项回查 Shevaldin，沿带状算子线索查 Lindner–Seidel 与后继工作。
- OpenAlex 预检受限流，未计入。Crossref 第 14 组第一次连接中断，单独补齐，第一份不全的本地表不作依据。arXiv 2503.19094 的 PDF 未能在此次网页工具打开，只采作者摘要所列保证。另一个 TUHH 预印本链接未能打开，未作证据。没有覆盖封闭数据库及全部非英文全文。以下逐项说明看的是定理、证明、引言还是摘要。原始论文和抓取响应不随仓库发布。

## 2　直接威胁与边界

|来源与定位|已经有的内容|对本文的影响|
|---|---|---|
|[Durfee 等，定义 1.1、定理 1.2、1.4](https://arxiv.org/pdf/1905.02149#page=4)|一维加权最大误差、值域和一二阶差分区间，判定可线性完成|等间隔标量问题直接落入其范围。非均匀时给差分加相邻时长比也能处理。不能主张首次联合约束或首次高效判定。向量欧氏球各坐标耦合，逐坐标运行只给盒约束。求出最优值的复杂度也不回答至少多少观测能近似该值|
|[Song 等，§2.2 Problem 1](https://sxsong.github.io/doc/21tods.pdf#page=8)|速度与加速度约束下进行序列修复，已有全局优化表述|应用动机已有先例。其修复距离、时间窗和任务定义不能直接替代此处的离散欧氏最大残差及全格子集证据|
|[Fefferman–Klartag，猜想 1.2 及随后反例](https://ems.press/content/serial-article-files/38271?nt=1#page=2)|连续 $C^2(\mathbb R^2)$ 插值中，即使允许很小的相对范数损失，也存在无统一有限点数的情形|“局部不能保证近最优整体”已有明确反例。其二维是自变量维数，连续延拓精确插值且改变范数额度。本文是一维时间自变量、可为向量的值、只给位置误差加固定量。要比较的贡献是量化增长率与假设|
|[Fefferman–Shvartsman，定理 1.2](https://arxiv.org/pdf/1801.00325#page=3)及 [Shvartsman，平面半平面选择算法摘要](https://arxiv.org/abs/2503.19094)|有界维凸值的 Lipschitz 选择已有尖锐有限点数，整体允许常数因子。后者给排除指定常数或返回至多三倍常数的选择|删去加速度行后，欧氏位置球上的速度约束正是时间轴上的 Lipschitz 选择。未选时刻可线性内插。允许放大速度会破坏本问题的要求。对偶中加速度还与速度通过位置差分相连|
|[Finiteness Principles for Smooth Convex Functions，定理 2、注 1.1](https://arxiv.org/pdf/2402.16232#page=1)|一维强凸插值，五点数目尖锐，梯度 Lipschitz 上界由 $M$ 到 $5M$|与“五点”很容易混淆。凸性、标量、连续插值和导数损失均不同。本文平面五点的一个来源是四维仿射参数空间的经典 Helly 定理|
|[Shvartsman，式 (1.3) 后的 Favard 讨论及定理 1.3](https://arxiv.org/pdf/1812.00817#page=3) 与 [Shevaldin，摘要及 §1](https://doi.org/10.1070/IM9125)|实线标量数据、差商和导数范数。后者在双向无穷、间隔有上下界的格上研究二阶极值插值|局部差分、粗细网格常数有深厚先例。最小化插值函数的导数范数与固定两项运动上限后比较完整、子集位置误差有不同量词。不能凭使用非等间隔建立新意|

## 3　方法重合与能否直接推出结果

1. [无维数 Helly，定理 1.2](https://arxiv.org/pdf/1806.08725#page=2) 把每 $k$ 集的交与同一球相交，转成一点距每集小于球半径除以 $\sqrt{k}$。设 $K_i$ 为满足全部运动约束且第 $i$ 点残差至多 $q$ 的路径集。如果每次局部解在共同的乘积欧氏球半径 $B$ 内，该定理给共同近似点，再取一个 $K_i$ 中的近邻恢复运动约束，位置多花至多 $2B/\sqrt{k}$。但逐点距离有固定上界时，直接换到乘积二范数已引入 $\sqrt n$，局部延伸还可能漂移。这样代入未给 B1 的 $O(\sqrt n)$ 支撑上界，也未给 C1 的 $O(1/\eta)$。这项比较只排查直接代入，不排除更精细的归约。
2. [Almendra-Hernández、Ambrus、Kendall，定理 1 和引言](https://real.mtak.hu/131747/2/32234.pdf) 以稀疏多面体近似控制交的直径和体积。不能把从许多凸约束中抽少数条视为独有思想。本文要保留全部运动行且只放宽目标，变量维数随时间增长。
3. [Lindner–Seidel，命题 6 及其证明](https://arxiv.org/pdf/1401.1300#page=6) 用有限传播宽度、局部乘法和近似最小增益将带状算子问题局部化。[后续谱包含研究，定理 1.2–1.4](https://ems.press/content/serial-article-files/47828) 也使用有限窗口。**这是重叠窗口方法的重要先例**。设 $T$ 为运动行的转置算子，本文比较 $T(\theta w)$ 与 $\theta Tw$，正是控制二者差值的做法。前者的受限向量、算子下范数和误差与本文归一化的锥对偶目标不同。具体新增候选限于按行中心计数、用粗路径余量估总乘子以及 $Q_r(R-E)$ 的显式不等式。不能把开窗或交换次序产生的边界估计称为新原理。
4. [NeurIPS 2020 离散测度支撑压缩，定理 1–2](https://papers.neurips.cc/paper_files/paper/2020/file/ac4395adcb3da3b2af3d3972d7a10221-Paper.pdf#page=1) 和 [Belík 等，§2](https://arxiv.org/pdf/2510.14916) 说明正权、矩保持及支撑删减已有明确方法。组内保质量与向量和只需维数加一的事实可直接移用。稀疏、随机、保持重心三点单独均不主张为新结果。
5. [Barnes 等，定理 1](https://arxiv.org/pdf/2402.14925) 研究给定稀疏度下非负无偏稀疏化的损失。[Frank–Wolfe 近似 Carathéodory，推论 5.1–5.3](https://arxiv.org/pdf/1911.04415) 给凸组合点的逼近与基数保证。本文每个实现须逐组精确守恒，同时以原时间次序的前缀误差控制小速度乘子的代价。直接逼近一个总向量会丢掉此前缀条件。

## 4　原创性裁决

- 优先送外审的是 B1 的双边阶、B2 的时间与场地联动、C1 的全套精确半径及严格阈值。具体组合在已核对条款中未发现直接等价结果。有界场地和可扩张场地要分别写，圆下界的强迫机制只依赖速度，不能把它说成两个约束同时活跃产生的现象。交替序列提供由二阶差分主导的另一种机制。
- 19C 通过重叠窗口和极点平均缩小上界常数，属于对既有证明的加强。组内压缩、球面平均、Helly、单调分段、优化器和约束清洗均有先例。带符号向量先合并再取模是三角不等式的具体利用，开发增益很小，不宜独立作为主创新。
- 尚无法排除用其他术语发表的离散受限逼近、精确常数的选择问题、带状优化与局部化定理可推出同阶界。投稿前应请逼近论和凸几何同行重点检查等价归约、证明中量词与端点，并据此缩减主张。开发数据不证明首创性、泛化或录用概率。
