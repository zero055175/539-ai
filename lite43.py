"""V43 descriptive serial-dependence audit; unchanged V41 sampling protocol."""
import random, math
from datetime import datetime,date,timedelta
from lite41 import ROOT,TZ,read,write,clean,sync
from lite42 import build as build42, PROBS

def serial_audit(rows, replicates=499):
    # Compare only adjacent records separated by one ordinary draw day.
    sets=[set(r['n']) for r in rows]; dates=[date.fromisoformat(r['d']) for r in rows]
    edges=[]
    for i in range(1,len(rows)):
        prev=dates[i]-timedelta(days=1)
        while prev.weekday()==6: prev-=timedelta(days=1)
        if dates[i].weekday()!=6 and dates[i-1]==prev: edges.append((i-1,i))
    n=len(edges)
    if n<30:return {'pairs':n,'status':'insufficient','skipped':max(0,len(rows)-1-n)}
    hist=[0]*6
    for i,j in edges:hist[len(sets[i]&sets[j])]+=1
    observed=sum(k*v for k,v in enumerate(hist))/n
    # Permutation preserves marginal and within-draw distributions; tests order exchangeability.
    rng=random.Random(43001); sims=[]; perm=list(range(len(rows)))
    for _ in range(replicates):
        rng.shuffle(perm);sims.append(sum(len(sets[perm[i]]&sets[perm[j]]) for i,j in edges)/n)
    center=sum(sims)/len(sims)
    # Two-sided doubled one-sided permutation tail; conservative with ties.
    p=min(1,2*min((1+sum(x>=observed-1e-12 for x in sims))/(replicates+1),(1+sum(x<=observed+1e-12 for x in sims))/(replicates+1)))
    return {'status':'exploratory','pairs':n,'skipped':len(rows)-1-n,'overlap_distribution':hist,'mean_overlap':observed,'fair_mean':25/39,'permutation_mean':center,'p':p,'replicates':replicates,'note':'探索性順序交換檢定；未校正反覆查看或其他檢定，不能證明可預測下一期。特殊開獎日未核對。'}

def zero_runs(samples):
    current=longest=0; scored=0; previous=None
    for r in sorted(samples,key=lambda r:r['date']):
        d=date.fromisoformat(r['date']); expected=d-timedelta(days=1)
        while expected.weekday()==6:expected-=timedelta(days=1)
        if previous!=expected:current=0
        hits=r.get('hits')
        if hits is None:current=0;previous=None;continue
        scored+=1;current=current+1 if hits==0 else 0;longest=max(longest,current);previous=d
    return {'scored':scored,'current_zero':current,'longest_zero':longest,'fair_two_zero':PROBS[0]**2,'note':'僅計算已核對且符合預設開獎日連續的樣本；缺期中斷。'}

def build(root=ROOT,now=None,sync_error=None):
    now=(now or datetime.now(TZ)).astimezone(TZ);q=build42(root,now,sync_error);h=read(root/'history.json',{'rows':[]});by,_,_=clean(h['rows'],now.date());rows=[{'d':d,'n':v} for d,v in sorted(by.items())];p=root/'lite43.json';old=read(p,{})
    audit=old.get('serial') if old.get('version')=='43.0' and old.get('data_sha256')==q['data_sha256'] else None
    q.update(version='43.0',serial=audit or serial_audit(rows),zero_runs=zero_runs(q['samples']));write(p,q);return q

if __name__=='__main__':
    err=None
    try:sync()
    except Exception as e:err=str(e);print('同步未完成，保留舊資料:',err)
    q=build(sync_error=err);print(q['message']);print('有效資料:',q['n'],'相鄰期對照:',q['serial']['pairs'])
