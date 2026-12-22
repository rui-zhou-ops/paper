# UAVDT 小样本轨迹复接

原论文先生成空间候选，再用 Grounding DINO 的车辆语义和框重合度复核。这个试验把候选从单帧的点云投影框换成断点前后的两段轨迹。视频只有 RGB，运动外推负责生成候选。原论文的独立语义验证、IoU 一致性、硬过滤和置信度衰减保留在复接打分中。

## 复现与评估

- 将每个原始跟踪 ID 的首尾作为一段轨迹，至少有 5 个观测。只比较先结束再开始、间隔最多 30 个缺帧且通过距离门限的两段轨迹。每条轨迹最多接受一个前继和一个后继。
- 两个几何对照分别用端点距离和双向运动外推。用与跟踪器同源的 Faster R-CNN 做一次对照，检查同源检测能否提供新增筛选信息。
- RGB 试验使用实际航拍帧和预训练 Grounding DINO Tiny。对两侧各取最接近断点的两张可用帧，取模型框与原轨迹框最大 IoU 的中位数。两侧都达到 0.5 即通过复核。硬过滤丢弃其余候选，软复核把其余候选的运动得分乘 0.1。类别提示为 `car. truck. bus.`，模型置信度和文本阈值均为 0.35。
- 真值用于事后评估。分别查看前、后轨迹靠近断点的 5 个观测，在 IoU 0.5 的帧级匹配下，两侧都至少有 3 个观测明确指向单一真值 ID 才判定。两侧同 ID 计为确认正确，异 ID 计为确认误接，其余计为未确认。
- 全部轨迹复接和按遮挡找回采用不同统计口径。前者固定接纳候选数。后者只纳入正确连接已经进入候选池的中重度遮挡断点，看首选候选。两个结果都没有记录人工复核时间。

## 官方 SORT 输出上的坐标对照

使用 UAVDT 官方的 Faster R-CNN + SORT 输出，覆盖 20 段测试序列。总计 7,796 个候选，以下方法各接纳 500 个。

| 方法 | 确认正确 | 确认误接 | 未确认 |
| --- | ---: | ---: | ---: |
| 端点距离 | 396 | 3 | 101 |
| 双向运动 | 409 | 0 | 91 |
| 双向运动 + 同源 Faster R-CNN 复核 | 409 | 0 | 91 |

当候选池确实包含中重度遮挡后的正确连接时，共有 10 个可做首选排名的断点。端点距离排对 7 个、排错 0 个、3 个未确认。双向运动排对 7 个、排错 2 个、1 个未确认。

坐标试验可用 `python tracklet_pilot.py` 复现。逐连接结果在 [links.csv](results/tracklet_sort/links.csv)，各档接纳数在 [comparison.csv](results/tracklet_sort/comparison.csv)，遮挡事件在 [occlusion_ranks.csv](results/tracklet_sort/occlusion_ranks.csv)。有关数据集和原图来源见 [DATASETS.md](DATASETS.md)。

## 真实视频帧上的语义复核

主样本覆盖 2 段白天视频和 3 段夜间视频里的 627 帧。其中白天窗口覆盖部分已识别遮挡错接，夜间包含候选密集窗口和案例窗口。所有方法用共同的 205 个候选，两段均有至少 2 张可用帧。同源检测对照的分数和双向运动相同。以下统计是预实验描述，样本窗并非随机抽取。

| 共同接纳数 | 方法 | 确认正确 | 确认误接 | 未确认 |
| ---: | --- | ---: | ---: | ---: |
| 10 | 端点距离 | 3 | 0 | 7 |
| 10 | 双向运动 | 5 | 0 | 5 |
| 10 | 双向运动 + Grounding DINO 硬过滤或软复核 | 7 | 0 | 3 |
| 24 | 端点距离 | 12 | 0 | 12 |
| 24 | 双向运动 | 13 | 0 | 11 |
| 24 | 双向运动 + Grounding DINO 硬过滤或软复核 | 13 | 4 | 7 |

夜间子集有 146 个候选。在各接纳 10 个的条件下，双向运动有 4 个确认正确、0 个确认误接；语义复核有 4 个正确、1 个误接。夜间 22 个确认正确的候选中只有 4 个同时通过两侧语义验证。低光相互作用需要更多重度遮挡并重现的车辆样本。

补齐白天遮挡窗口后，另做一个事件诊断，覆盖坐标版找到的 10 个中重度遮挡断点。每个断点单独比较首选连接。

| 方法 | 首选正确 | 首选误接 | 首选未确认 | 无候选通过 |
| --- | ---: | ---: | ---: | ---: |
| 端点距离 | 7 | 0 | 3 | 0 |
| 双向运动 | 7 | 2 | 1 | 0 |
| 双向运动 + Grounding DINO 硬过滤 | 3 | 1 | 1 | 5 |
| 双向运动 + Grounding DINO 软复核 | 7 | 2 | 1 | 0 |

M1303 的两个误接例子展示了运动候选竞争。GT 55 的真前段语义 IoU 仅 0.416，真连接和误接都在硬过滤中消失。GT 4 的真前段语义 IoU 为 0，且语义复核将一个未确认候选排到首位。GT 53 的另一个断点原由运动正确接回，但真前段同样未通过语义复核，误接通过后排到首位。将最大缺帧数从 30 提到 60，官方 SORT 输出中另找到一个夜间真实中重度遮挡案例 M1001，间隔 41 帧。双向运动和软复核均排对，硬过滤拒绝了该断点的三个候选。

两次误接对应 M1303 中真值车辆 55 与 4。复核可用 [逐连接帧号](results/tracklet_rgb_occlusion_audit/links.csv) 和 [RGB 帧清单](data/rgb_smoke/frames.csv) 定位同一视频片段。

主样本见 [逐连接结果](results/tracklet_rgb_sort/links.csv) 和 [各档数量对比](results/tracklet_rgb_sort/comparison.csv)。补齐窗口后的 [10 个遮挡事件排名](results/tracklet_rgb_occlusion_audit/occlusion_ranks_rgb.csv) 与 [夜间 41 帧案例](results/tracklet_rgb_night_gap60/occlusion_ranks_rgb.csv) 可独立核查。按原样本窗复现用以下命令。

```powershell
python tracklet_pilot.py --frames data/rgb_smoke --frame-windows rgb_primary_windows.csv --sequences M0606 M1303 M1001 M1101 M1007 --output results/tracklet_rgb_sort
```

原实验在同一 Python 环境中对主样本复跑，两次的逐候选、各档比较和遮挡排名 CSV 的 SHA-256 均一致。 [复现环境](REPRODUCE.md)

## 与公开 ByteTrack 比较

用相同的 UAVDT 官方 Faster R-CNN 检测文件和 20 段测试序列，运行 Ultralytics 8.4.2 中 ByteTrack 的默认配置，比较官方工具包提供的 SORT 输出。跟踪框覆盖率为 IoU 0.5 一对一匹配的真值框比例。跟踪框匹配率为匹配框占各方法输出框的比例。两个诊断都是按天气汇总框数计算，受忽略区域、检测阈值和输出策略影响。

| 条件 | SORT 跟踪框覆盖率 | ByteTrack 跟踪框覆盖率 | SORT 输出框匹配率 | ByteTrack 输出框匹配率 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 49.36% | 68.72% | 83.59% | 65.08% |
| 白天 | 54.06% | 72.10% | 89.17% | 69.63% |
| 夜间 | 78.60% | 88.42% | 68.57% | 50.81% |
| 雾天 | 24.97% | 51.83% | 84.21% | 65.91% |

同样的复接候选生成器在 ByteTrack 输出上产生 6,684 个候选对，其中 51 个确认正确、326 个确认误接、6,307 个未确认。SORT 相应为 7,796、1,381、3,915、2,500。两种前端的输出数量、真值匹配和轨迹分段不同，未确认比例相差较大，候选数用于描述本协议下可核查的修复机会。ByteTrack 有 5 个正确连接进入候选池的白天中重度遮挡断点，双向运动首选全部正确。原版和实现配置见 [ByteTrack 官方论文仓库](https://github.com/FoundationVision/ByteTrack) 与 [Ultralytics 配置](https://github.com/ultralytics/ultralytics/blob/v8.4.2/ultralytics/cfg/trackers/bytetrack.yaml)。逐序列 [跟踪对比](data/modern_tracker/comparison_050.csv) 和 [复接结果](results/tracklet_bytetrack/comparison.csv) 在此保存。

用相同的 627 帧复核 ByteTrack 输出时，185 个候选中 174 个未确认，只有 4 个候选通过硬过滤。软复核前 10 个有 0 个确认正确、1 个确认误接、9 个未确认。双向运动前 10 个有 1 个确认正确、0 个确认误接、9 个未确认。3 个有真实 RGB 且可确定正确连接的中重度遮挡断点，双向运动首选 3 个正确，软复核首选 1 个正确、1 个误接、1 个未确认。逐候选结果见 [ByteTrack 帧级复查](results/tracklet_rgb_bytetrack/comparison.csv) 和 [遮挡首选排名](results/tracklet_rgb_bytetrack/occlusion_ranks_rgb.csv)。

```powershell
python bytetrack_8_4_2/run_bytetrack.py
python tracklet_pilot.py --track-dir data/modern_tracker --output results/tracklet_bytetrack
python tracklet_pilot.py --track-dir data/modern_tracker --frames data/rgb_smoke --frame-windows rgb_primary_windows.csv --sequences M0606 M1303 M1001 M1101 M1007 --output results/tracklet_rgb_bytetrack
```

原实验两次生成的 20 份 ByteTrack 跟踪结果的 SHA-256 全部一致。逐帧框匹配诊断由 `bytetrack_8_4_2/compare_tracks.py` 生成。

## 对论文方向的判断

原框架的候选生成与多证据核查可以迁移到无人机轨迹复接。当前纯语义 IoU 只在接纳最靠前的少量候选时增加了可确认正确的连接，在更宽的接纳数和中重度遮挡事件上没有稳定优势。原论文的语义检查在这里判断候选区域中是否能定位车辆。断点复接需要判断两段是不是同一辆车。后续可直接在这些已知竞争事件上测试两侧多帧车辆外观、车道约束及显式拒判，再用实际计时比较同等人工复核时间的修复数和误接数。

## 第二轮验证｜多帧车辆外观

固定第一轮的 RGB 候选、真值判定、轨迹和一对一接纳规则。用原跟踪框裁剪断点前后最近的可用观测，按长宽比补边，将车辆图输入未微调的 DINOv2 Base。取归一化后的每帧全局特征，对每侧一帧、两帧或最多五帧做均值与再次归一化，两侧用余弦相似度比较。预先固定运动和外观的融合得分为 `motion × exp(4 × (cosine − 1))`。对三线索融合，同时应用原语义复核的 0.1 衰减。另以相同两帧的 RGB 联合直方图作低成本对照，每通道 8 档，先对每侧两帧平均分布，再取 Bhattacharyya 系数。 [DINOv2 论文](https://arxiv.org/abs/2304.07193) · [使用的权重](https://huggingface.co/facebook/dinov2-base)

### 原 627 帧主样本

候选数仍为 205。每格依次为确认正确、确认误接、未确认。Grounding DINO 固定预算代表其软复核分支。

| 方法 | 接纳前 10 个 | 接纳前 24 个 |
| --- | --- | --- |
| 双向运动 | 5 / 0 / 5 | 13 / 0 / 11 |
| 运动 + 原语义复核 | 7 / 0 / 3 | 13 / 4 / 7 |
| 两帧 RGB 直方图 | 4 / 0 / 6 | 13 / 0 / 11 |
| 仅两帧 DINOv2 外观 | 5 / 0 / 5 | 15 / 0 / 9 |
| 运动 + 单帧 DINOv2 外观 | 5 / 0 / 5 | 16 / 0 / 8 |
| 运动 + 两帧 DINOv2 外观 | 5 / 0 / 5 | 14 / 0 / 10 |
| 运动 + 最多五帧 DINOv2 外观 | 3 / 0 / 7 | 12 / 0 / 12 |
| 运动 + 两帧 DINOv2 外观 + 原语义复核 | 7 / 0 / 3 | 17 / 0 / 7 |

主样本各接纳 24 个时，三线索融合比原语义复核多确认修复 4 个、少误接 4 个。只加 DINOv2 外观时，运动与单帧的融合比两帧融合多确认 2 个。夜间子集各接纳 24 个时，双向运动为 11 / 0 / 13，两帧 DINOv2 与运动融合为 12 / 0 / 12。可确认的夜间中重度遮挡 41 帧长缺口案例中，双向运动及该两帧融合各排对 1 个。 [主样本明细](results/tracklet_appearance/tracklet_rgb_sort/comparison.csv) · [夜间事件明细](results/tracklet_appearance/tracklet_rgb_night_gap60/occlusion_ranks.csv)

### 已知中重度遮挡断点

每格依次为首选正确、首选误接、首选未确认。只纳入正确连接已进入候选池的事件。

| 方法 | 官方 SORT 10 个断点 | ByteTrack 3 个断点 |
| --- | --- | --- |
| 双向运动 | 7 / 2 / 1 | 3 / 0 / 0 |
| 运动 + 原语义软复核 | 7 / 2 / 1 | 1 / 1 / 1 |
| 仅两帧 RGB 直方图 | 9 / 0 / 1 | 2 / 1 / 0 |
| 仅两帧 DINOv2 外观 | 8 / 1 / 1 | 1 / 2 / 0 |
| 运动 + 单帧 DINOv2 外观 | 8 / 2 / 0 | 2 / 1 / 0 |
| 运动 + 两帧 DINOv2 外观 | 8 / 2 / 0 | 3 / 0 / 0 |
| 运动 + 两帧 DINOv2 外观 + 原语义复核 | 8 / 1 / 1 | 1 / 1 / 1 |

SORT 10 个断点里，6 个有两个或以上候选。两帧 RGB 直方图在这 6 个中为 5 / 0 / 1，纯运动为 3 / 2 / 1。颜色纠正了 M1303 重现轨迹 7384 和 7388 的两个原运动误接，两帧 DINOv2 与运动融合仍把两例排错。ByteTrack 的相同主样本中，185 个候选里有 174 个未确认。各接纳 24 个时，双向运动为 3 / 1 / 20，三线索融合为 0 / 2 / 22。 [SORT 逐断点排名](results/tracklet_appearance/tracklet_rgb_occlusion_audit/occlusion_ranks.csv) · [ByteTrack 逐断点排名](results/tracklet_appearance/tracklet_rgb_bytetrack/occlusion_ranks.csv)

### 新增长间隔断点复核

从原坐标试验的 90 帧候选池中，选择有超过 30 帧的正确遮挡连接、且前几轮未做过 RGB 复核的全部断点。得到 4 个白天断点，缺帧数为 45–80，涉及 3 段序列和 11 个候选。另取 75 张真实帧，覆盖各候选两侧的全部锚帧。方法和权重沿用主样本。首选正确表示两侧匹配到同一车辆 ID。同一辆车若有多个前段，结果表的 `best_true_rank` 单独记录含中重度遮挡的连接排名。

| 方法 | 4 个新断点首选正确 / 误接 / 未确认 |
| --- | --- |
| 端点距离 | 3 / 1 / 0 |
| 双向运动 | 4 / 0 / 0 |
| 仅两帧 RGB 直方图 | 2 / 2 / 0 |
| 仅两帧 DINOv2 外观 | 3 / 0 / 1 |
| 运动 + 两帧 DINOv2 外观 | 4 / 0 / 0 |
| 运动 + 最多五帧 DINOv2 外观 | 3 / 1 / 0 |
| 运动 + 两帧 DINOv2 外观 + 原语义复核 | 4 / 0 / 0 |

原主样本与长间隔复核一起看，外观线索可以改善部分候选的顺序，依赖颜色排序也会在新片段引入误接。通过当前实验无法确认增加帧数有稳定收益。对这批数据，运动与两帧外观的融合在新增的长间隔断点和 ByteTrack 已知事件上与纯运动持平。 [新断点与候选](results/tracklet_appearance/tracklet_rgb_long_gap/occlusion_ranks.csv) · [所用的 75 帧](data/rgb_long_gap/frames.csv)

```powershell
python -B tracklet_appearance.py
python -B tracklet_pilot.py --frames data/rgb_long_gap --sequences M0601 M1301 M1401 --max-gap 90 --output results/tracklet_rgb_long_gap
python -B tracklet_appearance.py --long-gap-frames data/rgb_long_gap
```
