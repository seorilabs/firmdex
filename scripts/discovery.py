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
    for pay,*_ in values:
        bins[min(pay//10,7)]+=1
    return dict(median=median(row[0] for row in values),bins=bins)

def size_band(n):
    return next((limit for limit in (1000,300,30) if n>=limit),None)

def board(values, ascending=False):
    def order(row):
        value,key,_,count=row
        return (value if ascending else -value,-count,key)

    top=nsmallest(101,values,key=order) if len(values)>=30 else []
    rows=[]
    for i,(value,key,name,count) in enumerate(top[:100]):
        if not i or value!=top[i-1][0]:
            rank=i+1
        rows.append([rank,value,key,name,count])
    tied=0
    if len(top)>100 and top[100][0]==top[99][0]:
        tied=sum(row[0]==top[99][0] for row in values)
    omitted=tied-sum(r[1]==top[99][0] for r in rows) if tied else 0
    return dict(count=len(values),rows=rows,tied=tied,omitted=omitted)

def generate(data,meta):
    regions=defaultdict(list)
    for i,name in enumerate(meta['regions']):
        if name!='미상':
            regions[region(name)].append(i)
    counts=defaultdict(int)
    tables=defaultdict(list)
    salaries=defaultdict(list)
    growth=[]
    for path in sorted(data.glob('d*.json')):
        for key,(row,_,history,*_) in json.loads(path.read_text()).items():
            _,name,r,_,industry,count,pay,cap=row
            area=region(meta['regions'][r])
            counts[area]+=1
            if count>=10 and pay and not cap:
                salaries[pay].append(row)
            if count>=30 and pay and not cap and history and history[-1] and history[-1]>=30:
                growth.append([key,name,industry,count,pay*100,round((count-history[-1])*1000/history[-1])/10])
            band=size_band(count)
            for i,value in enumerate(metrics(count,pay,cap,history[-1] if history else None)):
                if value is None:
                    continue
                entry=(value,key,name,count)
                for size in (0,band) if band else (0,):
                    for group in (industry,''):
                        tables['',group,size,i].append(entry)
                        if area!='미상':
                            tables[area,group,size,i].append(entry)
    assert sum(counts.values())==meta['total']
    (data/'growth.json').write_text(json.dumps(dict(version=1,month=meta['months'][0],
        prior=meta['months'][-1],rows=growth,excluded=meta['total']-len(growth)),
        ensure_ascii=False,separators=(',',':')))
    # One file per rounded salary. Both directions keep ID order within ties.
    meta['salaries']=sorted(salaries)
    for pay,rows in salaries.items():
        rows.sort(key=lambda row:row[0])
        (data/f'pay-{pay}.json').write_text(json.dumps(rows,ensure_ascii=False,separators=(',',':')))
    comparisons={}
    for name,ids in [('',[])]+list(regions.items()):
        suffix=str(ids[0]) if ids else 'all'
        for group in ['',*range(len(meta['labels']))]:
            for size in (0,30,300,1000):
                boards=[]
                for i in range(4):
                    values=tables[name,group,size,i]
                    boards.append([board(values),board(values,True)])
                stats=distribution(tables[name,group,size,2])
                if stats:
                    comparisons.setdefault(size,{}).setdefault(name,{})[str(group)]=[
                        stats['median'],len(tables[name,group,size,2])]
                path=data/f"rank-{suffix}-{group if group!='' else 'all'}-{size}.json"
                path.write_text(json.dumps(dict(boards=boards,stats=stats),
                                           ensure_ascii=False,separators=(',',':')))
    (data/'medians.json').write_text(json.dumps(comparisons,ensure_ascii=False))
    meta['areas']=[dict(name=name,ids=ids,count=counts[name]) for name,ids in regions.items()]
    (data/'meta.json').write_text(json.dumps(meta,ensure_ascii=False))

if __name__=='__main__':
    from pathlib import Path
    data=Path('static/data')
    generate(data,json.loads((data/'meta.json').read_text()))
