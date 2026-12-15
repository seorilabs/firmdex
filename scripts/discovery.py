from collections import defaultdict
from heapq import nsmallest
import json
from statistics import median

def region(name):
    return {'강원도':'강원특별자치도','전라북도':'전북특별자치도'}.get(name,name)

def metrics(count,pay,cap,prior):
    if count<10:
        return None,None,None,None
    growth=round((count-prior)*1000/prior) if count>=30 and prior and prior>=30 else None
    return count,growth,None if cap else pay,count-prior if growth is not None else None

def distribution(values):
    if len(values)<30:
        return None
    bins=[0]*8
    for pay,_,_ in values:
        bins[min(pay//10,7)]+=1
    return dict(median=median(v for v,_,_ in values),bins=bins)

def board(values, ascending=False):
    top=nsmallest(11,values,key=lambda x:(x[0] if ascending else -x[0],x[1])) if len(values)>=30 else []
    rows=[]
    for i,(value,key,name) in enumerate(top[:10]):
        if not i or value!=top[i-1][0]:
            rank=i+1
        rows.append([rank,value,key,name])
    tied=0
    if len(top)>10 and top[10][0]==top[9][0]:
        tied=sum(v==top[9][0] for v,_,_ in values)
    return dict(count=len(values),rows=rows,tied=tied)

def generate(data,meta):
    regions=defaultdict(list)
    for i,name in enumerate(meta['regions']):
        if name!='미상':
            regions[region(name)].append(i)
    counts=defaultdict(int)
    tables=defaultdict(list)
    salaries=defaultdict(list)
    for path in sorted(data.glob('d*.json')):
        for key,(row,_,history,*_) in json.loads(path.read_text()).items():
            _,name,r,_,industry,count,pay,cap=row
            area=region(meta['regions'][r])
            counts[area]+=1
            if count>=10 and pay and not cap:
                salaries[pay].append(row)
            for i,value in enumerate(metrics(count,pay,cap,history[-1] if history else None)):
                if value is None:
                    continue
                entry=(value,key,name)
                for group in (industry,''):
                    tables['',group,i].append(entry)
                    if area!='미상':
                        tables[area,group,i].append(entry)
    assert sum(counts.values())==meta['total']
    # One file per rounded salary. Both directions keep ID order within ties.
    meta['salaries']=sorted(salaries)
    for pay,rows in salaries.items():
        rows.sort(key=lambda row:row[0])
        (data/f'pay-{pay}.json').write_text(json.dumps(rows,ensure_ascii=False,separators=(',',':')))
    comparisons={}
    for name,ids in [('',[])]+list(regions.items()):
        groups={}
        for group in ['',*range(len(meta['labels']))]:
            boards=[]
            for i in range(4):
                values=tables[name,group,i]
                boards.append([board(values),board(values,True)])
            stats=distribution(tables[name,group,2])
            groups[str(group)]=dict(boards=boards,stats=stats)
            if stats:
                comparisons.setdefault(name,{})[str(group)]=[stats['median'],len(tables[name,group,2])]
        suffix=str(ids[0]) if ids else 'all'
        (data/f'rank-{suffix}.json').write_text(json.dumps(groups,ensure_ascii=False))
    (data/'medians.json').write_text(json.dumps(comparisons,ensure_ascii=False))
    meta['areas']=[dict(name=name,ids=ids,count=counts[name]) for name,ids in regions.items()]
    (data/'meta.json').write_text(json.dumps(meta,ensure_ascii=False))

if __name__=='__main__':
    from pathlib import Path
    data=Path('static/data')
    generate(data,json.loads((data/'meta.json').read_text()))
