# 19I-D　投稿定位与最接近的结果

2026-12-28 北京时间。接续 [19H](SPACE19H_SOURCES.md)。重点核对精确保值、标量非零项计数、运动半径不变时的窗口损失和数值取等。下列是内部复审。没有第三方审稿或优先权鉴定。

## 检索与去重

[12 组 Crossref 题名查询](space19i_search.py) 按初等向量、带状矩阵、稀疏不等式、标量与向量一致逼近、二阶差分、支撑、选择、严格求解和可达性补查。[记录](results/space19i/discovery.tsv) 共 240 条，239 个不同 DOI，相对 18、19B、19E、19F、19H 五张既有表未出现的 189 个。与上一轮同数，题词和实际 DOI 不同。记录含大量低相关条目，不能当成精读数或检索覆盖率。另按 `least cardinality essential sets`、`minimal infeasible subsystem sparse rows`、`three variables per inequality Helly`、`Chebyshev approximation bounded second differences`、`uniform trajectory coresets`、`finite selection almost optimal norm`、`discrete localization sine weights`、`interval Newton rigorous KKT` 检索，在原文、会议版本、出版社或元数据层级复核。未系统覆盖付费全文、zbMATH、MathSciNet、非英文最优控制与离散逼近文献。检索空白不能作首创依据。

## 逐项比较

1. [Durfee、Gao、Rao、Wild，WADS 2019](https://www.wild-inter.net/publications/durfee-gao-rao-wild-2019)，[原文](https://arxiv.org/pdf/1905.02149)。已有标量一阶、二阶差分和相邻比例约束的快速判定与加性近似。标量不等距速度差已经可以写进其框架。本文输出最少多少个**观测约束**足以维持原最优值，给出标量紧界、参数分界与二维反例。没有声称更快解决其判定问题。
2. [Geng、Xie、Modarresi，IEEE TCNS](https://doi.org/10.1109/TCNS.2021.3100404)，[预印本定理 5](https://arxiv.org/pdf/1910.07672#page=6)。场景规划中已用最稀疏对偶研究最小保值集合。另见 [Müller、Regensburger 对 Rockafellar 初等向量的总结](https://doi.org/10.3389/fgene.2016.00090)。稀疏乘子、符号极小化和秩论证属已有工具。本稿对被抵消的位置和保留的位置分别计数，再给出达到上限的运动构造。仍应检查是否存在等价的稀疏 Farkas 证书计数定理。
3. [Adiprasito、Bárány、Mustafa、Terpai，DCG 2020](https://doi.org/10.1007/s00454-020-00172-5)，[预印本定理 1.2](https://arxiv.org/pdf/1806.08725#page=2)。一般近似 Helly 结果以公共球和到凸集距离表述。这里的变量是一整条路径，球半径、运动可行性和位置误差须另行转换。用固定运动背景下的观测球逐个取子族，本文的精确极值可等价写成该特定可行性问题的最小检查规模。注意会议稿、扩展期刊稿作者表有差别，本稿引用四作者期刊版本。
4. [Fefferman、Shvartsman，GAFA 2018](https://doi.org/10.1007/s00039-018-0467-6)，[预印本定理 1.1](https://arxiv.org/pdf/1801.00325#page=2) 允许 Lipschitz 常数按因子改变。[Fefferman、Klartag，RMI 2009，第 425 页](https://ems.press/content/serial-article-files/38271?nt=1#page=3) 已有连续 Whitney 延拓近最优范数的有限性反例。本稿限制一维离散时间、向量位置、严格的两项运动上限。窗口权重分解后，用各位置净对偶质量与来自邻行的质量控制损失。抵消条件下的平方倒数上界、任意真子集的同阶下界与一般有界场地的一次倒数坏例是值得同行检验的组合。加窗、三角不等式和正弦权本身都不作为创新点。
5. [Boyd、Vandenberghe，第 5 章](https://web.stanford.edu/~boyd/cvxbook/)，[Krawczyk 1969](https://doi.org/10.1007/BF02234767)，[区间 Newton 方法](https://epubs.siam.org/doi/10.1137/1.9780898717716.ch8)，[Clarabel 论文](https://doi.org/10.1007/s12532-026-00320-7)。强对偶、KKT、预条件收缩不是本项目发明。贡献在于将原问题所需的局部可逆性、严格外段、唯一最小支撑及输入扰动保证连接成可重查的充分证书。第二份程序改变运算实现但不是独立同行评审。
6. [V2X-Seq，CVPR 2023](https://doi.org/10.1109/CVPR52729.2023.00531)，[数据格式](https://github.com/AIR-THU/DAIR-V2X-Seq/tree/main/dataset/v2x-seq-spd)，[SORT](https://doi.org/10.1109/ICIP.2016.7533003)。引用数据和前端思路，配对、分段与四路口结果是项目内的开发评价，非官方排行榜。不能将支撑数、毫米级优化余量或计时改善转述为定位、复接或人工复核效果。

## 论文组织与边界

[Mathematics 范围](https://www.mdpi.com/journal/mathematics/about) 含 Optimization and Control。[作者说明](https://www.mdpi.com/journal/mathematics/instructions) 接受自由格式初投，要求论文组成、投稿信、可重新编译的 LaTeX 压缩包、作者与利益声明、数据可用性和实质性生成式 AI 使用披露。稿件只在本地，保留作者核实标记。建议以精确维数差异、近似速率及可验证实例为一条主线。计时是次要应用结果，原 K 误差不作新算法成绩。不把“符合栏目范围”写成“达到录用要求”。在投稿前需由真实作者复核关键证明、相关工作和数据授权并确认全部声明。
