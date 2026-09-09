# NARA-MGMT-Import-Data

"수입데이터" 블록 — 관세청 Open API로 와인·주류 수입 실적을 수집해 대시보드로 보여준다.

- Nblocks 허브 블록: **m11 (매니지먼트 레이어, 경영기획팀)**
- 개발서버: 프론트 <http://192.168.47.105:3001/> / 백엔드 `:8010`
- 접근 권한: 사원+

## 데이터 소스

관세청 **품목별 수출입실적 Open API**(`nitemtrade`)에서 HS코드별·국가별 월 수입실적을
2018년부터 받아온다(`backend/customs_api.py`).

- HS코드에 대구분/중구분(와인·스파클링·맥주 등) 분류를 붙여 tidy DataFrame으로 정규화
- 상위 코드(2205, 220300)로 하위를 묶어 조회하므로 중복 집계되는 하위 코드는 목록에서 제외
- 응답은 `.cache` 볼륨에 피클로 캐시 — 재수집은
  `python -c "import customs_api as C; C.fetch_all(force=True)"`
- 정기 갱신: `backend/scheduled_update.py`
- 원본 14컬럼 엑셀 추출: `python backend/export_db.py [출력.xlsx]` (캐시만 읽고 API 재호출 안 함)

## 구성

```
backend/     FastAPI — main.py, customs_api.py(수집), scheduled_update.py, export_db.py
frontend/    Next.js — 수입실적 대시보드
deploy/      deploy.py + ssh_helper.py (paramiko 수동 배포 스크립트)
docker-compose.yml   backend 8010:8000, frontend 3001:3000, cache 볼륨
```

## 실행

```bash
docker compose up -d --build
```

백엔드 `.env`에 관세청 API 키가 필요하다(실제 값은 로컬 전용 파일에만 — 커밋 금지).

## 배포

CI 없음 — 수동 스크립트:

```bash
pip install paramiko
export DEPLOY_HOST=192.168.47.105 DEPLOY_USER=root DEPLOY_PASSWORD='...'
python deploy/deploy.py
```

> 백엔드가 공개 포트(8010)로 열려 있는 건 의도된 것이다 — 허브가 m11의 iframe을
> `http://192.168.47.105:3001/`로 하드코딩해서, 경로 기반 nginx 설정이 허브 재배포마다
> 덮어써졌다(`docker-compose.yml` 주석 참고).

신규 서버 최초 1회(스크립트에 없음): MariaDB `import_data` 스키마 +
`import_data_app`/`import_data_ro` 계정 생성, `docker compose up -d --no-start` 후
`.cache` 볼륨 시딩.

## 참고

- 허브 구조: [`NARA-AI-Playground/docs/ARCHITECTURE.md`](https://github.com/1kmwine/NARA-AI-Playground/blob/main/docs/ARCHITECTURE.md)
- 디자인 시스템: 색상 하드코딩 금지 — 허브 `design-system/design-system.css` 토큰 확인
