"""19U restricted development pass. No old window or score files."""
from fractions import Fraction as F
from math import isqrt, isfinite, lcm
from space19l_dev import (feed, audit, check, now, Path, sys, json, sha256,
                          threadpool_limits)
from space19p_bounds import T, SCALE as S, ETA
import numpy as np
import clarabel as cb
from scipy.sparse import csc_matrix

B = 10**18


def generate(w, h, active):
    # Integer-coefficient rows divided by their own normalizer.
    D = {}
    for j in active:
        if j < w:
            continue
        if j < 2*w-1:
            i = j-w
            D[j] = (i, {i:-1, i+1:1}, 1, 30*h[i]*10**6)
        else:
            i = j-2*w+2
            a, b = h[i-1:i+1]
            D[j] = (i, {i-1:b, i:-a-b, i+1:a}, a+b, 4*a*b)
    assert D and len(h) == w-1
    def maximal(sets):
        unique = set(sets)
        return sorted(A for A in unique if A and not any(set(A)<set(C) for C in unique))
    J = maximal(tuple(j for j,(i,*_) in D.items() if a<=i<a+w-3) for a in range(3))
    I = maximal(tuple(j for j,(_,R,*_) in D.items() if min(R)>=a and max(R)<a+w-1)
                for a in range(2))
    assert all(any(set(Q)<=set(P) for P in I) for Q in J)
    return D, J, I


def apply(R, X):
    return [sum(c * X[i][a] for i,c in R.items()) for a in (0,1)]


def mag(v):
    return isqrt(sum(z*z for z in v))


def propose(D, key, Y, eh):
    loc = sorted(set().union(*(D[j][1] for j in key)))
    n = len(loc)
    m = 1+2*n
    A = np.zeros((3*(n+len(key)), m))
    f = np.zeros(len(A))
    for z in range(n):
        a = 3*z
        A[a,0] = A[a+1,1+2*z] = A[a+2,2+2*z] = -1
    for z,j in enumerate(key, n):
        a = 3*z
        _,R,d,c = D[j]
        f[a] = c*(S//10**12)/eh
        f[a+1:a+3] = [x/(d*eh) for x in apply(R,Y)]
        for i,q in R.items():
            u = loc.index(i)
            A[a+1,1+2*u] = A[a+2,2+2*u] = q/d
    opt = cb.DefaultSettings()
    opt.verbose = False
    opt.max_threads = 1
    opt.tol_gap_abs = opt.tol_gap_rel = opt.tol_feas = 1e-10
    res = cb.DefaultSolver(csc_matrix((m,m)),np.eye(1,m)[0],csc_matrix(A),f,
                           [cb.SecondOrderConeT(3) for _ in range(n+len(key))],opt).solve()
    assert all(map(isfinite,res.x+res.z))
    # slack is (cap, R(Y-u)), hence minus the vector part of the SOC dual
    P = {i:[Y[i][a]-round(eh*res.x[1+2*z+a]) for a in (0,1)] for z,i in enumerate(loc)}
    W = [[-round(B*res.z[3*z+1+a]) for a in (0,1)] for z in range(n,n+len(key))]
    return P,W,str(res.status)


def verify(D,key,Y,P,W,eh):
    # Y is rounded down at 1/S after exact translation, error < 2/S.
    den = lcm(*(D[j][2] for j in key))
    G = {i:[0,0] for i in P}
    penalty, shrink = 0, S
    for j,v in zip(key,W,strict=True):
        _,R,d,c = D[j]
        for i,q in R.items():
            for a in (0,1):
                G[i][a] += q*(den//d)*v[a]
        cap = c*(S//10**12)
        penalty += (mag(v)+1)*cap*den
        shrink = min(shrink, S*d*cap//(mag(apply(R,P))+1))
    mass = sum(mag(g)+1 for g in G.values())
    num = sum(g[a]*Y[i][a] for i,g in G.items() for a in (0,1))-penalty
    lo = max(0,num//mass-2)
    hi = min(eh, 3+max(mag([S*Y[i][a]-shrink*p[a] for a in (0,1)])//S
                       for i,p in P.items()))
    assert 0 <= lo <= hi
    return dict(lo=lo,hi=hi,shrink=shrink,W=W,P=P)


def trial(y,h,c):
    t = now()
    l,r = c['S'][0],c['S'][-1]
    w = r-l+1
    a = c['Z'][2*w]
    el = isqrt((a-c['radius'])*S*S//T)
    eh = isqrt((a+c['radius'])*S*S//T)+1
    assert el>ETA
    Y = [[(F(p)-F(q))*S//1 for p,q in zip(v,y[l])] for v in y[l:r+1]]
    D,J,I = generate(w,h[l:r],c['act'])
    keys = sorted(set(J+I))
    t1 = now()
    cand = [propose(D,k,Y,eh) for k in keys]
    t2 = now()
    parts = [dict(rows=k,status=status,**verify(D,k,Y,P,W,eh))
             for k,(P,W,status) in zip(keys,cand,strict=True)]
    def layer(sets):
        K = [keys.index(k) for k in sets]
        lo,hi = (max(parts[i][side] for i in K) for side in ('lo','hi'))
        status = 'pass' if eh-lo<ETA else 'exclude' if el-hi>=ETA else 'open'
        return dict(lo=lo,hi=hi,status=status,K=K)
    return dict(w=w,el=el,eh=eh,parts=parts,J=layer(J),I=layer(I),
                tied=len(D)>len(set(v[0] for v in D.values())),
                speed=sum(j<2*w-1 for j in D), times=[t1-t,t2-t1,now()-t2])


def main(root,dest):
    assert dest.resolve().is_relative_to((root/'space19u/private').resolve())
    dest.mkdir(parents=True,exist_ok=False)
    t = now()
    raw = list(feed(root))
    assert len(raw)==1141 and sum(len(y) for _,_,y,_,_ in raw)==58946
    for p,s,y,h,c in raw:
        assert audit(y,h,c)==len(c['S'])
        if c['S']:
            assert check(y,h,c)==len(c['S'])
    u = now()
    out = [dict(path=p,site=s,**trial(y,h,c)) for p,s,y,h,c in raw
           if c['S'] and c['S'][-1]-c['S'][0]>=3]
    assert len(out)==568
    lock = dict(input_ns=u-t,trial_ns=now()-u)
    buf = json.dumps(out,separators=(',',':')).encode()
    lock['sha256'] = sha256(buf).hexdigest()
    (dest/'private.json').write_bytes(buf)
    (dest/'lock.json').write_text(json.dumps(lock))
    print('sealed',len(out),lock)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    with threadpool_limits(limits=1):
        main(*map(Path,sys.argv[1:]))
