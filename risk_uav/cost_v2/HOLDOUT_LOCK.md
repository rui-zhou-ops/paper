# 节点 24　独立视频预测与四种复核流程封存

2026-12-23 北京时间。[协议与拟合摘要](HOLDOUT_PLAN.md)随 [f3e9f4b](https://github.com/rui-zhou-ops/paper/commit/f3e9f4be06859bd8a686b3c339b568d336c5688d) 于 19:52:14 提交并推送核对，19:52:33 开始按协议查索引，再取图像。以下分配和程序在提取新参考标注、发出复核页之前提交。本页只记预测与实验设计。

## 五段均保留

按既有训练包目录[核对文件](results/holdout/members.csv)，分段读取原图成员并验长度及 CRC，合计 1,863 帧。索引中标签长度及 CRC 仅供后续验完整性。详见[逐视频摘要](results/holdout/roster.csv)。

|拍摄编号|帧|断点|
|---:|---:|---:|
|126|412|211|
|307|414|124|
|289|500|112|
|239|341|116|
|352|196|86|
|合计|1,863|649|

共 1,753 条候选，1,371 条通过基本条件。主方案选 14 条，固定两帧选 72 条，简单排序选 127 条。选择数不能表示正确数。保留[前端及历史策略](results/holdout/locked/lock.json)、[队列](results/holdout/queue/lock.json)、[证据](results/holdout/evidence/lock.json)、[概率和决策](results/holdout/pred/lock.json)、[随机分配](results/holdout/trial/lock.json)摘要。19:59 用第二次拟合产物重算全部预测，摘要逐项相符。从锁定输入重算抽样分配，与封存逐行一致，此时新标注目录不存在。

## 真人任务

主方案交人工的断点中，331 组符合本次多候选试验入池条件。五段均参加。抽到 8 个区组，组内四个不同断点各分到一种流程，候选数相同。区组内每个断点的候选数依次为 4、4、2、3、3、3、2、2。每臂有 3 个断点的两种排序首选不同。共 32 个断点、92 条候选，不能按 92 个独立样本推断。

|初审|完整核验|允许提前结束|
|---|---|---|
|原分数|A · 8 组 23 条|C · 8 组 23 条|
|多车竞争|B · 8 组 23 条|D · 8 组 23 条|

[离线页生成器](holdout_review.py)用 [同一模板](holdout_review.html)和 536 张本地图像。所有组均进入换序验收。两轮中任一共同作答的蓝框判定不同或目标判定不同，整组返工。一次额外未决处理后仍需转交的部分单列。计时包括主动查看全景，不重复计费。详见[导出校验与汇总](holdout_observed.py)。本地页面 SHA-256 为 `fe7a131997e73c303ed2b45b9e4256d58a7ab1da339c6e9a3a15822d1be52093`。仅公开空白模板，私有页面、回答及逐次耗时留本地。

## 复算顺序

沿用[拟合环境](HOLDOUT_PLAN.md)，在全新私有目录先拟合，令 `$b` 指向该目录，`$zip` 为原版训练包，`$weights` 为冻结检测权重。可用完整包复现分段取图。以下两段之间核对公开摘要，勿把标签放入第一段目录。

```powershell
python -W error holdout_source.py --base "$b" --zip "$zip"
python -W error holdout_source.py --base "$b" --weights "$weights"
python -W error holdout_freeze.py --base "$b"
python -W error holdout_review.py --base "$b" --out "$b/node24-review.html"
```

第二次封存后才运行[独立评分](holdout_eval.py)。最后一行仅在真实完成且导出齐全后运行，输出使用空目录。

```powershell
python -W error holdout_source.py --base "$b" --zip "$zip" --references
python -W error holdout_eval.py --base "$b" --out "$b/analysis"
python -W error holdout_eval.py --base "$b" --out "$b/legacy" --legacy
python -W error holdout_observed.py --base "$b" --page "$b/node24-review.html" --answers "$b/node24-review.json" --out "$b/observed"
```
