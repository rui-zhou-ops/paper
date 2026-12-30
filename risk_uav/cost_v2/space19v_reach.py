"""Post hoc interval implications only, from locked 19M/19U development results.
Usage: python -B -S space19v_reach.py ROOT   (parent of space19m and space19u).
No observation input, solver, identifiers or per-segment output.
"""
import hashlib
import json
import sys
from pathlib import Path
from collections import Counter


def load(root, tag, n):
    folder = root/('space19'+tag)/'private/run1'
    data = (folder/'private.json').read_bytes()
    assert hashlib.sha256(data).hexdigest() == json.loads((folder/'lock.json').read_bytes())['sha256']
    items = json.loads(data)
    assert {r['site'] for r in items} == {'08','09','10','13'}
    d = {r['path']:r for r in items}
    assert len(d) == len(items) == n
    return d


def bounds(rec):
    a,w,n = rec['left'],rec['w'],rec['n']
    b,r = a+w,w-1
    assert 0<=a<b<=n
    neg,pos = [],[]
    for key in ['B0','B1','B2','Inside','Xout']:
        obj=rec[key]
        off=a if key=='Inside' else 0
        if key!='Xout':
            assert obj['full']
            neg.extend((off+i,off+j) for i,j,_ in obj['proof'])
        i,j=obj['A'],obj['A']+obj['W']
        if j-i<=r:
            pos.append((i,j))
    assert pos and all(0<=i<j<=n for i,j in pos+neg)
    # A negative superwindow excludes its subwindows. A positive
    # subwindow certifies its superwindows. Uncovered starts remain open.
    possible,proved=[],[]
    for i in range(n-r+1):
        j=i+r
        reach=max(a-i,j-b,0)
        bad=any(l<=i and j<=u for l,u in neg)
        good=any(i<=l and u<=j for l,u in pos)
        assert not (bad and good)
        if not bad:
            possible.append(reach)
        if good:
            proved.append(reach)
    low,high=min(possible),min(proved)
    assert low<=high==min(max(a-l,u-b,0) for l,u in pos)
    # Second derivation. A failed interval excludes a closed interval
    # of starts. Greedily cover the expanded span at high-1.
    if high:
        left=max(0,a-high+1)
        right=min(n-r,b+high-1-r)
        cursor=left
        for l,u in sorted(neg):
            if l>cursor: break
            cursor=max(cursor,u-r+1)
        assert (cursor>right)==(low==high)
    else:
        assert low==0
    return low,high


def check(root):
    M,U=load(root,'m',1141),load(root,'u',568)
    assert {p for p,z in M.items() if z['w']>=4}==U.keys()
    counts=Counter()
    tab=Counter()
    for p,z in U.items():
        m=M[p]
        assert z['site']==m['site'] and m['w']==z['w']
        w=m['w']
        true=m['B1']['W']<w
        assert all(m[k]['full'] and m[k]['W']==m['B1']['W'] for k in ('B0','B1','B2'))
        free=z['I']['status']=='pass'
        assert z['I']['status'] in ('pass','exclude')
        inside=m['Inside']['W']<w
        bal=m['Xout']['W']<w
        assert free<=inside<=true and bal<=true
        counts.update(true=int(true),free=int(free),inside=int(inside),bal=int(bal),both=int(free and bal))
        if true and not free:
            l,h=bounds(m)
            assert (l==0)==(h==0)==inside
            counts.update(miss=1,recovered=int(bal),outer=int(not inside),
                          exact=int(l==h),outside_bal=int(not inside and bal))
            tab[l,h]+=1
    assert tuple(counts[x] for x in ('true','free','inside','bal','both','miss','recovered','outer'))==(87,82,83,77,75,5,2,4)
    print(' '.join(f'{k}={v}' for k,v in sorted(counts.items())))
    print('lower,upper,count')
    for (l,h),n in sorted(tab.items()):
        print(l,h,n,sep=',')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError("Run without -O")
    check(Path(sys.argv[1]))
