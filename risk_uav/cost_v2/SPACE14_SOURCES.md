# 路线 A 第十四阶段 · 先前工作逐项对照

北京时间 2026-12-25。主表共 32 条对照，含 4 篇中文期刊论文与 1 部教材。中文文章按发表语种列出，国外期刊与会议中也有中国团队。部分英文题名用缩写，链接指向出版记录或可读版本。表中“正文”指核对相关段落、公式或原文算法，不代表通读全篇。“摘要”限摘要与出版方介绍，“索引”限书目或检索库可见摘要。对应关系为本项目的判断。检索方法与局限见[主报告](SPACE14.md)。不拿不同数据集的性能直接相减。

## 路侧空间定位与校准

|编号|文献与核查范围|已有工作|本项目应如何定位|
|---|---|---|---|
|01|王伟等，2022，中国公路学报，[基于 CenterNet 的路侧单目视角车辆 3D 形态精确感知](https://zgglxb.chd.edu.cn/CN/10.19721/j.cnki.1001-7372.2022.09.009)，摘要|标定、几何约束和投影特征解码恢复车辆形态|不能首称路侧单目 2D 转 3D。三维 IoU 与水平中心距离有别|
|02|杜豫川等，2022，中国公路学报，[智能网联环境下路侧感知单元数据质量在线监测框架](https://zgglxb.chd.edu.cn/CN/10.19721/j.cnki.1001-7372.2022.03.023)，摘要|轨迹匹配、同步、绝对与相对定位精度评价|已有外部定位数据核查思路，本项目的两套标注可能共源|
|03|张长隆等，2024，公路交通科技，[基于 C-V2X 网联车的路侧摄像机标定方法](https://www.gljtkj.com/CN/abstract/article/1002-0268/10329)，摘要|网联车定位和图像配准、同步与直接线性变换|独立位置源可用来检查标定，但当前没有这类实测控制点|
|04|Lu 等，ICRA 2021，[CAROM](https://arxiv.org/abs/2104.00893)，摘要|从基建相机恢复车辆形状、位置、速度与交通场景，以 GPS 等验证|固定机位回放有直接先例，距相机 120 m **以内**的数字不能对比本项目参考前向 ≥120 m|
|05|Li 与 Yoon，Sensors 2023，[Vehicle Localization in 3D World Coordinates Using Single Camera at Traffic Intersection](https://www.mdpi.com/1424-8220/23/7/3661)，正文|标定路口，以回归纠正 YOLO 框中心定位偏差|对 H 的直接挑战，应做同框回归对照|
|06|Tang 等，Complex & Intelligent Systems 2023，[CenterLoc3D](https://doi.org/10.1007/s40747-022-00962-9)，正文|将空间约束、重投影和三维 IoU 用于车辆定位|几何约束入模已有工作，换网络会影响配对|
|07|Yang 等，CVPR 2023，[BEVHeight](https://openaccess.thecvf.com/content/CVPR2023/papers/Yang_BEVHeight_A_Robust_Framework_for_Vision-Based_Roadside_3D_Object_Detection_CVPR_2023_paper.pdf)，原文|处理路侧视角深度困难，使用相对地面的高度表示|高度替代深度本身不足以构成创新，任务仍有检测与条件定位之别|
|08|Yang 等，IEEE T-ITS 2024，[MonoGAE](https://doi.org/10.1109/TITS.2024.3412759)，[作者稿](https://arxiv.org/abs/2310.00400)正文|用地面感知嵌入及像素级地面方程信息处理相机姿态差异|静态点云局部面与深度网络实现有别，地面先验已有充分先例|
|09|Xu 等，Image and Vision Computing 2025，[UncertainBEV](https://doi.org/10.1016/j.imavis.2025.105567)，正文节选|雷视特征投影偏差与融合，在 DAIR 相关数据上检验|同步多模态分支和本项目静态地面支援需分开比较|
|10|Zhang 等，Sensors 2026，[Traffic-Oriented Three-Dimensional Vehicle Reconstruction Using Fixed Roadside Monocular Camera Sensors](https://www.mdpi.com/1424-8220/26/4/1324)，摘要|以特征点、运动恢复结构和局部束调整重建车辆|像素重投影改善不等于逐车世界坐标精度改善|

## 轨迹、标注和不确定性

|编号|文献与核查范围|已有工作|本项目应如何定位|
|---|---|---|---|
|11|丁深圳等，2023，公路交通科技，[协同自适应巡航控制环境下车辆轨迹数据重构方法](https://www.gljtkj.com/article/2023/1002-0268/20230821.htm)，正文|高位视频、速度与加速度异常反推位置、插值和滤波，以实测车速检验|已经有国内视频运动修正实证，差分参考速度不能充当仪表实测|
|12|Montanino 与 Punzo，TRR 2013，[Making NGSIM Data Usable for Studies on Traffic Flow Theory](https://doi.org/10.3141/2390-11)，摘要|局部处理异常加速度、恢复轨迹和过滤剩余噪声|运动重建需同时报告位置和过度平滑|
|13|Montanino 与 Punzo，Transportation Research Part B 2015，[Trajectory data reconstruction and simulation-based validation against macroscopic traffic patterns](https://doi.org/10.1016/j.trb.2015.06.010)，摘要|结合交通知识，以宏观量做一致性验证|宏观交通流与微观身份、绝对定位分别报告|
|14|Wang 等，TRC 2024，[Automatic vehicle trajectory data reconstruction at scale](https://doi.org/10.1016/j.trc.2024.104520)，[作者稿](https://arxiv.org/abs/2212.07907)摘要及[公开实现说明](https://github.com/I24-MOTION/I24-postprocessing-lite)|网络流关联轨迹片段，用二次规划校正，在 I-24 等检验|最接近工程路线的强基线之一，关联后优化不能主张首创|
|15|Aravkin 等，2013，[Optimization Viewpoint on Kalman Smoothing](https://doi.org/10.1007/978-3-642-38398-4_8)，[作者稿](https://arxiv.org/abs/1303.1993)正文|将平滑写成结构化优化，覆盖异常观测、不等式与稀疏扩展|K 的稳健损失、差分与带状求解均有通用背景|
|16|Cao 等，Sensors 2021，[V-Spline](https://www.mdpi.com/1424-8220/21/9/3215)，正文式 2|位置、速度观测与自适应加速度惩罚，含不规则采样|本项目速度来自位置有限差分，没有额外实测速度输入|
|17|Yi 等，AAAI 2024，[UCMCTrack](https://arxiv.org/abs/2312.08952)，摘要|地面卡尔曼滤波与投影分布、映射马氏距离做关联|投影不确定性传播已有先例，任务并非专门做绝对误差下界|
|18|Wang 等，IEEE OJITS 2026，[RM3DMOT](https://doi.org/10.1109/OJITS.2026.3706528)，[TRID 索引摘要](https://trid.trb.org/View/2732155)|V2X-Seq 上的路侧单目三维多目标跟踪融合运动与外观|同数据系的关联参考。MOTA、IDF1 无法换算为米制最大误差|
|19|Yu 等，CVPR 2023，[V2X-Seq](https://openaccess.thecvf.com/content/CVPR2023/papers/Yu_V2X-Seq_A_Large-Scale_Sequential_Dataset_for_Vehicle-Infrastructure_Cooperative_Perception_and_CVPR_2023_paper.pdf)，原文及[官方格式](https://github.com/AIR-THU/DAIR-V2X-Seq/blob/main/dataset/v2x-seq-spd/README.md)|顺序感知和预测数据，相机与雷达标签分时刻、同坐标系拟合|用两套标签做一致性检验，不能视作两次独立测绘|
|20|Miro 等，WACV 2026，[Correcting and Quantifying Systematic Errors in 3D Box Annotations for Autonomous Driving](https://doi.org/10.1109/WACV61042.2026.00650)，[作者稿](https://arxiv.org/abs/2601.14038)摘要|已用传感器和物理可行轨迹分析、修正三维框系统误差|标注误差诊断有直接前例。其数据不能证明 SPD 某个标签错误|
|21|Luiten 等，IJCV 2021，[HOTA](https://doi.org/10.1007/s11263-020-01375-2)，摘要与方法介绍|分辨检测、关联与定位质量|条件水平误差与完整跟踪质量应并列，不能相互替代|
|22|Romano 等，NeurIPS 2019，[Conformalized Quantile Regression](https://proceedings.neurips.cc/paper_files/paper/2019/hash/5103c3584b063c431bd1268e9b5e76fb-Abstract.html)，摘要|用保形校准处理异方差分位数区间|E3 的开发覆盖不能转成新相机的逐组保证|
|23|Barber 等，[Conformal Prediction Beyond Exchangeability](https://arxiv.org/abs/2202.13415)，作者稿 2022，摘要|研究非交换数据的覆盖影响及加权方法|跨路口、同轨相关，需单独给出假设与适用界|
|24|Sun 与 Yu，ICLR 2024，[CopulaCPTS](https://proceedings.iclr.cc/paper_files/paper/2024/hash/8707924df5e207fa496f729f49069446-Abstract-Conference.html)，原文摘要|多步预测的联合不确定性|整段同时覆盖已有专门研究，任务与离线重建有差异|

## 数学前例与期刊实例

|编号|文献与核查范围|已有工作|本项目应如何定位|
|---|---|---|---|
|25|Song 等，ACM TODS 2021，[Stream Data Cleaning under Speed and Acceleration Constraints](https://doi.org/10.1145/3465740)，[正文第 2 节](https://sxsong.github.io/doc/21tods.pdf)|速度与加速度约束下以总绝对修复距离为核心的全局 LP 和局部算法|约束与全局修复早已存在。可比较二维欧氏最大误差、超限次数与切口数的差异|
|26|Zhang 等，ACM 2024，[Multivariate Time Series Cleaning under Speed Constraints](https://doi.org/10.1145/3698821)，[作者稿第 2 节](https://arxiv.org/abs/2411.01214)|多维限速，最少修复点，混合整数与动态规划|最少改动已有直接前例。允许误差圆且加速度持续受限时不能照搬保留点连线|
|27|Jaulin，Automatica 2009，[Robust set-membership state estimation](https://doi.org/10.1016/j.automatica.2008.06.013)，正文节选|测量有界且窗口内允许一定数量异常，用集合传播估计|不确定集合和有限异常并用有先例，需区分给定异常预算与求最小必要预算|
|28|Boyd 与 Vandenberghe，2004，[Convex Optimization](https://web.stanford.edu/~boyd/cvxbook/)，教材第 4–5 章|二阶锥约束、拉格朗日对偶、严格可行性与强对偶|第十三阶段支持函数界是该标准理论的具体化|
|29|Pfetsch，SIAM Journal on Optimization 2008，[Branch-and-Cut for the Maximum Feasible Subsystem Problem](https://doi.org/10.1137/050645828)，摘要。另见 [Chinneck 的早期正文](https://www.sce.carleton.ca/faculty/chinneck/docs/MaxFeasible.pdf)|用不可行子系统覆盖表达最少删除数|命中矛盾再枚举有前例，原文的线性情形与本问题的时序锥约束需区分|
|30|Buchin 等，JOSIS 2011，[Segmenting trajectories](https://josis.org/index.php/josis/article/view/19)，[正文定理 4](https://research.tue.nl/files/3734277/2207673025417.pdf#page=10)|满足单调准则时最长前缀贪心最优|第十三阶段可直接归入这一类。许可间隙压成块仍具同样性质|
|31|Aronov 等，SODA 2013，[Segmentation of Trajectories on Non-Monotone Criteria](https://doi.org/10.1137/1.9781611973105.135)，[原文](https://fstaals.net/publications/trajectories/nonmonotone2013/nonmonotone2013_local.pdf)|含可容忍离群的非单调分段准则|分段和异常联合考虑也有前例，须比较其属性条件与本项目的全程离散动力学|
|32|Yin 等，Mathematics 2025，[Reconstruction of Highway Vehicle Paths Using a Two-Stage Model](https://www.mdpi.com/2227-7390/13/4/618)，正文|稀疏路网观测下路径选择与参数估计|证明选题附近有刊例，但还原路段选择与逐帧定位不是同一任务，不能推断录用|

## 另外两篇必须区分的视觉优化工作

- Olsson 等，[Outlier Removal Using Duality](https://doi.org/10.1109/CVPR.2010.5539800)，CVPR 2010，[正文](https://users.cecs.anu.edu.au/~hartley/Papers/PDF/Olsson%3ACVPR-2010.pdf)。多视图几何中用对偶处理离群早已有之。不能凭一个乘子界声称首创。
- Chin 等，[Guaranteed Outlier Removal with Mixed Integer Linear Programs](https://openaccess.thecvf.com/content_cvpr_2016/papers/Chin_Guaranteed_Outlier_Removal_CVPR_2016_paper.pdf)，CVPR 2016，正文。关注最大一致集及安全剔除。我们的次数证据不自动识别哪一帧必然错误。

## 增补检索 · 全局超限预算与分段

- Fearnhead 与 Rigaill，[Changepoint Detection in the Presence of Outliers](https://doi.org/10.1080/01621459.2017.1385466)，[作者稿摘要](https://arxiv.org/abs/1609.07363)。指出离群会诱发多余变化点，采用有界损失及动态规划。必须对比“容忍一个离群”和“增加切口”的代价。本项目用两个独立的整数预算，段内仍有直至每个时刻的运动耦合。
- Maidstone 等，[On Optimal Multiple Changepoint Algorithms for Large Data](https://doi.org/10.1007/s11222-016-9636-3)，[作者稿摘要](https://arxiv.org/abs/1409.1842)。固定段数或加惩罚的最优分割与剪枝已有专门研究。第五节按总超限预算保留最远前缀，需要与现有剪枝算法在同样的段成本下比较。
- Maniezzo 与 Vecchi，[Optimal Partitioning Changepoint Analysis](https://www.mdpi.com/2227-7390/14/8/1353)，Mathematics 2026, 14(8), 1353，摘要。该刊已有用整数规划与集合划分表达局部和全局约束的研究。可把区间、区间内允许的超限数和相应可行性组成列来做对照。仅有新的段成本和数据集不足以主张新的通用分段理论。

书目信息以论文首页和出版单位为先。第 30 项的 DOI 元数据与期刊页面在作者排序上有出入，按[期刊页面](https://josis.org/index.php/josis/article/view/19)列首位作者。查阅原文只为核对特定命题。正式写作前还需逐项核对引用版本、页码及定理条件。
