from collections import defaultdict
from heapq import nsmallest
import json

def region(name):
    return {'강원도':'강원특별자치도','전라북도':'전북특별자치도'}.get(name,name)

def metrics(count,pay,cap,prior):
    if count<10:
        return None,None,None
    growth=round((count-prior)*1000/prior) if count>=30 and prior and prior>=30 else None
    return count,growth,None if cap else pay

def board(values):
    top=nsmallest(11,values,key=lambda x:(-x[0],x[1])) if len(values)>=30 else []
    rows=[]
    for i,(value,key,name) in enumerate(top[:10]):
        if not i or value!=top[i-1][0]:
            rank=i+1
        rows.append([rank,value,key,name])
    return dict(count=len(values),rows=rows,tied=len(top)>10 and top[10][0]==top[9][0])

def generate(data,meta):
    regions=defaultdict(list)
    for i,name in enumerate(meta['regions']):
        if name!='미상':
            regions[region(name)].append(i)
    counts=defaultdict(int)
    tables=defaultdict(list)
    for path in sorted(data.glob('d*.json')):
        for key,(row,_,history,*_) in json.loads(path.read_text()).items():
            _,name,r,_,industry,count,pay,cap=row
            area=region(meta['regions'][r])
            counts[area]+=1
            for i,value in enumerate(metrics(count,pay,cap,history[-1] if history else None)):
                if value is None:
                    continue
                entry=(value,key,name)
                for group in (industry,''):
                    tables['',group,i].append(entry)
                    if area!='미상':
                        tables[area,group,i].append(entry)
    assert sum(counts.values())==meta['total']
    for name,ids in [('',[])]+list(regions.items()):
        groups={}
        for group in ['',*range(len(meta['labels']))]:
            groups[str(group)]=[board(tables[name,group,i]) for i in range(3)]
        suffix=str(ids[0]) if ids else 'all'
        (data/f'rank-{suffix}.json').write_text(json.dumps(groups,ensure_ascii=False))
    meta['areas']=[dict(name=name,ids=ids,count=counts[name]) for name,ids in regions.items()]
    (data/'meta.json').write_text(json.dumps(meta,ensure_ascii=False))

if __name__=='__main__':
    from pathlib import Path
    data=Path('static/data')
    generate(data,json.loads((data/'meta.json').read_text()))
