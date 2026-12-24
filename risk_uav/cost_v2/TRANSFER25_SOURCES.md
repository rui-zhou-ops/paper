# 补充 C 文献证据表

[研究判断与组合方案](TRANSFER25.md) · [数量界与工作量推导](TRANSFER25_THEORY.md)

**检索日期为北京时间 2026-12-24。** 本次采用针对问题的范围调研。收录 33 项，含中文期刊 8 项、跨场景跟踪 11 项、选择与风险 10 项、人机协作和主动标注 4 项。分组按发表语言和主题，不按作者国籍。文献中报告的方法与本项目提出的用法分列。没有提取可合并的效应量，也没有把外部数据集指标换成本项目的节省百分比。

## 检索与取舍

| 问题 | 实际使用的核心词组或题名检索 |
|---|---|
| 本土道路与航拍 | 无人机视角、多车辆跟踪、车辆轨迹提取、稳像、遮挡、轨迹修正、毫米波雷达组群、轨迹拼接 |
| 数据关联与决策 | 踪片关联、次模优化、角动量机制、分段延迟代价敏感三支决策 |
| 轨迹身份与直接相邻 | UAV VisDrone global link、tracklet stitching、split and connect、graph hierarchies、lifted disjoint paths、global tracklet association sports、test-time calibration MOT |
| 统计选择 | bipartite record linkage partial matching、selective classification、Learn then Test、non-monotone conformal risk、hierarchical selection e-values、covariate shift |
| 验收与人机分工 | exact finite population audit selective release、sampling without replacement、learning to defer、active multi-object tracking、clip-level uncertainty、cognitive forcing functions |

通过题名、关键词和关联文献追踪，优先核对原始论文与出版页。覆盖中文期刊官网、CVF、PMLR、NeurIPS、MDPI、arXiv 和部分 Crossref 元数据。按 DOI、预印本编号、规范化标题与首作者合并同一工作。多个版本仅列一次，arXiv 行以所查版本为准，不代表已同行评议。发表年与上传年可能不同。筛选条件是能指出作用于当前哪个环节、需要什么证据、可能在哪些条件下失败。未以引用量排序。排除只泛谈交通预测、没有可分辨的关联机制或找不到可核验来源的候选。节点 21 已引入的少数基础文献也保留，供说明与新增分析的边界。

检索环境未接入 Scopus、WoS、知网及万方的完整索引，OpenAlex 两次返回 429，未以其结果计数。中文电子与信息学报两项 DOI 在 Crossref 请求时返回 404，以期刊记录或论文首页核对。部分 CVF 摘要页未能加载，改查会议论文 PDF。未完整阅读全文的条目仅按论文摘要、方法描述或正式书目信息归纳。33 是采用的独立工作数，不代表全部命中数，不能据此断言某个组合在全球首次提出。

## 国内中文期刊

| 编号 | 题名及原文 | 作者与来源 | 原工作的可借鉴内容 | 本研究的迁移判断 |
|---|---|---|---|---|
| C01 | [基于踪片Tracklet关联的视觉目标跟踪：现状与展望](https://www.aas.net.cn/cn/article/doi/10.16383/j.aas.2017.c170117) | 刘雅婷等，自动化学报 2017 · [DOI](https://doi.org/10.16383/j.aas.2017.c170117) | 区分踪片生成、关联与补全 | 分别报告候选缺失、排序错误和直连失败，综述不能证明某个组合有效 |
| C02 | [无人机视角下的多车辆跟踪算法研究](https://html.rhhz.net/tis/html/202108014.htm) | 胡硕等，智能系统学报 2022 · [DOI](https://doi.org/10.11992/tis.202108014) | 以深度度量特征处理无人机密集车辆与身份切换 | 只对清晰且有区分力的片段提外观相似度，低清同型车留缺失标记 |
| C03 | [基于毫米波雷达组群的全域车辆轨迹检测技术方法](https://zgglxb.chd.edu.cn/CN/10.19721/j.cnki.1001-7372.2022.12.015) | 王俊骅等，中国公路学报 2022 · [DOI](https://doi.org/10.19721/j.cnki.1001-7372.2022.12.015) | 雷达组群先评价轨迹可信度，再用道路和跨设备轨迹特征拼接 | 迁移两端质量筛查与相邻车相对顺序，不假定航拍具备雷达坐标精度 |
| C04 | [多目标跟踪中基于次模优化的轨迹片段生成方法](https://jeit.ac.cn/cn/article/doi/10.11999/JEIT230208?viewType=HTML) | 孙瑾、杜官明，电子与信息学报 2024 · [DOI](https://doi.org/10.11999/JEIT230208) | 将片段生成转为设施选址与受约束的次模选择 | 可用于提出有差异的备选展示集，需验证是否遗漏直接前驱，禁止静默删去中间段 |
| C05 | [集成全局局部特征交互与角动量机制的端到端多目标跟踪算法](https://www.jeit.ac.cn/cn/article/doi/10.11999/JEIT240277) | 计忠平等，电子与信息学报 2024 · [DOI](https://doi.org/10.11999/JEIT240277) | 结合局部与全局特征，用角动量信息辅助运动方向关联，包含 UAVDT | 比较相机补偿后的方向连续性，低速停车时关闭方向证据 |
| C06 | [融合全尺度特征与轨迹修正的遮挡车辆跟踪](https://bhxb.buaa.edu.cn/bhzk/cn/article/doi/10.13700/j.bh.1001-5965.2023.0288) | 郭俊锋、张子华，北京航空航天大学学报 2025 · [DOI](https://doi.org/10.13700/j.bh.1001-5965.2023.0288) | 融合多尺度外观并修正遮挡期间运动估计 | 把轨迹修正前后差异作为脆弱性提示，修正后的框不能用于原严格评分 |
| C07 | [基于无人机视频数据的交通冲突自动检测与分析技术](https://transport.chd.edu.cn/cn/article/doi/10.19818/j.cnki.1671-1637.2026.038?viewType=HTML) | 郭延永等，交通运输工程学报 2026 · [DOI](https://doi.org/10.19818/j.cnki.1671-1637.2026.038) | 无人机稳像、旋转框、分置信度跟踪和轨迹平滑用于交通冲突分析 | 先诊断稳像可靠性，交通冲突准确率与断点复接风险分母不同 |
| C08 | [分段延迟代价敏感三支决策](https://www.jos.org.cn/jos/article/issue/2022_33_10) | 徐健锋等，软件学报 2022 · [DOI](https://doi.org/10.13328/j.cnki.jos.006302) | 三支决策中延迟判断代价随概率分段变化 | 比较接、转人工、追加证据三个动作，代价需按实际复核流程测量 |

## 航拍、遮挡、图关联与跨领域跟踪

| 编号 | 题名及原文 | 作者与来源 | 原工作的可借鉴内容 | 本研究的迁移判断 |
|---|---|---|---|---|
| T01 | [A Hierarchical Association Framework for Multi-Object Tracking in Airborne Videos](https://www.mdpi.com/2072-4292/10/9/1347) | Chen 等，Remote Sensing 2018 · [DOI](https://doi.org/10.3390/rs10091347) | 航拍中把不可靠检测、遮挡和相机运动交给分层关联处理 | 分层整理证据，先固定断点和候选再比较，不能靠更换检测器缩小分母 |
| T02 | [GIAOTracker: A Comprehensive Framework for MCMOT With Global Information and Optimizing Strategies in VisDrone 2021](https://openaccess.thecvf.com/content/ICCV2021W/VisDrone/papers/Du_GIAOTracker_A_Comprehensive_Framework_for_MCMOT_With_Global_Information_and_ICCVW_2021_paper.pdf) | Du 等，ICCV VisDrone Workshop 2021 | 从在线短轨迹到全局链接，结合相机运动、目标运动和外观 | 最接近的航拍参照之一。固定原前端，仅移植全局链接的证据 |
| T03 | [ByteTrack: Multi-Object Tracking by Associating Every Detection Box](https://arxiv.org/abs/2110.06864) | Zhang 等，arXiv 2021 版本 · 2110.06864 | 低置信检测可能包含遮挡目标，可与轨迹关联 | 只作缺口内佐证，若旧数据未保存该检测层就记不可用，不重跑前端 |
| T04 | [BoT-SORT: Robust Associations Multi-Pedestrian Tracking](https://arxiv.org/abs/2206.14651) | Aharon 等，arXiv 2022 版本 · 2206.14651 | 在跟踪中联合相机运动补偿、运动和外观 | 把背景配准误差及失败状态输入模型，行人设置不能直接外推到小车 |
| T05 | [StrongSORT: Make DeepSORT Great Again](https://arxiv.org/abs/2202.13514) | Du 等，IEEE TMM 2023 · [DOI](https://doi.org/10.1109/TMM.2023.3240881) | AFLink 从运动与时间信息做无外观全局关联 | 作为可解释的低算力对照，插值只能辅助推断，不能增加真实观测数 |
| T06 | [Observation-Centric SORT: Rethinking SORT for Robust Multi-Object Tracking](https://openaccess.thecvf.com/content/CVPR2023/papers/Cao_Observation-Centric_SORT_Rethinking_SORT_for_Robust_Multi-Object_Tracking_CVPR_2023_paper.pdf) | Cao 等，CVPR 2023 | 用观测信息缓解遮挡和非线性运动下的预测累积偏移 | 检验缺口两端向前和向后运动残差，虚拟观测不进标签 |
| T07 | [Split and Connect: A Universal Tracklet Booster for Multi-Object Tracking](https://arxiv.org/abs/2105.02426) | Wang 等，arXiv 2021 版本 · 2105.02426 | 先找片段内部身份切换，再连接片段 | 先只生成内部不纯警报，实际切分会改变断点集，应放在单独前端研究中 |
| T08 | [GTA: Global Tracklet Association for Multi-Object Tracking in Sports](https://openaccess.thecvf.com/content/ACCV2024W/MLCSA2024/papers/Sun_GTA_Global_Tracklet_Association_for_Multi-Object_Tracking_in_Sports_ACCVW_2024_paper.pdf) | Sun 等，ACCV Workshop 2024 | 体育跟踪中用全局外观关联拆分混合身份并连接同人片段 | 借鉴同一片段两端外观一致性检查，航拍没有球衣号码等强线索 |
| T09 | [Unifying Short and Long-Term Tracking With Graph Hierarchies](https://openaccess.thecvf.com/content/CVPR2023/papers/Cetintas_Unifying_Short_and_Long-Term_Tracking_With_Graph_Hierarchies_CVPR_2023_paper.pdf) | Cetintas 等，CVPR 2023 | 用层次图在多个时间尺度上学习关联 | 先在局部竞争图计算显式特征，长层图仅在轻量方法不足且样本足够时考虑 |
| T10 | [Lifted Disjoint Paths with Application in Multiple Object Tracking](https://proceedings.mlr.press/v119/hornakova20a.html) | Hornakova 等，ICML 2020 | 提升边表达路径上的远距离连通偏好，基础边表达路径步进，完整问题有计算难度 | 分开同一条链和相邻一步，在小分量比较。不能沿用简单匹配的全部精确性结论 |
| T11 | [Dual-level Adaptation for Multi-Object Tracking: Building Test-Time Calibration from Experience and Intuition](https://openaccess.thecvf.com/content/CVPR2026/papers/Guo_Dual-level_Adaptation_for_Multi-Object_Tracking_Building_Test-Time_Calibration_from_Experience_CVPR_2026_paper.pdf) | Guo 等，CVPR 2026 | 融合近期瞬时信息及历史经验做跟踪测试时适应 | 仅移植无标签漂移警报，可变模型不进入首轮，在线预测校准与统计风险保证有别 |

## 部分匹配、风险控制和有限总体抽查

| 编号 | 题名及原文 | 作者与来源 | 原工作的可借鉴内容 | 本研究的迁移判断 |
|---|---|---|---|---|
| R01 | [Bayesian Estimation of Bipartite Matchings for Record Linkage](https://arxiv.org/abs/1601.06630) | Sadinle，JASA 2017 · [DOI](https://doi.org/10.1080/01621459.2016.1148612) | 把二分匹配整体作为不确定对象，允许部分匹配未决 | 以强制或禁用某条边后的最优解变化衡量竞争，差值仍需单独校准 |
| R02 | [Selective Classification for Deep Neural Networks](https://papers.nips.cc/paper_files/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html) | Geifman 与 El-Yaniv，NeurIPS 2017 | 以拒绝一部分样本换取较低选择风险 | 画选择风险和覆盖量的完整关系，图匹配选中边存在依赖 |
| R03 | [Learn then Test: Calibrating Predictive Algorithms to Achieve Risk Control](https://arxiv.org/abs/2110.01052) | Angelopoulos 等，arXiv 2021 版本 · 2110.01052 | 将候选参数的风险校准表述为多重检验 | 预先限制可选组合和检验族，旧视频只能开发，不能兼作未见校准样本 |
| R04 | [Conformal Risk Control](https://arxiv.org/abs/2208.02814) | Angelopoulos 等，arXiv 2022 版本 · 2208.02814 | 基本保形风险控制针对期望单调损失 | 改动阈值后重新求匹配、分母变化可能破坏单调性，不能套用简单阈值保证 |
| R05 | [Distribution-free inference with hierarchical data](https://arxiv.org/abs/2306.06342) | Lee 等，arXiv 2023 版本 · 2306.06342 | 反复测量与层次数据需要更合适的交换性结构 | 按拍摄来源隔离整组，不能将同一视频内边数当独立校准量 |
| R06 | [Selection from Hierarchical Data with Conformal e-values](https://arxiv.org/abs/2501.02514) | Lee 与 Ren，arXiv 2025 版本 · 2501.02514 | 分层共形 e 值用于分组选择的错误发现率控制 | 可研究组相关选择，期望错误发现比例不等于每一批的实测上限 |
| R07 | [High Probability Risk Control Under Covariate Shift](https://proceedings.mlr.press/v266/almeida25a.html) | Almeida 等，COPA 2025 | 协变量偏移下以重要性权重调整校准损失 | 需要训练和目标分布支撑重合及适用的偏移假设，不能靠视频编号拟合 |
| R08 | [Conformal Risk Control under Non-Monotone Losses: Theory and Finite-Sample Guarantees](https://arxiv.org/abs/2604.01502v3) | Aldirawi 等，arXiv 2026 修订版 · 2604.01502v3 | 研究有限网格上非单调损失的保形控制与额外误差 | 对照阈值搜索成本，不能忽略小样本惩罚 |
| R09 | [Confidence sequences for sampling without replacement](https://arxiv.org/abs/2006.04347) | Waudby-Smith 与 Ramdas，arXiv 2020 版本 · 2006.04347 | 针对固定有限总体不放回抽样的时间一致推断 | 有中途查看时需要序贯有效性，定向盲查不能视作随机审计 |
| R10 | [Exact Finite-Population Sequential Auditing for Selective Release from Model-Proposed Candidate Sets](https://www.mdpi.com/2227-7390/14/18/3427) | Hu 等，Mathematics 2026 · [DOI](https://doi.org/10.3390/math14183427) | 先冻结候选和抽查计划，用超几何递推控制放行部分占全批不良结果的份额 | 与本研究分母不同。借鉴设计思想并对剩余自动集合的未通过率另推单次界 |

## 人机协作与标注负担

| 编号 | 题名及原文 | 作者与来源 | 原工作的可借鉴内容 | 本研究的迁移判断 |
|---|---|---|---|---|
| H01 | [Calibrated Learning to Defer with One-vs-All Classifiers](https://proceedings.mlr.press/v162/verma22c.html) | Verma 与 Nalisnick，ICML 2022 | 转交专家时需校准专家正确性 | 人工也有不确定性。两份独立答卷不能拟合可泛化的个人能力模型 |
| H02 | [Heterogeneous Diversity Driven Active Learning for Multi-Object Tracking](https://openaccess.thecvf.com/content/ICCV2023/papers/Li_Heterogeneous_Diversity_Driven_Active_Learning_for_Multi-Object_Tracking_ICCV_2023_paper.pdf) | Li 等，ICCV 2023 | 基于多种差异线索选择值得标注的帧 | 把分歧加多样性用于研发抽样，学习价值与当次标注工时分别计 |
| H03 | [Clip-level Uncertainty and Temporal-aware Active Learning for End-to-End Multi-Object Tracking](https://arxiv.org/abs/2605.09858) | Inoue 等，arXiv 2026 版本 · 2605.09858 | 利用多帧不确定性和时间差异选择片段 | 以短缺口为询问单元，不能直接把训练标注预算折算为本次节省 |
| H04 | [To Trust or to Think: Cognitive Forcing Functions Can Reduce Overreliance on AI in AI-assisted Decision-making](https://arxiv.org/abs/2102.09692) | Buçinca 等，arXiv 2021 版本 · 2102.09692 | 引入主动思考步骤可减少对模型盲从，但可能降低主观体验 | 先独立判断再提示内部矛盾，另测提示的改答、耗时和正确性 |

## 最需要正面区分的已有贡献

- T02、T05、T09、T10 已覆盖航拍全局重连、无外观连接、长短期图和路径可达性。只把局部匹配改成图模型，不能单独支撑创新主张。
- R01、R02、H01 已涉及整体匹配中的暂缓、选择性拒绝和人工转交。本文还需量化严格参考缺失、直接性和实际验收成本如何共同限制可部署数量。
- R10 与本项目最接近，尤其需要区分[原文的风险定义](https://www.mdpi.com/2227-7390/14/18/3427)的全批不良结果份额和本研究自动集合内未通过比例。固定一次抽查只是设计备选，不宣称发明一般的超几何抽查法。
- H02、H03 的核心是用有限训练标注预算改善模型。本项目交付的是逐条车辆轨迹，需要连同验收、退回和未决处理一起核算真实人工时间。
