# 19O 复现说明

## 无数据公开入口

在本目录使用 Python 3.10 或以上版本并保留断言。本批环境同 [19N](SPACE19N_REPRO.md)，Python 3.13.5。标准库入口不使用道路数据或求解器。

~~~text
python -B -S space19o_public.py
~~~

最后应为 PASS 19O。该入口同时调用 19N 及其前序回归。补充材料代码包的 base 和 extensions 要分别保留。base 的 check_r2.py 为历史主稿入口，extensions 的 space19o_public.py 为最新入口。按 base 依赖运行 rebuild_synthetic.py 可复算原合成表。

| 公开新增检查 | 范围 |
|---|---|
| 标量开区间 | 1,477 组差限，逐列表做正反最大连续和。用整数同倍放大，在每个正临界值及两侧 1/1000 处比较 2V，共 8,790 项。 |
| 投影变差 | 长度 1 至 6，11 个系数含区间外有符号值。枚举单纯形分格顶点，66 个问题，7,131 次顶点访问含重复。绝对值分段线性，边端差为单一坐标的倍数，枚举内部零墙和坐标零墙足够。 |
| 几何权下界 | 3,528 项分数运算，检查移位恒等式及支撑线性泛函的有理下界。选用整模长向量，来量用分量绝对和作保守界。指数放缩和极限另由证明给出。 |
| 旋转例 | 14 至 4,096 点的八种长度，边缘与内部缺位，共 336 个整数应力例，含重复构型。选中位置界及运动行内积均通过。错误的全格加强有 16 次失败。 |
| 区间 | 2 至 8 点，2,047 个非空极小候选反链，故意使部分内部节点无法判定。另核 36 行汇总、四站和两跨度组加和、所选基线及中位数。 |

有限检查不证明普遍成立。历史结果表不改写，命题 S3 不用实车数据作证明。

## 有权限的本地开发复现

沿用 [19M](SPACE19M_REPRO.md) 环境、输入摘要和 19I 完整证书。ROOT 为历史输出目录的父级，即包含 space19m、space19n 和 space19o 的目录。OUT 选独立空目录。保留已有批次。仅使用固定四开发路口，不改哈希。

~~~text
python -B space19o_dev.py ROOT ROOT/space19o/private/new_run
python -B space19o_report.py ROOT ROOT/space19o/private/new_run OUT
python -B space19o_cross.py ROOT ROOT/space19o/private/new_run OUT
~~~

- 方案 3290609，入口与分支 3dde799。沿用 feed 的输入校验，先核 1,141 段及 58,946 配对、完整解和独立核验器，再构造输入并按段和轮次轮换方法次序。只用一条数值库线程。三轮非时间字段一致后保存私有文件，封存摘要 1b882d7b9e3fa6772aade44a36e282ebe856ea6de44f2160df10997fe3456627。含计时，不要求复现该摘要。
- 报告阶段才开启历史最短宽度和近似支撑分组。核对路径、路口、精确支撑、两个基线的完整非时间记录、每种方法的见证起点和下一宽度的否定覆盖。O2 逐段与其所选分支完全一致。新旧比较不得混合不同机器负载的时间。
- 复验阶段重放 O1，核对全部非时间字段，并按段内区间去重，以纳米包围复验两个同期基线的否定记录中都没有的 O1 排除区间、O1 局部三点接受和非空缩短见证。沿用已有数值求解器，仅精度路径和判据不同。没有新增定位、人工标注或测试站点评估。

[window.csv](results/space19o/window.csv) 中 checked 为全部区间调用，path、shift、analytic、triple、line、drift、split 和 cones 为互斥出口，split 仅表示细分，fine 是额外精细后备，unknown 为未决。ns1 到 ns3 为各组整轮搜索纳秒，median_ns 为三轮中位。时间可加和的只限同一轮同一互斥划分。eligible 按原精确跨度至少 4，hard 按既有严格容差的最小支撑超过三，short 按原精确跨度至多 4，long 按原精确跨度至少 5。各分组有交叉。另见 [setup.csv](results/space19o/setup.csv) 与 [cross.csv](results/space19o/cross.csv)。
