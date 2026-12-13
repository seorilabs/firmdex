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
