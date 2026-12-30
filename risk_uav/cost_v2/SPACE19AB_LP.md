# 19AB-A　由权重单纯形直接核证对偶差与逐列计数

北京时间 2026-12-30。复核 [19AA (AA2)–(AA4)](SPACE19AA_GAP.md)。从原权重线性规划求对偶，保留每一行，以排序后的前缀总权控制越界。独立性只指推导路线，已读过旧证明。

## 1　费用、量纲及先验条件

沿用 [19Y 的密集标量例](SPACE19Y_DENSE.md)。偶数 $k$，$L=k+1$，$J=\{2,\ldots,k-1\}$，$N=L-3$。固定 $B>0$，$0<|\beta|\le B/L^2$，以下均取充分大的 $L$。记 $q_i=i-L/2,\ B_i=1+\beta q_i$。内点乘子为 $B_i/4$，两端外乘子为零。权重 $\theta\in\mathbb R^k$ 非负、和一，外补零。定义
$$
 z_s=(1-\beta)\theta_{s-1}-2\theta_s+(1+\beta)\theta_{s+1},
 \quad d=-z_{\rm int}=T\theta,\quad D_s=\theta_{s+1}-\theta_{s-1}.
$$
从四倍拆分项展开，$1\le i\le k,\ 0\le s\le L$ 时
$$
 R_{is}\theta=B_i z_s-\beta^2 q_i D_s
 -{\bf1}_{i=1}B_0\theta_{s-1}-{\bf1}_{i=k}B_L\theta_{s+1}.
$$
两处减法只用仿射外推的 $B_0,B_L$。内行未拆分和非正，故质量损失是正部和的两倍。乘子中的 $1/4$ 抵消后，有
$$
 Q(\theta)=2\Delta_\theta(b)=\sum_{i,s}(R_{is}\theta)_+,\quad
 C=\min_{\theta\in\mathcal S}Q(\theta),\quad \varepsilon=Q-C ,
$$
其中 $\mathcal S$ 是权重单纯形。外列 $s=0,L$ 的非零项全正于内部权重，总计 $a^\top\theta$，其中
$$
 a=(1+\beta)(N+H_0)e_1+(1-\beta)(N+H_L)e_k,\qquad
 H_0=B_2/(1+\beta),\quad H_L=B_{k-1}/(1-\beta).
$$
外列的两个零项对应恒零泛函。内列的两处角行 $(1,1),(k,k)$ 却有实际贡献，不能一并删去。

记 $\phi=T^{-\top}{\bf1}$，$T^{-\top}a=N{\bf1}+H$，后者由转置递推和两端边值直接验证。设 $\rho=\min_s(N+H_s)/\phi_s$，$P_s=N+H_s-\rho\phi_s$。$C-\rho$ 与 $\varepsilon$ 分开计。下列先验估计复用旧模型，可不依赖 (AA3)–(AA6) 或 20/27。

- 由 [19AA (AA1)](SPACE19AA_GAP.md)，$\phi_s=(1+O_B(1/L))s(L-s)/2$，$H_s=1+O_B(1/L)$。转置递推给 $\Delta^2 P=8/L+O_B(L^{-2})$，中央相邻差 $O_B(1/L)$，故零点 $c=L/2+O_B(1)$，$P_s\ge2r(r-1)/L,\ r=|s-c|$。在此 $c$ 处 $\phi_c=L^2/8+O_B(1)$，$\rho=8/L-16/L^2+O_B(L^{-3})$。
- 取 $d=e_c/\phi_c$ 试权。由 $(1+\beta)p_{j+1}=(1-\beta)p_j-d_j,\ p_j=\theta_j-\theta_{j-1},\ \sum p_j=0$，得 $\|D\|_\infty=O_B(L^{-2})$。舍去非正端行修正得到 $C-\rho\le\beta^2\sum_{i,s}|q_iD_s|=O_B(\beta^2L)$。内列在 $J$ 上先求和给 $N(z_s)_+$ 的下界，再加外列，即有 $C\ge\rho$。
- 对 $0\le\varepsilon\le\beta^2$，$\sum(P_s d_s^++(N-P_s)d_s^-)\le C-\rho+\varepsilon$，$\sum d_s^+\le Q/N$。后者用全列 $z$ 的和为零。由于 $N-P_s$ 在两端为 $3+O_B(1/L)$，余列至少 $7-O_B(1/L)$，得 $\sum d_s^-=O_B(\beta^2L)$。由 $r^2\le2r(r-1)+1$ 和柯西不等式得 $\sum r|d_s|=O_B(L^{-2})$。
- 因 $\phi^\top d=1$ 且 $\phi$ 的相邻差为 $O_B(L)$，有 $\sum d_s=8/L^2+O_B(L^{-3})$。迭代斜率并用零和，若将每个源移至 $c$，前缀和的绝对变化总计至多 $\sum r|d_s|$。故 $p_1=4/L^2+O_B(L^{-3})$，内列 $D_s=O_B(L^{-2})$。在两端各四分之一加两格内，源的绝对和仅 $O_B(L^{-3})$，所以斜率分别为 $\pm4/L^2+O_B(L^{-3})$。中部高度为三角形高度加 $O_B(L^{-2})$，所有内权至少为正数乘 $L^{-2}$。有非零被减邻项的端行严格负，因为 $(z_s)_+=O_B(L^{-3})$。

## 2　直接对偶与逐项恒等式

引入 $u\ge R\theta,\ u\ge0$，最小化 $\mathbf1^\top u$。对 $\theta\ge0,\ \mathbf1^\top\theta=1$ 的对偶是
$$
 \max \lambda\quad\text{使}\quad 0\le\gamma\le1,\quad R^\top\gamma\ge\lambda{\bf1}.
$$
原问题紧致可取最小值，线性规划强对偶给 $\lambda=C$。由上一步，至少一个最优权的每一分量严格正，互补松弛迫使**任意一组**最优对偶满足 $R^\top\gamma=C{\bf1}$。固定这样一组。对一切单纯形权重，令 $r=R\theta$，直接相减得
$$
 \boxed{Q(\theta)-C=\sum_{i,s}\big[(1-\gamma_{is})(r_{is})_++\gamma_{is}(-r_{is})_+\big].} \tag{AB1}
$$
行和取遍原始矩阵，包括外列。这一步没有使用候选的近优性。在最优权处，正行必选、负行不选，零行仍须满足全局对偶方程。外列的非零行均选，始终无差额。候选不在近优范围时，删去内列有被减项的端行仍给下界，不保证等号。例如取 $\theta=e_3$。行 $(i,s)=(1,2)$ 在最优权处严格负，故 $\gamma_{1,2}=0$，而在此候选处 $R_{1,2}\theta=B_2>0$。只对 $I_s$ 求和至少漏掉 $B_2$。这只反驳无条件删行，并不影响 19AA 的原命题。

令 $I_s=J$，仅 $I_1$ 再加 1，$I_k$ 再加 $k$。记 $W_s=\sum_{i\in I_s} B_i\gamma_{is}$，$\nu_s=\sum_{i\in I_s}q_i\gamma_{is}$，$G=T^{-1}$，$D(v)_s=v_{s+1}-v_{s-1}$。用 $G e_s$ 测试对偶等式，因 $z_{\rm int}(G e_s)=-e_s$，有
$$
 \boxed{ W_s=N+H_s-C\phi_s-\beta^2\nu^\top D(G e_s). } \tag{AB2}
$$
外列给 $N+H_s$，无减项的内列给 $-W_s-\beta^2\nu^\top D(G e_s)$。这也核对了旧式符号，因为由 $z$ 到 $D$ 的矩阵是 $-DG$。由斜率递推 $\|D(G e_s)\|_\infty=O_B(1)$ 和 $\|\nu\|_\infty=O(L^2)$，得到 $W_s=P_s+O_B(1/L)$。

## 3　用有限前缀代替连续分布计数

记 $\delta_s=\sum_{I_s}B_i-W_s$，$\delta_*=\min(\delta_1,\delta_k)$。端列有 $\delta_s=4+O_B(1/L)$，余列至少 $7-O_B(1/L)$。令 $a_s=P_s/N,\ \xi_s=(1-2s/L)^2,\ b_i=\beta^2 q_iD_s/B_i$。在 $I_s$ 内以 $b_i$ 升序排列。

若 $D_s\ne0$，写 $x_j=b_{(j)}/(\beta^2L|D_s|)$，$F_j=\sum_{h\le j} B_{(h)}$，$n=|I_s|$，$F_0=0$。存在只依赖 $B$ 的常数 $c_0\ge1$ 使
$$
 |L(x_j+1/2)-j|\le c_0,\qquad |F_j-j|\le c_0,\qquad |W_s-La_s|\le c_0 .
$$
因为 $q/(1+\beta q)$ 递增，次序为正序或逆序，缺少的端行有界，且 $B_i=1+O_B(1/L)$。这里 $0\le a_s\le1$。取固定 $M>3c_0+8$，$h_s=\beta^2L|D_s|(a_s-1/2)_+$，$R_s=M\beta^2|D_s|$。

- 高侧。取 $u=h_s+R_s$。若全部阈值都不超过 $u$，其未选权为 $\delta_s$。否则设 $j$ 为第一个高于 $u$ 的秩。则 $j> L\max(a_s,1/2)+M-c_0$，故前 $j-1$ 项的未选权至少 $F_{j-1}-W_s>5$。无需在上端截断分情况逼近分布函数。
- 低侧。只需处理 $\ell=h_s-R_s>0$。最后一个严格低于 $\ell$ 的秩 $j$ 满足 $j<La_s-M+c_0$，若无则 $j=0$ 也满足。故余下项的已选权至少 $W_s-F_j>5$。严格和非严格比较使平局也计入有用一侧。
- $D_s=0$ 时 $h_s=R_s=0$，只有高侧，全部阈值为零，直接支付 $\delta_s(z_s)_+$。若低侧阈值非正，不得处罚大的负 $z_s$。

由 (AB1) 一列至少支付 $\delta_*(|(z_s)_+-h_s|-R_s)_+$，因两侧越界互斥。在外四分之一 $|D_s|=8/L^2+O_B(L^{-3})$，中部 $a_s,\xi_s\le1/2$，且一致有 $a_s-\xi_s=O_B(1/L)$。于是对充分大的固定 $K$，在 $\varepsilon\le\beta^2$ 时
$$
 \boxed{\delta_* E_K\le\varepsilon,\qquad E_K=\sum_{s=1}^k\left(\left|d_s^--\frac{8\beta^2}L(\xi_s-1/2)_+\right|-K\beta^2/L^2\right)_+.} \tag{AB3}
$$
这给出零超额的逐格界和近最优的带外偏差界。精确解的逐格归一化绝对误差为 $O_B(L^{-2})$。测量对象仍是差分负部，不能推出权重唯一或逐格相对精度。[端列核算](SPACE19AB_EDGE.md)另行检验 $\delta_*$ 与下确界的关系。
