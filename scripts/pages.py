import json,os
from html import escape
from pathlib import Path
base=os.getenv('VITE_PREFIX','')
build=Path('build')
data=build/'data'
meta=json.loads((data/'meta.json').read_text())
from discovery import generate
generate(data,meta)
google=Path('src/app.html').read_text().split('<!-- google-start -->')[1].split('<!-- google-end -->')[0]
def page(path,title,html):
    dest=build/'explore'/path
    dest.mkdir(parents=True,exist_ok=True)
    (dest/'index.html').write_text(f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{google}<title>{title} · 기업도감</title><style>body{{background:#f5faf8;color:#142c39;font:17px/1.65 system-ui;max-width:800px;margin:5% auto;padding:20px}}a{{display:inline-block;color:#096655;background:white;border-radius:12px;margin:4px;padding:12px;text-decoration:none}}</style></head><body>
<a href="{base}/">기업도감 홈</a><h1>{title}</h1>{html}<p>국민연금공단 {meta['months'][0]} 기준</p></body></html>""")
rows=[]
for p in sorted(data.glob('b*.json')):
    rows.extend(json.loads(p.read_text()))
assert len(rows)==meta['total']
assert len(meta["featured"])==120
links=''
for key,field,title in [('g',4,'업종별'),('r',2,'지역별')]:
    links+=f'<h2>{title}</h2>'
    for i,label in enumerate(meta['labels' if key=='g' else 'regions']):
        slug=f'{key}{i}'
        subset=[a for a in rows if a[field]==i]
        links+=f'<a href="{slug}/">{label}</a>'
        sample=''.join(f'<a href="{base}/company/?id={a[0]}">{escape(a[1])}</a>' for a in subset[:24])
        page(slug,label+' 사업장',f'<p>도감에 등록된 사업장 {len(subset):,}곳</p>{sample}<p><a href="{base}/search/?{key}={i}">전체 탐색</a></p>')
page('','지역 및 업종 색인',links)
assert sum(f.stat().st_size for f in build.rglob('*') if f.is_file())<700000000
# 월중 정정도 감지한다. 생성 시각과 파일 시스템 순서에 의존하지 않는다.
import hashlib
digest=hashlib.sha256()
for file in sorted(data.glob('*.json')):
    digest.update(file.name.encode())
    digest.update(hashlib.sha256(file.read_bytes()).digest())
(build/'dataset.sha256').write_text(digest.hexdigest()+'\n')
