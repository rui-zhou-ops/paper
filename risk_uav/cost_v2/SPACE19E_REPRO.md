# 19E · 复现与数据边界

[总报告](SPACE19E.md) · [原计划](SPACE19E_PLAN.md) · [追加记录](SPACE19E_EXTRA.md) · [19D 环境和旧回执](SPACE19D_REPRO.md)

## 离线核查

在 `risk_uav/cost_v2` 运行 `python -B -S space19e_check.py`，只需标准库，保留断言。检查有理数反例、384 个端状态衔接、20 种结点删除、10 组采样加密、7 组远对与局部三点、336 行主比较及 294 行追加比较的计时、分组和计数关系，以及 DOI 去重。数值样例只检查实现，任意长度的命题见[数学证明](SPACE19E_SPAN.md)。公开汇总无法独立恢复每辆车的每一行证据。

## 本地开发复核

Windows 11，i7-14650HX，Python 3.13.5，NumPy 2.1.3、SciPy 1.15.3、pandas 2.2.3、Numba 0.61.0、Clarabel 0.11.1、threadpoolctl 3.5.0，项目原依赖。以 `17b50d3` 为起点，`7db2cd0` 预登记，`f78f829` 冻结主算法，`db29893` 和 `d766fce` 登记并冻结 B3，`5766b66` 和 `81fa347` 记录中点和 B4 方案，`768a770` 冻结 B4。B3 后续增加独立入口参数，原调用的所有非时间事件与 B4 批中的 B3 逐条一致。

沿用 `space16_data.paths` 及 `space15_data` 的 08、09、10、13 输入摘要，原始位置和微秒间隔。计时中只给方法传坐标和时间差，外层保留段索引用于配对。`space19e_bench.py` 不读取历史评估。锁定后 `space19e_eval.py` 对照 19D 的三轮回执，核对第十七阶段三表摘要、原路口和各最少数频数。旧 `space19d/private_cases.csv` 和 `private_mechanisms.csv` 的本机 SHA-256 按文件顺序列在下方。保留旧 k=2 下界列在 `space19d_tables.cases` 的原还原规则。

```text
20ccbce00f6de5d4adda4fd974c822eb064661932c1751755cf80d8f45c642cb
2f90250b9c464f398eeb636dda700e2a459d583485c8f2f03a2650b0a03078c8
```

下例 `$root` 为已授权的仓库外开发缓存根，须含既有 17、19D 产物，`$dest` 是新的空目录。计时入口拒绝覆盖既有轮次。三轮回执的锁用于固定本机快照，重计时的摘要会改变。主计时锁 SHA-256 为 `c79eb46a90d46d1f273ef93d20b2679ef65e4e345fc936de8199e5095e0a4f3b`。另两批锁见追加记录。私有数据、逐段集合与回执始终留在仓库外。

```powershell
$dest = Join-Path $root 'space19e-reproduction'
$pub = Join-Path $dest 'aggregate'
python -B space19e_bench.py $root (Join-Path $dest 'timed')
python -B space19e_eval.py $root $dest $pub
python -B space19e_relax.py $root (Join-Path $dest 'extra')
python -B space19e_margin.py $root (Join-Path $dest 'margin')
python -B space19e_audit.py $root $dest $pub
python -B space19e_span.py $root $dest $pub
```

`python -B space19e_bench.py` 不带参数只跑合成预检，90 项原核验、96 个新增方法事件、266 个下界检查。可选 `python -B space19e_search.py (Join-Path $dest 'discovery') $pub` 使用缓存或从 Crossref 查询公开题录，实时排名可能变化。首轮回执后形成的 `private_eval.csv` 是事后目标差缓存，重建时使用新目录。此处从锁和本地评价缓存再次导出 10 份汇总，逐文件 SHA-256 一致。所有程序均须启用断言。

## 计时及字段

种子 191905。打乱原段一次。主批按 D0、A1、D2、B1、D7、A2、D4、B2 排列，第 $i$ 段第 $r$ 轮循环移位 $(i+3r)\bmod8$，均从 0 起。追加按 D0、B1、B3 和 D0、B1、B3、B4 两批，移位 $(i+r)$ 对方法数取余。每批单线程三轮，未覆盖每一种顺序。外层主批含回执约 49.67、50.15、52.05 秒，首次小提议和编译约 0.376 秒另列。方法内计时排除导入、预热、读写、事后重解。三轮对比每段每档的非时间事件。不同批次各用同批对照。

- `method.csv` 和 `timing.csv` 以 group、tol_um、method 为键。`size_sum` 为输出点数，回退计全长。`minimal` 只在主档对照原最少数。`gap_*` 由全段和子集各自上下界交叉相减，再与运行证据上界取小，单位微米。`width_*` 来自运行中 U−L。`full/sub` 是主处理与子处理实际返回运动乘子的调用数，直接返回路径时不计，局部重解归 sub。`attempt` 计初解和子集尝试，`second` 单列二级操作。A2 的 `span` 为累计重解格点，`cropped` 为区间数，含恰好覆盖全长的情形。
- `s1,s2,s3` 为同档每轮逐段求和，`median_s` 取三轮中位。逐段先取三轮中位，再求 P50、P90、P99。`wins` 与同批 D0 比，`path_wins_vs_parent` 的 A、B 分别对 D7、D2。计时以本机为限，未扣除算法自身组织开销。
- `compare.csv` 的 `ideal4` 沿用 19D 事后四点对照，`d2_true` 检查实际选点，`bridge` 表示调用全解后才以原集合出证。`trials.csv` 是主档沿途尝试，`prefix.csv` 为事后按原最少数核查。`extra.csv`、`margin.csv` 分批记录追加，`conditional.csv` 内 `unknown` 是中点之前的未决，`remaining` 是中点之后，`final_unknown` 是所有证据合并后。`no_locked_cert` 只和 l 比，严格反证用 `impossible`。
- `span.csv` 的 `W` 和 `Jupper` 为各自逐段数之和，`closed` 记录上下界相等段数。`A1W` 表示输出包络长度等于 W，`A1both` 还须达到最少数。`hard`、`near`、`equal` 分别为 113、70、958，互斥。`fixed/pack` 将 113 分为 105 与 8，`hard4/hard56` 分为 101 与 12。`long` 沿用原 963 段条件，和这些分组有交叠。
