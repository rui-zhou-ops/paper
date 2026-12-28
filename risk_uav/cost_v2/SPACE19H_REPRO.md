# 19H　复现、命令与文件边界

[主报告](SPACE19H.md) · [原计划](SPACE19H_PLAN.md) · [事后登记](SPACE19H_EXTRA.md) · [19G 输入](SPACE19G_REPRO.md)

在 `risk_uav/cost_v2` 执行，断言开启。主批 Windows 11，Python 3.13.5、NumPy 2.1.3、SciPy 1.15.3、pandas 2.2.3、Numba 0.61.0、Clarabel 0.11.1。进程内 `threadpool_limits(limits=1)`，Clarabel 单线程。读入整段连续数组后按固定随机顺序循环平移。主批每法独立运行三轮，另做两档一次性互核。三轮所有非计时输出逐段一致。预热和合成约 1.951 秒，不计入算法交付。计时为墙钟，受机器状态影响。主批与追加批分别比较，不把跨批差值当配对。

## 无需私有数据

运行 `python -B -S space19h_check.py`。只需标准库。核对 2,431 个全点构造删除方程，153 组不等间隔插值（并核逐边中点求和），6,561 组弦径测试，速度活跃反例和公开汇总的一致性。初版汇总脚本误读检索表后缀，已改用 TSV 解析并复查。没有改动冻结的实测回执。运行 `python -B space19h_bench.py` 无参数，在完整依赖下执行 18,507 次单调族与穷举对比，324 次随机运动方法事件，另检严格门槛及 4、8 位置的兼得反例。合成计数含不同种子或方法的重复问题。它们不能代替一般数学证明。

## 授权开发环境

`$root` 为原开发缓存根，须含 [19F](SPACE19F_REPRO.md) 与 19G 的既有历史核验依赖。使用原有加载器、摘要保护及 08、09、10、13 白名单。`$dest`、`$pub` 各取仓库外独立新空目录。逐段文件仅在 `$dest`，公开汇总写 `$pub`。保持原冻结算法，不以先前最优清单初始化。命令按序单独运行。

```powershell
python -B space19h_bench.py $root (Join-Path $dest 'bench')
python -B space19h_exact.py $root $dest
python -B space19h_eval.py $root $dest $pub
python -B space19h_extra.py $root (Join-Path $dest 'extra')
python -B space19h_extra.py $root (Join-Path $dest 'extra') $pub
python -B space19h_conflict.py $root $dest $pub
python -B space19h_margin.py $root $dest
python -B space19h_margin.py $root $dest $pub
```

[主批](space19h_bench.py) 先锁定，精确包络主批只读本轮 H2、G4 上下界和 H2 候选。两份均锁定后，[评价](space19h_eval.py) 才核对历史 19D、E、F、G 和 F3 全部最少解。交叉核验 H1 全体最少集合、H2/H3 主档成员资格及跨度、旧 G4/G8/G9 的集合和证据。附档 H2/H3 逐段比较 $(k,W,J)$，使用相同的底层证明逻辑。两段冲突另用直接枚举。追加 H4 与 H2 新批相邻轮交换先后，锁后核对全部集合、证据和历史通过解。追加包络独立跑全体后再取界的交集。后续代码增加默认关闭的 `lazy` 和 `precise` 分支，主批参数未改。

若完整最优值在 $[l,u]$、所选子集在 $[l_S,u_S]$，运行时完整上界为 $U$、选集下界为 $L$，则损失在 $[\max(0,l-u_S),\min(U-L,u-\max(l_S,L))]$。全表损失取零。实际损失区间由旧通用子问题程序在本轮锁后再验，运行证据宽度为 $U-L$。均值按段等权。计时取每轮总和的中位，分项各自取中位，逐段分位及配对取每段三轮中位。表内计时以秒或毫秒表示。`calls` 为未缓存判定请求，`cones` 为其中调用局部模型接口的次数（可直接返回），种子中的局部调用另记 `init_cones`。`pairs` 为预扫测试事件，包括相邻预检，可能重复。`saved` 为无需恢复对偶即返回的分支次数，不能直接当作省下的求解次数。

## 审计

起点 b79bb3f。预登记 dd700e5，主批程序 2ed20a6，运行中未读结果时登记精确分支 74c005a，精确程序 2c43d0e，主批汇总 621ceac。H4 登记与程序 a90ad04，冲突结果及精确追加登记 18854cf，逐行余量 a4082d8。按主批计时索引、主批精确回执、追加计时索引、逐行余量回执顺序的 SHA-256 如下。重计时会改变摘要。

```text
3e1ea00707a9a1252537db0387dffe3ec62402c94452d9e5305026a2d3180cbb
eebe0e7de8d68d2256fa4fd4720121a4a1acec881932ac8bf141fbd617d324e1
30d698e49c320351118771f66bd949a400424972ad18e608f0ccac693f843cce
352d7636d8fd8c125c53c8797ea2a140230b022b8d24116bedeff6a7f1027686
```

[公开目录](results/space19h) 的 `method` 共 140 行。`timing`、`steps`、`routes` 给出比较、分解和分支。`exact`、`ranges` 为主批精确界，`margin`、`margin_ranges` 为追加交集。`upper_or_11plus` 中 11 代表至少 11 的上界，不代表最优点数至少 11。`closed` 表示上下界相同，`more` 表示已证明精确点数超过主档点数。`strict` 表示所有原边上已证速度严格留余量。`old3` 只统计旧上界低于旧完整下界的情形，`proof` 只计本轮非零非全表包络证明。`extra` 保存追加配对，`conflict` 给共同区间。14 组继承 [19D](space19d_tables.py)，彼此有交叠。原 105、8 段分组依据 1 毫米必要点，与精确支撑必要点是不同口径。

文献表可另以 `python -B space19h_search.py $cache $pub` 取得，`$cache` 为独立检索缓存，联网排名可能变化。[原始命中表](results/space19h/discovery.tsv) 固化此次检索。公开汇总可复查算术、分支规则和构造，无法由其还原各段的轨迹、证明和时间；真实结果重新求证须原授权数据环境。
