# 19D 复现与字段

[主报告](SPACE19D.md) · [计算前计划](SPACE19D_PLAN.md) · [追加记录](SPACE19D_EXTRA.md) · [证明](SPACE19D_MATH.md) · [离线交互页](results/space19d/index.html)

## 版本和数据流

北京时间 2026-12-28。以 c975c26 为基线。7cba8fb 登记主方案，c1aa43b 冻结 [算法](space19d_algo.py) 与 [计时入口](space19d_bench.py)。主计时锁定后才用 [关联程序](space19d_eval.py) 读 17 的三张历史表。c62ecd4 记录事后追加，f37fb2e 冻结 [D7](space19d_once.py)，5b12ed4 另记多选检查及单项最少数核验。两次锁定摘要见追加记录。带纳秒用时的文件每次运行会改变，摘要只用于核对本次本地快照。

[原开发读取器](space16_data.py) 核验 [旧输入指纹](space15_data.py)，只读取开发用 `space2/observations.csv`、`space5/positions.csv`，核对 08、09、10、13 与原配对数量。按原轨迹顺序使用参考水平坐标和整数微秒时间差。外层保留原段序号用于配对，编号混合、路口、历史最少数和答案不作为算法入参。主程序并不读取旧的评价结果。事后读入 `space17/support.csv`、`essential.csv`、`packets.csv`，校验字节摘要，见 [计划](SPACE19D_PLAN.md)。代码和计时分开保存。需要许可的逐车输入、标签、时间戳、集合、求解回执和核查缓存均在仓库外。未接触独立路口、图像、点云、人工材料或无人机数据。

## 运行

在 `risk_uav/cost_v2` 下执行。保留断言。公开核查不需要第三方包，交互页可直接在浏览器本地打开。网页只嵌入公开表格的数字，不联网。

```powershell
python -B -S space19d_check.py
python -B -S space19d_view.py
```

公开核查交叉检查 336 行方法分组与计时、84 行限点比较、分层加和、单项边界和合成反例。它无法单凭汇总重建道路逐段的整数证据。带研究依赖的 `python -B space19d_tests.py` 无需道路数据，核查 90 项预热、另 126 个方法与容差事件、105 个连续窗口的穷举对照、168 个加速度子集、400 个整根向上取整和严格阈值。恰好 1 毫米的例子用两点相距 0.125 米、间隔 4100 微秒构成，限速最多走 0.123 米。

开发计算需原项目环境与本地冻结缓存。运行环境为 Windows 11、Intel Core i7-14650HX、Python 3.13.5、NumPy 2.1.3、SciPy 1.15.3、pandas 2.2.3、Numba 0.61.0、Clarabel 0.11.1、threadpoolctl 3.5.0。继承既有项目模块的依赖。以下 PowerShell 示例中 `$root` 指向仓库外已有的开发缓存根目录，`$dest` 是本次全新的仓库外目录。`$pub` 指向新建的复核导出目录，避免覆盖历史汇总。

```powershell
$dest = Join-Path $root 'space19d-reproduction'
$pub = Join-Path $dest 'aggregate'
python -B space19d_bench.py $root (Join-Path $dest 'timed')
python -B space19d_eval.py $root $dest join
python -B space19d_eval.py $root $dest detail
python -B space19d_once.py $root (Join-Path $dest 'extra')
python -B space19d_tables.py $root $dest $pub
python -B space19d_audit.py $root $dest $pub
python -B space19d_single.py $root $dest $pub
```

计时入口拒绝非空的目标目录，关联和结构明细用独占新文件。主算法锁定后才执行的诊断与汇总不计入运行时。`space19d_structure.fit` 在单项核查中改为支持子集，使用同一函数逐段比对原来的 366 个单项区间，均一致。任何依赖变化都应先核对区间和分类。不要用新结果覆盖旧运行。开发数据上的结论仍需外部复核。

## 时间和核查口径

- 预热后统一单线程，Numba 只加速 D4 的候选枚举，首次编译连同一次小提议约 0.404 秒。没有用同等编译优化所有方法，实际用时仅针对当前实现。主计时在同一进程中按种子 191904 打乱段序，每段顺序偏移 `(i+2*rep)%6`。追加 D0、D7 用同种子，按照段号在打乱后的顺序及轮次奇偶交替。各跑三轮，每次都核验非时间事件一致。主三轮含记录与核查的外层耗时为 60.024、59.223、57.956 秒。
- 每个事件用 `perf_counter_ns` 从方法入口累计，含提议、路径核验、整数证据、追加、端部延伸和回退。100、10、1 毫米共用同一次过程，记录首次通过的累计时刻，1 毫米计至方法收尾。文件读取、解释器启动、首次编译、预热、计时回执写盘、事后查表和结构分析不计。表中每轮秒数是组内各段耗时之和。先取每段三轮中位再算分位数，与三轮总秒的中位数不同。计时分辨率、温度、后台负荷和求解器版本都可影响结果。
- D1、D2、D5 对照 17 同规则集合。D1、D2 核对当前半径差区间与旧表交叠。D5 使用同一整段乘子来源、稳定排序及同一四点定义，1 毫米达标逐段核对，16 次回用在事后另核验确为四点不足。D3、D4 的候选在首次超出四点前取最后一次不超过四点的活跃集合，提早退出沿用其活跃集合，解析成功沿用公式集合，均在输出压缩前记录。D1–D4 的四点耗时只到这一中间时刻，D4 解析直接通过取其完成时刻。D5 没有单列所有四点中间时刻，D6 不计时。D6 的 `cap_sum` 仅为每段最多四点的总预算。
- 回退时按原长计入，D5 复用全解也计全长。D0、D5、D7 都先处理完整目标。其余方法中原长本来很短时，一次活跃尝试也可能已经覆盖全部位置。所有联合模型保留整段运动行，D4 的延伸另计调用。D7 只有一次全格处理，若输入直接合规则无需调用锥求解器。调用次数不等于选点数。
- 关联表内部非困难非空段的 `k=2` 只是临时下界。汇总时，以原 [最少数量表](results/space17/sizes.csv) 为约束，恰有三段非空且二点公式取等，已用尽原二点的三个名额。其余非空且非困难的段均为三点。程序逐路口复核，所有最少数比较均在此修正后进行。

## 八张公开表

距离除有标识外均为微米。`turn` 代表相邻平均速度的向量差约束，同时限制纵向和横向变化。`hard` 是原 113 段，`rest` 是其余 1,028 段，内含 `equal` 958 段及 `near` 70 段。`long` 仅限原长大于四且完整半径下界至少 1 毫米的 963 段。`fixed`、`pack` 是 105 段单点必要性足够、8 段需位置组。`hard56` 合并五、六点需求。分层有重叠。

|表|阅读方法|
|---|---|
|[accuracy](results/space19d/accuracy.csv)|四点预算的目标值差上下界、事后通过、失败、未决和可用的中间时间。`max_U` 是最大差的上界。|
|[online](results/space19d/online.csv)|`pre` 为未回退或回用即通过，`pre_le4` 要求当时活跃至多四点。`active_sum` 汇总通过时证据对应的压缩前集合，D5 四点成功记四，D7 记全长。`size_sum` 为输出数。`shorter` 含空集。`minimal` 按历史 1 毫米最少数核对。`width` 为停止时上下界之差。`full/sub/ext` 是完整锥、子集锥、端部锥次数。`attempt` 含直接可行尝试，不含解析及端部。`bad` 是路径未过核验的尝试。|
|[timing](results/space19d/timing.csv)|主计时和追加两批。`wins` 按各段三轮中位比同批 D0 快的段数，另报相等和三轮总秒胜出轮数。|
|[sizes](results/space19d/sizes.csv)|1 毫米时最终输出 0 至 7 个和更多位置的段数。|
|[profile](results/space19d/profile.csv)|编号混合、原间隔至少 150 毫秒、原参考相邻超速、完整半径与三点差距。`matched` 在原较长组中按同路口、最近长度有放回匹配。`E_gt10m` 衡量拟合半径。|
|[mechanism](results/space19d/mechanism.csv)|`alone` 为单项完整半径超过联合三点半径至少 1 毫米，`loss` 为联合完整半径超过单项完整半径至少 1 毫米。`W` 为最短窗口，`outer` 是前缀后缀给出的长度下界。`queries` 计缓存未命中，含直接返回的查询。|
|[single](results/space19d/single.csv)|追加的最少数双向核查。`min_shortage_L` 为只限加速度时少一点的差距下界的最小值，`max_k_gap_U` 为足量集合差距上界的最大值。`speed_zero` 表示最少数为零。|
|[audit](results/space19d/audit.csv)|`weak/wrong` 分解 D7 多选，`in_set` 表示最终集合内含足量的最小子集。D1–D4 的 `gap` 计最多四点事后达标而当时未证成的段数，`upper` 计其中替换为已核验完整上界即可通过者，`low` 计其中原路径上界比核验完整上界至少大 1 毫米者。此诊断不参与运行时选点。|
