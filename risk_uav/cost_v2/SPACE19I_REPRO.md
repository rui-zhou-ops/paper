# 19I 复核与数据边界

[总报告](SPACE19I.md) · [主计划](SPACE19I_PLAN.md) · [精确细则](SPACE19I_EXACT_PLAN.md) · [结构追加](SPACE19I_EXTRA.md) · [扰动追加](SPACE19I_STABILITY_PLAN.md)

## 公开的独立入口

在 `risk_uav/cost_v2`，Python 3.10 以上，保持断言开启，执行

```powershell
python -B -S space19i_public.py
```

[纯标准库入口](space19i_public.py) 读取 `results/space19i`。两份算术程序核验 8 份合成证书，包括活跃速度与加速度、不等时距及外段，另检输入变化、五点例、16,348 个非空真子集的整数扰动等式及 15 个汇总组。输出 `OK 8 synthetic certificates, 15 groups, 16348 proper subsets`。这里并未复现私有道路输入。单独运行方式如下。

```powershell
python -B -S space19i_verify.py results/space19i/examples.json
python -B -S space19i_cross.py results/space19i/examples.json
python -B -S space19i_stability.py results/space19i/examples.json
```

## 完整依赖的合成试验

在同一目录按下列顺序，`$scratch` 设为仓库外新空目录。Windows 11，Intel Core i7-14650HX，Python 3.13.5、NumPy 2.1.3、SciPy 1.15.3、pandas 2.2.3、Numba 0.61.0、Clarabel 0.11.1，threadpoolctl 限一线程，绘图 Matplotlib 3.10.0。依赖来自同目录历史程序。不同平台求解器产生的近似逆、外段或计时不要求逐位相同。

```powershell
python -B space19i_exact.py $scratch
python -B space19i_test.py $scratch
python -B space19i_bench.py
python -B space19i_figures.py results/space19i $scratch
```

第一条重新产生候选及 8 份公开合成证书，并拒绝 24 份破坏版本。第二条检查 17,616 次扰动、3,899 个非空子集及事后推导的 280 组点数与跨度公式。追加公式后再次运行，`synthetic.csv` 与追加前逐字节相同。第三条对照 H1 穷举输出共 325 个合成方法事件，含零半径、非等距、旋转、主档严格等号和兼得反例。最后一条只从公开汇总生成两幅 600 dpi PNG。可选 [题名检索](space19i_search.py) 需网络，给两个新目录，首个缓存元数据，第二个接收 DOI 表，检索结果会变化。

## 已授权开发环境

`$root` 指向包含原冻结缓存及历史回执的开发根。原始文件摘要见 [space15_data.py](space15_data.py)。输入由 [space16_data.py](space16_data.py) 核对，仅从 `space2/observations.csv` 与 `space5/positions.csv` 中形成既有四路口的配对时间格。包括多编号轨迹、原长间隔和单点，不新增删改。锁后比较依赖 [19H 复现](SPACE19H_REPRO.md) 和之前的 19D–G 原记录，包含 H4 及 H 的余量追加。`$dest`、`$pub` 各为仓库外新空目录。代码不负责授予数据访问权。

```powershell
New-Item -ItemType Directory -Path (Join-Path $dest 'bench'),(Join-Path $dest 'exact')
python -B space19i_bench.py $root (Join-Path $dest 'bench')
python -B space19i_exact.py $root (Join-Path $dest 'exact')
python -B space19i_eval.py $root $dest $pub
python -B space19i_cross.py $root (Join-Path $dest 'exact')
python -B space19i_structure.py $root $dest $pub
python -B space19i_describe.py $root $dest $pub
python -B space19i_stability.py $root $dest $pub
```

主选择程序只接收方法、参考坐标与原微秒间隔。轨迹编号只供驱动写入回执，求解不读旧记录。三轮乱序交错，种子 191921，轮内按段和轮号移位，排除合成预热、输入和写盘。先锁定三个计时文件和独立精确批次，再打开历史回执交叉核验。`$dest` 下均属私有，逐段证书、轨迹、计时与名单不提交。仅人工检查后的汇总进入公开版本。复查时不要将更改过的计时记录视为原来的三轮。

## 表格

- [sample](results/space19i/sample.csv) 为锁后数据说明，分段半径取证书中心开方描述，按原段计。`mixed` 由配对参考编号数大于一识别，不改变原配对。
- [exact](results/space19i/exact.csv) 和 [transition](results/space19i/transition.csv) 的数量均按段求和。`old_lower,old_upper` 是 19H 主批和追加交集的原段界之和，`extra` 是精确数大于主档最少数的段数。`open29` 为原未决组。
- [quality](results/space19i/quality.csv) 单位以列名为准。`low_nm, high_nm` 为最优值损失的外包区间，`cert_nm` 是交付证据宽度。全段求值 G4 不提供窗口或最少数，`W` 原回执用 −1 表示未交付，故合计为负段数，不能当作物理长度。`both`、`same` 对 G4 只指事后集合偶然相同。I0–I3 的 `complete` 指交付最优点数、最短窗口和最少点解最短包络，不要求列出所有最少解。
- [timing](results/space19i/timing.csv) 三轮总秒的中位，段级先对三轮取中位再按段取分位，胜平相对 I0。[calls](results/space19i/calls.csv) 中 `cones` 为新查询进入模型接口的次数，提议失败后另解计为 `miss`，`init_cones` 为初始化附加局部模型，不能简单当成同一算法总锥调用数。[stages](results/space19i/stages.csv) 每步独立取三轮中位，不要求相加等于中位总时。
- [structure](results/space19i/structure.csv) 与 [stability](results/space19i/stability.csv) 为事后解释，前者 `mandatory_new` 和 `for_both` 为各段最少换入点数之和，后者 `e_j` 为每坐标同时允许 $10^{-j}$ 米变化时的充分证书数。所有分组沿用 [19H](SPACE19H.md)，其中 `near` 为允许主档损失才进入三点档的 70 段，`hard` 为 113 段，`fixed,pack` 为其中原 105、8 段。不是车辆身份或定位错误标签。
