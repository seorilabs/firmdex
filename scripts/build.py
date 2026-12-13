import duckdb,json,re,unicodedata,collections,math,bisect,shutil
from pathlib import Path
from rules import estimate,public_name
db=duckdb.connect(config={'threads':4,'memory_limit':'3GB'})
files=Path('.cache/files').read_text().splitlines()
assert len(files)==13
out=Path('.cache/atlas')
if out.exists():shutil.rmtree(out)
out.mkdir()
def write(key,data):
    (out/(key+'.json')).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
months=[]
for i,path in enumerate(files):
    db.execute(f"""create or replace temp table raw as select * from read_csv('{path}',all_varchar=true,header=true,strict_mode=false,nullstr='__NULL__')""")
    (month,),=db.execute('select distinct 자료생성년월 from raw').fetchall()
    print(month,flush=True)
    if months:
        def num(s):return int(s[:4])*12+int(s[-2:])
        assert num(months[-1])-num(month)==1
    months.append(month)
    db.execute(f"""create temp table t{i} as
    select left(sha256(to_json([사업장명,사업자등록번호,사업장지번상세주소,사업장도로명상세주소,고객법정동주소코드,적용일자,"사업장형태구분코드 1 법인 2 개인"])),24) id,
    가입자수::integer n {', 사업장명 nm, 사업장지번상세주소 addr, 사업장업종코드명 industry, 당월고지금액::bigint amount' if not i else ''}
    from raw where "사업장가입상태코드 1 등록 2 탈퇴"='1' and 적용일자<>'' and 고객법정동주소코드<>''
    qualify count(*) over(partition by id)=1""")
    count=db.execute(f'select count(*) from t{i}').fetchone()[0]
    raw_count=db.execute('select count(*) from raw where "사업장가입상태코드 1 등록 2 탈퇴"=1').fetchone()[0]
    assert count>400000 and count>raw_count*.99
    if i==0:current=count
    if i==1:assert current>=count*.9
groups=['게임','소프트웨어|정보|컴퓨터|통신|프로그래밍','금융|보험|은행|투자|증권','의약|병원|의원|의료|약국|바이오','교육|학원|학교','제조|가공|생산','건설|공사|건축|부동산','운송|운수|물류|운수|화물','판매|도매|소매|유통','음식|식당|숙박|커피|한식','문화|예술|공연|영화|스포츠']
labels='게임 IT 금융 의료 교육 제조 건설 운송 유통 외식 문화 기타'.split()
def classify(s):return next((i for i,g in enumerate(groups) if re.search(g,s)),11)
def normalize(s):return re.sub(r'주식회사|\(주\)|유한회사|\(유\)|[^가-힣a-z0-9]','',unicodedata.normalize('NFKC',s).lower())
regions=set()
rows=[]
peer=collections.defaultdict(list)
hidden=set(json.loads(Path('scripts/exclude.json').read_text()))
for k,name,addr,ind,n,p in db.execute('select id,nm,addr,industry,n,amount from t0 order by id').fetchall():
    if k in hidden or not public_name(name) or not normalize(name):continue
    area=addr.split()
    region=area[0] if area else '미상'
    city=area[1] if len(area)>1 and area[1].endswith(('시','군','구')) else ''
    regions.add(region)
    pay=estimate(months[0],n,p)
    group=classify(ind)
    cap=bool(pay and pay>=math.ceil((659 if months[0]>='2026-07' else 637)*.012*.95*10))
    bucket=bisect.bisect_right([10,30,100,300,1000],n)
    if pay and not cap:peer[group,bucket].append(pay)
    rows.append(([k,name,region,city,group,n if n>=10 else 0,pay,cap],ind,bucket))
for vals in peer.values():vals.sort()
db.execute('create table hist as select id,'+','.join(f't{i}.n h{i}' for i in range(1,13))+' from t0 '+' '.join(f'left join t{i} using(id)' for i in range(1,13)))
history=dict(db.execute('select id,['+','.join(f'h{i}' for i in range(1,13))+'] from hist').fetchall())
regions=sorted(regions)
print(len(rows),regions,flush=True)
details=collections.defaultdict(dict)
search=collections.defaultdict(list)
browse=[]
for row,ind,bucket in rows:
    k,name,region,city,g,n,pay,cap=row
    row[2]=regions.index(region)
    vals=peer[g,bucket]
    rank=max(1,math.ceil((len(vals)-bisect.bisect_left(vals,pay))*100/len(vals))) if pay and not cap and len(vals)>=30 else None
    hist=[v if v and v>=10 else None for v in history[k]] if n else []
    details[k[:3]][k]=[row,ind,hist,rank,len(vals)]
    browse.append(row)
    s=normalize(name)
    for b in {(ord(s[i])*31+ord(s[i+1]))%2048 for i in range(len(s)-1)}:
        search[b].append(row)
for k,v in details.items():write('d'+k,v)
for k in range(2048):write('s'+str(k),search[k])
for i in range(0,len(rows),2000):write('b'+str(i//2000),browse[i:i+2000])
write('meta',dict(months=months,regions=regions,labels=labels,total=len(rows),featured=[r for r in browse if r[6] and 70<=r[5]<=3000 and len(r[1])<=14][:120]))
size=sum(p.stat().st_size for p in out.iterdir())
print(size)
assert size<680000000
target=Path('static/data')
target.parent.mkdir(parents=True,exist_ok=True)
if target.exists():shutil.rmtree(target)
out.rename(target)
