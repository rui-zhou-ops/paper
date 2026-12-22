# 研究进度与版本入口

时间按北京时间（UTC+8）记录。下列时间对应原仓库的提交或本轮实际运行节点。GitHub 的上传时间以提交记录为准。

| 时间 | 节点 | 可直接调用的内容 |
|---|---|---|
| 2026-12-22 15:35 | ICSI 2026 会议稿及 UAVDT 预实验归档 | [7d0648c](https://github.com/rui52866/paper/commit/7d0648c8bad739bcc5e58343a667a6e25350b4c9) · [原稿](paper-original/) · [预实验](uavdt_pilot/) |
| 2026-12-22 16:28–16:29 | 重建 20 段 UAVDT 序列，整理 30、90 帧缺口和两套跟踪输出 | [特征与样本统计](risk_uav/data/) · [候选提取](risk_uav/prepare.py) |
| 2026-12-22 16:30–16:32 | 第一轮三动作决策与六种策略对照 | [主表](risk_uav/results/SORT30_result.csv) · [决策算法](risk_uav/policy.py) · [逐折结果](risk_uav/results/SORT30_result_folds.csv) |
| 2026-12-22 16:33–16:36 | 70 个复核事件与固定候选敏感性分析 | [复核页](risk_uav/UAVDT_review_online.html) · [标签口径对照](risk_uav/results/SORT30_fixed_pair_sensitivity.csv) |
| 2026-12-22 16:37 | Mathematics 投稿模板 | [ea52e73](https://github.com/rui52866/paper/commit/ea52e73bd12e8f36306e58000f934f5ca1b044a2) · [使用说明](submission/mathematics/README.md) |
| 2026-12-22 16:41 | 第一轮研究记录和复现检查 | [研究报告](risk_uav/REPORT.md) · [环境和命令](risk_uav/README.md) · [对照图](risk_uav/results/evidence.png) |

## 从仓库根目录运行

```bash
cd risk_uav
python -m pip install -r requirements.txt
python -m unittest -v
python experiment.py --cases SORT30 --out rerun
```

原始素材按发布方条款从来源取得。复核页下载后可按需联网加载原图，另有生成离线版的脚本。人工复核记录留在本机。不要将答案表发给复核者。
