# 의료기기 UDI 추적 및 리콜 대응 시스템

가상의 의료기기·기관 데이터를 사용하는 포트폴리오용 실행 가능한 Django MVP입니다. 환자정보나 개인정보를 저장하도록 설계하지 않았으며 실제 규제 준수나 법적 전자서명을 자동 보장하지 않습니다.

## 주요 기능

- UDI-DI, LOT, 시리얼, 출고처 통합 추적과 역추적
- 조건형 리콜 범위 및 트랜잭션 기반 대상 자동 생성
- DRAFT → REVIEW → APPROVED → IN_PROGRESS → COMPLETED → CLOSED 상태 검증
- 회수량 서버 계산, 고객기관별 조치, 효과성 점검
- 작성자/승인자 분리, 불변 감사 로그, 역할별 REST API
- Bootstrap/Chart.js 대시보드, Swagger, UTF-8-SIG CSV 가져오기
- UUID 첨부파일 저장, 확장자/크기/다운로드 권한 검증
- DOCX/PDF 보고서와 최종 검토 경고문
- PostgreSQL 동시성 테스트, Redis/Celery, Docker Compose, GitHub Actions

## 실행

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec web python manage.py seed_demo
```

브라우저: `http://localhost:8000`, Swagger: `http://localhost:8000/api/docs/`

로컬 실행은 Python 3.12 환경에서 `pip install -e ".[dev]"`, `python manage.py migrate`, `python manage.py seed_demo`, `python manage.py runserver` 순서입니다. 테스트는 `pytest`로 실행합니다.

## 샘플 계정

모든 비밀번호는 `DemoPass!2026`입니다: `staff`(STAFF), `raqa`(RA_QA), `admin`(ADMIN). 운영 배포 전에 반드시 삭제하거나 비밀번호를 변경하십시오.

## 구조와 역할

`apps/accounts` 사용자·역할, `devices` 기기/UDI/LOT/시리얼/CSV, `organizations` 출고처, `shipments` 출고 추적, `recalls` 범위/대상/조치/승인, `audits` 감사, `reports` DOCX/PDF, `config` 환경·API·Celery, `templates` 화면, `tests` 회귀 및 PostgreSQL 동시성 테스트입니다. 사용자 CRUD와 전체 감사 로그 화면은 Django admin에서 ADMIN만 사용합니다.

## API

`/api/devices/`, `/api/lots/`, `/api/serials/`, `/api/shipments/`, `/api/recalls/`, `/api/actions/`가 검색·필터·정렬·페이지네이션을 제공합니다. 세션 또는 Basic 인증이 필요합니다.

## 운영 환경 과제와 한계

- TLS, 보안 쿠키, HSTS, 비밀관리 서비스, S3형 비공개 저장소, 백업/복구, 모니터링을 운영 인프라에서 구성해야 합니다.
- 파일 확장자와 크기는 검증하지만 실제 악성코드 검사는 ClamAV 등의 별도 격리 인프라가 필요합니다.
- 개인정보·환자정보를 입력하지 않도록 조직 정책과 교육이 필요합니다.
- 보고서는 담당자 최종 검토가 필요하며 규제 제출 적합성, 전자서명, 법적 준수를 보증하지 않습니다.
- PostgreSQL 동시성 테스트는 SQLite에서는 skip되며 CI의 PostgreSQL 서비스에서 수행됩니다.

