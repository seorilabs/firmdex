import json,re,ssl,certifi,time
from urllib.request import urlopen
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

base='https://www.data.go.kr/'
def get(url):
    for attempt in range(3):
        try:
            with urlopen(base+url,context=ssl.create_default_context(cafile=certifi.where()),timeout=120) as r:
                return r.read()
        except OSError:
            if attempt==2:raise
            time.sleep(3*(attempt+1))
latest=re.search(r"fn_fileDataDown\('15083277', '(uddi:[\w-]+)'",get('data/15083277/fileData.do').decode())[1]
args='?publicDataPk=15083277&publicDataDetailPk='
history=get('tcs/dss/selectHistAndCsvData.do'+args+latest).decode()
keys=list(dict.fromkeys([latest]+re.findall('data-public-pk="(uddi:[\\w-]+)"',history)))[:13]
assert len(keys)==13
cache=Path('.cache')
cache.mkdir(exist_ok=True)
def fetch(k):
    path=cache/(k[5:]+'.csv')
    if not path.exists():
        meta=json.loads(get('tcs/dss/selectFileDataDownload.do'+args+k+'&atchFileId=&fileDetailSn=1&publicDataTyCode=PR0051'))
        data=get('cmm/cmm/fileDownload.do?atchFileId='+meta['atchFileId']+'&fileDetailSn=1').decode('cp949')
        assert data.startswith('자료생성년월') and data.count('\n')>400000
        path.write_text(data)
    with path.open() as f:
        print(next(f).strip()[:12],next(f)[:7],flush=True)
    return str(path)
with ThreadPoolExecutor(2) as pool:
    (cache/'files').write_text('\n'.join(pool.map(fetch,keys)))
