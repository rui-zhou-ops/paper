# UAVDT 预实验复现

以下命令从 `uavdt_pilot` 目录执行。仓库内已有全部公开归档的结果表，以及 ByteTrack 8.4.2 生成的 20 段轨迹文本。

## 准备输入

从 [UAVDT 官方下载页](https://sites.google.com/view/grli-uavdt) 获取 DET/MOT toolkit 和 Attributes。工具包外层可能为 `UAV-benchmark-MOTD_v1.0`。将其 `GT`、`RES_DET` 和 `RES_MOT` 保留原子目录结构，放入 `data/official_toolkit`。属性压缩包放在 `data/M_attr.zip`，无需解包。数据的访问和使用遵守原始发布条款。 [工具包镜像](https://huggingface.co/datasets/vanthanh/UAVDT-Benchmark-M/tree/main)

```text
data/
  M_attr.zip
  official_toolkit/GT/
  official_toolkit/RES_DET/det_FRCNN/
  official_toolkit/RES_MOT/FRCNN/SORT/
  modern_tracker/
  rgb_smoke/frames.csv
  rgb_long_gap/frames.csv
  rgb_long_gap/events.csv
```

RGB 实验所需帧号位于 [常规帧清单](data/rgb_smoke/frames.csv) 和 [长间隔帧清单](data/rgb_long_gap/frames.csv)。主样本只用 [主样本窗口](rgb_primary_windows.csv) 中的 627 帧。取得图像后按 `data/rgb_smoke/Mxxxx/imgNNNNNN.jpg` 或 `data/rgb_long_gap/Mxxxx/imgNNNNNN.jpg` 放置，`NNNNNN` 为六位帧号。可从完整数据集取得，或从 [逐帧镜像](https://huggingface.co/datasets/mythrise66/UAV_6G/tree/main/uavdt_yolo/images/test) 按相同序列和文件名获取。归档实验使用 1024 × 540 JPEG。

## 环境

坐标实验依赖 NumPy 和 SciPy，归档运行用 NumPy 2.0.2 和 SciPy 1.13.1。图像实验使用 PyTorch 2.8.0、torchvision 0.23.0、Transformers 4.56.2 和 Pillow 11.0.0。模型会下载到本机 Hugging Face 缓存。 [Grounding DINO Tiny](https://huggingface.co/IDEA-Research/grounding-dino-tiny) · [DINOv2 Base](https://huggingface.co/facebook/dinov2-base)

复跑 ByteTrack 使用 Ultralytics **8.4.2**，脚本会检查版本。也可直接使用本仓库中的 [跟踪输出](data/modern_tracker/) 和 [运行记录](data/modern_tracker/manifest.json)。

## 运行

```powershell
# 逐帧错误归因及 IoU 敏感性
python analyze.py
python analyze.py --iou 0.3 --output results/iou030

# 固定 Faster R-CNN 输入得到 ByteTrack 输出及逐序列比较
python bytetrack_8_4_2/run_bytetrack.py
python bytetrack_8_4_2/compare_tracks.py

# 轨迹复接及最长间隔对照
python tracklet_pilot.py
python tracklet_pilot.py --max-gap 60 --output results/tracklet_sort_gap60
python tracklet_pilot.py --max-gap 90 --output results/tracklet_sort_gap90
python tracklet_pilot.py --track-dir data/modern_tracker --output results/tracklet_bytetrack

# Grounding DINO 主样本和定向遮挡样本
python tracklet_pilot.py --frames data/rgb_smoke --frame-windows rgb_primary_windows.csv --sequences M0606 M1303 M1001 M1101 M1007 --output results/tracklet_rgb_sort
python tracklet_pilot.py --frames data/rgb_smoke --sequences M0606 M1301 M1302 M1303 M1401 --output results/tracklet_rgb_occlusion_audit
python tracklet_pilot.py --frames data/rgb_smoke --sequences M1001 --max-gap 60 --output results/tracklet_rgb_night_gap60
python tracklet_pilot.py --track-dir data/modern_tracker --frames data/rgb_smoke --frame-windows rgb_primary_windows.csv --sequences M0606 M1303 M1001 M1101 M1007 --output results/tracklet_rgb_bytetrack

# 复用冻结候选再比较单帧、多帧外观
python tracklet_appearance.py
python tracklet_pilot.py --frames data/rgb_long_gap --sequences M0601 M1301 M1401 --max-gap 90 --output results/tracklet_rgb_long_gap
python tracklet_appearance.py --long-gap-frames data/rgb_long_gap
```

上面的命令以归档输出目录为目标。用于新的实验时可以通过脚本的 `--output` 选项指定其他目录。
