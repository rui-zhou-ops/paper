# UAVDT 错误归因预实验

使用 UAVDT 官方 20 段测试序列、公开 Faster R-CNN 检测候选和对应的 SORT 轨迹。序列属性来自 `M_attr.zip`。输入文件来自 [UAVDT 官方工具包的公开镜像](https://huggingface.co/datasets/vanthanh/UAVDT-Benchmark-M/tree/main)，配套检测和跟踪的设置见 [UAVDT 论文](https://openaccess.thecvf.com/content_ECCV_2018/papers/Dawei_Du_The_Unmanned_Aerial_ECCV_2018_paper.pdf)。

## 逐帧结果（IoU ≥ 0.5）

| 条件 | 序列数 | 真值框帧次 | 检测无匹配 | 跟踪无匹配 | 检测有匹配且跟踪无匹配 |
|---|---:|---:|---:|---:|---:|
| 白天 | 12 | 208,452 | 57,615（27.64%） | 95,754（45.94%） | 40,440（19.40%） |
| 夜间 | 5 | 41,954 | 5,194（12.38%） | 8,977（21.40%） | 4,501（10.73%） |
| 雾天 | 3 | 90,500 | 41,771（46.16%） | 67,901（75.03%） | 27,207（30.06%） |

对 `*_gt.txt` 中每帧的车辆真值分别匹配检测框和跟踪框。两路均采用类别合并后的车辆框、逐帧一对一匹配，优先最大化匹配数，再最大化 IoU 之和。各百分比的分母都是该条件下的真值框帧次。未匹配包含漏报和定位偏差。公开检测候选中的匹配框还可能经过跟踪器内部的分数和轨迹输出筛选。由于不同条件的序列内容不同，此处的差值是描述性统计。

## 遮挡重现

以单辆车的一次遮挡为单位。在 `*_gt_whole.txt` 中取至少连续 3 帧为中度或严重遮挡且未出画的区间。前后各看 15 帧，从中选距遮挡最近、无遮挡且进入 MOT 评估的最多 5 帧。两侧各需至少 2 帧满足此条件。若估计某侧的 ID，该侧还要有至少 2 帧相同、无冲突的跟踪 ID。

按此口径，夜间共筛出 2 个事件。M1101 的车辆 15 保持 ID 6079，M1001 的车辆 20 缺少稳定的前后 ID，归为无法确认。白天共 9 个事件，其中 3 个以新 ID 重启、6 个无法确认。雾天共 0 个事件。IoU 门槛降至 0.3 后，这些事件分类相同。结果来自标注和基线文本，事件尚未看原视频复核。

## 复跑

```powershell
python -B analyze.py
python -B analyze.py --iou 0.3 --output results/iou030
```

默认输出在 [results](results)，包含 [分组汇总](results/by_weather.csv)、[逐序列统计](results/sequences.csv)、[遮挡事件明细](results/occlusion_events.csv) 和 [测试集覆盖](results/coverage.txt)。

数据路径和依赖见 [复现说明](REPRODUCE.md)。
