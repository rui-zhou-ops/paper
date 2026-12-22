# 用实际回答重新运行轨迹链

工作台为 [review_chains.html](review_chains.html)。完成全部重点断点，导出 CSV。每次运行请使用独立的输出目录，本例从本目录运行。Python 环境见 [依赖文件](../requirements.txt)。

```bash
python -m unittest -v
run=../../private_review/session01
python replay_review.py ~/Downloads/chain-review.csv --out "$run"
python review_followup.py "$run" --identity 0.95
```

第一条研究命令在读取参考判定之前，用实际回答重建询问路径，检查每个事件、候选、状态及其依据的断点。发现重复、漏答、非整数计时或依赖不符会停止。历史作答可能随改答失效，只对当前路径进行决策。总计时保留历史成本。只有在提交了额外场景建议时才能从导出表识别扩展已开启。若该开关没有产生任何建议，两条路径等价。

| 输出 | 用途 |
|---|---|
| summary.json、comparison.csv | 当前状态、前台计时、常规事件的工时平衡点，扩展开关的成对比较 |
| events.csv、exceptions.csv | 逐条回放，及不满足严格确认规则的建议 |
| sequences.csv、vs_simulation.csv | 各视频相对固定两帧的任务变化，实际建议与模拟建议的交叉表 |
| answers_by_audit.csv、suggestions_by_source.csv | 人工所答断点与参考结果的交叉表，建议按来源分组后的表现 |
| timing_ms.csv | 分回答的毫秒计时，无法用来推算全部任务的实测总时间 |
| sensitivity.csv、followup_key.csv | 第二条研究命令输出各筛选设置的后果以及拟补查项和参考结论 |

按视频前缀整组抽取 5,000 次，每次抽取与原前缀数相同，允许重复，种子为 6030。保存复核数降幅、保守未通过比例的 2.5% 与 97.5% 分位数。抽样时固定人工路径和已训练模型。分组较少，结果只反映样本构成变化。

## 可选的原始标注核对和离线补查

```bash
python replay_review.py ~/Downloads/chain-review.csv --out "$run" --toolkit ../../uavdt_pilot/data/official_toolkit --pilot ../../uavdt_pilot
python review_followup.py "$run" --identity 0.95 --cache ../../private_review/rgb
```

使用第一轮工具包会生成 verification.csv。脚本对已作答和自动建议重新做帧级指派并要求与严格口径一致，同时记录阈值 0.3 及 gt_whole 的敏感性结果。请勿将这些替代结果覆盖主指标。

补查程序适用于关闭同视频扩展的回放。身份分数低于阈值时，该建议及同一人工断点同方向更远的建议均转回人工。阈值 0.95 为事后探索值。没有自动修改原回答或将退回项计为已处理。提供 --cache 才会从公开图像镜像下载缺失帧并生成 followup.html，页面只含打乱顺序的候选和原图，不含分数或参考答案。只将该页面提供给有数据使用权限的研究人员。使用独立的浏览器记录，导出文件名为 chain-followup.csv。先答完再看答案与误接案例。
