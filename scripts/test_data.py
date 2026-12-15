from rules import estimate, public_name
assert estimate('2025-12',10,4500000)==60
assert estimate('2026-01',10,4750000)==60
assert estimate('2026-06',10,6100000)==None
assert estimate('2026-07',10,6100000)==77
assert estimate('2026-07',9,4200000)==None
assert estimate('2026-07',0,0)==None
assert not public_name('회사 010-1234-1234')

from discovery import board, metrics, region, distribution
assert region('강원도')==region('강원특별자치도')
assert region('전라북도')==region('전북특별자치도')
assert metrics(9,30,False,30)==(None,None,None,None)
assert metrics(30,75,True,30)==(30,0,None,0)
assert metrics(29,40,False,30)==(29,None,40,None)
assert metrics(60,None,False,30)==(60,1000,None,30)
assert metrics(30,40,False,None)==(30,None,40,None)
assert metrics(30,40,False,29)==(30,None,40,None)
same=[(75,str(i),'기업',i+10) for i in range(101)]
assert not board(same[:29])['rows']
for ascending in (True,False):
    tied=board(same,ascending)
    assert len(tied['rows'])==100 and tied['tied']==101 and tied['omitted']==1
    assert [r[2] for r in tied['rows']]==[str(i) for i in range(100,0,-1)]
    assert all(r[0]==1 for r in tied['rows'])
assert not board(same[:100])['tied']
assert [r[0] for r in board([(80,'a','a',20)] + same[:29])['rows']]==[1]+[2]*29
assert metrics(30,40,False,60)==(30,-500,40,-30)
assert board([(-1,'z','x',120)]+same, True)['rows'][0][1]==-1
assert not distribution(same[:29])
assert distribution([(v,str(v),'',20) for v in range(5,35)])==dict(median=19.5,bins=[5,10,10,5,0,0,0,0])
from discovery import size_band
assert [size_band(n) for n in [29,30,299,300,999,1000]]==[None,30,30,300,300,1000]
