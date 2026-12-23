# UAVDT 风险感知轨迹标注 · 第一轮

[中文研究报告](REPORT.md) · [对照图](results/evidence.png) · [主结果](results/SORT30_result.csv) · [固定候选敏感性](results/SORT30_fixed_pair_sensitivity.csv)

[第二轮人工成本实验](cost_v2/README.md) · [轨迹链复核工作台](cost_v2/review_chains.html) · [按日期查找版本](../MILESTONES.md)

本目录可独立复算模型、候选选择、延迟决策、消融及固定候选敏感性。使用 CPU，无需 PyTorch 或预训练权重。原始视频和 UAVDT 工具包未包含在压缩包中。使用原始跟踪框重建特征时，将本目录作为新子目录放在原仓库的 uavdt_pilot 旁，或者通过 --pilot 指定原仓库的 uavdt_pilot 路径。代码不修改原实验。

## 直接复跑

在 risk_uav 目录中使用 Python 3.12。requirements.txt 记录的是本次实际使用的版本。已有相应环境可跳过安装步骤。

```bash
python -m pip install -r requirements.txt
python -m unittest -v
python experiment.py --cases SORT30 --out rerun
python ablation.py --out rerun
python sensitivity.py --out rerun
```

不带 --cases 参数时 experiment.py 会跑全部四个组合。--out 可保存新结果，默认写回 results。plot.py 使用 results 中的主表和固定候选敏感性表，生成 PNG 和 SVG。对同一环境的主表复现可用下面的命令核查。

```bash
python -c "import pandas as p; p.testing.assert_frame_equal(p.read_csv('results/SORT30_result.csv'), p.read_csv('rerun/SORT30_result.csv'))"
python plot.py
```

## 原始输入

- [原仓库快照](https://github.com/rui-zhou-ops/paper/tree/7d0648c8bad739bcc5e58343a667a6e25350b4c9/uavdt_pilot) 用于帧级匹配的 analyze.py、association.py，及 data/modern_tracker/ 中的 20 份 ByteTrack 8.4.2 轨迹和运行清单。对照 comparison_050.csv，两个跟踪器逐序列的框数和真值匹配数均一致。
- [UAVDT 项目页](https://sites.google.com/view/grli-uavdt/)及[原始论文](https://openaccess.thecvf.com/content_ECCV_2018/papers/Dawei_Du_The_Unmanned_Aerial_ECCV_2018_paper.pdf)。从[工具包镜像](https://huggingface.co/datasets/vanthanh/UAVDT-Benchmark-M/tree/main)取得 UAV-benchmark-MOTD_v1.0.zip。SHA-256 为 1e565da8c2a035bf1e56b1322de76c74b73702ea3b0f918f45debf69c2b26799。解包后指定含 GT 和 RES_MOT/FRCNN/SORT 的目录。本轮不用额外下载 6.8 GB 完整视频包。
- [RGB 逐帧镜像](https://huggingface.co/datasets/mythrise66/UAV_6G/tree/main/uavdt_yolo/images/test)仅用于复核。按序列名和帧号定位，检查图像完整性和 1024 × 540 尺寸。遵守原始数据集使用条件，未经许可不要公开再分发素材。以往样本的镜像核验记录见原仓库 DATASETS.md，本轮没有逐帧与原始全量视频包比对。

### 从轨迹重建

下列示例按原仓库的目录约定运行。若工具包在别处，替换 toolkit 的值。原始数据读入需要原仓库的两个 Python 文件和运行清单，已打包的特征复算不需要它们。

```bash
toolkit=../uavdt_pilot/data/official_toolkit
for tracker in SORT ByteTrack; do
  for gap in 30 90; do
    python prepare.py --toolkit "$toolkit" --tracker "$tracker" --window "$gap" --output rebuilt
  done
done
python experiment.py --data rebuilt --out rerun
python diagnose.py --toolkit "$toolkit" --results rerun
python sensitivity.py --toolkit "$toolkit" --data rebuilt --out rerun
python ablation.py --data rebuilt --out rerun
```

公开仓库不包含 UAVDT 原图与本地缓存。输入文件由原始发布方及其镜像提供。

## 人工复核

从 GitHub 下载 [UAVDT_review_online.html](UAVDT_review_online.html) 后用桌面浏览器打开。页面从 Hugging Face 公开镜像按需加载图片，不上传复核答案。如需离线复核，请按下方命令在本地生成 UAVDT_review.html。使用数字键 1、2、3 作答，点击图像查看完整帧，返回前例可修改。每位复核者应使用独立浏览器配置，完成后导出 CSV。浏览器是否持久保存本地文件的作答记录取决于浏览器设置，应以导出的记录为准。view_ms 是前台查看时间，含原图放大操作和已提交的修改，不能单独视为正式人工标注耗时。不要把 results/review_key.csv 交给复核者。由研究人员按 id 和序列、前后轨迹 ID 核对答案。

使用以下命令重新生成页面，缺帧会用 curl 从公开镜像下载。为命令添加 --stream 可生成按需加载版。review.html 是模板，需运行 review.py 填充图片。页面由 55 个未通过严格验证的自动连接和 15 个随机通过者构成，不能直接外推整体准确率。当前没有真实人工标签。

```bash
python review.py --toolkit "$toolkit" --cache ../uavdt_pilot/data/rgb_smoke --output ../UAVDT_review.html
```

## 文件和指标

| 路径或列名 | 含义 |
|---|---|
| prepare.py | 根据真实观测时间构造前缀特征，另附离线核验结果 |
| policy.py | 特征白名单、有限时域等待收益、因果的一对一接纳规则 |
| experiment.py | 视频分组、训练、独立折校准、评估、门槛扫描与汇总 |
| diagnose.py | 事后重算严格、低 IoU 与完整标注三套结果，不参与训练 |
| ablation.py / sensitivity.py | 分别测试允许改变候选排名、锁定候选两种情形 |
| data/*_audit.csv | 每段视频的跟踪框数、真值匹配数、候选门控与条件召回分母 |
| data/*.csv.gz | 以 seq、new、old、delay 为键的候选行。audit 只用于训练目标与事后评分 |
| results/*_result.csv / *_result_folds.csv | 汇总和分折结果。upper05、upper10、upper20 是校准目标，q 为分数门槛，1.01 代表整折放弃自动接纳 |
| results/*_curve.csv / *_curve_folds.csv | 各固定分数门槛的探索曲线 |
| results/*_decisions.csv.gz | upper10 下逐事件最终选择，候选被撤回时 old 为 −1 |
| results/*_proposals.csv.gz | 每个决策时刻得分最高的候选，未施加接纳或互斥限制 |
| results/*_fold*.npz | 对应折的预测和训练内交叉预测轨迹，可用于复算决策 |
| results/*_fixed_pair_labels.csv.gz | 固定候选对与端点标签，供独立重算敏感性 |
| upper / lower | 未通过严格验证比例、已知异 ID 或旧 ID 返回比例。分母为自动数，零接纳时留空 |
| review100 / mean_wait | 每 100 个候选事件的人工队列长度、所有候选事件的平均追加观察帧数 |

本轮没有将研究脚本接入生产标注流程，不自动改写跟踪 ID 或上传复核数据。所有条件和局限详见研究报告。
