# 19P 从分拆定义复推 S3 与有限证书

承接 [19N 的尖锐系数](SPACE19N_MATH.md) 与 [19O 原命题](SPACE19O_MATH.md)。以下 $k$ 是共同权的长度，窗口宽 $r=k+2$，与支撑基数 $k_*$ 不同。轨迹在原时间格上，位置残差、速度与中点速度差均用欧氏范数。只考虑完整最优半径 $E>0$。归一化最优运动乘子集合记为 $\mathcal B$，在一个给定最优路径上把乘子写成紧行方向乘非负大小，净残差系数 $g=R^\top b$，$a_i=\|g_i\|$，$\sum_i a_i=1$。对任何最优路径，对偶等式要求每一项同向且紧。不紧的系数为零，故此面为闭凸多面体。各运动上界严格正，配对数据减去包围球中心后有 $\sum_l c_l\|b_l\|\le R_0-E$，故逐实例紧。无需假设不同实例有同一张最优面。

## 1. 原定义中的两项

速度行中心在左，速度差行中心在中。对每个位置，把来自左邻中心、自身和右邻中心的向量和分别记作 $L,C_0,U$，故 $g=L+C_0+U$。设 $D=U-L,\ d=\|D\|,\ G=L+U$。非负权 $\theta_1,\ldots,\theta_k$ 和为一，外部补零。第 $s$ 项分量和超额为

$$
v_s=L\theta_{s-1}+C_0\theta_s+U\theta_{s+1}
=\theta_sg+\frac{\theta_{s+1}-\theta_{s-1}}2 D+
\frac{\theta_{s+1}-2\theta_s+\theta_{s-1}}2 G,
\quad
\delta_i=\sum_{s=0}^{k+1}\|v_s\|-a_i,\quad \Delta=\sum_i\delta_i .
$$

两端各多一项。$\sum_s v_s=g$ 保证每个 $\delta_i\ge0$。总评分为 $E/(1+\Delta)$。最好的单个平移和最优窗口可以更强。

## 2. 放宽条件后的命题 S3

写 $B_D=\sum_i d_i,\ B_G=\sum_i\|G_i\|$。在 $k\to\infty,\ k+2\le n$ 的每个问题上，对所有归一化最优乘子一致假设

$$
 B_D\le B<\infty,\qquad B_G\le b'_k=o(k).
$$

二者均不超过原总来量 $B_1$，故原假设足够。设 $Z(b)=\{i:a_i=0\}$，$Z_*=\cap_{b\in\mathcal B} Z(b)$，$d_*=\min_b\sum_{i\in Z_*}d_i$，$z(b)=\sum_{i\in Z(b)}d_i$。每个实例单独算 $d_*$，不要求其收敛。定义

$$
 F_k(b)=\sum_i\frac{d_i^2}{d_i+k a_i},\qquad
 T_k(C,b)=\sum_{0<ka_i\le C d_i}d_i,\qquad 0/0=0.
$$

以下五条等价。

1. $k\min_{b,\theta}\Delta-2d_*\to0$。
2. 对称权限制下第 1 条成立。
3. 固定正弦平方权 $\theta_s=2\sin^2(s\pi/(k+1))/(k+1)$，有 $k\min_b\Delta-4d_*\to0$。
4. $\min_b F_k-d_*\to0$。
5. 存在同一列 $b_k$，使 $z(b_k)-d_*\to0$，且对每个固定 $C>0$ 有 $T_k(C,b_k)\to0$。

### 4 与 5

$d_*\le z$，且

$$
 \frac{T_k(C,b)}{1+C}\le F_k-z\le T_k(C,b)+\frac{B_D}{1+C}.
$$

这是将正位置分成两组逐项估计。第 4 条成立时任取其极小点序列即可，反向先固定 $C$ 令 $k$ 增长再令 $C$ 增长。极小点存在，因为商在原点连续且受 $d_i$ 控制。用 $t_i\ge\|D_i\|,\ u_i\ge0,\ t_i^2\le u_i(t_i+k a_i)$ 最小化 $\sum_i u_i$，商对 $t_i$ 单调不减。这是在已知精确最优面上的锥规划。逐个最大化 $a_i$，仅当最大值严格等于零才能判为强制零。浮点小数不能代替这个判断。

### 必要性

在正位置取 $p=g/a$，$h_p(x)=\|x\|-p\cdot x$ 非负、次可加且正齐次。任取 $\sigma=\pm1,t>1$，令 $\phi_s=t^{-\sigma s}/\max_{0\le j\le k+1}t^{-\sigma j}$。内侧承重位置给出 $W=\sum_s\phi_s\theta_s\ge t^{-k}$。指数可用 $k$，因外侧两点均无原始权。直接平移求和，

$$
 X=g+\sigma PD+QG,\quad P=(t-t^{-1})/2,\quad Q=(t+t^{-1}-2)/2,\quad
 \delta_i=\sum_s h_p(v_s)\ge h_p\left(\sum_s\phi_s v_s\right)=W h_p(X)\ge t^{-k}h_p(X).
$$

这也是一个有限下界，方向可逐位置另选。对 $0<ka\le C d$ 选 $p\cdot\sigma D\le0$，用单位向量 $\sigma D/d$ 测试 $X$，得 $h_p(X)\ge Pd-2a-2Q\|G\|$。设 $\lambda=2C+1,\ t=1+2\lambda/k$，则 $P\ge\lambda/k,\ Q\le2\lambda^2/k^2$，$k(Pd-2a)\ge d$。保留负项时用 $W\le1$。合并零点下界，

$$
 k\Delta\ge k\gamma_k z+e^{-2\lambda}T_k(C,b)-4\lambda^2 b'_k/k.
$$

普通权或对称权可取定理 12 的 $\gamma_k=\rho_k$，$k\gamma_k\to2$。正弦平方权取两条奇偶子序列峰值之和 $A_k$，反射配对消去偶项，$kA_k\to4$。因 $d_*\le z\le B$，第 1、2、3 条任一成立均迫使同一列极小点满足第 5 条。旧版较保守的指数常数也成立。

### 充分性

固定第 5 条的一列证书。第一组为所有零点与 $0<ka_i\le C d_i$，第二组有 $\sum d_i^2/a_i\le kB/C$。令 $\alpha=\pi/(k+1)$。第一组按三角不等式，奇项的绝对和是两条奇偶子序列的峰值之和乘 $d_i$。第二组在内部只对奇项应用 $\|tp+u\|\le t+p\cdot u+\|u\|^2/(2t)$，其中 $t=\theta_s a_i$ 且 $p$ 单位。内部奇项为 $2\sin\alpha\cos\alpha\sin(2s\alpha)D_i/(k+1)$，和为零，二次项合计不超过 $2\sin^2\alpha\,d_i^2/a_i$。第二组两端还须付 $\theta_1d_i$。两组偶项含外端均不超过 $2\sin^2\alpha\|G_i\|$。故

$$
 \Delta_{\rm sine}\le A_k(z+T_k)+2\sin^2\alpha(kB/C+B+b'_k).
$$

对称权取长度 $\ell=k-m+1$ 均匀权与长度 $m$ 的正弦平方权卷积。第一组中，半中心一阶差分的绝对和不超过 $2/\ell$，半二阶差分不超过 $4/(\ell(m+1))$，由两个因子各求一次差分。第二组用短正弦权各平移的凸平均。得到

$$
 \Delta\le\frac{2(z+T_k)}{\ell}+\frac{4b'_k}{\ell(m+1)}
 +2\sin^2(\pi/(m+1))(kB/C+B+b'_k).
$$

取 $m=\lceil\varepsilon k\rceil,\ 0<\varepsilon<1$。乘 $k$ 并减对应主项，先取上极限，两式分别至多 $2\pi^2B/C$ 和 $2B\varepsilon/(1-\varepsilon)+2\pi^2B/(C\varepsilon^2)$。再依次令 $C\to\infty$、$\varepsilon\downarrow0$，配合零点下界完成证明。普通权可用这列对称权作上界。没有使用同时对乘子与权重的联合凸性。

## 3. 条件边界与可复算反例

$n=k+2,\ h=1/(k+1)$ 秒，$V=30,\ A=8$。在 $i=0,\ldots,m+1$ 取一维 $x_i=4(ih)^2$，后续按末速度延伸，$4\le m\le k$。速度小于 8，未缩放二阶差分仅前 $m$ 行紧，值 $8h^2$。这些行取 $b_j=1/4$，其余补零。$g$ 仅在 $0,1,m,m+1$ 为 $(1,-1,-1,1)/4$，取 $y_i=x_i+0.01\operatorname{sign}(g_i)$（零处不偏移）。原路可行且乘子给等，故 $E=0.01$ 米。

对任何归一化最优乘子，只有这些加速度行能非零，方向非负。在 $2\le i<m$ 观测松，$g_i=0$ 强迫 $b_1,\ldots,b_m$ 成等差数列。由四端符号和归一化有 $2(b_1+b_m)=1$。所以

$$
 B_1=B_G=m/2,\quad B_D=1+2(m-2)|b_m-b_1|/(m-1)\le2 .
$$

常数选择使 $z=d_*=0,\ F_k=O(k^{-1})$。取 $m=\lfloor\sqrt k\rfloor$、$k\ge16$ 即得旧假设不适用而新命题适用的序列。

取 $m=k$。对任意共同权令 $\mu=\sum_s s\theta_s$。在 $2\le i<k$，补零后左右平移可得

$$
 \sum_s v_s=0,\qquad\sum_s(s-\mu)^2v_s=G_i .
$$

因为 $\sum_s(s-\mu)\theta_s=0$。从平方多项式减常数 $k^2/2$，其绝对值至多 $k^2/2$。故 $\delta_i\ge2\|G_i\|/k^2$。内部的 $G_i$ 和为 $(k-2)/2$，于是 $k\min_{b,\theta}\Delta\ge(k-2)/k$。第 4 条成立，第 1 条不成立。仅管 $B_D$ 或允许 $B_G=O(k)$ 不足以保证五条等价。没有证明 $o(k)$ 对每个问题都必要。

对称权的 $\mu=(k+1)/2$。取 $M=\lfloor(k+1)^2/4\rfloor$，改用 $s(k+1-s)-M/2$，给出 $\delta_i\ge2\|G_i\|/M$。常数乘子配三角权 $\theta_s=\min(s,k+1-s)/M$，二阶差分绝对和为 $4/M$，每个内部位置成本 $1/M$。位置 1 产生 $(\theta_{s+1}-2\theta_s)/4$，仅第零项为正，和为负。与镜像位置合计超额 $1/M$，最外两端为零。故

$$
 (k-2)/M\le\min_{b,\theta\ {\rm symmetric}}\Delta\le(k-1)/M,\qquad k\min_{b,\theta\ {\rm symmetric}}\Delta\to4.
$$

固定正弦平方权时，反射保持最优面和目标。固定权下关于乘子凸，故可取任意最优乘子和其反射的平均，即常数选择。二阶差分绝对和为

$$
 \frac{4\sin^2\alpha}{k+1}\left(1+\sum_{s=1}^k|\cos(2s\alpha)|\right)\sim8\pi/k^2.
$$

乘 $(k-2)/4$ 为内部成本。由正弦凹性，$s\ge3$ 时 $\theta_{s+1}\le(1+1/s)^2\theta_s\le2\theta_s$，其余边界超额 $O(k^{-3})$。故 $k\min_b\Delta_{\rm sine}\to2\pi$。这里不声称无对称限制的最佳常数为 4。更关键的是此例窗口宽恰为全长，实际最优窗口损失恒为零。

## 4. 有限长度另证

固定最优乘子，取 $k=w-3$，其中 $w$ 是精确支撑跨度。长度更短的权右端补零即嵌入当前单纯形，超额不变。因此覆盖 $3\le r<w$ 的共同权，逐长度指定的正弦权无需满足这种单调性。第 $j$ 个权取单位质量时，将 $Ev_s$ 记作 $C_{isj}$。定义

$$
 N_*=\min_{\theta\ge0,\ \sum\theta=1}\sum_{i,s}\Big\|\sum_j C_{isj}\theta_j\Big\|
 =\max_{\|u_{is}\|\le1}\min_j\sum_{i,s}u_{is}\cdot C_{isj}.
$$

右端任取一组单位球内测试向量即为下界。列的凸包与半径 $N_*$ 的块范数和开球不交。分离后把泛函按最大块范数归一，每列配对至少 $N_*$，即得反向。左侧任意可行权给上界。$N_*=E(1+\min_\theta\Delta)$，最佳合计评分为 $E^2/N_*$。以 $(E-\eta)N_*<E^2$ 为唯一通过标准，等号不能通过。

已有命题 11 的可逆导数保证本批正半径实例的归一化乘子唯一。一般非唯一时，固定一个乘子得到的排除不能覆盖其他乘子。S3 的 $F_k$ 只作描述，绝未代替这个有限判定。更多结果见 [19P](SPACE19P.md)。
