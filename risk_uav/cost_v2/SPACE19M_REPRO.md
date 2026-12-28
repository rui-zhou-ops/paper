# 19M 复现说明

从本目录运行，保留 Python 断言。公开检查只需 Python 3.10 或更新版本的标准库。实测 Python 3.13.5，开发运行另有 NumPy 2.1.3、SciPy 1.15.3、Clarabel 0.11.1 与原环境。下游汇总只在目标文件不存在时写入。

~~~text
python -B -S space19m_public.py
~~~

入口串联 19L 及以前的公开回归。space19m_test 对 n=2 到 8 的上闭区间族及可用初值穷举扫描和分块搜索，64,338 组、380,196 次查询。另有严格边界、非均匀三点、盒与未知分支。space19m_filter 以 27,200 个窗口核首失败表。space19m_dual 有理枚举小多面体的基本点，检查内部最小、强制退到边界和无有限解，以及 126 组远端开关和 183 个关闭时的四点窗。主入口还做 17,376 次整数矩检验，100 次数值奇偶峰核查及 900 次方向余量数值检查。它们不代替通用证明。

**仅供已获授权的四站本地环境。** 延用 [19L 复现入口](SPACE19L_REPRO.md)，ROOT 表示本地输出根。不要使用独立站点或自行更换哈希。用全新空目录名替代下方示例，保留原批次。先运行生成并锁定，再运行相应评分。三项分别登记，后两项属于观察主批后的补充。

~~~text
python -B space19m_dev.py ROOT ROOT/space19m/private/primary_new
python -B space19m_report.py ROOT ROOT/space19m/private/primary_new OUT
python -B space19m_cross.py ROOT ROOT/space19m/private/primary_new OUT
python -B space19m_post.py ROOT ROOT/space19m/private/post_new
python -B space19m_post_report.py ROOT ROOT/space19m/private/primary_new ROOT/space19m/private/post_new OUT
python -B space19m_mass.py ROOT ROOT/space19m/private/mass_new
python -B space19m_mass_report.py ROOT ROOT/space19m/private/primary_new ROOT/space19m/private/mass_new OUT
python -B space19m_mass_cross.py ROOT ROOT/space19m/private/mass_new OUT
~~~

space19l_dev.feed 核对原两份缓存及 19I 完整证书，只允许 08、09、10、13。完整证书是本题的已知输入。历史 I2 与 19L 宽度只在评分使用。三轮轮换核对全部非计时输出。封存摘要用于回查本轮本地批次，不要求另一台机器得到相同计时。主批及平移补充的生成文件含计时，分别为 241fb439abd72a2f3835f4851d75bc04a1516ade369168ce70845ea277865c05 和 fd2ae6670d7c369fe938d3a4bbee929613d38597877f8666bad179abd5203a90。无计时的质量诊断为 8e08c51dad8cbea9d5cb98b118e7ff344ac8924deb6c470ba7b6356f5719ceb1。命令输出的逐段文件只存本地。主批后将计时循环参数化以共用补充入口，默认方法与判定未改。补充批 B1 逐字段比对了主批，时间除外。

- [width](results/space19m/width.csv) 的 at_min 只数有机会且达到最短，need_exit 两列按组重复，improved_vs_inside_X 的对照为 Xin。clip 为历史截取，mixin、mixout 为截取同相应端点补偿两者取短。全体计空集，eligible 限 w≥4，hard 限近似支撑数大于三。
- [calls](results/space19m/calls.csv) 中 checked 计窗口或证书查询。full 仅对证明最短的流程有意义。negative_intervals 为产生的负区间数，未去冗余。exit 与 disjoint 指选中见证，不能直接外推为所有最短窗。[audit](results/space19m/audit.csv) 的 remote_only 才由交叠窗排除证明。witness 为去重正宽改善见证数。其独立核式初版内积中 NumPy 浮点把有理数转回了浮点，已显式把两个因子都转为有理数并断言类型后重核，汇总数与纳米上取整未变。原初步输出仅本地保留。测试汇总首版也曾把 X 的纯证书尝试误纳入锥判定拆分断言，已分开检查。
- [time](results/space19m/time.csv)、[setup](results/space19m/setup.csv) 和 [post](results/space19m/post.csv) 全为纳秒。post 为另三轮，主批与追加的 B1 分别计时。字段 barrier 计固定平移排除数。
- [mass](results/space19m/mass.csv) 的 any 列为任意共同权均不能用合计比分通过的已证个数，sine 为平方正弦。condition 为 any 时不过滤是否存在改善，reducible 才按历史实际改善筛选。[mass_cross](results/space19m/mass_cross.csv) 直接使用物理行、逐乘积区间与解析余弦下界，每个认定排除必须是主批排除，计数相同意味着排除集合相同。

对外材料只能检查构造与汇总一致性，不能据此重建或独立认证逐段道路输入。
