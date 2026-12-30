# 19AA-A　由原对偶差直接控制每一列

核查对象是 [19Z 的 Z1、Z2](SPACE19Z_SOURCE.md)。以下用同一组最优对偶变量，逐项比较任意近最优权的正部与线性支撑。全程不把候选权向目标带内移动，也不假定阈值固定。使用了 19Z 中已出现的活动梯度思想，新增核查在于把它变成适用于另一组权的精确剩余量恒等式。与旧证明共享模型和必要的先验估计，不是盲审。

## 1　从原始分项核对单位

仅讨论式（S14）所在的全饱和标量例。偶数 $k$，$L=k+1$，$N=L-3$，$J=\{2,\ldots,k-1\}$，固定 $B>0$，$0<|\beta|\le B/L^2$。可反射至 $\beta>0$。记 $q_i=i-L/2$，$B_i=1+\beta q_i$。实际乘子为 $B_i/4$（$1\le i\le k$），其余为零。$B_0,B_L$ 仅在公式中作仿射外推。权 $\theta$ 在 $1,\ldots,k$ 上非负、和一，外部补零。设
$$
 z_s=(1-\beta)\theta_{s-1}-2\theta_s+(1+\beta)\theta_{s+1},\qquad
 d_s=-z_s,\quad D_s=\theta_{s+1}-\theta_{s-1}.
$$
以下未注明时源指标只取内列 $1\le s\le k$，$d_s^-=(z_s)_+$。四倍分项为
$$
 r_{is}=B_i z_s-\beta^2 q_i D_s
 -{\bf1}_{i=1} B_0\theta_{s-1}-{\bf1}_{i=k} B_L\theta_{s+1}.
$$
核对符号的方法是展开 $B_i(1\pm\beta)\mp\beta^2q_i=B_{i\pm1}$。位置 $1,\ldots,k$ 的未拆分和非正，其绝对值损失为两倍正部和，端外位置无损失。故两倍原费用 $Q=2\Delta_\theta(b)$ 恰为这些 $r_{is}$ 的正部和，包含两外列。外列 $s=0,L$ 的贡献分别为 $(N+H_0)z_0,(N+H_L)z_L$，其中 $z_0=(1+\beta)\theta_1$，$z_L=(1-\beta)\theta_k$，$H_0=B_2/(1+\beta)$，$H_L=B_{k-1}/(1-\beta)$。

令 $T\theta=d$，$\phi=T^{-\top}{\bf1}$（零边值），$H$ 满足相同的转置齐次方程和上述边值。$T$ 是不可约的 Dirichlet 差分矩阵，最大值原理给出逆正性。定义
$$
 \rho=\min_{1\le s\le k}(N+H_s)/\phi_s,\quad
 P_s=N+H_s-\rho\phi_s,\quad a_s=P_s/N.
$$
由转置求和，$\sum_{s=0}^L P_s z_s=\rho w$，$w=\sum_s\theta_s=-\phi^\top z$。因而对非负、未必已归一的权，
$$
 F(z)=Q-\rho w=\sum_{i,s=1}^k(r_{is})_+-P^\top z,\qquad
 g=C_L(\beta)-\rho,\quad C_L(\beta)=\min_{w=1}Q.
$$
此处 $Q$ 作正齐次延拓。$g$ 是原问题最小值超出放宽值的量，$\varepsilon=Q-C_L(\beta)$ 是候选权超出**同漂移真实最优值**的量，二者不可互换。对 $w=1$ 有 $F=g+\varepsilon$。

## 2　不预设目标分布的先验界

令 $\alpha=L^2\beta$。下列常数只依赖 $B$，长度充分大。以零漂移的二次、三次多项式核算转置方程，设
$$
 f_s=s(L-s)/2,\qquad h_s=s(L-s)(L-2s)/6 .
$$
有 $T^\top f=1+\beta(L-2s)$，$T_0 h=L-2s$，故 $T^\top(f-\beta h)=1+O_B(L^{-2})$。逆正性和 $T^\top f=1+O_B(1/L)$ 给
$$
 \phi_s=f_s-\beta h_s+O_B(f_s/L^2). \tag{AA1}
$$
$H=1+O_B(1/L)$，其差分为等比列，故一阶差 $O_B(L^{-2})$、二阶差 $O_B(L^{-4})$。由 (AA1) 得 $\rho=8/L+O_B(L^{-2})$，$\phi$ 的相邻差为 $O_B(L)$，中央相邻差为 $O_B(1)$。由转置递推，$P$ 普通二阶差为 $8/L+O_B(L^{-2})$，中央相邻差为 $O_B(L^{-1})$。所以任一零点 $c$ 都满足 $c=L/2+O_B(1)$，且令 $r=|s-c|$ 时 $P_s\ge2r(r-1)/L$。再代 (AA1) 于 $c$，得
$$
 \rho=8/L-16/L^2+O_B(L^{-3}),\qquad
 a_s=\xi_s+O_B(L^{-1}),\qquad \xi_s=(1-2s/L)^2.
$$
$N-P_s=\rho\phi_s-H_s$ 在首尾为 $3+O_B(1/L)$，其余至少 $7-O_B(1/L)$。

取 $p_j=\theta_j-\theta_{j-1}$。由
$$
 (1+\beta)p_{j+1}=(1-\beta)p_j+z_j,\qquad \sum_{j=1}^L p_j=0
$$
知从 $z$ 到 $p$ 或 $D$ 的线性映射各元素为 $O_B(1)$。这是因为公比的前 $L$ 个幂都为 $1+O_B(1/L)$，零和用其总和作分母确定初值。用 $d=e_c/\phi_c$ 得正试权，$P_c=0$，$z\le0$，$\max |D|=O_B(L^{-2})$。各列舍去非正接触修正后只需支付至多 $\beta^2\sum_{i,s}|q_iD_s|=O_B(\beta^2L)$。

对 $J$ 内各行先相加再取正部，下界为 $N(z_s)_+$。又 $Q\ge N\sum_{s=0}^L(z_s)_+=N\sum d_s^+$。因此 $0\le g=O_B(\beta^2L)$，在 $0\le\varepsilon\le\beta^2$ 下有
$$
 \sum_s(P_s d_s^++(N-P_s)d_s^-)\le g+\varepsilon,\quad
 \sum d_s^-=O_B(\beta^2L),\quad \sum d_s^+=O_B(L^{-2}).
$$
由 $r^2\le2r(r-1)+1$ 得 $\sum r^2d_s^+=O_B(L^{-2})$。柯西不等式和 $L\sum d_s^-$ 给 $\sum r|d_s|=O_B(L^{-2})$。由 $\phi^\top d=1$ 及相邻差界，$\sum d_s=8/L^2+O_B(L^{-3})$。

斜率递推给 $p_j=p_1-\sum_{s<j}d_s+O_B(L^{-3})$。将全部源集中到 $c$ 改变的前缀和之绝对值总计至多 $\sum r|d_s|$，故零和给 $p_1=4/L^2+O_B(L^{-3})$。两臂斜率相对 $(4-8{\bf1}_{j>c})/L^2$ 的绝对偏差和为 $O_B(L^{-2})$。在两端四分之一加两格内由第一矩界知源总绝对值 $O_B(L^{-3})$，于是两端分别有 $p_j=\pm4/L^2+O_B(L^{-3})$，$|D_s|=8/L^2+O_B(L^{-3})$。中间权为三角形高度加 $O_B(L^{-2})$，下界为正常数乘 $1/L$。全体内权至少为正常数乘 $1/L^2$。

据此，有被减邻项的接触行因 $(z_s)_+=O_B(L^{-3})$ 均严格不活动。其余记为 $i\in I_s$，其中 $I_s=J$，仅 $I_1$ 加 1，$I_k$ 加 $k$。这里端行不能少算。

## 3　一次选取的精确对偶差

只在精确最优源 $z^*$ 选取系数。它对应严格正的内权，所以在其开邻域内 $F(z)+g\phi^\top z\ge0$，且在 $z^*$ 取零。此函数是有限个线性函数的最大值，活动梯度的凸包含零，否则严格分离给同时下降方向。令 $D=Az$。故可选一组 $\gamma_{is}\in[0,1]$，最优分项严格正时取 1、严格负时取 0，等号处按凸组合选定。写
$$
 W_s=\sum_{i\in I_s}B_i\gamma_{is},\qquad
 v_s=\sum_{i\in I_s}q_i\gamma_{is},\qquad
 W=P-g\phi+\beta^2A^\top v . \tag{AA2}
$$
被删接触行在最优点严格负，其系数取零。由于 $\sum|v_s|=O(L^3)$，$\|W-P\|_\infty=O_B(1/L)$。

将 (AA2) 与**任意另一个**归一化可行源 $z$ 配对。得到
$$
 \boxed{\displaystyle
 \varepsilon=\sum_{i,s=1}^k
 \left[(1-\gamma_{is})(r_{is})_+ +\gamma_{is}(-r_{is})_+\right].} \tag{AA3}
$$
因为 $\sum\gamma_{is} r_{is}=P^\top z-g\phi^\top z=P^\top z+g$，减去这个量正好给出上式。即使某个被删行在另一组权上变正，保留该行右侧也仍为非负。这里的 $D_s$ 属于候选权本身。未比较两组阈值，也不要求 $\gamma$ 在候选权处仍是次梯度。

## 4　按可用权重计数

设
$$
 \delta_s=\sum_{i\in I_s}B_i-W_s,\quad
 \delta_*=\min(\delta_1,\delta_k),\quad
 m_s=(8\beta^2/L)(\xi_s-1/2)_+ .
$$
由端行和 (AA2)，$\delta_*=4+O_B(1/L)$，其他内列 $\delta_s\ge7-O_B(1/L)$。下证常数可以直接选 $\delta_*$。

在候选权处，令 $b_{is}=\beta^2q_iD_s/B_i$，$h'_s=\beta^2L|D_s|(a_s-1/2)_+$，$R_s=M\beta^2|D_s|$，其中 $M$ 是充分大的固定数。若 $D_s\ne0$，以 $\beta^2L|D_s|$ 为单位时，分点为 $\operatorname{sign}(D_s)(i/L-1/2)+O_B(1/L)$。因此小于或小于等于 $y$ 的两种加权计数均为 $N\min(1,\max(0,1/2+y))+O_B(1)$。每点位移只有有界个格距，单权偏差 $O_B(1/L)$，增删行有界，误差对所有 $y$ 一致。

- **过高。** 截于 $u=h'_s+R_s$。若所有分点不高于 $u$，下方的未选权 $\sum_{b_{is}\le u} B_i(1-\gamma_{is})$ 恰为 $\delta_s$，包括 $D_s=0$ 的情况。若还有更高分点，令 $y=u/(\beta^2L|D_s|)$。当 $y\le1/2$，计数减 $W_s$ 至少 $NM/L-O_B(1)$。当 $y>1/2$，由最高点不超过 $1/2+C_B/L$，得 $1-a_s\ge(M-C_B)/L$，故计数减 $W_s$ 至少 $N(M-C_B)/L-O_B(1)$。取 $M$ 足够大，两者均超过 5。下方未选权至少为计数减 $W_s$。所以一列对 (AA3) 的贡献至少为 $\delta_*(z_s-u)_+$。
- **过低。** 只需考虑 $\ell=h'_s-R_s>0$。此时 $a_s>1/2+M/L$，低于 $\ell$ 的计数至多 $N(a_s-M/L)+O_B(1)$。故 $\sum_{b_{is}\ge\ell}B_i\gamma_{is}\ge5$。该列贡献至少为 $5(\ell-z_s)_+$。若 $\ell\le0$ 不需要此估计，尤其不能处罚中心的大负 $z_s$。
- **合并。** 每列两种偏差互斥。得到下界 $\delta_*(|(z_s)_+-h'_s|-R_s)_+$。只有外四分之一区域中 $a_s$ 或 $\xi_s$ 才可能大于 $1/2$。由第 2 节斜率界，$|h'_s-m_s|+R_s\le K_B\beta^2/L^2$ 在所有列成立，包含 $D_s=0$。

于是
$$
 \boxed{\displaystyle
 \delta_*\sum_{s=1}^k\big(|d_s^--m_s|-K_B\beta^2/L^2\big)_+\le\varepsilon .} \tag{AA4}
$$
这独立恢复 19Z 的不等式。精确最优时每列都在带内，归一化逐格误差 $O_B(L^{-2})$，求和后的绝对误差和 $O_B(1/L)$。任意近最优权的归一化绝对误差和至多 $O_B(1/L)+\varepsilon/(\delta_*\beta^2)$。等距求和给 $M^-/\beta^2=4(\sqrt2-1)/3+O_B(1/L+\varepsilon/\beta^2)$。零漂移由放宽取等另得 $M^-=0$，不可作上述除法。

[端点核证](SPACE19AA_EDGE.md)进一步说明有限长度的 $\delta_*$ 接近 4 的方向。这里没有从先前的 20/27 系数或负源等式倒推先验界，未证明权重唯一性或任意数据集上的误差界。
