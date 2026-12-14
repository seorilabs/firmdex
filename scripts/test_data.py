from rules import estimate, public_name
assert estimate('2025-12',10,4500000)==60
assert estimate('2026-01',10,4750000)==60
assert estimate('2026-06',10,6100000)==None
assert estimate('2026-07',10,6100000)==77
assert estimate('2026-07',9,4200000)==None
assert estimate('2026-07',0,0)==None
assert not public_name('회사 010-1234-1234')

from discovery import board, metrics, region
assert region('강원도')==region('강원특별자치도')
assert region('전라북도')==region('전북특별자치도')
assert metrics(9,30,False,30)==(None,None,None)
assert metrics(30,75,True,30)==(30,0,None)
assert metrics(29,40,False,30)==(29,None,40)
assert metrics(60,None,False,30)==(60,1000,None)
assert metrics(30,40,False,None)==(30,None,40)
assert metrics(30,40,False,29)==(30,None,40)
same=[(100,str(i),'이름') for i in range(30)]
assert not board(same[:29])['rows']
assert board(same)['tied']
assert [row[0] for row in board([(101,'x','x')]+same)['rows']]==[1]+[2]*9
