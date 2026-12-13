from rules import estimate, public_name
assert estimate('2025-12',10,4500000)==60
assert estimate('2026-01',10,4750000)==60
assert estimate('2026-06',10,6100000)==None
assert estimate('2026-07',10,6100000)==77
assert estimate('2026-07',9,4200000)==None
assert estimate('2026-07',0,0)==None
assert not public_name('회사 010-1234-1234')
