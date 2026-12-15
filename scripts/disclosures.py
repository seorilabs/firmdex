"""Check the reviewed 2025 annual figures against DART. Amounts in KRW millions."""
import html,json,re,ssl,time,certifi
from pathlib import Path
from urllib.request import urlopen

def get(url,params=None):
    for attempt in range(3):
        try:
            with urlopen(url,params.encode() if params else None,context=ssl.create_default_context(cafile=certifi.where()),timeout=30) as response:
                return response.read().decode()
        except OSError:
            if attempt==2:raise
            time.sleep(3)

def section(main,name):
    fragment=main.split(name+'";',1)[1][:520]
    info=dict(re.findall(r"\['(\w+)'\] = \"([^\"]+)\"",fragment))
    query='&'.join(k+'='+info[k] for k in ['rcpNo','dcmNo','eleId','offset','length','dtd'])
    page=get('https://dart.fss.or.kr/report/viewer.do?'+query)
    return ' '.join(html.unescape(re.sub('<[^>]+>',' ',page)).split())

def check(f):
    query='pageIndex=1&recordCountPerPage=100&sortStdr=crp&sortOrdr=asc&selectYear=2025&reportCode=11011&gubun=B&corpTypeAll=1&corpType=P&textCrpCik='+f['id']
    index=get('https://opendart.fss.or.kr/disclosureinfo/biz/list.do',query)
    ids=set(re.findall(r'id="r_(\d+)"',index))
    if ids!={f['receipt']} or f['name']+' 기업개황' not in index or '2025-12-31' not in index:
        raise ValueError(f['name']+' 공시 변경 또는 조회 실패')
    main=get('https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+f['receipt'])
    finance=section(main,'요약재무정보')
    staff=section(main,'임원 및 직원 등의 현황')
    assert '연결' in finance[:65] and '백만원' in finance[:65]
    for pattern,field in [('매출액|영업수익','sales'),('영업이익','profit')]:
        value=re.search('(?:'+pattern+r')(?:\(손실\))? ([\d,]+)',finance)[1]
        assert value==format(f[field],','), f['name']+field
    unit=staff.split('기간의 정함이 없는')[0][-160:]
    assert '2025년 12월 31일' in unit and '백만원' in unit
    total=re.search(r'합 계 [\d,]+ [\d,-]+ [\d,]+ [\d,-]+ ([\d,]+) (.+?) [\d,]+ (\d+) ',staff)
    assert total.groups()==(format(f['employees'],','),f['years'],str(f['salary'])),f['name']
    print(f['name'],f['receipt'],'OK')

if __name__=='__main__':
    from annual_web import reports
    active = {r['receipt'] for r in reports()}
    for item in json.loads(Path('src/reports.json').read_text()):
        if item['receipt'] in active:
            check(item)
