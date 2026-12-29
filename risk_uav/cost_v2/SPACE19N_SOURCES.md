# 19N 原创性复审与文献边界

2026-12-29 北京时间。在 [19M 核对表](SPACE19M_SOURCES.md) 上针对最接近的结果查缺。学术 MCP 不可用。按题名、DOI、作者、引文链、H-sets 与受限逼近、差分算子局部化、概率卷积峰值和最短区间分别查出版网页、开放论文、Crossref 与 DataCite。没有把元数据匹配等同于通读原文。

| 已有工作与证据范围 | 对我们的限制及差别 |
|---|---|
| [Brannigan 1985，SIAM 摘要及书目](https://epubs.siam.org/doi/10.1137/0722001) 和 [Schaback，H-sets for kernel-based spaces，定理 1–3](https://num.math.uni-goettingen.de/schaback/research/papers/HSfKBS.pdf) | 前者处理一般矩阵和线性约束并以 H 集表征解，后者清楚展示线性优化、符号与有限极值集的关系。一般证书、交替或支持集刻画不能单列为创新。继续以作者、题名、1977 年早期 H-set 文献和引用链查找，未取得 1985 年文章的合法全文。无法排除内部推论，不能声称已完成等价性终审。 |
| [Durfee 等，式 (1)](https://arxiv.org/pdf/1905.02149#page=2) | 固定标量子集求值可用 0/1 权重表达，速度差还要按后一时间间隔换算。正文仅主张原网格上的指定集合可实现性、严格松弛、最大基数与压缩递推。需要检查早期文献是否已有投影后的一跳一自由块论证。 |
| [Chandler-Wilde、Chonchaiya、Lindner，尤其第 3.2 节](https://arxiv.org/pdf/2401.03984) | 带状算子的窗口局部化、正弦权、优化权向量已有研究。本文的目标是完整最优乘子的各片欧氏模之和扣除完整质量，且运动罚项的合计严格不变。本文定理 12 还给出方向投影、偶数宽度代数根以及满足原运动行的取等实例。算子范数上下界不能直接替换这个目标。 |
| [Matolcsi 与 Vinuesa，摘要](https://arxiv.org/abs/0907.1379) | 自卷积峰值已是经典极值问题。这里在有限序列上只让一个因子取两项，另一个因子为任意非负概率权，投影参数还可能超出概率范围。目标是差分的总变差。峰值只是下界的一步，需再证明平台解达到总变差界。分别查 polynomial coefficient maximum、Bernoulli convolution peak、minimum discrete total variation 及 uniform factorization，未核到同一有限常数，仍可能有其他术语下的结论。 |
| [Wachsmuth，出版摘要](https://www.sciencedirect.com/science/article/pii/S0167637712001459) | 乘子唯一性的梯度独立性推理有先例。只用于将裁窗系统对应到全格乘子，不主张一般乘子唯一性的创新。 |
| [Buchin 等，期刊页](https://josis.org/index.php/josis/article/view/19) 和 [Chen 与 Chao，原文](https://www.csie.ntu.edu.tw/~kmchao/papers/2005_IPL_Longest.pdf) | 单调区间、最短和阈值段、扫描和分块不能作主要创新。端点弦界是相邻速度变化的平均估计，仿射变换保持二阶差分也是基础性质。本轮工作是将它们转为严格单向判定，在已知完整拟合下测量节省的调用与实际时间。 |

**判断。** 可以优先请同行复核标量投影判别、二维尖锐阶、共同权的有限长最优系数以及零质量集合上的极限。一般对偶、锥规划、包围盒和分块都按工具处理。实际改进只多排除一个共同权合计评分案例。本文没有证明任意局部证书都会失败，也没有提出新的车辆定位精度纪录。

**书目与投稿格式。** 本地新增 MDPI 分支的 50 条书目保留并逐条检查对应文内引用，增加乘子唯一性和两项区间研究。52 条 DOI 加 1 条无 DOI 的书章。51 条批量请求中 48 条元数据返回成功。三条遇限流后核对 [extent](https://experts.illinois.edu/en/publications/approximating-extent-measures-of-points/)、[TAPVid-3D](https://www.proceedings.com/079017-2611.html)、[SORT](https://ieeexplore.ieee.org/abstract/document/7533003/)。Chen 与 Chao 单独核查。[Rockafellar 著作目录](https://sites.math.washington.edu/~rtr/papers.html)用于书章。4 条在线与卷期年份不同，按 [Mathematical Programming](https://dblp.org/db/journals/mp/mp167.html)、[Bulletin](https://discovery.ucl.ac.uk/id/eprint/10150082/)、[IMRN](https://academic.oup.com/imrn/issue/2022/23)、[SIAM](https://epubs.siam.org/doi/10.1137/050622870) 正式卷期。Buchin 条目的元数据与期刊页面作者顺序不同，依期刊原页。参考 [Mathematics 作者要求](https://www.mdpi.com/journal/mathematics/instructions)，沿用工作区新增的期刊模板、独立补充材料、方法与致谢中的 AI 披露。作者署名、责任、利益冲突、伦理适用性、经费和会议稿重叠情况仍需确认。未投稿。
