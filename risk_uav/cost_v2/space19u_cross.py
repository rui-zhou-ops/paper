"""Alternative exact check on development data. No solver call."""
from fractions import Fraction as F
from math import isqrt
from space19i_cross import rows
from space19l_dev import feed,Path,sys,json,sha256

S = 10**30
D = 10**42
EPS = F(1,1000)


def norm(z):
    return F(1+isqrt(sum(t*t for t in z)*D*D//1),D)


def prod(A,X):
    return [sum(v*X[i][a] for i,v in A.items()) for a in [0,1]]


def assess(y,h,cert,case):
    a,z = min(cert['S']),max(cert['S'])
    w = z-a+1
    assert case['w']==w
    R = list(rows(w,h[a:z]))
    Y = [[F(x)-F(q) for x,q in zip(v,y[a])] for v in y[a:z+1]]
    active = set(cert['act'])-set(range(w))
    # This simplification is asserted for the actual sample, not assumed by generation.
    assert all(2*w-1<=i<3*w-3 for i in active)
    sets = [sorted(j for j in active if a<=min(R[j][0]) and max(R[j][0])<a+w-1)
            for a in (0,1)]
    assert sorted(sets)==[p['rows'] for p in case['parts']]
    assert case['J']['K']==case['I']['K']==[0,1]
    el,eh = F(case['el'],S),F(case['eh'],S)
    assert el**2<=F(cert['Z'][2*w]-cert['radius'],10**36)
    assert eh**2>=F(cert['Z'][2*w]+cert['radius'],10**36)
    bounds = []
    speeds = True
    for p in case['parts']:
        X = {int(i):[F(t*p['shrink'],S*S) for t in v] for i,v in p['P'].items()}
        for i in range(w):
            X.setdefault(i,Y[i])
        g = [[F(0),F(0)] for _ in Y]
        penalty = 0
        for j,v in zip(p['rows'],p['W'],strict=True):
            B,c,scale = R[j]
            # R has physical acceleration units. Its rescaling is dt_left * dt_right / 2.
            assert sum(t*t for t in prod(B,X))<=c*c
            penalty += c*scale*norm(v)
            for i,q in B.items():
                for d in (0,1):
                    g[i][d] += q*scale*v[d]
        num = sum(s*t for i,r in enumerate(g) for s,t in zip(r,Y[i]))-penalty
        lo = max(0,num/sum(map(norm,g)))
        hi = min(eh,max(norm([v-q for v,q in zip(x,Y[i])]) for i,x in X.items()))
        assert lo<=hi and hi*S>=p['lo'] and lo*S<=p['hi']
        bounds.append((lo,hi))
        # Secondary diagnostic: feasibility for speed rows in both clipped windows.
        for start,A in enumerate(sets):
            if A==p['rows']:
                for j in range(w+start,w+start+w-2):
                    B,c,_ = R[j]
                    speeds &= sum(t*t for t in prod(B,X))<=c*c
    l,r = map(max,zip(*bounds))
    status = 'pass' if eh-l<EPS else 'exclude' if el-r>=EPS else 'open'
    assert case['I']['status']==case['J']['status']==status
    return dict(path=case['path'],status=status,speeds=speeds)


def run(root,dest):
    buf = (dest/'private.json').read_bytes()
    assert sha256(buf).hexdigest()==json.loads((dest/'lock.json').read_text())['sha256']
    data = {r['path']:r for r in json.loads(buf)}
    assert len(data)==568
    out = []
    for p,s,y,h,c in feed(root):
        if c['S'] and max(c['S'])-min(c['S'])>=3:
            rec = data.pop(p)
            assert rec['site']==s
            out.append(assess(y,h,c,rec))
    assert not data
    with (dest/'cross.json').open('x') as f:
        json.dump(out,f)
    print('cross-checked',len(out),'both with speed',sum(o['speeds'] for o in out))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run(*map(Path,sys.argv[1:]))
