# Firmdex 기업도감

공공데이터로 대한민국 사업장을 탐색하고 비교하는 웹사이트입니다.

## 로컬 실행

Node.js 24 및 Python 3.14에서 아래 순서로 실행한다. 다운로드와 가공에는 약 4GB의 여유 디스크가 필요하다.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/test_data.py
.venv/bin/python scripts/download.py
.venv/bin/python scripts/build.py
npm ci
npm run build
npm run dev
```

[국민연금공단 가입 사업장 내역](https://www.data.go.kr/data/15083277/fileData.do)의 월별 공개 CSV를 이용한다. 원본과 인증 파일은 저장소에 올리지 않는다. 정정이 필요한 사업장은 검토 후 공개 ID를 scripts/exclude.json에 넣고 다시 생성한다. 업종은 공개 업종명을 이용한 분류이고 사업장 간 법인 동일성을 보증하지 않는다.

## 공개 절차

Atlas가 13개월을 가공하고 독립 Chromium 검사로 정적 빌드를 검증한다. main 병합, 수동 실행, 매월 20일 이후 예약 실행에서 배포 파일을 만들고, Atlas가 성공하면 Pages가 그 파일을 바로 배포한다. 검수 근거 파일과 릴리스는 필요 없다. 이는 중앙 계약 `webDeployException`에 등록된 예외다. 병합이 곧 공개이므로 설계에 적은 검수는 병합 전에 마친다. 실패하면 이전 게시본을 유지한다. 공공데이터 서버의 시간 초과로 실패했으면 Atlas를 `main`에서 다시 실행한다. 원복은 변경을 되돌리는 PR을 병합해 다시 게시한다.

## 순위와 기업 공시

지역별 가입자 수는 구 강원과 전북 명칭을 합산한다. 각 순위는 공개용 상세 파일에서만 생성하며 30곳 미만은 표시하지 않는다. 검색과 상세의 기업 공시 카드는 국민연금 사업장과 독립적이다. src/reports.json은 2025년 사업보고서 기준이며 금액은 백만원 단위다. scripts/disclosures.py는 각 기업의 OpenDART 직원 현황 접수번호와 원문 합계, 단위, 연결 재무 수치를 검사한다. 정정이 감지되면 원문과 주석을 재검토하고 변경한 뒤 재배포한다.

공시 페이지의 중앙값, 순위와 비슷한 기업은 `src/lib/server/peers.js`가 같은 사업연도 공시가 30곳 이상일 때만 만든다. PR의 Atlas는 기본 공시 4곳으로 빌드해 이 구역이 나오지 않는다. 고칠 때는 공개 사이트의 `/data/annual.json`을 `static/data/`에 내려받아 로컬에서 빌드하고 확인한다. 다른 화면에서 인사이트로 가는 링크는 `/insights/#id=…`처럼 쓴다. `?`를 쓰면 검색엔진에 중복 주소가 생겨 빌드 검사가 실패한다.

## 광고 운영 조건

GitHub Pages에서의 수익화 적합성, 루트 사이트 승인, 개인정보 및 적용 지역별 동의 요건, 자동 광고 비활성화와 수동 광고 단위를 확인하기 전에는 ADSENSE_APPROVED를 설정하지 않는다. 승인 후 GitHub Actions 변수 ADSENSE_CLIENT와 ADSENSE_SLOT에 공개 게시자 ID와 단위 번호를 설정하고 ADSENSE_APPROVED를 true로 지정해 재빌드한다. 중단 시 승인 변수를 제거하고 수동으로 다시 배포한다. 수집과 비교, 검색에는 광고를 삽입하지 않는다.

광고 동의 검사는 공개하지 않는 로컬 개발 서버에서만 수행한다. VITE_ADSENSE_APPROVED=true, VITE_ADSENSE_CLIENT=ca-pub-0000000000000000, VITE_ADSENSE_SLOT=0000000000으로 npm run dev -- --port 4124를 실행하고 node scripts/ad-consent.mjs로 외부 요청을 가로채 동의 전후를 검사한다.

### 사업보고서 자동 갱신

최초 배포 전 저장소 관리자가 `gh release create annual-data --target main --prerelease --latest=false --title '기업도감 검증 공시 데이터' --notes '복원 검증을 통과한 공시 요약'`을 한 번 실행한다. 일반 웹 릴리스와 분리해 유지한다. 첫 배포는 복원한 파일의 SHA-256을 지정한다. 기존 공개본이 없으면 최초 검증한 해시만 허용한다.

수집기는 매일 한국시간 03시에 신규 접수와 과거 자료를 처리한다. `dart stopped`가 기록되면 해당 회차 공시 게시를 건너뛰고 기존 집계만 갱신한다. 한도 소진 외의 오류는 백업을 마친 뒤 작업 실패로 표시한다. 재개 시 처리 대기 건부터 이어간다. 장애 시 수집기에서 공시 전용 볼륨과 마운트를 함께 해제하고 Atlas에서 마지막 정상 공개본의 해시로 재검증한다. 공개본보다 기업이 줄어들면 철회 내역을 확인해야 한다. 백업과 이전 데이터 파일은 유지한다.

## 인사이트 갱신

`npm run build`는 기존 공개 공시와 국민연금 상세에서 `insights.json`, `growth.json`을 생성한다. 공시 API를 웹 브라우저에서 호출하지 않는다. `scripts/finance.json`은 공시 접수번호별 공개 업종 두 자리와 원 단위 대표·별도 매출 및 영업이익만 담는다. 새 공시와 정정본은 기존 번호의 보강 자료를 재사용하지 않는다. 미대조 공시는 기존 검증된 백만원 단위, 업종 미분류로 표시한다.

공시 추가 후 비공개 수집 환경에서 `python scripts/collect_finance.py <OpenDART 인증 파일 경로> <새 검토 파일 경로>`를 실행한다. 기업당 기업개황과 주요 계정 각 1회가 필요하다. 누락, 한도 또는 불일치가 있으면 새 파일을 발행하지 않는다. 기존 파일과 건수·범위·차액을 대조한 뒤 검토한 공개 수치만 PR로 갱신한다.

출처 연결은 `python scripts/insight_sources.py <비공개 입력 JSON 경로> <새 집계 경로>`로 별도 수행한다. 원본은 저장소 밖에 둔다. 입력과 경계 사례는 scripts/test_insights.py에 있다.

- 금융위 기업개요의 정규화 행을 outline에, 공정위 지정 기업집단 소속회사 조회의 동일 지정일 XML을 ftc 항목의 pages에 순서대로 제공한다. asof는 지정일이다. 급여 산정 평균 인원이 검증된 접수번호에만 averageHeadcounts를 채운다. 계열회사 관계만으로 집단명을 만들지 않는다.
- 사업자 상태는 국세청 상태 이력 states와 기간 쌍 periods로 산출한다. 법인은 별도 등기 근거로 검증된 observations만 받는다. 생존율은 관측 시작 시 존속한 집단 기준이다. 창업 이후의 전체 생존율로 해석하지 않는다.
- sites에는 양 시점에 공식 주소와 전체 번호를 대조한 사업장만 제공한다. 국민연금 부분 번호만으로는 대상이 될 수 없다.
- 공개 필드와 출처 표본을 검토한 집계만 scripts/verified-aggregates.json으로 반영한다. 고유번호 원본과 주소는 넣지 않는다. 표본과 기간이 달라지면 재검증한다. 게시 전 빌드·검수와 웹 배포는 기존 절차를 따른다.
