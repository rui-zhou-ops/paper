# 19AB-B　端列显式解与第一阶系数的双向核证

承接 [19AB-A](SPACE19AB_LP.md)。复核 [AA5](SPACE19AA_EDGE.md)。沿偶数 $k$，$L=k+1$，$\alpha=L^2\beta$，固定 $0<|\alpha|\le B$ 的范围，允许 $\alpha$ 随长度任意接近零。固定任一足够大的带宽常数 $K\ge K_B$。记
$$
 \kappa_K=\inf_{\theta\in\mathcal S,\ 0\le Q-C\le\beta^2,\ E_K>0}
 \frac{Q-C}{E_K}.
$$
下文给出 $\delta_*\le\kappa_K\le\delta_*+O_{B,K}(L^{-2})$。左边由 (AB3)。右边直接对 (AB1) 中的各项作增量估计，省去放宽目标的归一化补偿。

## 1　直接解端列

设 $v=G e_1$，$\lambda=\operatorname{arctanh}\beta$，$r=(1-\beta)/(1+\beta)$。则
$$
 v_j=\frac{r^j-r^L}{(1-\beta)(1-r^L)}
 =\frac{e^{-j\lambda}}{1-\beta}\frac{\sinh((L-j)\lambda)}{\sinh(L\lambda)},\quad 1\le j<L. \tag{AB4}
$$
常数与 $r^j$ 都满足内点齐次递推。右端为零，左端若作齐次外推值为 $1/(1-\beta)$，改为实际边值零恰在第一行产生单位源。计算 $D(v)$ 时左端必须取零。右列由反射并将 $\beta$ 换为 $-\beta$ 得到。

内点序列为正且单调下降，包括两侧真实零边值的总变差为 $2v_1$，故 $\|D(v)\|_1\le4v_1=O_B(1)$。由于 $L|\lambda|=O_B(1/L)$，用在零处连续的 $\sinh(x)/x$ 作展开，不会引入 $1/\alpha$ 发散的余项。对全部 $j$，
$$
 v_j=\frac{L-j}{L}\left[1+(1-j)\beta+O_B(L^{-2})\right].
$$
求和给
$$
 \phi_1=\frac{L-1}2-\frac{(L-1)(L-2)}6\beta+O_B(1/L)
 =\frac{L-1}2-\frac{\alpha}6+O_B(1/L),\quad
 \phi_k=\frac{L-1}2+\frac{\alpha}6+O_B(1/L).
$$
与 19AA 通过转置多项式得到的值相同。

## 2　下界的两个来源

$H_0=B_2/(1+\beta)$，故 $B_1-H_0=\beta^2q_1/(1+\beta)$。$H_L-H_0=O_B(1/L)$，其相邻差为等比列，公比的前 $L$ 次幂均为 $1+O_B(1/L)$，所以 $B_1-H_1=O_B(L^{-2})$，另一端相同。由 (AB2)
$$
 \delta_1=B_1-H_1+C\phi_1+\beta^2\nu^\top D(v).
$$
最后一项由端列总变差和 $\|\nu\|_\infty=O(L^2)$ 控制在 $O_B(L^{-2})$。仅用逐项有界会留下 $O_B(L^{-1})$，不足以核证首个修正。

由 $0\le C-\rho=O_B(\beta^2L)$ 有 $C=8/L-16/L^2+O_B(L^{-3})$。故
$$
 \delta_1=4-\frac{12+4\alpha/3}{L}+O_B(L^{-2}),\qquad
 \delta_k=4-\frac{12-4\alpha/3}{L}+O_B(L^{-2}).
$$
其中 $12=4+8$，分别来自 $(8/L)(-1/2)$ 和 $(-16/L^2)(L/2)$，漂移项来自 $(8/L)(\mp\alpha/6)$。取较小端时绝对误差不放大。即使两端之差小于余项，展开仍一致，端点选择的唯一性却不能推出。

## 3　按对偶差直接给出匹配上界

取任意最优权 $\theta^*$。选实际较小端 $e\in\{1,k\}$，写 $v=G e_e$，$t=\beta^2/8$，
$$
 \widehat\theta=\theta^*-tv,\qquad
 w={\bf1}^\top\widehat\theta=1-t\phi_e,\qquad
 \theta'=\widehat\theta/w .
$$
$1-w=O_B(L^{-3})$，且 $t\|v\|_\infty=O_B(L^{-4})$。内部权重原来至少为正数乘 $L^{-2}$，有被减邻项的接触行负余量也至少同阶，故性状保持。外列的对偶差仍为零。内源 $z$ 仅在端列增加 $t$，而 $D$ 在各列同时改变。

设 $\psi_\gamma(x)=x_+-\gamma x$。对 $h\ge0$，任意实数 $u$，
$$
 \psi_\gamma(x+h+u)-\psi_\gamma(x)\le(1-\gamma)h+|u|.
$$
这是正部的单侧斜率与 $\psi_\gamma$ 的 1-Lipschitz 性。对 (AB1) 的内列取 $h=B_i t{\bf1}_{s=e}$，$u=\beta^2tq_iD(v)_s$。原最优点各项均为零，逐项求和后用正齐次性得
$$
 0\le Q(\theta')-C
 \le\frac{\delta_*t+\beta^2t\sum_s |D(v)_s|\sum_i|q_i|}{w}
 =(\delta_*+O_B(L^{-2}))t. \tag{AB5}
$$
这里 (AB1) 对未归一权给 $Q(\widehat\theta)-Cw$。最后除以 $w$，不会漏掉旧证明的 $+g\phi_e$。由 $t=\beta^2/8$，新解最终满足 $\varepsilon<\beta^2$。

令 $m_s=(8\beta^2/L)(\xi_s-1/2)_+$。由 (AB3) 在原解取零，端列 $z_e^*=m_e+O_B(\beta^2/L^2)>0$，故 $E_K(\theta')\ge (z_e^*+t)/w-m_e-K\beta^2/L^2\ge t-O_{B,K}(\beta^2/L^2)>0$。分母相对误差为 $O_{B,K}(L^{-2})$。与下界匹配，得到
$$
 \boxed{\kappa_K=4-\frac{12+4|\alpha|/3}{L}+O_{B,K}(L^{-2}).} \tag{AB6}
$$

## 4　尝试推翻与有效边界

- 直接用 4 或仅扣 $O(L^{-2})$ 均失败。沿 $\beta=L^{-5}$，(AB6) 为 $4-12/L+O_K(L^{-2})$，与原稿特例一致。固定非零 $\alpha$ 时，仅扣 $12/L$ 也不够。
- 对同一集合换用未加倍费用，分子除以二，包括修正。若将 $Q-C$ 改成 $Q-\rho$，最优权处仍有正差，(AB1) 立即不成立。
- 误差带内的偏差未计费。不能把 $E_K$ 换为未扣带宽的总误差。也不能让 $K$ 无限制增长，例如 $K=L^2$ 时逐格带宽为 $\beta^2$，(AB5) 的扰动仍在带内，不能证明相同上界。零漂移时 $E_K>0$ 的候选集合为空，公式不在此定义。
- 负部总量变成 $(M^-+t)/w$，除以 $\beta^2$ 的增量趋于 $1/8$。由 (AB3)、(AB5) 知 $\varepsilon/\beta^2\to1/2$。这排除了用 $O(\beta^2)$ 超额无条件保证原总量极限。
- (AB6) 只核证首个修正，未声称每个有限长度的精确下确界、最优权唯一性或负部总量的下一项。推导与 20/27 无逻辑循环。
