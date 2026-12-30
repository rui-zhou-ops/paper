"""Finite checks specific to 19U. No solver or restricted records."""
from fractions import Fraction as F
from itertools import product, combinations
from pathlib import Path
import csv


def interp(t,h,i,a,c):
    return ((t[c]-t[i])*h[a]+(t[i]-t[a])*h[c])/(t[c]-t[a])


def evaluate(t,p):
    # Bareiss elimination of the full-span policy on the interior.
    m = len(t)-1
    M = []
    for i,(a,c) in enumerate(p,1):
        row = [0]*(m+1)
        row[i] = t[c]-t[a]
        row[a] = t[i]-t[c]
        row[c] = t[a]-t[i]
        M.append(row[1:m]+[t[c]-t[a]])
    last = 1
    for i,u in enumerate(M):
        assert u[i]>0
        for v in M[i+1:]:
            for j in range(i+1,m):
                v[j],rem = divmod(u[i]*v[j]-u[j]*v[i],last)
                assert not rem
        last = u[i]
    H = [F(0)]*(m+1)
    for i in range(m-1,0,-1):
        v = M[i-1]
        H[i] = (v[-1]-sum(v[j-1]*H[j] for j in range(i+1,m)))/F(v[i-1])
    return H


def envelope(t,L):
    m = len(t)-1
    ops = [[(a,a+L) for a in range(max(0,i+1-L),min(i,m-L+1))] for i in range(1,m)]
    p = [row[len(row)//2] for row in ops]
    while True:
        H = evaluate(t,p)
        step = False
        for i,row in enumerate(ops,1):
            q,a,c = min((interp(t,H,i,a,c),a,c) for a,c in row)
            if 1+q<H[i]:
                p[i-1] = a,c
                step = True
        if not step:
            break
    # Independent test against every shorter chord.
    for i in range(1,m):
        assert H[i]>=interp(t,H,i,i-1,i+1)
        assert H[i]==1+min(interp(t,H,i,a,c) for a in range(i)
                           for c in range(i+1,min(m,a+L)+1))
    return H


def coins(m,L):
    s,t = L//2,L-L//2
    ways = [set() for _ in range(m+1)]
    for i in range(m//s+1):
        for j in range((m-i*s)//t+1):
            ways[i*s+j*t].add(int(i>0)+2*int(j>0))
    return {0,m}|{i for i in range(1,m) if any(x|y==3 for x in ways[i] for y in ways[m-i])}


def closed(m,L):
    s,t = L//2,L-L//2
    Z = set(range(m+1))
    while True:
        A = {0,m}|{i for i in Z if (i-s in Z and i+t in Z) or (i-t in Z and i+s in Z)}
        if A==Z:
            return A
        Z = A


def check():
    trials = 0
    for m in (16,17,18,20,22,25):
        for L in range(2,m+1):
            for reg in (True,False):
                t = [i if reg else 13*i+(i*i+7*i)%11 for i in range(m+1)]
                H = envelope(t,L)
                assert min(H[1:m])>=1
                if reg:
                    v = L*L//4
                    P = [F(i*(m-i),v) for i in range(m+1)]
                    assert max(H)==H[m//2]
                    assert all(0<=h-p<=F(L,L-1)-F(L,v) for h,p in zip(H,P))
                    assert {i for i in range(m+1) if H[i]==P[i]}==coins(m,L)
                trials += 1
    print('All-chord tests of full-span policies:',trials)
    count = 0
    for L in range(2,22):
        for m in range(L,224):
            Z = closed(m,L)
            assert Z==coins(m,L)
            if L%2==0 and L>2:
                assert (m//2 in Z)==(m%L==0)
            if L%2 and L>=5 and m>=2*(L//2)**2:
                assert (m//2 in Z)==(m>2*(L//2)**2)
            count += 1
    print('Closure / arithmetic criterion:',count)
    # Global chord excess for arbitrary scalar input, no endpoint assumption.
    vals = list(product((-1,0,1),repeat=6))
    tests = 0
    for t in [[0,1,5,6,8,15],[0,1,2,6,11,12]]:
        tri = list(combinations(range(6),3))
        for L in range(2,5):
            H = envelope(t,L)
            for z in vals:
                v = [(interp(t,list(map(F,z)),j,a,c)-z[j],j,c-a) for a,j,c in tri]
                local = max([F(0)]+[u for u,j,d in v if d<=L])
                assert all(u<=H[j]*local for u,j,d in v)
                tests += 1
    print('Pointwise transfer on arbitrary inputs:',tests)
    # Two runs with opposite signs share a cancelled contact.
    g = [1,-2,0,2,-1]
    e = [1,-1,0,1,-1]
    assert sum(a*b for a,b in zip(g,e))==sum(map(abs,g))==6
    assert [F(e[i]-2*e[i+1]+e[i+2],4) for i in (0,2)]==[F(3,4),F(-3,4)]
    print('Opposite signs at a shared endpoint: E/C = 4/3')


def totals():
    p = Path(__file__).resolve().parent/'results/space19u'
    def records(name):
        with (p/(name+'.csv')).open(encoding='utf8') as f:
            return [{k:int(z) if k!='group' and z.isnumeric() else z for k,z in x.items()} for x in csv.DictReader(f)]
    G = {x['group']:x for x in records('groups')}
    for k,x in G['all'].items():
        if k!='group':
            assert x==sum(G[s][k] for s in ('08','09','10','13'))
            assert G['miss'][k]==sum(G[s][k] for s in ('gain','row','outer'))
    for g in G.values():
        assert g['shift']+g['gain']==g['free']
        assert g['free']+g['row']==g['inside'] and g['inside']+g['outer']==g['true']
        assert g['free']+g['excluded']==g['n'] and g['unresolved']==0
    assert [G['all'][k] for k in ('n','shift','free','inside','true')]==[568,65,82,83,87]
    assert G['miss']['speed_test']==22 and G['hard']['free']==17
    for x in records('bounds'):
        assert G[x['group']]['n']==x['n'] and 0<=x['lo_nm']<=x['hi_nm']
    d, = records('diagnostic')
    assert d['Solved']==1136 and sum(d[k+'_ns'] for k in ('setup','solve','verify'))<=d['trial_ns']
    print('Public totals: 65 + 17 + 1 + 4 = 87 of 568')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    check()
    totals()
