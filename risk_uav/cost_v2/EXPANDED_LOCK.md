# 节点 25　新视频预测和扩大复核任务封存

2026-12-23 北京时间。20:22:35 [预设协议与抽样程序](https://github.com/rui-zhou-ops/paper/commit/6cec64a1581e01088f74f16b73ba3088ce0ab523)提交，推送核对后才开始从同一训练包分段取图。按[目录](results/expanded/members.csv)和压缩包索引逐帧核对文件名、长度和 CRC。新参考标注在本次封存推送前未提取。全部 8 个拍摄编号均参与自动评分。

图像合计 1,686,067,059 字节。全批 1,371 个断点，5,172 条候选，4,342 条合格。主模型选出 19 条，固定两帧选 86 条、简单分数选 246 条。以上是预测数量。20 号视频没有断点，留在自动评估清单，零放行时风险不可估。

试验候选池 547 组，形成 12 个完整区组。96 个断点共 248 条候选，每种处理组合 12 个断点、31 条候选。预设有暂缓机会层 6 个区组，另 6 个来自其余层。按拍摄编号 244、248、263、270、300、357 分别抽中 32、1、7、24、12、20 个断点。此次抽样有意增加可暂缓的任务，且不同场景数目不均，不能将结果直接推广到全部断点。

|份次|区组|断点|候选|两排序首选不同|暂缓机会层断点|
|---:|---:|---:|---:|---:|---:|
|1|4|32|72|5|16|
|2|4|32|96|7|16|
|3|4|32|80|6|16|
|总计|12|96|248|18|48|

## 封存与复核

保留[逐视频摘要](results/expanded/roster.csv)、[前端及旧策略](results/expanded/locked/lock.json)、[排程](results/expanded/queue/lock.json)、[近端证据](results/expanded/evidence/lock.json)、[预测与决策](results/expanded/pred/lock.json)、[人员分配](results/expanded/trial/lock.json)及[页面核验](results/expanded/design.csv)。使用节点 24 的另一份同摘要拟合件重算预测，逐表比对。由预测重做抽样并逐行检查，验证每块八种组合、候选数平衡、顺序、交叉端点及人工池与自动决策互斥。由原始输入重建离线任务，逐份比对页面摘要。

[页面生成器](expanded_review.py)和[空模板](expanded_review.html)不带人工答案。初审沿用节点 24 的规则。每份均先初审再换序验收，验收时不显示初审答案或排序分数。允许批量确认的组仍须核对每一个蓝框，可将未作答的至少两条主动确认为异车。逐项改答保留，记录批量操作覆盖、改答、暂缓补齐、差异返工和未决处理。只统计真实完整答卷。主检验按随机分配，另核对实际触发者和批量判定与严格参考的差异。

[统计程序](expanded_observed.py)固定另外两个因素，在每个区组得到四对比较。每项用毫秒配对差的绝对值作非负权重，等可能符号翻转等价于抽取子集。总权重为 $W$、原有符号和为 $S$，非零时双侧尾数为权重和不超过 $(W-|S|)/2$ 的子集数的两倍，零差时所有分配均在尾部。权重为零的配对仍保留两种分配。按[原定协议](EXPANDED_PLAN.md)只对早停及验收两项总时间作 Holm 校正。用节点 24 真实历史计时核对，精确复现 4,170 和 46,688 两个尾部计数，均以 65,536 为分母。此检查未生成任何新人工结果。

## 历史数据上的新增补证检查

[补证程序](expanded_reference.py)在旧节点 24 既有数据中运行。旧 1,753 条候选的[四层参考覆盖](results/expanded/prior/reference.csv)依次为 843、928、994、1,002 条。新增同车 1 条、异车 7 条，参考完整的断点由 312 到 318 个。旧试验 92 条关系中已有多帧增强与此次补证均覆盖 75 条。[遮蔽检查](results/expanded/prior/masked.csv)在 546 个具备分离参考的长段端点中没有新增支持，无法用此项估算新增规则的可靠性。上述是历史诊断，未调整新样本标准。

## 复现

沿用[节点 24 环境](HOLDOUT_LOCK.md)，单线程，固定 `PYTHONHASHSEED=0`。以下 `$b` 指向节点 25 的全新本地目录，`$old` 为同级 node24 目录，`$zip` 为完整固定版本训练包，`$weights` 为原检测权重。公开复现入口从完整包取出相同成员。新生成路径与文件均需未占用。

```powershell
python -W error expanded_reference.py --historical --base "$old" --out "$b/prior"
python -W error expanded_source.py --base "$b" --zip "$zip"
python -W error expanded_source.py --base "$b" --weights "$weights"
python -W error expanded_freeze.py --base "$b"
python -W error expanded_review.py --base "$b" --out "$b/pages"
python -W error expanded_replay.py --base "$b" --fit "$old/checkfit" --pages "$b/pages" --before-labels --out "$b/design.csv"
```

独立评分必须在决策和分配锁定后进行。最后一条仅在所有真实导出齐全后运行，`$answers` 为私有答卷目录。

```powershell
python -W error expanded_source.py --base "$b" --zip "$zip" --references
python -W error expanded_eval.py --base "$b" --out "$b/analysis"
python -W error expanded_eval.py --base "$b" --out "$b/legacy" --legacy
python -W error expanded_reference.py --base "$b" --out "$b/coverage"
python -W error expanded_observed.py --base "$b" --pages "$b/pages" --answers "$answers" --out "$b/observed"
```
