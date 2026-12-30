"""Best single shift, locked development input only. No earlier window decisions."""
from fractions import Fraction as F
from math import isqrt, isfinite
from space19l_dev import (feed, check, audit, Path, sys, threadpool_limits, now,
                          sha256, json)
from space19p_bounds import blocks, T, SCALE as S, ETA, dot, length, ceilq
import numpy as np
from scipy import sparse
import clarabel as cl

U = 10**15


def rectangle(y, h, c):
    # All coordinates in units 1/S. A and e have l2 radii in the last entry.
    A, _, el, eh = blocks(h, c)
    n, l = len(A), c["S"][0]
    X = [[t * S // T for t in c["Z"][j:j+2]] for j in range(0, 2*n, 2)]
    err = 2 * (2 + ceilq(F(S * c["radius"], T)))
    e = [tuple((F(t)-F(a))*S//1 - b for t, a, b in zip(p, y[l], x))+(err,)
         for x, p in zip(X, y[l:l+n])]
    D = {}
    for i, row in enumerate(A):
        for j, v in enumerate(row):
            if any(v):
                D.setdefault(i+j-1, {})[i] = v
    assert D and min(D) >= 0 and max(D) <= n-2
    return n, D, X, e, el, eh


def groups(D, n):
    # Intersect with [0,n-2]. Shifting an overhang inward can only add centers.
    k = n-3
    sets = {tuple(sorted(d for d in D if j <= d < j+k)) for j in range(3)}
    return [a for a in sorted(sets) if a and not any(set(a)<set(b) for b in sets)]


def solve(cols, e, eh):
    # min t, ||u_i|| <= t, A_d^T u >= A_d^T e. Distances scaled by eh.
    g = len(cols)
    I = sorted(set().union(*cols))
    m = len(I)
    N = 1+2*m
    B = np.zeros((g+3*m, N))
    rhs = np.zeros(len(B))
    scale = []
    for j, col in enumerate(cols):
        a = sum(map(length, col.values()))
        assert a > 0
        scale.append(a)
        for i, v in col.items():
            l = 1+2*I.index(i)
            B[j,l:l+2] = [-v[t]/a for t in (0,1)]
            rhs[j] -= dot(v,e[i])/(a*eh)
    for j in range(m):
        B[g+3*j,0] = B[g+3*j+1,1+2*j] = B[g+3*j+2,2+2*j] = -1
    cones = [cl.NonnegativeConeT(g)]+[cl.SecondOrderConeT(3) for _ in I]
    s = cl.DefaultSettings()
    s.verbose = False
    s.max_threads = 1
    s.tol_feas = s.tol_gap_abs = s.tol_gap_rel = 1e-10
    res = cl.DefaultSolver(sparse.csc_matrix((N,N)), np.eye(1,N)[0],
                           sparse.csc_matrix(B), rhs, cones, s).solve()
    assert all(map(isfinite, res.x+res.z))
    W = [max(0,t)/a for t,a in zip(res.z[:g], scale)]
    W = [round(u*U/max(W)) for u in W] if max(W) else [1]*g
    P = {i: [round(u*eh) for u in res.x[1+2*j:3+2*j]] for j,i in enumerate(I)}
    return W, P, str(res.status)


def verify(cols, X, e, W, P, eh):
    # Lower via one nonnegative mixture. Upper via a repaired primal point.
    assert min(W) >= 0 and max(W) > 0
    mix = {i: [0]*3 for i in P}
    delta = 0
    origin = X[min(P)]
    H = {i: [x-y for x,y in zip(X[i],origin)] for i in P}
    for col,w in zip(cols,W,strict=True):
        num = den = 0
        for i,a in col.items():
            for j in range(3):
                mix[i][j] += w*a[j]
            v = [x-y for x,y in zip(e[i],P[i])]
            num += dot(a,v)+(length(v)+1)*a[2]+(length(a)+1+a[2])*e[i][2]
            den += dot(a,H[i])-(length(H[i])+1)*a[2]
        assert den > 0
        delta = max(delta, ceilq(F(num*S,den)))
    num = sum(dot(a,e[i])-(length(e[i])+1)*a[2]-(length(a)+1+a[2])*e[i][2]
              for i,a in mix.items())
    mass = sum(length(a)+1+a[2] for a in mix.values())
    lo = max(0,num//mass)
    hi = min(eh, max(ceilq(F(length([S*x+delta*y for x,y in zip(P[i],H[i])])+1,S))
                     for i in P))
    assert 0 <= lo <= hi
    return dict(lo=lo,hi=hi,delta=delta,weights=W,point=P)


def trial(y,h,c):
    start = now()
    n,D,X,e,el,eh = rectangle(y,h,c)
    sets = groups(D,n)
    t = now()
    proposals = [solve([D[d] for d in J],e,eh) for J in sets]
    u = now()
    rec = [dict(centers=J,status=status,**verify([D[d] for d in J],X,e,W,P,eh))
           for J,(W,P,status) in zip(sets,proposals,strict=True)]
    lo,hi = max(r["lo"] for r in rec), max(r["hi"] for r in rec)
    assert el > ETA
    result = "accept" if eh-lo < ETA else ("exclude" if el-hi >= ETA else "open")
    return dict(w=n,el=el,eh=eh,lo=lo,hi=hi,parts=rec,result=result,
                times=[t-start,u-t,now()-u])


def main(root,dest):
    assert dest.resolve().is_relative_to((root/"space19t/private").resolve())
    dest.mkdir(parents=True,exist_ok=False)
    t = now()
    data = list(feed(root))
    assert len(data)==1141 and sum(len(y) for _,_,y,_,_ in data)==58946
    for p,s,y,h,c in data:
        assert audit(y,h,c)==len(c["S"])
        if c["S"]:
            assert check(y,h,c)==len(c["S"])
    start = now()
    out = [dict(path=p,site=s,**trial(y,h,c)) for p,s,y,h,c in data
           if c["S"] and c["S"][-1]-c["S"][0]>=3]
    assert len(out)==568
    lock = {"input_ns":start-t,"trial_ns":now()-start}
    buf = json.dumps(out,separators=(",",":")).encode()
    (dest/"private.json").write_bytes(buf)
    lock["sha256"] = sha256(buf).hexdigest()
    (dest/"lock.json").write_text(json.dumps(lock))
    print("sealed",len(out),lock)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    with threadpool_limits(limits=1):
        main(*map(Path,sys.argv[1:]))
