"""Post-seal comparisons on original keys only. Write aggregates only."""
from space19m_report import joined, opened, save, Path, sys, json
from collections import Counter

S = 10**30
NM = S//10**9
EPS = S//1000


def report(root,src,dest):
    U,lock = opened(src)
    T,_ = opened(root/'space19t/private/run1')
    M,_ = joined(root,root/'space19m/private/run1')
    M = {r['path']:r for r in M}
    X = json.loads((src/'cross.json').read_text())
    assert len(U)==len(X)==len(T)==568 and len(M)==1141
    states = Counter()
    for u,t,x in zip(U,T,X,strict=True):
        assert u['path']==t['path']==x['path']
        m = M.pop(u['path'])
        assert u['site']==t['site']==m['site'] and u['w']==t['w']==m['w']
        assert u['J']==u['I'] and u['speed']==0 and not u['tied']
        assert (u['el'],u['eh'])==(t['el'],t['eh'])
        assert u['I']['status']==x['status'] and m['Inside']['full']
        assert t['lo']<=u['I']['hi'] and t['result'] in ('accept','exclude')
        assert u['I']['lo']==max(p['lo'] for p in u['parts'])
        assert u['I']['hi']==max(p['hi'] for p in u['parts'])
        states.update(p['status'] for p in u['parts'])
        c = t['result']=='accept'
        d = x['status']=='pass'
        ex = x['status']=='exclude'
        assert d==(u['eh']-u['I']['lo']<EPS)
        assert ex==(u['el']-u['I']['hi']>=EPS)
        inside = m['Inside']['W']<u['w']
        q = m['W']<u['w']
        assert c<=d<=inside<=q
        u.update(shift=c,free=d,excluded=ex,unresolved=not(ex or d),inside=inside,true=q,
                 gain=d and not c,row=inside and ex,outer=q and not inside,
                 hard=m['k']>3,bal=m['Xout']['W']<u['w'],speed_test=x['speeds'],
                 dense=len(set(j for p in u['parts'] for j in p['rows']))==u['w']-2,
                 loss=(max(0,u['el']-u['I']['hi']),u['eh']-u['I']['lo']),
                 incr=(max(0,u['I']['lo']-t['hi']),u['I']['hi']-t['lo']))
    assert not any(u['unresolved'] for u in U)
    labels = 'shift free excluded unresolved inside true gain row outer hard bal speed_test dense'.split()
    cats = dict(all=U,miss=[u for u in U if u['true'] and not u['shift']],
                hit=[u for u in U if u['shift']])
    for key in ('gain','row','outer','hard','dense','bal'):
        cats[key] = [u for u in U if u[key]]
    for site in ('08','09','10','13'):
        cats[site] = [u for u in U if u['site']==site]
    tab = [dict(group=name,n=len(G),**{k:sum(r[k] for r in G) for k in labels})
           for name,G in cats.items()]
    timing = [dict(input_ns=lock['input_ns'],trial_ns=lock['trial_ns'],
                   setup_ns=sum(u['times'][0] for u in U),solve_ns=sum(u['times'][1] for u in U),
                   verify_ns=sum(u['times'][2] for u in U),
                   max_width_pm=-(-max(u['I']['hi']-u['I']['lo'] for u in U)//(S//10**12)),
                   **states)]
    table = []
    for g in ('all','miss','gain','hit'):
        for measure in ('loss','incr'):
            G = cats[g]
            lo,hi = [sorted(u[measure][i] for u in G)[(len(G)-1)//2] for i in (0,1)]
            table.append(dict(group=g,n=len(G),measure=measure,lo_nm=lo//NM,hi_nm=-(-hi//NM)))
    dest.mkdir(exist_ok=False,parents=True)
    for name,items in [('groups',tab),('bounds',table),('diagnostic',timing)]:
        f = dest/(name+'.csv')
        save(f,items)
        print(f.read_text().strip())


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    report(*map(Path,sys.argv[1:]))
