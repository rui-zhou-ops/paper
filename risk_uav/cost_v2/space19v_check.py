"""Exact arithmetic checks for the central and pointwise constants (19V).
Run python -B -S space19v_check.py with assertions enabled. No data or solver.
"""
from fractions import Fraction as R
from math import lcm


def gamma(L):
    s, t = L//2, (L+1)//2
    if L <= 3:
        return R(0)
    return R(1, 4) if L == 4 else R(t, L-1) - R(1, s)


def margins(s, e):
    """Cleared polynomial numerators in s. Each degree is at most five."""
    L, t = 2*s+e, s+e
    v = s*t
    G = gamma(L)
    for q in (R(2), R(s)):
        B = 1 + (L+q)/(2*(L-q)) - (L+q)**2/(4*v)
        yield (G-B)*4*v*(L-1)*(L-q)
    for q in (R(L, 2), R(3*s-1, 2)):
        H = 1 + (q+R(1, L))/(2*(L-q)) - (q*(2*L+q)-1)/(4*v)
        yield (G-H)*16*v*(L-1)*L*(2*(L-q))
    for d in (R(s, 2), R(3*s-1, 2)):
        T = (1-d*(L-d)/v)/(1-d/(L+s))
        yield (G-T)*4*v*(L-1)*(2*(L+s-d))


def check_polynomials():
    for e in (0, 1):
        for values in zip(*(margins(s, e) for s in range(4, 12))):
            diffs = []
            while values:
                diffs.append(values[0])
                values = [b-a for a,b in zip(values,values[1:])]
            assert diffs[0] > 0 and all(x >= 0 and x.denominator == 1 for x in diffs)
            assert not any(diffs[6:])
            print(e, *(int(x) for x in diffs[:6]))
    for L in (6,7):
        s, t = 3, L-3
        # Short, intermediate and long cases for s=3.
        assert min(tuple(margins(s,L-6))[:2]) > 0
        assert 1+R(2,L-4)-R(2*(L+2),s*t)<gamma(L)
        for d in (2,4):
            assert (1-R(d*(L-d),s*t))/(1-R(d,L+s))<gamma(L)


def policy(m,L):
    # Evaluate on reflection orbits, improve over all full chords.
    h = m//2
    def orbit(i):
        return min(i, m-i)
    def row(i,k):
        return orbit(k),orbit(k+L),k+L-i,i-k
    choices = [[row(i,k) for k in range(max(0,i-L+1),min(m-L,i-1)+1)]
               for i in range(1,h+1)]
    p = [x[0] for x in choices]
    while True:
        M = []
        for i,(a,b,x,y) in enumerate(p,1):
            r = [R(0)]*(h+1)
            r[i] = R(L)
            r[a] -= x
            r[b] -= y
            r[0] = R(L)
            M.append(r)
        for i in range(h):
            v = M[i][i+1]
            assert v
            M[i] = [z/v for z in M[i]]
            for j in range(h):
                if i != j and M[j][i+1]:
                    M[j] = [z-M[j][i+1]*y for z,y in zip(M[j],M[i])]
        U = [R(0)]+[r[0] for r in M]
        change = False
        for i,ops in enumerate(choices):
            v,a = min((x*U[l]+y*U[r],(l,r,x,y)) for l,r,x,y in ops)
            if L+v < L*U[i+1]:
                p[i],change = a,True
        if not change:
            return [U[orbit(i)] for i in range(m+1)]


def verify(m,L,U):
    # Every allowed length, both endpoints, no assumed policy.
    D = lcm(*(x.denominator for x in U))
    W = [int(x*D) for x in U]
    assert W[0] == W[m] == 0
    active = set()
    for a in range(m):
        for b in range(a+2,min(a+L,m)+1):
            for i in range(a+1,b):
                z = (b-a)*(D-W[i])+(b-i)*W[a]+(i-a)*W[b]
                assert z >= 0
                if not z:
                    active.add(i)
    assert active == set(range(1,m))
    s,t = L//2,(L+1)//2
    F = [x-R(i*(m-i),s*t) for i,x in enumerate(U)]
    f = F[m//2]
    assert min(F)>=0 and U[m//2]==max(U)
    assert f<=gamma(L) and max(F)<=R(L,L-1)-R(L,s*t)
    assert (f==gamma(L)) == (L<=3 or (L==4 and m%4==2) or (L>=5 and m==L+1))
    if m==L+1:
        assert F[1]==R(L,L-1)-R(L,s*t)
    # Independent test of zero gap at every interior state.
    def decompositions(d):
        return [(u,(d-u*s)//t) for u in range(d//s+1) if (d-u*s)%t==0]
    for i in range(1,m):
        can = any(u+r and v+w for u,v in decompositions(i) for r,w in decompositions(m-i))
        assert (F[i]==0)==can


def check():
    check_polynomials()
    # Additional grid sizes, outside 19T and 19U finite tables.
    pairs = {(m,L) for m in (19,21,23,24,26,27,29,31,32) for L in range(2,m+1)}
    for L in range(4,25):
        s=L//2
        for q in (s,s+1,s+(s+1)//2-1,s+(s+1)//2):
            m=L+q
            if m>25:
                pairs.add((m,L))
    for m,L in sorted(pairs):
        verify(m,L,policy(m,L))
    print('New policy certificates:',len(pairs))
    # Distinct analytic extremizers, avoiding pairs above.
    for L in range(48,81):
        m=L+1
        verify(m,L,[R(0)]+[1+R(min(i,m-i),L-1) for i in range(1,m)]+[R(0)])
    print('Closed-form extremizers: 33')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError("Run without -O")
    check()
