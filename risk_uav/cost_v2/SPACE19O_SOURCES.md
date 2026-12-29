# 19O 已有工作与原创性复审

北京 2026-12-29。以 [19N 来源表](SPACE19N_SOURCES.md) 为基线。用出版方、作者公开版、Crossref、DataCite 和机构目录核查。按原稿顺序分批处理原 53 条，增引两篇后正文共 55 条，检查首次出现顺序与补充材料手写引文。以下列主张边界，完整分项核查表随作者包保存在本地。书目核对、摘要阅读、局部定理核查和全文复审的证据强度不同。

## 已知结论具体覆盖了哪一步

| 对照来源 | 本轮判断与改稿 |
|---|---|
| 新增 [M. Brannigan 1983，Lemma 1 和 Corollary 1](https://www.sciencedirect.com/science/article/pii/0021904583900928) 与 [Müller 和 Regensburger 2016，定理 3](https://www.frontiersin.org/journals/genetics/articles/10.3389/fgene.2016.00090/full) | 正依赖系数到比例的唯一性、沿零向量消去系数、保符号分解均已有依据。在定理 2 前后明确归因。需要比较的是短运动行的关联计数与取等，不主张一般消元创新。 |
| [Brannigan 1985，SIAM](https://epubs.siam.org/doi/abs/10.1137/0722001) 与 [Kamalov 和 Protasov，定理 5.2 及注 5.4](https://journalofconvexanalysis.com/articles/jca34025/jca34025.pdf?v=3#page=13) | 前者的摘要已覆盖一般线性约束的离散切比雪夫逼近、H 集和交换法。本轮另循 DOI、准确题名、作者机构、引文、[OpenAlex](https://openalex.org/W2018975689) 和公开仓储核查，未取得该文合法全文。不能把读到 1983 文当作读完 1985 文。等式投影不能无条件替代不等式乘子符号。例取一步变化上限 1，观测 (1,0)，候选 (0,1)。带符号残差向量在活跃行正交补上能相抵，但直接取观测可使误差为零。此反例只针对忽略符号的推广。后者按刊方正式 2027 卷年列出。 |
| [Durfee 等，原问题定义](https://arxiv.org/pdf/1905.02149#page=2) | 对给定标量子集，保留者权一、其余权零，除以后段时距的差分换算后已有求值框架。避免除零可对删去位置沿保留锚点加冗余速度界。固定网格上哪些集合能反过来成为不可删集合仍须另证。 |
| [Gordon 与 Petrov，定理 3](https://amj.math.stonybrook.edu/pdf-Springer-final/017-0063.pdf#page=4) 与 [D’Alì 等](https://www.combinatorics.org/ojs/index.php/eljc/article/view/v29i3p24) | 指定紧边的非严格可行判据已有。把非指定边及连向零点的边统一略缩，要求指定边仍为最短路长度，则严格版本由此推出。定理 3 应强调位移投影的秩、内跳一一占据自由块、反向构造与必要性。暴露面相加由线性函数逐项最大化自证，[Mukhi 等](https://arxiv.org/html/2503.23458v2) 只作相关应用背景。 |
| [Geng 等，定理 5 与备注 3](https://arxiv.org/pdf/1910.07672) 和 [Wachsmuth](https://www.sciencedirect.com/science/article/pii/S0167637712001459) | 最小保值集合、非退化下对偶稀疏性和乘子独立性已有。正文容许多个最小支撑。引理 1 改为平方可微模型，补上 [凸优化第 5.5.3 节](https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf#page=257) 的适用条件。命题 11 为轨迹系统的可验证充分条件。 |
| [Shvartsman 长版定理 1.3](https://arxiv.org/pdf/2503.19094v2) 与 [Fefferman 和 Klartag](https://web.math.princeton.edu/facultypapers/Fefferman/counter_mar13.pdf) | 前者三倍界限于平面最大范数下半平面的选择。后者的二维定义域 Whitney 反例不能代替一维离散时间的反例。此处固定两项运动上限，仅增加位置拟合半径。 |
| 新增 [Lindner 与 Seidel 2014，命题 6 及证明](https://arxiv.org/pdf/1401.1300#page=6)，[Lindner 与 Schmidt](https://arxiv.org/pdf/1606.03941#page=2)，[Chandler-Wilde 等](https://arxiv.org/pdf/2401.03984) | 一维带算子下范数的局部化在 p=1 已有逆长度估计。正弦权和优化权并非新工具。本文把运动惩罚精确分摊，处理同一位置的方向抵消，在附加条件下证明二阶界，并给出运动可行的取等量级族。应继续核对能否通过其他算子的构造归约。 |
| [Roos，Closeness of convolutions](https://projecteuclid.org/journals/bernoulli/volume-16/issue-1/Closeness-of-convolutions-of-probability-measures/10.3150/08-BEJ171.pdf#page=3) 与 [自卷积峰值](https://arxiv.org/abs/0907.1379) | 核查概率卷积平滑、平移总变差、峰值、负实根与有限系数极值。定理 12 在投影参数属于单位区间时等价于优化两点卷积与其一次平移的距离，采用差分绝对和，等于概率总变差距离的两倍。其余参数允许有符号。须同时说明有限长度奇偶常数、平台取等和真实运动行的代数实现。近邻工具不能当成整个结论的独创性证明。 |
| [Buchin 等，期刊正式次序](https://josis.org/index.php/josis/article/view/19) 与 [Chen 和 Chao](https://doi.org/10.1016/j.ipl.2005.08.006) | 一般区间扫描和切分已有，O1/O2 作为本任务的免训练实现比较。前者作者次序与 DOI 元数据有出入，采用期刊页和 PDF 的 Buchin 在前。 |

## 等价结果排查及余留风险

本轮补查 constrained discrete Chebyshev approximation、minimal H-sets、tight edges Lipschitz polytope、lower norm localization band operators、one-step shift Bernoulli convolution total variation、minimum peak polynomial negative root、geometric test convolution variation lower bound 等组合，沿最接近文献核定理和原假设。按目标函数、可选变量、范数、常数、量词及取等族逐项比较。检索噪声较大，尤其是生成函数和小正质量条件。未在已核材料中定位到以下完整等价结果，不能据此宣布首次发现。

1. 固定标量网格的指定观测支撑逆刻画，连同可达区间递推和反向构造。
2. 运动限值完全固定的平面旋转族与有界抵消条件下的上下同阶。
3. 共用权列的精确投影常数、受限运动行实现，以及命题 S3 在最优证书集合上对增长网格一阶主项的充要判据。S3 的各个工具，包括透视函数、二阶锥、几何权与阈值分组，均按通用工具处理。

最高优先缺口仍是早期受限逼近全文、跨术语等价检索及独立数学同行审阅。按 [Mathematics 作者指南](https://www.mdpi.com/journal/mathematics/instructions) 检查摘要、材料、作者责任及生成式 AI 披露。模板处于作者审阅状态，不能代替全体作者确认。
