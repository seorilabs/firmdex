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

Atlas가 13개월을 가공하고 독립 Chromium 검사로 정적 빌드를 검증한다. 수동 실행 또는 매월 20일 이후 예약 실행에만 배포 파일을 만든다. Pages는 최신 릴리스의 승인 근거와 실행 SHA가 일치하고 중앙 검증을 통과하면 해당 실행 파일을 배포한다. 실패하면 이전 게시본을 유지한다. 원복은 직전 승인본의 근거와 해당 배포 파일을 확인하고 중앙 검증 후 다시 게시한다.

## 순위와 기업 공시

지역별 가입자 수는 구 강원과 전북 명칭을 합산한다. 각 순위는 공개용 상세 파일에서만 생성하며 30곳 미만은 표시하지 않는다. 검색과 상세의 기업 공시 카드는 국민연금 사업장과 독립적이다. src/reports.json은 2025년 사업보고서 기준이며 금액은 백만원 단위다. scripts/disclosures.py는 각 기업의 OpenDART 직원 현황 접수번호와 원문 합계, 단위, 연결 재무 수치를 검사한다. 정정이 감지되면 원문과 주석을 재검토하고 변경한 뒤 재배포한다.

## 광고 운영 조건

GitHub Pages에서의 수익화 적합성, 루트 사이트 승인, 개인정보 및 적용 지역별 동의 요건, 자동 광고 비활성화와 수동 광고 단위를 확인하기 전에는 ADSENSE_APPROVED를 설정하지 않는다. 승인 후 GitHub Actions 변수 ADSENSE_CLIENT와 ADSENSE_SLOT에 공개 게시자 ID와 단위 번호를 설정하고 ADSENSE_APPROVED를 true로 지정해 재빌드한다. 중단 시 승인 변수를 제거하고 수동으로 다시 배포한다. 수집과 비교, 검색에는 광고를 삽입하지 않는다.

광고 동의 검사는 공개하지 않는 로컬 개발 서버에서만 수행한다. VITE_ADSENSE_APPROVED=true, VITE_ADSENSE_CLIENT=ca-pub-0000000000000000, VITE_ADSENSE_SLOT=0000000000으로 npm run dev -- --port 4124를 실행하고 node scripts/ad-consent.mjs로 외부 요청을 가로채 동의 전후를 검사한다.

### 사업보고서 자동 갱신

최초 배포 전 저장소 관리자가 `gh release create annual-data --target main --prerelease --latest=false --title '기업도감 검증 공시 데이터' --notes '복원 검증을 통과한 공시 요약'`을 한 번 실행한다. 일반 웹 릴리스와 분리해 유지한다. 첫 배포는 복원한 파일의 SHA-256을 지정한다. 기존 공개본이 없으면 최초 검증한 해시만 허용한다.

수집기는 매일 한국시간 03시에 신규 접수와 과거 자료를 처리한다. `dart stopped`가 기록되면 해당 회차 공시 게시를 건너뛰고 기존 집계만 갱신한다. 한도 소진 외의 오류는 백업을 마친 뒤 작업 실패로 표시한다. 재개 시 처리 대기 건부터 이어간다. 장애 시 수집기에서 공시 전용 볼륨과 마운트를 함께 해제하고 Atlas에서 마지막 정상 공개본의 해시로 재검증한다. 공개본보다 기업이 줄어들면 철회 내역을 확인해야 한다. 백업과 이전 데이터 파일은 유지한다.
