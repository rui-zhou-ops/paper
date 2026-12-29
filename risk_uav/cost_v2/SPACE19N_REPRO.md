# 19N 复现与审计

公开入口在当前目录。保留断言，使用 Python 3.10 或更高版本。实测沿用 19M 的 Python 3.13.5 环境。公开回归只用标准库，既不会访问道路位置，也不需要新建模型。

~~~text
python -B -S space19n_public.py
~~~

应以 PASS 19N 结束。入口串联 19M 及以前公开回归。新增 68,824 个整数局部式、32 个用有理参数逼近的取等构造、7,440 个卷积浮点检查，还含不等时距三点、严格边界、速度拒绝和公开汇总一致性。偶数根用 48 次有理二分，取下界时分子取左界、分母取右界。上例只用来核对数学构造。

## 仅限获得许可的本地开发环境

沿用 [19M](SPACE19M_REPRO.md) 原环境、两份输入哈希与 19I 完整解锁定文件，ROOT 为原来各阶段输出的父目录。须在保存了历史批的环境运行。保留原文件，用新目录名。不要更换哈希、改用验证站点或向公开目录写逐段信息。

~~~text
python -B space19n_dev.py ROOT ROOT/space19n/private/new_windows
python -B space19n_mass.py ROOT ROOT/space19n/private/new_mass
python -B space19n_report.py ROOT ROOT/space19n/private/new_windows ROOT/space19n/private/new_mass OUT
python -B space19n_cross.py ROOT ROOT/space19n/private/new_windows OUT
~~~

- space19l_dev.feed 读取已封存的开发材料，限定 08、09、10、13。space19n_dev 复用 19M 的三轮计时框架，独立输出目录。先检查正值 1,018 段和零值 123 段，再运行 N0–N4。每段每轮起始方法循环移动。数学库单线程。未调用以往的最短宽度或近似支撑名单。判定结果需三轮逐字段相同。计时封存摘要 da22c24d2fb03d1bcf5cc74c4994dd0c73a3c7e13b52bb77aeda4fa7c2e0c31b 只标识本批。
- space19n_mass 从物理行重新累积二阶系统的坐标及乘子区间。在唯一最小支撑外计算净方向差的保守下界并向下取整，目标半径也用下界。设最大 k 为 w−3。对于所有更短长度，旧一阶矩系数至少 2/k，不小于最大长度的对称权最优系数，所以只需检查最大长度。首次生成时局部有理变量与外部函数重名报错，未写输出。将函数以 sharp_bound 导入后换空目录重跑。封存摘要 1a296cff976ca3fcbcd8c327eb3fd9db4a1882b5bd12f959856dff51ea8c2084。
- 以上两批封存后，space19n_report 才经 19M 评分器读取以往的近似支撑基数和全格最短宽度。核对路径编号、站点、精确支撑大小与跨度、见证、负区间序列、覆盖及两基线的全部非时间字段。调用次数按请求进入原锥判定的次数计，若需要纳米级后备会另计 fine。本轮没有后备或未决。
- space19n_cross 重放新增算法，另用纳米级包围复验它们新排除的所有区间、三点通过的全部区间和所有非空缩短见证。按段和区间去重，共 2,083 次复验。初版直接比较内存元组和 JSON 数组出现类型差异，改为一致的序列化表示后通过。该检查和主程序共用底层求解器，不能宣称独立实现。公开检查首版误从 19M 导入内嵌读表函数，已改用独立 CSV 读取。均未改变算法、阈值或封存预测。

## 结果表

[window](results/space19n/window.csv) 中 width 是每组总宽，shorter 含可取空集的改善，proved 需要最短证明。checked 等于 path、shift、analytic、drift、line、triple、cones 之和。后四种依次指仿射修正、平移弦、非连续三点、原锥判定。ns1–3 和 median_ns 是同轮整组求和及其中位数，单位纳秒。[setup](results/space19n/setup.csv) 单列读取、两套核验及准备时间。未包括先前完整证书的生成。[cross](results/space19n/cross.csv) 各分项为去重前次数，maximum_nm_ceiling 是复验中所有接收区间的最大损失上包围，向上取整到纳米。[mass](results/space19n/mass.csv) 各组只含 w≥4，gains=1 时另限真正可缩短者。even 是最大 k 为偶数的个数，old、sharp、symmetric 各为能严格排除相应合计评分的个数。无论哪个表，hard 均指最小近似基数大于三。分组不可相加。

本地英文作者包的 base 另附新增排版分支保留的加强版合成检查，extensions 为含 19N 的扩展回归。旧测试中较弱的下界不替代正文的加强版。公开仓库不包括私有逐段解与未投稿英文稿。
