# 补充 J　方法、推导及复现

[实验约定](MOTION25_PLAN.md) · [结果报告](MOTION25.md) · [补充 I 理论](JOINT25_THEORY.md) · [历史开发数据](NETCOST.md)

## 1　新增无标签证据

[提取程序](motion25_evidence.py)只枚举原四个开发名单，核对拍摄编号不重复、缓存与公开名单一致、原 SORT、检测文本和依次拼接的 JPEG 字节摘要。仅用 540 像素高的旧工作帧。每端从最靠缺口的一次真实 SORT 输出开始，向段内取至多五次。旧段时刻降序，新段时刻升序。用真实帧号差，缺失时刻不作观测。沿用原轨迹框，不把预测位置写入轨迹。两端框的尺度分别为面积平方根，位置误差除以二者的几何平均 $s$。

### C　相机运动

对相邻帧将检测框和轨迹框向外扩四像素后遮掉。背景面积均至少 25%，最多取 300 个角点，作相邻帧双向金字塔光流。剔除出界、落入下一帧前景、跟踪失败和往返误差大于 1 像素的点。至少 30 个有效点，按索引每五个取一个不参与拟合。其余点用 RANSAC 拟合相似变换 $A_i$，包括平移、旋转和等比缩放。拟合内点阈值 2 像素，内点比例至少 60%，凸包面积至少占图像 10%，留出点中位误差至多 2 像素，缩放在 $[0.95,1.05]$ 内。留出点只是配准质量检查。场景视差、前景漏检与连续累积漂移仍会带来误差。

在同一连续有效区间内令 $H_i=A_iH_{i-1}$，首帧为单位阵。将时刻 $i$ 的齐次中心坐标变换到旧段末帧 $a$，即 $H_a H_i^{-1}x_i$。遇到失败就重置。整个两端观测窗都有效才生成校正位移与校正时序，否则保留有效比例及缺失标记。7 个 C 量为有效标志、通过比例、最小内点率、最大留出中位误差、校正位移、配准后的两端距离、相对原距离的变化。原坐标证据始终可用。

### R　观测可靠性

对每一真实框，取 IoU 最大的检测，以 IoU 乘其置信度衡量支持。若恰好一个检测 IoU ≥0.5，其他同时刻轨迹与本框的最大 IoU <0.5，按可见框像素面积估计的截断率 <0.1，则该次记为唯一且低干扰的检测支持。此标志不使用身份信息。灰度框缩放到 24×24，统计灰度标准差和拉普拉斯响应标准差除以灰度标准差加 5 的比值。

每端汇总第三大支持、最高支持、支持标准差、唯一低干扰次数、最大重叠、最大截断、对数宽高标准差之和、实际观测密度、对比度和纹理中位数。对干扰与波动取两端最大值，其余取较小值，共 10 项。检测支持与近端严格身份的三次匹配属于不同测量。

### T　双向时序

用各端锚点与其余观测的逐坐标斜率中位数估计正向速度 $v_a,v_b$。新段首帧为 $b$，令 $\Delta=b-a$ 和 $d=x_b-x_a$。三项距离为

$$
e_f=\|v_a\Delta-d\|/s,\qquad e_r=\|v_b\Delta-d\|/s,\qquad
e_m=\|(v_a+v_b)\Delta/2-d\|/s.
$$

$e_r$ 等于把新段速度向后外推到 $a$ 的误差。再加最大端点误差、两误差之差的绝对值、速度差范数除以 $s$、两端拟合平均残差中较大值及方向差，共 8 项。方向差用 1 减余弦，分母下限 $10^{-8}$。CT 另给出校正坐标下的 8 项和最大误差下降值。由此全组合有 44+7+10+8+9=78 维。CT 的变化同时包含交互特征，不能作单一因果效应解释。

## 2　模型和判据

[拟合](motion25_fit.py)读取[节点 22 联合特征](proximal_model.py)与[节点 23 场景特征](netcost_data.py)。四批使用统一白名单。拍摄编号只分组和查表，原参考、复核答案和计时不进特征。数据属于同一训练包的历史开发材料。每臂对四种三批组合和六种两批组合分别训练一次并缓存预测。外层留出 $i$，内层校准批 $j$ 的分数只由排除 $i,j$ 的另两批拟合。每个外层校准器只用其余三批的折外分数。树模型采用 100 轮直方图梯度提升，学习率 0.075，最多 9 叶，最小叶样本 15，L2 为 2，随机种子 2201，不早停。

- product 模型分别学 $q=P(\mathrm{known})$ 和 $r=P(\mathrm{direct}\mid\mathrm{known})$，条件树只训练可判定边。合格边有同车、异车和未确认，未见返回。直接支持蕴含可判定，故 $p=qr$。这是条件概率乘法，不需要独立假设。
- stack 模型以 $q,r,qr$ 各自的对数几率和 8 个场景与端点量为输入。scene 模型直接拟合直接支持，再以该树分数的对数几率和相同 8 项校准。对数几率前裁到 $[10^{-5},1-10^{-5}]$。仅在内层训练侧拟合标准化和逻辑回归，$C=0.2$。各自校准严格同车和直接支持，取较小值。scene 无新增特征项沿用原归档。
- [决策与评分](motion25_eval.py)把无标签分数送入原 prepare、solve。先据所有合格概率排除两跳均 ≥0.5 的跨越边，再在 ≥0.5 的剩余边上按视频求解。每端至多用一次，所选 $M_v$ 满足 $\sum_{e\in M_v}(1-p_e)\le0.1|M_v|$。保留空匹配。收益 $1+p_e/(m+1)$ 中 $m$ 是该图边数，任一匹配的附加总收益小于 1，故优先最大化数量。用整数最小费用流逐视频复核容量及所选损失。先生成选择再接回原参考。

## 3　两个不同的最小化问题

**补充 I 的理想改动数。** [计算](motion25_joint.py)按小数点后 15 位舍入预测值，再用补充 I 的整数尺度 $10^{20}$。逐段构造自身筛选图，另对三个指定分数取筛选图交集。23×24 项自身图的边数、整数容量和实际决策逐项核对。这里的共同图含事后选出的 scene_RT，属于补充诊断。按[补充 I 的极大匹配及前缀算法](joint25.py)对每个视频计算数量 $t$、严格未通过 $f$ 下的最小理想降零条数 $D_v(t,f)$。保留同一数量下未通过和改动的非支配状态。逐视频卷积后求

$$
D(T)=\min_{\sum t_v=T,\ 10\sum f_v\le T} \sum_v D_v(t_v,f_v).
$$

[公开局部表](results/motion25/profiles.csv)含保留的原价损失和，不含连接端点。空白表示无解的目标或无法估计的风险。另算 $\min_{u\ge T}D(u)$，不假设两种目标相等。表中 exact_failed 是最少改动下可达到的最低未通过数。这里没有把改动数解释为新增放行数、人工修改次数或可实现的预报改善。

**逐视频配额必须放弃多少。** 这是看到等量比较结果后增加的诊断。以固定两帧逐段自动数 $k_v$ 为参照。在全部合格图上，移除概率门槛、桥接排除及预测预算，保留端点互斥与时序。令 $F_v(t)$ 为恰选 $t$ 条时原标记未通过数的最小值，用 0/1 代价最小费用流求解。由较大匹配删除边仍为匹配，故 $F_v$ 非降。给定分配 $\mathbf t$，所有匹配至少有 $\sum_v F_v(t_v)$ 条未通过，逐段各取一个最小解即取等。因此该放松问题目标 $T$ 下的最少配额减少数为

$$
\min_{\sum_v t_v=T,\ 10\sum_v F_v(t_v)\le T}\ \sum_v(k_v-t_v)_+ .
$$

对每个视频将 $(t,F_v(t),(k_v-t)_+)$ 作为状态，按数量及未通过数相加，取最小代价。相同数量下若有代价和未通过均不更大的方案，替换不影响其余视频可行性，故可删支配状态。初始仅空集合，逐段组合枚举全部数量向量，得精确值。新增配额由总量守恒得 $T-\sum k_v+\sum(k_v-t_v)_+$。这只度量跨段数量分配，允许同数量全部换边。放松问题有解不代表真实预测可行。参见[逐段曲线](results/motion25/quota/curves.csv)与[合并程序](motion25_audit.py)。

## 4　复现与隐私

在 risk_uav/cost_v2 下运行。仅用 Python 标准库执行公开核算，可核对历史控制组、逐视频与分批风险、交换数、等量分母、配额下界、剔除敏感性及补充 I 全部 390 行目标统计。私有数据未提供，公开汇总无法独立重建图像特征、每条标签和完整匹配图。

```powershell
python -W error motion25_audit.py
```

本地环境为 Windows、Python 3.13.5、opencv-python-headless 4.12.0.88、NumPy 2.1.3、pandas 2.2.3、SciPy 1.15.3、scikit-learn 1.6.1、Matplotlib 3.10.0。依赖及缓存沿用[节点 22](PROXIMAL.md)和[节点 23](NETCOST.md)。将环境变量 VISDRONE_DEV_ROOT 指向 node19 至 node22 的共同上级。缓存包括四批原 locked、front、frames、node22 原参考归档、history、evidence19 至 evidence22 及 pred。cohorts 沿用 node23 为路径参数，只使用其上级的开发缓存，不调用人工计时入口。OpenCV 在本地由旧 node13/packages 提供，若已安装则无须另设模块路径。测试中的几何变换只用于算术校验。

```powershell
$env:PYTHONHASHSEED = "0"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:OPENBLAS_NUM_THREADS = "1"
python -W error -m unittest -v test_motion25
python -W error motion25_plot.py --out rerun/motion25-figure
```

持有原缓存时，可在新的私有输出路径下完整复现。下列命令不调用旧方法训练或旧人工试验。仅在原输入及环境可用时执行，输出路径须未使用。

```powershell
$d = $env:VISDRONE_DEV_ROOT
$j = "../../private_review/reproduction-j"
python -W error motion25_evidence.py --root "$d" --out "$j/evidence"
python -W error motion25_fit.py --root "$d" --evidence "$j/evidence" --out "$j/pred"
python -W error motion25_eval.py --root "$d" --evidence "$j/evidence" --pred "$j/pred" --out "$j/analysis"
python -W error motion25_joint.py --root "$d" --evidence "$j/evidence" --pred "$j/pred" --analysis "$j/analysis" --out "$j/public"
python -W error motion25_quota.py --root "$d" --evidence "$j/evidence" --out "$j/public/quota"
python -W error motion25_diagnose.py --root "$d" --evidence "$j/evidence" --pred "$j/pred" --out "$j/public/mechanism"
python -W error motion25_audit.py --folder "$j/public" --emit
python -W error motion25_audit.py --folder "$j/public"
```

输出逐边 CSV 采用本机默认行尾。当前工作副本特征文件 SHA-256 为 `151743fa13736ba19429c05c402100a5006f1ebc57c963f481e8eac7381fbf94`，23 列分数与四个索引列的文件为 `aa616be752c6f836f906811baac420f645793085812cd93e4c773facca83b7fd`。不同浮点环境、图像解码与行尾可能影响摘要。未将预测、特征、图像、逐边参考、个人计时或答卷纳入公开目录。

[机制核验](motion25_diagnose.py)逐批核对固定两帧、简单排序和固定数量的历史自动数、原严格确认、未确认与直接支持数。其余对照按[23 项主分析](results/netcost/analysis/summary.csv)、[每批 41 项历史策略](results/netcost/analysis/automatic.csv)、[原排程](results/netcost/analysis/allocation.csv)及[节点 22 对照与消融](results/netcost/analysis/previous.csv)保留。排程第 19 批 15 行，其他每批 18 行，没有补造缺项。最高分区、剔除诊断及模型组合仅解释开发数据。没有将旧复核、假设性降零或任何人工工作量折算写成新人工实测。
