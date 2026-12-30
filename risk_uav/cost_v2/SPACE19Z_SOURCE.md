# 19Z-A　负差分源的逐点估计和近最优误差

承接 [19Y 的下界和补偿列证明](SPACE19Y_SOURCE_MASS.md)。本次从原目标另推。下面的证法只需一个粗试权，不依赖 20/27、8/15、19Y 的负源下界或单列补偿。这里的独立性指论证路线，尚未经过外部同行复核。

## 1　问题和结论

只考虑[全段饱和标量构造](SPACE19Y_DENSE.md)，沿偶数 $k$，$L=k+1$，$N=L-3$。固定任意有限 $B>0$，$0<|\beta|\le B/L^2$，反射可令 $\beta>0$。$\theta_1,\ldots,\theta_k$ 非负、总和一、其余补零。设
$$
 z_s=(1-\beta)\theta_{s-1}-2\theta_s+(1+\beta)\theta_{s+1},\quad
 d_s=-z_s,\quad D_s=\theta_{s+1}-\theta_{s-1},\quad 1\le s\le k .
$$
$M^-=\sum_s(z_s)_+$，$C_L(\beta)=\min_\theta 2\Delta_\theta(b)$ 是固定漂移的**两倍原费用**最小值。记
$$
 \varepsilon=2\Delta_\theta(b)-C_L(\beta),\quad
 \xi_s=(1-2s/L)^2,\qquad m_s=\frac{8\beta^2}{L}(\xi_s-1/2)_+ .
$$

**结论。** 存在仅依赖 $B$ 的常数 $K_B$ 和长度门槛。充分大的 $L$、$0\le\varepsilon\le\beta^2$ 时，有
$$
 \boxed{\displaystyle
 (4-K_B/L)\sum_{s=1}^k
 \left(\left|(z_s)_+-m_s\right|-K_B\beta^2/L^2\right)_+
 \le\varepsilon .} \tag{Z1}
$$
这里允许每格一个 $O_B(\beta^2/L^2)$ 误差带。带外累积偏差的前置常数 4 渐近不可提高，见[锐性检查](SPACE19Z_TESTS.md)。这是局部费用范围内的结论，非任意漂移、任意数据的通用误差界。

精确最优时立即得到更强的逐格估计
$$
 \max_s\left|\frac{d_s^-}{\beta^2}
          -\frac8L(\xi_s-1/2)_+\right|=O_B(L^{-2}). \tag{Z2}
$$
求和恢复 19Y 的绝对误差和 $O_B(1/L)$。且对上述近最优范围，
$$
 \left|\frac{M^-}{\beta^2}-\frac{4(\sqrt2-1)}3\right|
 \le O_B(L^{-1})+\frac{\varepsilon/\beta^2}{4-K_B/L}. \tag{Z3}
$$
因为 $8\int_0^1(y^2-1/2)_+\,dy=4(\sqrt2-1)/3$，分段光滑函数的等距求积误差为 $O(1/L)$。所以 $\varepsilon=o(\beta^2)$ 足以保持总量及归一化绝对误差和的极限。零漂移不作除法，精确解由放宽取等条件有 $M^-=0$。

## 2　把原目标写成齐次函数

记 $J=\{2,\ldots,k-1\}$，$q_i=i-L/2$，$B_i=1+\beta q_i$。内列上的正部自变量为
$$
 B_i z_s-\beta^2q_iD_s
 -{\bf1}_{i=1} B_0\theta_{s-1}
 -{\bf1}_{i=k} B_L\theta_{s+1},\quad 1\le i\le k.
$$
这是直接展开四倍分项得到的，$B_0,B_L$ 仅作外推。令 $T\theta=-z$（此后 $z$ 为内列向量），$\phi=T^{-\top}{\bf1}$。设 $H$ 在内部满足
$$
 (1-\beta)H_{s+1}-2H_s+(1+\beta)H_{s-1}=0
$$
且 $H_0=B_2/(1+\beta),\ H_L=B_{k-1}/(1-\beta)$。取
$$
 \rho=\min_s\frac{N+H_s}{\phi_s},\quad
 P_s=N+H_s-\rho\phi_s,\qquad a_s=P_s/N .
$$
由转置配对，权和 $w=-\phi^\top z$。外列费用为 $(N+H_0)(1+\beta)\theta_1+(N+H_L)(1-\beta)\theta_k$。故对任意非负权，内列正部之和减 $\sum P_s z_s$ 定义的函数 $F(z)$ 恰为两倍原费用的齐次延拓减 $\rho w$。在 $w=1$ 上其最小值为 $g=C_L-\rho$。重要的是对任意 $w>0$，有
$$
 F(z)\ge gw . \tag{Z4}
$$
这一步只对延拓函数用正齐次，未改变原概率权的定义。对 $J$ 先求和再取正部可得
$$
 F(z)\ge\sum_s[P_s d_s^++(N-P_s)d_s^-].
$$

## 3　不使用负源首项的先验界

以下常数均可依赖 $B$。记 $p_j=\theta_j-\theta_{j-1}$。递推
$$
 (1+\beta)p_{j+1}=(1-\beta)p_j+z_j,\quad\sum_{j=1}^L p_j=0
$$
说明任意源改动 $u$ 产生
$$
 \|\delta p\|_\infty+\|\delta D\|_\infty\le C_B\|u\|_1,
 \qquad \|\delta\theta\|_\infty\le C_B L\|u\|_1 . \tag{Z5}
$$
事实上相邻倍率的前 $L$ 个幂均为 $1+O_B(1/L)$。逐项迭代后，零和决定的初始斜率为 $O_B(\|u\|_1)$。同样的估计对反漂移成立。

设 $v_s=s(L-s)/2$。代入 $T^\top v$ 得 $1+O_B(1/L)$，逆矩阵正性给 $\phi_s=v_s(1+O_B(1/L))$，再用反漂移的 (Z5) 作用于 $\phi-v$ 得相邻差误差 $O_B(1)$。$H=1+O_B(1/L)$ 且其相邻差 $O_B(L^{-2})$，因为边值差 $O_B(1/L)$，各相邻差成公比接近一的等比数列。故
$$
 \rho=8/L+O_B(L^{-2}),\quad
 a_s=\xi_s+O_B(L^{-1}),\quad
 N-P_s=\rho\phi_s-H_s\ge
 \begin{cases}
 3-O_B(1/L)&s=1,k,\\
 7-O_B(1/L)&2\le s\le k-1 .
 \end{cases} \tag{Z6}
$$
首尾处实际为 $3+O_B(1/L)$。由转置方程，$\phi$ 的普通二阶差为 $-1+O_B(1/L)$，$H$ 的为 $O_B(L^{-4})$。所以 $P$ 的普通二阶差为 $8/L+O_B(L^{-2})$。中央相邻差为 $O_B(1/L)$。故任一零点 $c$ 满足 $c=L/2+O_B(1)$，并有 $P_s\ge2r(r-1)/L$，$r=|s-c|$。这也给出 $0\le a_s<1$。

取 $d=e_c/\phi_c$，则 $\theta=T^{-1}d$ 为正且和为一。由 (Z5) 有 $\max|D_s|=O_B(L^{-2})$。因 $z_s\le0,\ P_c=0$，舍去被减接触项作上界，
$$
 0\le g\le\beta^2\sum_{i,s}|q_iD_s|=O_B(\beta^2 L).
$$
故待审查权的 $F(z)=g+\varepsilon=O_B(\beta^2 L)$。由 (Z6)、合并下界及两倍费用至少为 $N\sum d^+$（外列计入），得
$$
 \sum d^-=O_B(\beta^2 L),\quad
 \sum d^+=O_B(L^{-2}),\quad
 \sum r^2d^+=O_B(L^{-2}),\quad
 \sum r|d|=O_B(L^{-2}). \tag{Z7}
$$
后两步用 $r^2\le 2r(r-1)+1$、柯西不等式和 $L\sum d^-$。由 $\phi^\top d=1$、$\phi_c=L^2/8+O_B(L)$ 和斜率界可知 $\sum d=8/L^2+O_B(L^{-3})$。

迭代斜率递推得 $p_j=p_1-\sum_{s<j}d_s+O_B(L^{-3})$。将全部源移到 $c$，前缀和的累计绝对误差至多 $\sum r|d|$。再由 $\sum p=0$ 得 $p_1=4/L^2+O_B(L^{-3})$。故两臂斜率与 $(4-8{\bf1}_{j>c})/L^2$ 的绝对误差之和为 $O_B(L^{-2})$。在距两端各至多 $L/4+2$ 的范围，相关前缀或尾和由 (Z7) 仅为 $O_B(L^{-3})$，所以这两段上分别逐点有
$$
 p_j=\pm4/L^2+O_B(L^{-3}),\qquad
 |D_s|=8/L^2+O_B(L^{-3}). \tag{Z8}
$$
中段高度为由两臂斜率形成的折线高度加 $O_B(L^{-2})$，至少为正常数乘 $1/L$。故所有内权至少为某正常数乘 $1/L^2$。

## 4　接触行与冻结阈值

由 (Z7)，$(z_s)_+=O_B(\beta^2 L)=O_B(L^{-3})$。接触行凡有非零被减邻项，均严格不活动。在任意 $\|u\|_1=O_B(\beta^2 L)$ 的源改动下，(Z5) 保证权只改变 $O_B(L^{-3})$，仍为正，前述接触仍不活动。只有 $(1,1),(k,k)$ 不能删。记 $I_s=J$，仅 $I_1$ 多行 1，$I_k$ 多行 $k$。于是
$$
 F(z)=\sum_s f_s(z_s),\quad
 f_s(x)=\sum_{i\in I_s} B_i(x-b_{is})_+-P_s x,\qquad
 b_{is}=\beta^2 q_i D_s/B_i .
$$
这里 $f_s$ 为冻结当前 $D$ 后的单列函数。比较变化后的真实阈值与冻结阈值，正部的 Lipschitz 性给
$$
 \left|F(z+u)-\sum_s f_s(z_s+u_s)\right|
 \le C_B\beta^2 L^3\|u\|_1\le C_B\|u\|_1/L. \tag{Z9}
$$
(Z4) 还给 $F(z+u)\ge g(1-\phi^\top u)$，且 $g\|\phi\|_\infty=O_B(1/L)$。因此只要有合法的同时移动，冻结时节省的费用至多为 $\varepsilon+C_B\|u\|_1/L$。未假设各列可以独立最优化。

## 5　用有限移动把所有列推入误差带

记 $h_s=\beta^2 L|D_s|(a_s-1/2)_+$，$R_s=M\beta^2|D_s|$，其中 $M$ 是充分大的固定常数。把 $z_s$ 高于 $h_s+R_s$ 的部分截到上边界。仅当 $h_s>R_s$ 时，把低于 $h_s-R_s$ 的部分推到下边界。其他位置不动。以上改动合为 $u$。特别地，$h_s=0$ 时绝不把负的主峰推到零。

**可行性。** 向下移动总量至多 $\sum d^-=O_B(\beta^2 L)$。向上移动只发生在 $P_s>N/2$，那里 $\sum d_s^+\le 2F(z)/N=O_B(\beta^2)$。又 $\sum h_s=O_B(\beta^2)$，故 (Z9) 对此 $u$ 有效。改动后的权和为 $1-\phi^\top u=1+O_B(1/L)>0$，故可直接按总和缩放。

**单列节省。** $f_s$ 在 $x$ 的左导数为严格小于 $x$ 的阈值权和减 $P_s$，右导数用小于等于。若 $D_s\ne0$，以 $\beta^2L|D_s|$ 为单位，阈值为
$$
 \operatorname{sign}(D_s)(i/L-1/2)+O_B(1/L).
$$
对任意实数 $y$，这两种累计权和在归一化坐标 $y$ 处均为 $N G(y)+O_B(1)$，$G(y)=\min(1,\max(0,1/2+y))$。这是因为点移至多常数个格距、每个权改变 $O_B(1/L)$，端行数有界。

- 上边界以上，在 $y\le 1/2$ 时，$G(y)-a_s\ge M/L$。若 $1/2<y$ 且尚有阈值未严格越过，则 $y\le1/2+C_B/L$，故 $1-a_s\ge(M-C_B)/L$。两种情况下取 $M$ 充分大使左导数至少为 5。
- 所有阈值已严格越过时，导数恰为 $\sum_{I_s} B_i-P_s$。由 (Z6) 及端列额外权 $1+O_B(1/L)$，该量至少为 $4-O_B(1/L)$。$D_s=0$ 时只可能发生这个上截情形。
- 正的下边界以下，$a_s>1/2+M/L$。在 $y\ge-1/2$ 时 $a_s-G(y)\ge M/L$，再往左差距至少为 $1/2$。故右导数至多为 $-5$。

沿线段积分（或逐段求斜率），总节省至少为 $(4-O_B(1/L))\|u\|_1$。由 (Z9) 及齐次下界得
$$
 (4-O_B(1/L))\|u\|_1\le\varepsilon .
$$
这也覆盖恰好取零及阈值重合。移动后有 $|(z_s+u_s)_+-h_s|\le R_s$。当 $a_s$ 或 $\xi_s$ 大于 $1/2$，该列必在外四分之一区域，因中段 $\xi_s\le1/4$。由 (Z6)、(Z8) 得 $|h_s-m_s|+R_s=O_B(\beta^2/L^2)$，其他列由 $h_s=m_s=0$ 直接成立。最后用正部的 Lipschitz 性逐列扣掉误差带，求和即为 (Z1)。

**边界。** 该结果给带宽外的绝对误差，不保证每一格相对误差、所有有限长度的零点结构或最优权唯一性。代入已独立复核的自由最优漂移即得 $L^4M^-=400(\sqrt2-1)/243+O(L^{-1/2})$。这里更慢的余项来自漂移估计。以上费用无量纲。
