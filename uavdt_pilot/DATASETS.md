# 无人机车辆轨迹数据集

| 数据集 | 可用信息 | 适合本课题的验证 |
| --- | --- | --- |
| UAVDT | 官方 MOT 测试集有 20 段道路视频，包含白天、夜间和雾天。提供车辆 ID、框、遮挡和出画属性，以及 Faster R-CNN 和 SORT 基线。 | 已有同一批检测框和真值，适合先测原框架的候选复核。夜间中重度遮挡重现样本需要先计数。 [官方主页](https://sites.google.com/view/grli-uavdt) · [论文](https://openaccess.thecvf.com/content_ECCV_2018/papers/Dawei_Du_The_Unmanned_Aerial_ECCV_2018_paper.pdf) |
| VisDrone-MOT | 官方发布视频和标注，有目标 ID、类别、遮挡和截断字段。MOT 2021 共 56 段训练、7 段验证、33 段测试。 | 在公开标注的验证集筛道路车辆，验证方法是否适用于更拥挤的场景。夜间样本需要逐段确认和计数。 [任务与标注说明](https://aiskyeye.com/challenge/multi-object-tracking/) · [官方数据入口](https://github.com/VisDrone/VisDrone-Dataset) |
| DynUAV | CVPR 2026 基准，有 42 段视频，含真实夜间视频、剧烈视角及尺度变化。提供跟踪标注，遮挡期间位置可推断时继续标注。 | 适合检验相机运动下的鲁棒性。按遮挡等级复现 UAVDT 的事件协议需要先核对标注字段，必要时补做事件标注。 [论文](https://arxiv.org/html/2603.05970v1#S3.SS1) · [项目和基线](https://github.com/kxzhang-lab/DynUAV) |
| MiTra | 多架无人机的高速公路车辆轨迹，数据记录和技术验证展示了遮挡前后同车追踪。 | 可补充道路遮挡案例。数据组织是车辆轨迹与录像，需要转为与单视角 MOT 相同的评估口径。 [论文与数据说明](https://www.nature.com/articles/s41597-025-05472-0) |
| MDMOT | 多无人机视角的道路、昼夜路口及高架遮挡场景，论文记录 ByteTrack 后人工修正身份和漏检。 | 对复核流程有参考价值。小样本阶段优先用已能落地的单视角公开基准。 [FusionTrack 数据与标注](https://arxiv.org/html/2505.18727v2#A1.SS1) |

本次车辆框、轨迹及属性用了 UAVDT 工具包，RGB 测试帧来自 [匹配官方帧名的公开镜像](https://huggingface.co/datasets/mythrise66/UAV_6G/tree/main/uavdt_yolo/images/test)。按 UAVDT 官方研究使用条款使用原始素材，并在结果中保留序列与帧编号，以便复核原图和标注对齐情况。

镜像原图实测为 1024 × 540。八个序列分别抽取一帧与 [完整 UAVDT 档案的 ZIP 目录](https://huggingface.co/datasets/vanthanh/UAVDT-Benchmark-M/blob/main/UAV-benchmark-M.zip) 对照，文件 CRC32 和字节长度一致。主样本的 627 帧范围在 [rgb_primary_windows.csv](rgb_primary_windows.csv)。其他帧只用于补齐已定位的白天遮挡断点窗口。
