# 19F　复现与检查

[总报告](SPACE19F.md) · [原计划](SPACE19F_PLAN.md) · [追加和错误](SPACE19F_EXTRA.md) · [上轮环境与输入](SPACE19E_REPRO.md)

## 公开部分

在 `risk_uav/cost_v2`，使用启用断言的 Python 3.13。`python -B -S space19f_check.py` 只需标准库。核对 9 张 CSV 共 784 行的组别、主结论、上下界、计时和 DOI 去重，含 336 种端速预算与时间表组合、2,880 条边界向量构造、177 组一维等号和越界、248 组快速与直接中点求和、256 个时间格上 1,024 个单点删除。`python -B -S space19f_verify.py` 仅做合成数学检查。完整依赖下 `python -B space19f_bench.py` 不带参数复核原 90 项、新 120 个事件与 266 个候选下界等。`python -B space19f_global.py` 无参数核对 2,063 种小集合族及两组远对反例。公开汇总无法代替私有逐段证据。

## 本机版本和锁

Windows 11，i7-14650HX，Python 3.13.5、NumPy 2.1.3、SciPy 1.15.3、pandas 2.2.3、Numba 0.61.0、Clarabel 0.11.1、threadpoolctl 3.5.0。沿用 19E 环境。起点 704a1b5，计划 9565869，主算法 bdd60b4，局部界 c471611，追加登记 f96c94f，全局算法 f1da065，几何追加 dbb31ad。707547e 中辅助端点错误已修正，使用含本说明的版本。三个锁的本机 SHA-256 按主计时、局部界、追加计时排序，重测时间变化会改变摘要。

```text
b777c86e17c20aa61f6dbdd9e9c09c67e136c7600462de4735f4e1cceb8be654
05ffda11826cc2171f03f8086e37d61f4560967722f1af3e45d91c54cc66f76d
e8be1d306dcbca76dd46bea221d72a501e7e9c7c8c51d726e3dc08563b3985c8
```

保持原 08、09、10、13 开发摘要、`space16_data.paths`、原时间表、全部 1,141 段。主批只向方法传本段坐标、间隔及方法名。局部界读取主批已锁定的新回执。事后 `verify` 才读历史 17、19D、19E 结果，验证 19D 两份表摘要、最少数频数和三种对照非计时事件。追加 F3 输入与主选择器同样受限，追加对照逐事件核对。三轮输出和非时间统计一致。历史 k 沿用 `space19d_tables.cases` 对二点下界的还原，并与新枚举逐段核对。

## 复现顺序

`$root` 是已授权的仓库外开发缓存根，包含以前各阶段的必需本地文件。`$dest` 使用新的空目录。环境须能导入上列依赖。全部命令保留断言。两批计时不要同时运行。输出中只有 `$pub` 对应的指定汇总文件适合公开。其余含逐段材料，保留本地。

```powershell
$dest = Join-Path $root 'space19f-reproduction'
$pub = Join-Path $dest 'aggregate'
python -B space19f_bench.py $root (Join-Path $dest 'timed')
python -B space19f_local.py $root $dest
python -B space19f_eval.py $root $dest $pub
python -B space19f_global.py $root $dest
python -B space19f_sharp.py $root $dest $pub
python -B space19f_audit.py $root $dest $pub
python -B space19f_window.py $root $dest $pub
```

可选 `python -B space19f_search.py (Join-Path $dest 'discovery') $pub`，以缓存或 Crossref 公开题录重建 DOI 表，实时排名会变化。首次事后评估在私有目录写入 `private_eval.csv`，以后同一目录重用；重建时用全新目录。本机按锁和评价缓存重复导出主批 5 张 CSV 与 DOI 表，6 个文件 SHA-256 逐一一致。局部与追加核验不重写旧回执。

## 计时及表头

- 主批 191906，段序打乱一次。按 D0、F1、A1、F2、A2 循环移位 $(i+3r)\bmod5$，段序与轮次均从零起。五种顺序未完全平衡。追加 191907，D0、F3、A2 移位 $(i+r)\bmod3$。三轮单线程，外层含回执写入各约 48.48、49.06、48.66 秒与 127.97、127.78、127.55 秒。主批冷启动检查约 0.396 秒。方法计时排除导入、编译预热、数据读取、落盘和事后检查。主档 F1/F2 包含从 A2 开始到主档输出的全部计算，附档按 A2 首次出证加本档独立处理，不把三个时间相加。
- `method.csv`、`timing.csv`、`compare.csv` 保留 14 组和三档。`group` 见 `space19d_tables.groups`。四路口、hard 与 rest 分别可加，hard、near、equal 也可加，其余存在重叠。hard 是原 113，fixed 与 pack 是其中 105 与 8；long 是原 963。`known_W` 在主表只认原 113 主档，`both` 要求数量和包络都最优。`minimal` 只核主档。`duration_s` 是原时间跨度之和，`span_sum` 含端点。`cert` 为运行上界减下界，`mean/med/max_L,U` 是事后用完整与包络证据交叉得到的目标损失区间，单位微米。`conic` 等 F 字段只计新删换部分，计时仍含 A2。`less_loss` 和 `more_loss` 只计两损失区间严格分开。`wins` 与 D0 逐段三轮中位配对，`s1,s2,s3` 每轮逐段求和，再取中位。
- `local.csv` 和 `blocks.csv` 计不交区间、各目标界、附加成本与分类。`uniform` 和 `actual` 共用分段尝试与时间，`union` 包括两类核验，非三轮测速。`pos_bound` 只计非空的全部最少解上界短于原长。`geometry.csv` 已知 k 和完整半径区间，只评价必要条件；`graph` 再与连续界取小。`possible` 仅统计内部区间新半径非负且超过原斜坡值的次数。
- `global.csv` 和 `global_time.csv` 是探索性追加。`mandatory` 单点必需数之和，`pack` 列是最大不交必命中区间数之和，与组名 pack 含义不同。`saturated` 为 $p=k$。`singleton` 含空集。`same_span` 指 $J=J_{\max}$，`same_objectives` 指 $W=J$。`solutions` 含每个空集段的一解。`setup_s` 为 F3 重新求全段界的三轮中位，已在总耗时内。`window.csv` 的 `fixed` 是仅靠必需单点或空集即可判定，`by_size` 为其余 $J=k$，`tested` 是另需逐窗复查。`max_add` 从 F2 直接变成兼得解时，最少换入数的组内最大值。
