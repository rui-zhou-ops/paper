"""Exact checks for Section S12. Run python -B -S space19s_check.py."""
from fractions import Fraction as F

V, A, H, D = 30, 8, F(1, 10), F(1, 100)
ETA = F(1, 1000)


def diff(x):
    return [b-a for a, b in zip(x, x[1:])]


def vel(t, x):
    return [v/h for v, h in zip(diff(x), diff(t))]


def transpose(t, b):
    """Sum the three actual entries of each velocity-change row."""
    g = [F(0)] * len(t)
    h = diff(t)
    for j, u in enumerate(b, 1):
        g[j-1] += u/h[j-1]
        g[j] -= u/h[j-1] + u/h[j]
        g[j+1] += u/h[j]
    return g


def mass(g):
    return sum(map(abs, g))


def dot(a, b):
    assert len(a) == len(b)
    return sum(u*v for u, v in zip(a, b))


def test_weights(k):
    for w in ([1]*k, [1]+[0]*(k-1), list(range(1, k+1)),
              [i % 2 for i in range(1, k+1)]):
        yield [F(x, sum(w)) for x in w]


def uniform_grid():
    t = [i*H for i in range(5)]
    x = [V*u for u in t]
    scores = []
    for e in (F(1, 1000), F(2, 1000)):
        z = [-D, -D+e, F(0), D-e, D]
        y = [u+v for u, v in zip(x, z)]
        assert vel(t, x) == [V]*4 and diff(vel(t, x)) == [0]*3
        assert min(diff(z)) > 0
        best = 0
        for i, j in [(0, 3), (1, 4), (0, 4)]:
            rad = (y[j]-y[i]-V*(t[j]-t[i]))/2
            off = (z[j]+z[i])/2
            assert max(abs(y[a]-x[a]-off) for a in range(i, j+1)) == rad
            if j-i == 3:
                best = max(best, rad)
            else:
                assert rad == D
        assert D-best == e/2 and ((D-best < ETA) == (e == ETA))
        row = []
        for w in test_weights(2):
            total = num = 0
            for j in range(-1, 4):
                b = [w[i-j]/2 if 0 <= i-j < 2 else F(0) for i in range(4)]
                total += mass(diff([F(0)]+b+[F(0)]))
                num += dot(b, diff(z))
            assert total == 1+F(3, 2)*mass(diff([0]+w+[0])) and num == D
            row.append(num/total)
        assert max(row) == F(4, 1000)
        scores.append(row)
    assert scores[0] == scores[1]


def dense(n, u):
    k = n-3
    t = [0, H, H*(1+u), H*(2+u)] + [
        H*(2+u+F(i, n-4)) for i in range(1, n-3)]
    h = diff(t)
    assert len(t) == n and min(h) > 0
    x = [4*(a-t[2])**2 for a in t]
    e = D*u
    z = [D, D-e, D-e] + [-D+2*D*F(i, n-4) for i in range(n-3)]
    y = [a+b for a, b in zip(x, z)]
    c = [A*(l+r)/2 for l, r in zip(h, h[1:])]
    assert diff(vel(t, x)) == c and max(map(abs, vel(t, y))) < V
    assert max(map(abs, y)) < F(1, 5)
    p = 2+u
    b = [min(a, p*(t[-1]-a)) for a in t[1:-1]]
    g = transpose(t, b)
    M = mass(g)
    assert min(b) > 0 and M == 2*(1+p)
    assert g == [1, 0, 0, -1-p]+[0]*(n-5)+[p]
    assert dot(g, y)-dot(b, c) == D*M
    d = e/(4+2*u)
    for start, stop, line in [(1, n, [d*(2*(a-t[3])/H-1) for a in t]),
                               (0, n-1, [d*(1-2*a/t[3]) for a in t])]:
        path = [a+b0 for a, b0 in zip(x, line)]
        assert diff(vel(t, path)) == c and max(map(abs, vel(t, path))) < V
        assert max(abs(y[j]-path[j]) for j in range(start, stop)) <= D-d
    # A second certificate on the right window. Use the full original grid.
    q = (t[3]-t[1])/(t[-1]-t[3])
    a = [min(s-t[1], q*(t[-1]-s)) for s in t[1:-1]]
    f = transpose(t, a)
    assert f[0] == 0 and min(a) == 0 and mass(f) > 0
    assert (dot(f, y)-dot(a, c))/mass(f) == D-d
    # Follow-up: all k available centers of one shift realize the right window.
    ratios = [aj/bj for aj, bj in zip(a[1:], b[1:])]
    assert len(ratios) == k and min(ratios) > 0
    weights = [r/sum(ratios) for r in ratios]
    one = [F(0)]+[w*bj for w, bj in zip(weights, b[1:])]
    test = transpose(t, one)
    assert (dot(test, y)-dot(one, c))/mass(test) == D-d
    incoming = sum(x0*(1/l+1/r) for x0, l, r in zip(b, h, h[1:]))
    lo = 2*(1+2/u-p)/(k*M)
    hi = 2*incoming/(k*M)
    assert 0 < lo <= hi and incoming-(1+2/u) <= 6*n*n
    for index, w in enumerate(test_weights(k)):
        totals = [F(0)]*n
        num = F(0)
        for j in range(2-k, n-1):
            bw = [a0*w[i-j] if 0 <= i-j < k else F(0)
                  for i, a0 in enumerate(b, 1)]
            a0 = transpose(t, bw)
            num += dot(a0, y)-dot(bw, c)
            totals = [m+abs(u0) for m, u0 in zip(totals, a0)]
        tv = mass(diff([0]+w+[0]))
        assert num == M*D and totals[1] == (1+1/u)*tv
        assert totals[2] >= (1/u-p)*tv
        delta = sum(totals)/M-1
        assert delta >= lo and (index or delta <= hi)
    return 1000*d, 1000*D/(1+hi), 1000*D/(1+lo)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    uniform_grid()
    print("Fixed grid: losses 1/2 and 1 mm. Both optimal scores 4 mm.")
    print("n  exponent  window loss (mm)  score interval (mm)")
    for size in (5, 6, 7, 10, 16, 32, 64):
        for power in (1, 2, 3):
            print(size, power, *dense(size, F(1, size**power)))
    print("OK: 2 fixed and 21 irregular cases, 4 weight probes per case.")
