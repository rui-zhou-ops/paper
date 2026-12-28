# 19L 可复核范围

与 19I 保持同一开发批次、时标、运动限制和近似阈值。公共复现只需 Python 3.10 以上标准库。在 risk_uav/cost_v2 下使用下列命令，保留断言。

~~~text
python -B -S space19l_public.py
~~~

先进行 [19K 离线核验](SPACE19K.md)，再执行 [19L 反例与算术](space19l_tests.py) 和 [汇总核对](space19l_public.py)。无原始道路数据，不能借此重算开发效果。需要查看较长证明时见 [19L 数学说明](SPACE19L_MATH.md)。

## 仅限有授权冻结输入的本地环境

本次 Windows 11，Python 3.13.5，NumPy 2.1.3、pandas 2.2.3、SciPy 1.15.3、Clarabel 0.11.1、threadpoolctl 3.5.0。见 [19I 配置说明](SPACE19I_REPRO.md)。在完整仓库的 risk_uav/cost_v2 目录运行。ROOT 指本地既有 output 目录，RUN 必须是 ROOT/space19l/private 下尚不存在的专用子目录，TABLE 是独立的空目录。以下大写项为位置参数占位。不要把逐段文件复制进仓库。

~~~text
python -B space19l_dev.py ROOT RUN
python -B -S space19l_report.py ROOT RUN TABLE
python -B space19l_extra.py ROOT RUN TABLE
python -B space19l_cross.py ROOT RUN TABLE
python -B space19l_odd.py ROOT TABLE
~~~

1. [主批](space19l_dev.py) 入口 space16_data.paths 仅读哈希锁定的 space2/observations.csv 和 space5/positions.csv，及 space19i/exact 下 SHA-256 为 a72aeadaeb0f4da6f0fef2d87a1b6d252e0182a91496b7cf1eb39ae8ad816d92 的完整证书。正值逐段运行两个既有验算器，空集直接核对全部速度和加速度。未输入历史最小近似集合。首轮锁 50e8355f62dcf120a8745bfe37f8939f53c6cdd3d49d1ff5e13c79a10ec5f6d3 含计时，换机运行不应要求时间和该哈希一致。每次运行只对本次生成文件封存复查。另将全部截取窗的边界分解与直接重新打分比较，对每个有资格作截取的正半径段核验最短通过窗及首端。
2. [评分](space19l_report.py) 锁后读取 space19i/bench/private_0.jsonl 的 I2，哈希 3abb4d47ee302f6a15d4ebbe3331a967d728a09fd7957713e8b2933d2623f9f6。这里使用此前三轮相符且已与其他枚举交叉检查的记录作 B4 标尺。未以这些记录选窗或重跑最优名单搜索，不作新独立真值声明。若返回宽度优于历史最短值立即报错。原 113 段按 k_eta 大于 3 定义，仅读后分层。
3. [追加项](space19l_extra.py) 的 X 用相同完整证书，三轮 X 输出完全相同，追加逐段宽度锁 f36bda3f622983658e403fd7ee9539f39e7069d83205681310e117278f5aba8e。再读取标尺。对主批 Cclip 缩短者独立用物理行重建。漏掉的 32 条各用原始有界求解器检查精确跨度的两个端点删除窗，微米级下界与完整上界之差严格小于 1 毫米才记有内窗。两个端删窗都以原始上界和完整下界排除时，任何更短内窗都是其子集。无法判别则保留 unknown。
4. [第二公式](space19l_cross.py) 仅在 X 的返回长度上逐窗重建核系数与显式转置，核对 76 条非空改进。只证该宽度下有达到容差的窗，未声称两种程序选出完全相同的索引。[方向诊断](space19l_odd.py) 用完整根盒包住所有行的方向差。若净质量为零而方向差某分量与零严格分离则记无穷。模糊时标为未知，未由中心浮点值直接判定。
5. [核心计算](space19l_core.py) 在已知证书上预先生成位置质量下界和邻行输入量上界。使用 Machin 恒等式与交错级数、反射和正弦交错展开进行有理包围。平方项系数对正弦平方为仿射函数，取两个端点较大者。分片建议值用有理上端作为权重，直接以有理输入和有理运动乘子形成分子，范数向上舍入到 10 的负 27 次方。Cclip 物理行复核、X 核复核分别用负 45、负 40 次方的范数单位。所有判定先于展示舍入。

## 表格字典

- [windows.csv](results/space19l/windows.csv) 的 count、positive、eligible、opportunity 是总段、正值段、w 至少 4、确实可以缩窗段数。shorter 是扫描后的段数，at_w_minus_1 是单独运行 w−1 这一名义长度的段数，空白代表未单列或不适用。shortest_among_gains 仅计缩短者里宽度达到全局最短的段。未获证时回退原跨度。所有 all 行的 shorter 都可能包括 1 条直接取空集的退化成功，不能把该条记给定理。min_mm、median_mm、max_mm 是合格段 w−1 的未截断充分上界，可大于完整半径。
- B0 均匀，B1、B2、B3 保持原来外部正弦平方上界并依次用 9、2、显式系数，B3s 另精算正弦。后缀 u 再与 B0 取小。C0 从总质量代数自归一。Cmass 对平移分片合并分子、分母，Cbest 取其中单片最大比值。分片可在边界截短，记录的是名义宽度。Cclip 是保留窗内完整运动行。union 仅含主批，ref 是 B4。扫描逐一尝试允许宽度，不要求名义通过随宽度单调。
- [ratios.csv](results/space19l/ratios.csv) 是同段同长度前后比，better 为严格下降。[overlap.csv](results/space19l/overlap.csv) 是两种缩减的交叉计数。[odd.csv](results/space19l/odd.csv) 使用更松的方向系数 2。 [extra.csv](results/space19l/extra.csv) 中 X 是端点法，combo 是与 Cclip 取小，clip 字段只描述 Cclip，不能相加。[cross.csv](results/space19l/cross.csv) 按组复核 X 的非平凡缩窗，展示上界使用毫米。
- [time.csv](results/space19l/time.csv) 记录主批三轮单线程计时，位置和轮次轮换起始方法，单位纳秒，包含 Python 函数调用和空段分支。共用读入、验算、系数准备和三角表另列。Cmass 和 Cbest 各自把两种汇总都算完再取对应分数。[extra_time.csv](results/space19l/extra_time.csv) 为事后 X 独立三遍。均不含求完整证书或写盘，无从零求解加速比。历史 I2 计时见 [19I](results/space19i/timing.csv)。
