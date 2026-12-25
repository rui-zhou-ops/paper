# 第十八阶段 · 复核和重建

[主报告](SPACE18.md)　[事前设计](SPACE18_PLAN.md)　[事后扩展](SPACE18_EXTRA.md)　[汇总和证明材料](results/space18/)

工作目录为 `risk_uav/cost_v2`。阶段起点是提交 1c0121c，事前计划 5f66c4f，主计时方法记录于 3dbe1c4，追加对照在 f639cd7。原有阶段文件保持不变。以下命令在 Python 3.13.5、Windows PowerShell 环境验证，保留断言，不使用 `-O`。计时对硬件与系统负载敏感。

## 1　无需任何道路数据的公开核验

```powershell
python -S space17_check.py
python -S space18_check.py
```

所需均为 Python 标准库及同仓库文件。核验器在内存中重建图和表，不需要网络。内容分四层。

1. [整数和有理数](space18_triangle.py)复核 176 条三点路径、弦长限制、分离方向及两档四点余量。[有限块](space18_bounds.py)读入上阶段及本阶段证据，重算 32 组上下界。[时间格](space18_skips.py)从原始速度系数展开，核验 32 组恰相等的有理上下界。[匀速线和改动](space18_helly.py)复核 5 至 120 个间隙的公式。
2. [交替序列](space18_alternate.py)对 3 至 13 个位置的 16,376 个子集作整数和分数检验。[一般公式](space18_theory.py)检查有限维恒等式与大圆充分条件。[取等条件](space18_force.py)检查合成边界。有限验证不取代对任意维数和长度的证明。
3. [计时重算](space18_times.py)由两份各 1,800 行逐轮记录重建 450 行汇总，核对方法顺序、数量及两项实验共同方法的非时间统计。道路表检查路口加总、多少项由微米细化到纳米后解决、是否有未决、取等证据的变化及交叉关系。公开记录不含输入坐标，不能用它们独立重算逐车最优值。
4. [离线页面](results/space18/index.html)由 `python -S space18_view.py` 重建。核验时只比对内容。[清单](results/space18/receipt.json)对本阶段的程序、报告、公开结果和第十七阶段清单按相对路径排序，将 CRLF 归一为 LF 再取 SHA-256，排除自身。它用于检查文件一致性。

## 2　从零生成合成证据和数值交叉检查

研究环境还使用 NumPy 2.1.3、SciPy 1.15.3、pandas 2.2.3、Clarabel 0.11.1、threadpoolctl。沿用[第十七阶段](SPACE17.md)依赖环境。选择仓库外的空目录。路径仅作示例。以下 `$root` 是已有开发缓存的父目录，无需打开任何验证视频。

```powershell
$root = (Resolve-Path "../../../output").Path
$new = Join-Path $root "space18-rebuild"
if (Test-Path -LiteralPath $new) { throw "Choose an empty destination" }
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:NUMEXPR_NUM_THREADS = "1"
$env:RAYON_NUM_THREADS = "1"
python space18_fold.py "$new"
python space18_export.py "$new"
python space18_nominal.py "$new"
python space18_rank.py "$new"
python space18_lp.py "$new"
```

`space18_export.py` 可不依赖大规模搜索缓存，按明确写出的初始条件和迭代次数重建选用块及未过档的近例。然后独立作整数检验。不同浮点求解器或版本可能给出不同的可行路径。不能仅凭浮点目标替换公开证明。[标量线性规划](space18_lp.py)用 HiGHS 双单纯形法另建逐个子集的模型，共 8,174 个基础问题及 48 个外移问题，读数以厘米计。[正多边形系统](space18_rank.py)仅提供数值交叉检查。

**完整搜索的附加记录。** 下列是生成候选的命令，核验上述结论无须重跑。`space18_chain.py` 的参数为目录、阶数、连续块数、距离阈值、解类型、初值数、最大迭代步数、初始编号。`space18_blocks.py` 的跨度为间隙数，区间左闭右开。

```powershell
python space18_chain.py "$new/candidates" 4 2 10 linear 50 25 0
python space18_chain.py "$new/candidates" 4 3 10 linear 36 26 0
python space18_chain.py "$new/candidates" 4 2 10 grid 160 32 0
python space18_chain.py "$new/candidates" 4 2 20 grid 192 32 0
python space18_chain.py "$new/candidates" 3 3 20 grid 60 28 0
python space18_chain.py "$new/candidates" 3 5 20 grid 15 24 0
python space18_blocks.py "$new/isolated" 4 10 4 8 1 6 23 0
python space18_blocks.py "$new/isolated" 4 10 4 27 1 84 52 6
python space18_blocks.py "$new/isolated" 5 10 6 14 1 64 56 0
python space18_blocks.py "$new/isolated" 5 10 18 47 3 35 64 0
python space18_blocks.py "$new/isolated" 5 10 49 90 5 14 68 0
python space18_blocks.py "$new/isolated" 5 20 6 14 1 64 56 0
python space18_blocks.py "$new/isolated" 5 20 16 36 2 38 64 0
python space18_blocks.py "$new/isolated" 5 20 40 66 4 19 68 0
python space18_extra.py "$new/extra"
python space18_export.py "$new/cached" "$new"
```

独立块搜索保留 3,968 个记录，定向追加 1,494 个。另用 [space18_pool.py](space18_pool.py) 对旋转方向作启发式探索，参数为目录、连续块数、阈值和角度。对块数 3、6 和阈值 10、20 的组合尝试 118.5 度。追加调用 `trial(Path(folder), k, t, angle, loops=5)`，角度取 116、117.5、118、119、119.5、120、121、122、123。部分结果在 20 米下接近 0.48 米，未证明跨过 0.5 米。按小部分约束搜索出的临时高值不计入证明。三点、四点的无限序列以[解析式](SPACE18_MATH.md)为准。

## 3　持有原始开发缓存时才可重算的结果

[路径读取](space16_data.py)沿用[锁定摘要](space15_data.py)检查 `space2/observations.csv` 与 `space5/positions.csv`，只保留原四路口，要求合计 58,946 行、1,141 段。另需第十七阶段本地产生的 `space17/support.csv` 供临界任务及原段上下界交叉核对。所有输出放在仓库外。已有逐轮文件可断点继续，但须确保是同一环境、同一版程序和同一次运行。

```powershell
python space18_grids.py "$root" "$new"
python space18_affine.py "$root" "$new"
python space18_transfer.py "$root" "$new"
python space18_bench.py "$root" "$new/timing" cuts 10
python space18_bench.py "$root" "$new/timing" tight 10
python space18_bench.py "$root" "$new/timing" fixed 10
python space18_times.py "$new/timing" "$new"
python space18_thin.py "$root" "$new/thin" "$new/timing"
python space18_times.py "$new/thin" "$new" --thin
```

前面三步分别生成原时间表、纯仿射加强对照及有理规划的表。`grids.csv` 中 `sequences` 为原段数，`hundred` 为重叠的 100 位置窗口数。`coarse_help` 的粗路径取第一点作圆心并向上留余量，用定理 C 的保守充分条件比较点数。它是该选法的诊断。计时汇总中 `threshold` 默认以微米计，`minus`、`plus` 为每条原段自己的临界阈值。`answer` 在分段任务为切口数，在单窗任务为拒绝数。`whole` 含进入完整算法但能直接通过的情形，`solves` 为实际调用锥求解器次数。`*_ratio` 为指定基准中位数除以该方法中位数，`*_paired` 为配对比值中位数，`*_faster` 为该方法快于基准的轮数。

追加的真实六位置研究按下列顺序进行。先重建各阶上、下界，再处理未决及解析取等问题。最后一步对当前版本的唯一未决样本有断言，若求解器变化导致未决集合改变，须按实际候选另核对。

```powershell
python space18_six.py "$root" "$new/actual"
python space18_orders.py "$root" "$new/actual"
python space18_refine.py "$root" "$new/actual"
python space18_reasons.py "$root" "$new/actual" --raw
python space18_reasons.py "$root" "$new/actual"
python space18_rigidity.py "$root" "$new/actual"
python space18_extend.py "$root" "$new/actual"
python space18_close.py "$root" "$new/actual"
python space18_tail.py "$new/actual"
```

- `actual3.csv`、`actual4.csv`、`actual.csv` 分别对应三、四、五点，连同 `gain.csv` 第一遍按微米给界。`extra` 数直接求解子集问题的次数，不含完整解与尝试修改对偶方向的次数。`precise.csv` 的 `start/end` 为所比较的阶数，6 是完整解，最大差区间为纳米。`le10um` 统计上界至多 10 微米。所有表的 `pass1000` 等字段后缀始终是微米，因此 1000 为 1 毫米。`reasons_raw.csv` 和 `reasons.csv` 分别在补充解决显式下界比较的 3 处歧义前后生成。
- `covered/excluded` 按统一逼近工具在 10 厘米的时间格结论分组。`ge5/lt5` 按完整半径是否达到 5 米分组。`rigidity.csv`、`extend.csv`、`closure.csv` 和 `tail.csv` 在[取等附录](SPACE18_EXACT.md)依次解释。最后一表补充上一表的唯一未决窗口。不要将同一窗口在各分组中的行累加。
- 所有以 `private_` 开头的文件、逐轮本地摘要、个体坐标和时刻、原始缓存均不得公开。只归档明确选取的汇总表和合成证明。题录检查可单独用 `python space18_search.py "$new/crossref"` 刷新，返回会随时间变化，历史版本以[查询与边界说明](SPACE18_SOURCES.md)和已存 DOI 为准。
