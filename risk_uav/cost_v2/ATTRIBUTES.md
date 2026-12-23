# 节点 16　车辆目标核验与多属性断点复接

2026-12-23 北京时间。[预设方案](ATTRIBUTES_PLAN.md) · [评分前锁定](ATTRIBUTES_LOCK.md) · [逐视频输入与校验](results/attributes/roster.csv) · [结果目录](results/attributes/) · [上一轮的真实复核](PATHS_OBSERVED.md)

**主方案未同时实现 10% 风险目标和减少人工事件。** 车辆检测器在局部画面中经常认不出真实车辆。以检测支持不足为由暂停复接，会让 108 个有同车参考的事件中的 79 个失去所有已确认的正确候选。单独检查多属性冲突保留了已确认的同车候选，但仍有大量关系无法判明。现阶段应保留原候选以便回查，优先测量核验成本。

## 1　验证条件

从节点 15 的 a70ef2a 接续。先提交[方案 36d8c01](https://github.com/rui-zhou-ops/paper/commit/36d8c01e180ea14bf709de94cd7e2f4c0a25147b)，再提交[代码与 11 张决策表的摘要 2c759cd](https://github.com/rui-zhou-ops/paper/commit/2c759cd6a3ff63d2d8f8e0380da995dfd8332678)，随后才读取新序列参考身份。用相同的前端与属性缓存再生成一次，11 张表的 SHA-256 均相符。没有重抽题目或改动参考标注。

- 新留出序列 M0206、M0207、M1006 共 2,155 帧。前缀在以往实验中出现过，不能推及独立新场景。YOLO11s 检测，SORT 式主轨迹，辅助 ByteTrack，最大断点 30 帧。两帧候选仅指生成时机。复接使用整段视频，包含后续证据。
- [开发集](attributes_data.py)排除原第 0、3 折，取节点 13、14、15 的 7、5、3 段，分别为 1,499、4,484、3,167 条候选，共 9,150 条。原对照按各自历史分折和训练数据重放。base16 与 fusion 同训练集，专门比较新增属性。
- [端点测量](attributes_vision.py)在原段末尾和新段开头各取至多三张图。同一检测器复查车辆大类，区分小汽车、客车与货车。局部复查所得是支持票，无法提供独立真值。颜色取框中央区域的 Lab 中位数，花纹用去均值的九块颜色和梯度方向分布近似。几何比较面积和宽高比，运动先补偿画面平移。仅凭这些信息无法识别具体车型或精细涂装。
- [模型](attributes_model.py)在原有 112 维输入上增补六组特征。两个梯度提升分类器分别估计参考身份可判定概率与可判定时的同车概率，两者乘积为 $p_{ij}$。对时间上可行的边，定义 $g_{ij}=\min(1,1-p_{ij}+\max_k\min(p_{ik},p_{kj}))$，没有中间段时额外项为零。先算跳段惩罚再作屏蔽。对每段视频，在每个片段至多一个前驱和一个后继、单边 $g\le0.20$、所选边平均 $g\le0.10$ 下，先最大化自动量，再最小化总损失。[选择代码](attributes_freeze.py) · [优化器](paths_opt.py)。模型损失是选择依据，不能代替实测风险。
- 主方案 combined 暂停任一端车辆支持弱或存在强属性冲突的建议。方向明显相反可单独触发，其他情况要求车型、颜色、花纹、几何中至少两项冲突。详细阈值见[评分前说明](ATTRIBUTES_LOCK.md)。保留全部 741 个事件，728 个有候选，13 个原本无两帧候选。暂停一条边仍可查其他候选，空候选也计人工。
- [参考评分](separation_eval.py)按帧以 IoU 0.5 匹配，端点五次观测内至少三次归属明确且一致才支持该 ID。全体候选中 121 条同 ID、231 条异 ID、1,911 条未确认，无原段返回。严格未通过比例为 $1-N_{\rm same}/N_{\rm auto}$，异 ID、返回和未确认全计入，零自动时无定义。身份未确认不等于非车，端点同 ID 也不能保证整条路径无误。

## 2　哪些候选被拦下

[总体](results/attributes/screen.csv) · [逐视频](results/attributes/screen_by_video.csv)。筛选统计覆盖全部 2,263 条候选。最后一列只看原先至少有一个同 ID 候选的 108 个事件。各条件重叠，不能相加。

| 暂停条件 | 暂停边 | 其中同 ID | 异 ID | 未确认 | 新增空候选事件 | 失去全部已知同车候选的事件 |
|---|---:|---:|---:|---:|---:|---:|
| 原段支持弱 | 1,173 | 77 | 156 | 940 | 273 | 68 |
| 新段支持弱 | 1,277 | 74 | 152 | 1,051 | 445 | 66 |
| 任一端支持弱 | 1,611 | 89 | 198 | 1,324 | 487 | 79 |
| 仅检查多属性冲突 | 398 | 0 | 46 | 352 | 37 | 0 |
| 弱支持与冲突交集 | 228 | 0 | 35 | 193 | 29 | 0 |
| 主方案取并集 | 1,781 | 89 | 209 | 1,483 | 500 | 79 |

冲突条件覆盖已知异 ID 的 46/231（19.91%）。46 条都来自 M1006。M0206、M0207 的 25、262 条冲突全部未确认，M1006 另有 65 条未确认。不能断言 398 条全部错误，或在新场景也不会误拦。

各单项条件命中的同 ID / 异 ID / 未确认依次为车型 1 / 8 / 183，车色 1 / 57 / 427，花纹 0 / 6 / 124，几何 0 / 66 / 439，方向 0 / 3 / 80。**单凭车色或大类不同都会损失已知正确候选。** 缺少可靠外观证据时应留给核验。路牌等背景物即使跨帧外观一致也不能复接为车辆。

[首选排名](results/attributes/ranking.csv)先按事件取第一名，暂不作跨事件路径选择。原排序在 728 项中有 107 同 ID、39 异 ID、582 未确认。多属性不拦截为 107、41、580。仅拦属性冲突为 107、38、546，另有 37 项无候选。主方案为 29、11、188，另有 500 项无候选。主方案相对原排序找回 1 项、丢失 79 项。删去很多备选并不意味着首选准确度提高。

## 3　原风险目标和成本

[自动决策全表](results/attributes/automatic.csv) · [逐视频](results/attributes/auto_by_video.csv) · [评分代码](attributes_eval.py)。下列各行的自动边中，除同 ID 外均为未确认，没有明确异 ID 或原段返回。表内人工为剩余事件量，尚未实际逐一完成。

| 方法 | 自动 | 同 ID | 未确认 | 严格未通过 | 人工 | 较固定两帧增减 |
|---|---:|---:|---:|---:|---:|---:|
| 固定两帧 | 35 | 15 | 20 | 57.14% | 706 | 0 |
| 简单分数 | 145 | 47 | 98 | 67.59% | 596 | −110 |
| 节点 12 | 17 | 5 | 12 | 70.59% | 724 | +18 |
| 节点 13 分离 | 13 | 2 | 11 | 84.62% | 728 | +22 |
| 节点 14 分层 | 8 | 2 | 6 | 75.00% | 733 | +27 |
| 节点 15 路径 | 4 | 0 | 4 | 100% | 737 | +31 |
| 同源基础模型 | 1 | 1 | 0 | 0/1 | 740 | +34 |
| 多属性不拦截 | 6 | 6 | 0 | 0/6 | 735 | +29 |
| 仅拦属性冲突 | 6 | 6 | 0 | 0/6 | 735 | +29 |
| 仅拦弱支持 | 1 | 1 | 0 | 0/1 | 740 | +34 |
| 主方案 | 1 | 1 | 0 | 0/1 | 740 | +34 |

主方案平均预测损失 8.51%，仅拦冲突与不拦截均为 9.54%。这几种方法的自动项全在 M1006。后两者选择的 6 条边完全相同，其中 3 条路径的所有片段首尾均有一致参考且无已知跳段。样本极少且集中，观察到零次未通过不足以保证总体风险。按[节点 15 实测单查](results/paths/observed/timing.csv)每项 135.55/24 秒等价换算，主方案比固定两帧多 192.03 秒，仅拦属性冲突多 163.79 秒。换算未计任务难度和返工，不能作为实测工时。

- 逐组移除有效性、车型、颜色、花纹、几何、运动后，不作硬拦截的同 ID 数 / 自动数依次为 2/2、5/6、3/3、5/5、5/6、1/1。移除车型或几何各出现一条未确认。选中集合和自动量均有变化，不能据此确定单个属性的净收益。
- 等量诊断放宽风险约束。逐视频匹配简单排序的 145 条，基础、多属性分别确认 54、52 条。主方案屏蔽后只能选择 104 条。逐视频匹配到这 104 条时，基础、多属性、主方案分别确认 40、39、25 条。主方案还有 73 条未确认、6 条明确异 ID。禁止把等量诊断当作可部署的自动建议。
- 沿用[节点 14 队列](results/attributes/legacy14_priority.csv)与[节点 15 队列](results/attributes/legacy15_priority.csv)及各自旧计价。节点 15 主预算下合题调度、全单查和低分优先分别命中 27、20、16 项。该计价与节点 15 后续真实单查均价不同，不能把命中数当作本轮真实节省。

## 4　事后诊断与成本持平条件

以下只作解释，不修改冻结结果。

1. [参考覆盖](results/attributes/posthoc_coverage.csv)。M0207 的工具包参考有 3 个 ID，覆盖 885 帧中的 571 帧。1,090 对候选中有 1,059 对两端均缺可靠身份，1,088 对未确认。即使是车辆也可能缺少身份参考，因此单独核验目标非常必要。
2. [误拦原因](results/attributes/posthoc_causes.csv)。89 条被拦的同 ID 中，88 条至少一侧车辆支持票不足，其中 72 条至少一侧零票。仅一条由静止且峰值低单独触发。节点 15 两处已知路侧误检中，原尺度只标出[一处](results/attributes/prior_cases.csv)，仍漏掉路牌。
3. [扩大画面](results/attributes/posthoc_context.csv)。把裁剪边长和输入边长同时加倍至原视野的两倍与 448 像素，车辆像素尺度保持不变。弱支持误拦的同 ID 从 89 降为 51，41 条恢复，3 条新受阻。拦下的异 ID 也从 198 降为 122，未确认从 1,324 降为 987。旧误检[两处都被标出](results/attributes/posthoc_context_prior.csv)。这两处仅做已知案例回查。新旧视野用同一检测器，均不能作为独立车辆真值。
4. [固定同一批自动边](results/attributes/posthoc_workload.csv)。固定多属性不拦截的 6 条自动边，其余 735 个事件中，仅拦冲突使候选数从 2,247 降至 1,853，多候选事件从 545 降至 485，首选以外的候选从 1,525 降至 1,168，空候选从 13 增至 50。没有事件失去全部已知同车候选，仍须回查未确认关系。
5. [各用本身的自动决策](results/attributes/posthoc_comparison.csv)。设手工处理一个事件的基本时间为 $b$，每多看一个候选增加 $c$，空候选需额外回查 $h$，两种方案未纳入上述三项的总工时差为 $\Delta R$。假设逐个查看所有保留候选且各项单价可加，仅拦冲突相对固定两帧的工时差为

$$
\Delta T = 29b - 290c + 37h + \Delta R.
$$

因此在 $b=135.55/24$、$\Delta R=0$ 的条件下，要省时需 $c>0.565+0.128h$ 秒（系数取近似）。这给出了后续要测量的量。若人工只看首选，或空候选必须遍查原片，少显示候选未必有净收益。两组自动项的质量也不同。该式没有计入为达到同等质量必须追加的复审，当前不能声称实际降本。

## 5　目标有效性盲查

后续已完成[真实车辆盲查和计时](ATTRIBUTES_OBSERVED.md)。另见[道路与停车位置事后验证](ROAD.md)。以下保留评分时的方案。

[抽样规则](ATTRIBUTES_LOCK.md) · [分层基数](results/attributes/validity.csv) · [离线页生成与验收](attributes_review.py)。2,263 条候选涉及 810 个不同轨迹号，每条选定一端，弱支持 498、通过 312。按三段视频与两种支持状态分六层，每层随机抽四个，共 24 题。每题只问当前框跟踪的目标是不是车，允许无法判断。保留角色以区分原段末端与新段开头。轨迹号各异，同一车辆可能出现多次。

每层以该层轨迹数除以四为权重，分别估计两组车辆、非车、未决占比，分母含未决。该估计针对上述端点总体，不能外推为所有候选对的误接率。主动时间扣除暂停，页内墙钟含暂停，关页间隔不计。暂未获得新回答，不报告实测非车率、新任务单价或最终质量。题目与原图只在本机，GitHub 仅提供空白模板。

## 6　复算入口

沿用[节点 13 的来源与环境](SEPARATION.md)和[节点 15 的前端与训练缓存](PATHS.md)。[UAVDT](https://sites.google.com/view/grli-uavdt) · [原帧镜像](https://huggingface.co/datasets/vanthanh/UAVDT-Benchmark-M/tree/main) · [YOLO11s](https://huggingface.co/Ultralytics/YOLO11/blob/main/yolo11s.pt)。分析环境 Python 3.13.5、NumPy 2.1.3、pandas 2.2.3、SciPy 1.15.3、scikit-learn 1.6.1。前端和视觉复查用 ultralytics 8.4.2、PyTorch 2.8.0+cu128，与早期依赖清单有差异。不同平台的检测和同分解可能不同。摘要不匹配时不可沿用旧评分。

在 risk_uav/cost_v2 下运行。`root` 为私有工作区，其中 node13 至 node15 目录有各自的 frames、front，node15 有 dev.npz。新目录 node16/frames/序列名 下为按顺序命名的原始 JPEG，首帧 img000001.jpg。`weights` 和 `zip` 为本机校验过的权重与工具包。每次运行使用新输出目录。评分与事后扩大画面的程序可另加 `--flags "$root/node15/observed/visual.csv"` 回放两处旧案例。无此私有文件时只跳过两张旧案例表。

```bash
w="$root/node16"
python attributes_front.py --frames "$w/frames" --weights "$weights" --out "$w/front"
python attributes_data.py --root "$root" --toolkit-zip "$zip" --out "$w/development.npz"
python attributes_vision.py --root "$root" --weights "$weights" --out "$w/views"
python attributes_freeze.py --root "$root" --cache15 "$root/node15/dev.npz" --cache "$w/development.npz" --views "$w/views" --out "$w/locked"
python attributes_eval.py --root "$root" --locked "$w/locked" --toolkit-zip "$zip" --out "$w/results"
python attributes_diagnosis.py --root "$w" --toolkit-zip "$zip" --out "$w/diagnosis"
python attributes_vision.py --root "$root" --weights "$weights" --out "$w/wide" --wide --sequence M0704 M0206 M0207 M1006
python attributes_context.py --root "$w" --toolkit-zip "$zip" --out "$w/context"
python attributes_review.py --root "$w" --out "$w/node16-validity.html"
python -W error -m unittest -v test_attributes
```

设置 UAVDT_NODE16_ROOT 指向 node16 目录，UAVDT_NODE14_ZIP 指向同一工具包后可执行私有回归。收到真实导出后另用 `python attributes_review.py --root "$w" --answers "$answers" --out "$w/observed"`。[测试](test_attributes.py) · [事后诊断](attributes_diagnosis.py) · [视野比较](attributes_context.py)。
