# 19V　早期结果及等价性复审

承接 [19U](SPACE19U_SOURCES.md) 和 [19U2](SPACE19U2_SOURCES.md)。北京时间 2026-12-30。公开来源按 DOI 和版本合并。核查重点为定理 3 的量词和定理 16 的有限格常数。只有摘要的条目不据以推断定理内容。

## 1　定理 3 中可归约的部分

- [Rice 1963，原文定理 5](https://homepage.divms.uiowa.edu/~atkinson/papers/Multivariate%20polynomial%20approximation/john%20rice%201963.pdf#page=10)，[DOI](https://doi.org/10.1090/S0002-9947-1963-0157165-0)。线性一致逼近的最优性可由极值点中包含一个临界集合来刻画。此处多了有方向的运动不等式。用少数极值点证明最优性的思想早已存在。
- [Schaback 作者版，第 3 节定理 2–3](https://num.math.uni-goettingen.de/schaback/research/papers/HSfKBS.pdf#page=3)，[2023 期刊页](https://doi.org/10.1016/j.jat.2023.105942)。带符号的行存在非零非负左零向量等价于 H 集的不可严格分离。线性规划对偶直接给出此类集合。该文引 Brannigan 1977 与 1983，未当作读过 1981、1985 的替代证据。
- [Müller 与 Regensburger 2016，定理 3](https://www.frontiersin.org/journals/genetics/articles/10.3389/fgene.2016.00090/full)，[预印本第 6 页](https://arxiv.org/pdf/1512.00267#page=6)。子空间与非负性相交所得锥可按保号的极小支撑向量分解。这里仅需其中最简单的有限支撑删减。

**精确归约。** 固定一个正半径最优解 x。每个接触位置放一行 $\operatorname{sign}(x_i-y_i)e_i^\top$，每个活动运动不等式 $a^\top x\le b$ 放一行 $a^\top$，组成矩阵 M。列出满足 $M^\top\lambda=0,\ \lambda\ge0$ 的所有非零向量的极小支撑，投影到观测索引，再按包含关系删除非极小投影。结果恰好是给定数据全部极小精确支撑。

证明如下。运动行本身不可能有非零非负依赖，将等式与 x 内积会给出正数，因为活动运动行的右端均正。故每个依赖都可按观测质量归一，得到该投影上的最优证书。反之，给定任一精确支撑，x 也是相应子问题的最优解，线性规划最优性给出一个非负依赖。删除至极小后，其投影仍包含在给定支撑内。逐个投影再取极小即得所述结论。[19S2](SPACE19S2.md) 的三点例解释了最后一步为何不可省。

**另一个无需网格结构的推论。** 若 S 为极小精确支撑，把 S 外观测改为 x 对应的拟合值，S 上不变。则新数据的全部精确支撑正好是 S 的超集。含 S 的支撑保持原最优值。对不含 S 的 T，在 $S\cap T$ 上可找到严格更小误差的可行解。由 x 向它作足够小的凸组合，在 $T\cap S$ 上严格改进，在 $T\setminus S$ 上从零残差出发仍小于 E。空交集也成立。这个论证对凸可行集和范数误差同样有效。定理 3 的条件 1 推出 3 本身不单列创新。仍须数学论证的是消去数据和活动面后得到的**指定位置、非相邻交替的严格速度差可行判据及最长列表算法**。

## 2　仍未取得原文的两篇文献

[Brannigan 1981](https://academic.oup.com/imajna/article-abstract/1/2/169/720135) 公开摘要覆盖秩亏时的线性约束交换算法与 strict 解。[Brannigan 1985](https://epubs.siam.org/doi/abs/10.1137/0722001) 公开摘要覆盖一般线性约束下无 Haar 假设的 H 集刻画。19V 新增按题名、临界集合、混合行、正依赖、作者单位、后续引用和不同拼法查找。两项 Crossref 题录相符。SIAM PDF 入口只到摘要，[JSTOR](https://www.jstor.org/stable/2156916) 未能显示全文，OUP 文件入口未取得原文。没有查到可用公开补充材料。不可把检索失败解读为没有这些材料。若后续获得全文，查其定理是否消去全部活动集并给出同一离散网格判据。若只有固定输入下的 H 集证书，仍须逐步比较逆构造。

## 3　定理 16 及最小附加量

[有限随机最短路](https://web.mit.edu/dimitrib/www/Stochasticsp.pdf) 可直接解释求 U。[近似凸极值理论](https://people.math.sc.edu/howard/Reprints/almostcon_published.pdf#page=11)、[距离误差包络](https://files.ele-math.com/articles/jmi-17-31.pdf#page=16)与[鞅不动点](https://www.math.columbia.edu/~mnutz/docs/martingaleIneqs.pdf#page=9)均限制优先权主张。新增以 fair game、bold play、minimum duration、house limit、martingale exit、bounded conditional range、restricted Jensen、local chord defect 等检索。等距动作的左右长度和受限，概率保持均值，若规定公平等概率下注会少掉非对称步。固定一侧赌注上限也不能直接当作总跨度限制。最大条件方差、二次下界及吸收递推不作为原创主张。暂未从核得的资料中推出固定 L 的最小中央附加量、L=4 的例外或全部取等分类。此为检索边界内的判断，不能证明全球首创。

学术专用接口缺失，OpenAlex 返回 429。改用网页检索、Crossref、期刊和作者公开文本。按已确认的公开正文及公开补充范围操作。自动查找未定位正式文件的条目中，上述三篇比较文献另从公开文本读到相应定理。此次没有付费、绕开访问限制或上传私有数据。未重做无关查新。[期刊指南](https://www.mdpi.com/journal/mathematics/instructions) 的摘要、生成式 AI 使用、数据和作者要求仍须在正式提交时再确认。
