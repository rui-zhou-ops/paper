# 19T 等价结论与先例复核

北京时间 2026-12-30。承接 [19S](SPACE19S_SOURCES.md) 的 60 条文献与证据层级，本次集中考察“只保留一个平移”的已知工具和新问题。合入并行 [19S2](SPACE19S2_SOURCES.md) 的 Chalmers 1976 后，正文增加 [62]–[66]。以下“未见”仅指列出的材料，不是优先权结论。

## 能直接还原的部分

- [Glover 1975，原文第 434 页](https://leeds-faculty.colorado.edu/glover/fred%20pubs/60%20-%20surrogate%20-%20theory%20-%20OR%2075.pdf#page=2) 已研究用代理约束代替原约束及其对偶。本文先沿最优运动方向投影，再按中心固定相对系数，形成多个半空间。对半空间求最大模距离，使用已有范数对偶与严格可行强对偶。定理 15 的等值和互补性很大程度是经典凸分析的应用，不能独立包装成一般新对偶定理。特有之处在于原格上保留哪些行、同中心必须共用权、何时达到原窗口值以及能核验哪些漏检。
- [Ubhaya 1979，第 347 页定理 3.2](https://www.sciencedirect.com/science/article/pii/0022247X79902932) 给出离散凸逼近与最大凸下界、最大间距之半的关系。出版页面文本有识别噪声。[Cullinan 2010 预印本，第 5–7 页定理 2](https://arxiv.org/pdf/1007.4518#page=6) 直接给出一侧形状限制下的构造并追溯前人。用负残差做凸逼近，符号翻回即得正文弦公式，明确列为已有结果。Cullinan 参考末尾的年份与正式期刊记录不同，本稿采用出版社与 Crossref 的 1979。另核 [Zwick 1987](https://doi.org/10.2307/2322845) 及 [Weinstein 与 Xu 1991](https://digitalcommons.odu.edu/mathstat_fac_pubs/119/) 的连续情形题录和摘要，未用作离散定理证明。
- [Dilworth、Howard、Roberts 2002，定理 2](https://people.math.sc.edu/howard/Reprints/ulam-hyers.pdf) 已研究在单纯形顶点控制函数、由近似凸性给出极值函数和最佳常数。其组合规则与本文不同。这里插值比例由指定时间网格决定，可选端点还受原始索引跨度限制。若去除跨度限制，每个内点可直接用两端，K=1，原问题中的局部传播随之消失。不能以“近似凸极值函数”为独立创新。
- [Bertsekas 与 Tsitsiklis 1991，第 3 节命题 2](https://web.mit.edu/dimitrib/www/Stochasticsp.pdf) 的有限随机最短路框架包含本递推。把两个端点合并为零费用终点，动作是可用弦，转移概率是时间插值系数，每步费用一。全部策略都有有限吸收均值。唯一性、线性策略求值与策略改进是既有结论。普通[赌博达到目标概率](https://www.randomservices.org/random/games/Optimal.html)的最优化目标与最小期望吸收步数不同。本文定理 16 候选贡献是**该值恰为全约束拟合与单片之比的精确最坏值**，从受限插值反构造可实现的全轨迹、取等传播和等步长误差至多一的界。一般动态规划本身不作贡献。
- 两个分离方向分开。命题 14 在指定缩步族上实现 $C=Q$ 而 $B/E$ 趋零。S13 另给出等步长加密且全变化乘子正时 $C/Q$ 趋零。已对照 [带状算子权优化，第 3.2 节](https://arxiv.org/pdf/2401.03984#page=35)，其二次型比值不同。不能由构造推出开发数据的漏检机制。

## 仍有风险的早期论文

[Chalmers 1976](https://doi.org/10.1090/S0002-9947-1976-0440868-7) 的 AMS 直链在 19T 返回 HTTP 403。并行完成的 [19S2 原作核查](SPACE19S2_SOURCES.md) 已经从 [期刊版](https://www.ams.org/journals/tran/1976-223-00/S0002-9947-1976-0440868-7/S0002-9947-1976-0440868-7.pdf) 核对第 105、107–108、122、127–129 页，已合入定稿。本轮不把这项继承证据重复计为独立获取。第 2 节定理 1 的凸包判据无需 Haar 假设。速度及速度变化可分别写为一阶导数平均和二阶导数的三角核积分。相邻核重叠，不能直接套用分离支撑的积分例，也不能仅凭差分形式排除一般推论。[Brannigan 1981](https://academic.oup.com/imajna/article-abstract/1/2/169/720135) 的摘要已包含带一般线性限制、秩亏或病态的离散逼近；[Brannigan 1985](https://epubs.siam.org/doi/abs/10.1137/0722001) 的摘要明确不要求 Haar 条件。两者公开全文本次均未取到。[Brannigan 1983](https://doi.org/10.1016/0021-9045(83)90092-8) 另核题录，未新增全文判断。

可直接看出在标量固定观测集上，观测矩阵取坐标行，约束矩阵取正负速度与正负速度变化行，确实落入一般线性约束的 Chebyshev 框架。只证明一般最优性、计算某给定窗口或存在某个紧约束集，均不足以区分先例。仍应由全文核查三项。第一，H 集在消除运动行后是否已经等价于指定观测集的存在性与反构造。第二，是否限定选自同一全最优乘子的同中心非负缩放。第三，是否同时研究所有短区间和完整约束最优半径之比，并给出可实现的精确最坏常数。没有看到全文不能据摘要排除。

## 检索与材料

- 网页、出版社、作者公开稿和 arXiv 交叉检索。重点词组包括 discrete Chebyshev linear restrictions、H-sets、surrogate constraint duality、discrete convex approximation greatest convex minorant、local chord defect、extremal approximately convex functions、controlled martingale exit time、stochastic shortest path proper policies、band operator localization。除题名查询外，分别按半空间距离、单边弦缺口、局部到整体稳定性及吸收时间四个等价对象反查。
- 按 DOI 查询 Crossref 与 OpenAlex。十条期刊记录的题名、卷页与来源已核，另查 Cullinan 的 arXiv 记录并按原稿题头核名，未把其标作正式期刊。公开正文与公开补件同时检索，下载器首批五个 DOI 未取得原件。指定公开链接另取到 Glover 原文，Ubhaya 与 Cullinan 通过公开网页核读。未取得可核验的新增出版补件，不能断言不存在。未上传稿件和轨迹。
- [Mathematics 作者指南](https://www.mdpi.com/journal/mathematics/instructions) 要求作者负责、披露相关生成式 AI 用途、确认投稿函必要声明等。正文和附录仍为作者审阅稿。出版许可、署名及既往投稿关系没有由本次核查解决。
