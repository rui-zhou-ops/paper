# 19L-D 命题级原创性核查

检索时间 2026-12-28 北京时间。以 [19K 的等价性记录](SPACE19K_SOURCES.md) 为基线。此次补查投影后指定支撑、正负取等、局部误差、最短区间和非均匀差分逆。检索不含未公开观测。学术检索专用服务未挂载，OpenAlex 主题接口首次请求 429。改用网页、作者公开稿、期刊、Crossref、OpenAlex 的具体 DOI 记录及 Semantic Scholar 的公开状态。OpenAlex 对 Lindner 的一次 TLS 读取未成功，Crossref 成功。无权访问的全文没有当成已读。这里的排查不保证无其他先例。

## 一维指定集合

- 词组包括 discrete Chebyshev linear constraints H-sets Brannigan、minimal extremal signature alternation constrained derivative approximation、Lipschitz polytope weighted graph tight edges projection、perfect splines discrete extremal sequences。查看 [Brannigan，1985，SIAM 出版页](https://epubs.siam.org/doi/abs/10.1137/0722001) 的摘要，明确给出一般线性限制、H 集刻画和上升交换方法。Crossref 题名、作者、卷页一致，OpenAlex 与 Semantic Scholar 均标为关闭，另查公开存档未得到可核验正文。这是最大剩余文献风险。必须核其 H 集投影后是否已有指定观测集的双向分类，特别是对固定差分矩阵、任意正间隔、任意两端以及可实现唯一最小集的推论。
- [Schaback，H-Sets for Kernel-Based Spaces](https://num.math.uni-goettingen.de/schaback/research/papers/HSfKBS.pdf) 第 1、3 节把 H 集与线性泛函及优化联系起来。已知的符号支撑、误差极值证书、极小线性关系不宜独立宣传。对线性空间的消去条件还需处理本题正运动行惩罚、饱和面和积分映射。
- 重核 [Durfee 等第 2 页式 (1)](https://arxiv.org/pdf/1905.02149#page=2) 的零权差分拟合和 [Gordon、Petrov 引理 1、定理 3](https://amj.math.stonybrook.edu/pdf-Springer-final/017-0063.pdf#page=4)。前者涵盖指定标量子集求值，后者对所选边长仍为最短路的图可以测试同步取等，严格情形可按 19K 缩短非选边。故不能把“固定跳变序列能否实现”当原创。仍需证明投影面秩迫使每个内部跳变独占自由块、符号交替，及反向实现指定观测集。命题 4 最有区分度的是按计数、末符号保留一个开区间为何无信息损失，未证明时间最优。

## 窗口与证书

- 词组包括 band operator lower norm sine localization tridiagonal、discrete IMS localization partition quadratic error、second differences dual certificates contiguous windows。对照 [Chandler-Wilde 等第 3 节](https://arxiv.org/pdf/2401.03984) 及 [Lindner、Schmidt](https://doi.org/10.7153/oam-2017-11-80)。平移加窗、正弦权和低阶差分不是独创。谱量、局部算子下范数与本题带固定运动惩罚的向量模之和不同。使用同样的试函数不足以直接给出定理 8、10 或方向条件。本文可单列的候选贡献是带惩罚分片后的额外质量、只控制左右差的平方量、排除一切有限 H 证书的周期族与任意真子集旋转下界。未证明最优常数。
- 搜索 shortest segment satisfying a sum constraint、shortest subsequence monotone queue。核读 [Chen、Chao，2005，第 4 节](https://www.csie.ntu.edu.tw/~kmchao/papers/2005_IPL_Longest.pdf#page=4) 和 [IEICE，2010，摘要](https://www.jstage.jst.go.jp/article/transinf/E93.D/2/E93.D_2_250/_article/-char/en)。线性搜索最短区间有直接先例。命题 12 的贡献限于把本问题的截取评分化到两个端点修正和四处对偶损失。只对固定行向量、固定舍入规则作最短性声明。四点反例证明不能替代全局搜索。
- 搜索 discrete Green function nonuniform grid、second differences spline inverse divided differences trend filtering、interpolating curves minimizing acceleration。对照 [Tibshirani 的离散样条原文](https://arxiv.org/pdf/2003.03886)、[期刊版](https://doi.org/10.1561/2200000099) 及 [Kaya、Noakes 的出版摘要](https://epubs.siam.org/doi/10.1137/12087880X)。前者有系统的差商与逆运算，后者对给定点精确插值降低峰值加速度。两端零矩、两次累加、Dirichlet 核和速度曲线半程点估计本身均属基础工具。命题 13 的作用是从完整拟合保留内部系数，给出可检验的位置损失界。附加试算与通用最优定理分开。
- 三条新增引用均已由 Crossref 和 OpenAlex 逐项核过 DOI、期刊卷页，并对照公开原文或出版页。Chen 与 Chao 为 10.1016/j.ipl.2005.08.006，卷 96 页 197–201。Kaya 与 J. Lyle Noakes 为 10.1137/12087880X，卷 51 页 442–464。Tibshirani 为 10.1561/2200000099，卷 15 页 694–846，使用正式题名。原 22 条沿用上轮核查，未声称本轮逐篇重读。

## 投稿判断

[Mathematics 作者指南](https://www.mdpi.com/journal/mathematics/instructions) 当前允许首次自由格式，要求摘要、相关文献、方法结果、数据说明、投稿信和适用声明。生成式工具的实质参与应按指南披露。以指定集合分类和局部误差理论为主线，保留方向充分条件不增加道路适用数及四点失效例。早期模型、通用核、扫描步骤和上下界常数单独作贡献的风险较高。投稿前仍需取得核心先例正文、人工复推、确认数据权利及真实作者声明。未对外投稿。
