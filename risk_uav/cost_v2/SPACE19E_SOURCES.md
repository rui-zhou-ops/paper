# 19E-D · 原创性复审

北京时间 2026-12-28。先比对 [18 来源](SPACE18_SOURCES.md) 和 [19B](SPACE19_SOURCES.md)。[12 个 Crossref 题名查询](space19e_search.py)各取前 20 个，保存[检索序号、排名、DOI 及历史命中](results/space19e/discovery.tsv)。240 条，按 DOI 去重 229，较两份历史表新增 210。后者指题录标识，含远邻和可能的版本差异。没有逐篇阅读全文。OpenAlex 预检受限流，未计命中，未覆盖全部非英语或订阅数据库。以下另以公开论文、作者稿、教材、arXiv 和出版社摘要核对直接威胁，重复工作只核对相关命题。没有把网页搜索结果与 DOI 条数相加。

|问题|已核到的先例|本轮判断|
|---|---|---|
|运动限制和一致逼近|[Durfee 等，定义 1.1、定理 1.2](https://arxiv.org/pdf/1905.02149#page=4)处理标量加权最大误差和一、二阶约束。[Brannigan，1981，摘要](https://academic.oup.com/imajna/article-abstract/1/2/169/720135)已有线性约束离散切比雪夫逼近的交换算法|标量拟合和反复选活跃约束已有强先例。二维欧氏范数不能简单分坐标等价求解。未从标量效率结果推出近似支撑的最短包络|
|证书与舍入|[Jansson，摘要及锥规划部分](https://arxiv.org/pdf/0707.4366)已讨论二阶锥的严格误差界和舍入|不能主张首次验证浮点解。A1 的可归档内容是把遗漏系数在整型转置上精确消去并核查两类运动成本|
|两锚与累加|[Cao、Wen、Yuan，引言](https://arxiv.org/pdf/2307.00358)研究线性外推误差。[Tibshirani，附录的累加及差分算法](https://arxiv.org/pdf/2003.03886#page=71)涵盖非均匀离散样条运算。另见 19B 的保矩压缩来源|仿射权、二重前缀和、凸函数弦差都属已有工具。单原子代价由二次函数直接给出。具体组合可作推论和算法说明，不适合独立主打|
|两组预算|[Mavrotas，2009](https://www.sciencedirect.com/science/article/pii/S0096300309002574)将次目标改写成约束。[Ogryczak、Śliwiński，摘要](https://www.ia.pw.edu.pl/~wogrycza/publikacje/artykuly/mylncs06.pdf)讨论按排序结果的字典序极小化|B1 是预分组、留有微米余量的两阶段约束优化。它没有逐个极小化全部有序残差。条件函数的斜率和反证可由紧凸分离推出|
|直接找合规路径|[Boyd、Vandenberghe，`11.4.1 式 11.19](https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf#page=593)给出公共违反量的第一阶段问题|B4 把违反量改符号，应用到以米计的锥行和严格阈值。可报告同一四点下 785 个正证、104 个反证。公共余量方法本身已有先例|
|最小冲突集|[Amaldi、Pfetsch、Trotter，引言](https://www.math.ucdavis.edu/~deloera/MISC/LA-BIBLIO/trunk/Trotter/16100045.pdf)区分不可约与最小基数。[Basu 等，摘要和证书框架](https://arxiv.org/abs/2111.05225)从 Helly 系统研究证明大小|取 $q=E-\eta$ 后，最少位置数相当于只按位置组计数的最小不可行子系统。一般线性系统的困难性不能直接移用。$k\le W\le J$ 本身是定义推论|
|局部与整体|[Fefferman、Shvartsman，定理 1.2](https://arxiv.org/pdf/1801.00325#page=3)从小集选择推出允许常数倍的整体 Lipschitz 选择。19B 已比对 Whitney 延拓、导数极值、带状算子局部化|固定运动常数、只增加位置拟合半径的量词不可删除。固定时长反例的分段饱和二次函数与经典完美样条十分接近，不能把交替符号或二阶饱和单独写成贡献|
|端状态衔接|[Hauser、Ng-Thow-Hing，ICRA 2010，第 3 页起](https://fileadmin.cs.lth.se/ai/Proceedings/ICRA2010/MainConference/data/papers/0280.pdf#page=3)研究受限速度和加速度的端状态插值及固定时间问题。[Hauser，轨迹生成教材](https://motion.cs.illinois.edu/RoboticSystems/RobotControl.html)讨论梯形速度曲线|加速、匀速、减速是标准构造。沿反方向取两端速度得到的连续最坏常数也很容易从一维包络推导。值得送审的是不均匀离散中点、欧氏向量端速度全称量词、无内部位置限制下的精确预算和由它推出的不可再删集合相邻间隙界|

补充检索围绕 “minimum span infeasible subsystem”, “shortest contiguous infeasible subsequence”, “Helly systems certificates”, “perfect splines interpolation minimum derivative”, “bounded acceleration shortcuts fixed time”, “double integrator bounded velocity state transfer” 及对应的轨迹简化术语。约束删除、最短子序列有不少仅题名相近的命中。没有用跨领域题名作定理证据。出版社页面只核到摘要或片段时，未据此排除全文里可能更强的先例。

**判断。** 最值得进一步审稿的是[跨度附录](SPACE19E_SPAN.md)中三个能在同一物理上限和正容差下实现的分离族，以及有明确量词的离散衔接推论。抽象集合系统中完全可以指定一个远距离二元冲突和一个局部三元冲突，故抽象分离并无充分新意。需要展示它们确实来自同一离散运动模型，且所有其他对或删除后的全量观测均按严格标准处理。本轮未核到逐项等价的组合定理。已有工具很强，不能排除已有推论、换名结果或更早的直接构造。建议将 19A–C 的支撑增长阶留作主线，19E 作为边界和可核验证据，接受独立证明审查后再决定主定理范围。
