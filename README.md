# 의료기기 UDI 추적 및 리콜 대응 시스템

의료기기의 UDI-DI, 생산 LOT, 시리얼 번호와 출고처를 추적하고, 결함 발생 시 리콜 대상 제품을 신속히 식별하여 회수 조치·효과성 점검·승인·규제 대응 보고서를 관리하는 포트폴리오용 웹 시스템입니다.

> 모든 의료기기, 제조사, 기관과 계정은 가상 데이터입니다. 개인정보와 환자정보를 저장하지 않으며 실제 규제 준수나 법적 전자서명을 자동 보장하지 않습니다. 생성된 보고서는 규제기관 제출 전 담당자의 최종 검토가 필요합니다.

## 기술 스택

- Python 3.12, Django 5, Django REST Framework
- PostgreSQL 16, Redis 7, Celery
- Bootstrap 5, Chart.js
- pytest, pytest-django
- drf-spectacular OpenAPI/Swagger
- python-docx, ReportLab
- Docker Compose, Gunicorn, WhiteNoise
- GitHub Actions, django-environ, django-axes

## 역할별 권한

| 역할 | 권한 |
|---|---|
| STAFF | 의료기기·출고 조회, 회수 결과 등록 |
| RA_QA | 리콜 생성, 범위 설정, 위험평가, 조치계획, 보고서 생성 |
| ADMIN | 사용자·권한 관리, 리콜 승인·종료, 전체 감사 로그 조회 |

- Django Groups와 사용자 역할 필드를 함께 사용합니다.
- API 읽기·쓰기별 역할 검증과 로그인 실패 5회 제한을 적용합니다.
- 비밀번호 최소 길이는 10자이며 Django 기본 유사성·상용·숫자 비밀번호 검사를 사용합니다.

## 구현 기능

### 의료기기와 생산정보

- 제조사, 제품명, 모델명, 품목코드와 제품 상태 관리
- UDI-DI 등록 및 데이터베이스 수준 중복 방지
- 제품별 LOT 번호, 제조일과 사용기한 관리
- LOT별 시리얼 번호 관리
- 제조사·모델, 제품·LOT, LOT·시리얼 조합에 `UniqueConstraint` 적용
- 사용기한이 제조일보다 빠른 데이터 차단

### 출고와 추적성

- 병원, 대리점 및 기타 고객기관 관리
- 출고번호, 출고일, 출고처, UDI, LOT, 시리얼과 수량 기록
- UDI와 LOT의 제품 불일치, LOT와 시리얼 불일치 차단
- 시리얼 제품의 출고 수량을 1로 검증
- UDI·LOT·시리얼·기관명을 이용한 통합 검색과 역추적
- 기관별 리콜 대상과 예상 회수량 조회

### 리콜 관리

- 제목, 사유, 위해도, 조치계획, 기한, 상태와 보고서 버전 관리
- 특정 UDI, LOT, 시리얼 범위, 제조일 범위, 출고처를 조합한 범위 설정
- 출고 항목 기준 `RecallTarget` 자동 생성
- `(Recall, ShipmentItem)` 유일 제약과 `get_or_create`를 통한 중복 방지
- 예상 회수량, 실제 회수량과 미회수량 서버 집계
- 중요 변경에 `transaction.atomic`과 `select_for_update` 적용

```text
DRAFT → REVIEW → APPROVED → IN_PROGRESS → COMPLETED → CLOSED
          └────→ DRAFT
```

정의되지 않은 상태 이동은 차단하며 `APPROVED`, `CLOSED` 전환에는 ADMIN 권한이 필요합니다.

### 회수 조치와 효과성 점검

- 기관별 연락일, 연락 방법, 담당자와 비고 기록
- 회수, 교환, 현장 수정, 폐기 및 미조치 상태 관리
- 회수 수량이 예상 수량을 초과하지 않도록 검증
- 완료일과 기한을 이용한 미조치·기한 초과 집계
- 표본 기관, 연락 성공, 조치 확인, 결과와 후속 조치 기록
- 응답률과 성공률 서버 계산

### 승인과 감사 로그

- 검토, 승인, 종료 승인 이력과 승인자·시각·의견 저장
- 작성자와 승인자가 같으면 승인 차단
- 생성, 수정, 삭제, 승인, 보고서 생성과 다운로드 기록
- 변경 전후 값을 JSON으로 저장
- 감사 로그 수정·삭제 차단

### 첨부파일 보안

- PDF, DOCX, XLSX, CSV, JPG, JPEG, PNG만 허용
- `MAX_UPLOAD_MB` 기반 최대 크기 제한
- UUID 저장명과 `basename` 처리로 경로 조작 방지
- 인증·역할 확인 후 다운로드, 원본명은 별도 메타데이터로 보관
- 실제 악성코드 검사는 ClamAV 등의 별도 격리 인프라 필요

### 대시보드와 보고서

- 진행 중 리콜, 대상 수, 회수율, 미회수 수량, 기한 초과 조치
- 위해도별 분포 Chart.js 그래프
- 리콜 정보, 대상 LOT·기관, 수량, 조치, 효과성 점검, 승인 이력을 포함한 DOCX/PDF
- 생성일, 버전, 최종 검토 경고문과 생성·다운로드 감사 기록

### CSV

- UTF-8-SIG, 필수 컬럼, 빈 값, 파일 내부 중복과 기존 UDI 중복 검증
- 오류 행 번호와 사유 반환
- 모든 행이 유효할 때만 저장하는 원자적 트랜잭션

```csv
manufacturer,name,model_name,item_code,udi_di
가상 새빛메디컬,가상 정밀주입펌프,VP-100,DEMO-VP100,08800000000001
```

## 데이터 모델 관계

```text
Manufacturer
└─ MedicalDevice
   ├─ DeviceIdentifier (UDI-DI)
   └─ ProductionLot
      └─ SerialNumber

CustomerOrganization
└─ Shipment
   └─ ShipmentItem ── UDI / LOT / SerialNumber

Recall
├─ RecallScope
├─ RecallTarget ── ShipmentItem / CustomerOrganization
│  └─ RecallAction
├─ EffectivenessCheck
├─ Attachment
└─ Approval

AuditLog ── 주요 업무 행위의 변경 전후 JSON
```

## 화면

- 로그인과 대시보드
- 의료기기, LOT, 시리얼과 고객기관 관리
- 출고 목록·상세와 통합 추적 검색
- 리콜 목록·상세, 대상 기관과 조치 현황
- 효과성 점검, 승인 이력과 보고서 정보
- Django Admin 기반 사용자·권한·감사 로그 관리
- Swagger API 문서

## REST API

| 경로 | 기능 | 검색·필터 |
|---|---|---|
| `/api/devices/` | 의료기기 | 이름, 모델, 품목코드, UDI, 상태, 제조사 |
| `/api/lots/` | 생산 LOT | LOT, 제품, 제조일 |
| `/api/serials/` | 시리얼 | 시리얼, LOT |
| `/api/shipments/` | 출고 | 출고번호, 기관, UDI, LOT, 시리얼, 출고일 |
| `/api/recalls/` | 리콜 | 제목, 사유, 상태, 위해도, 기한 |
| `/api/actions/` | 회수 조치 | 결과, 리콜, 기관 |
| `/api/schema/` | OpenAPI 스키마 | JSON/YAML |
| `/api/docs/` | Swagger UI | 브라우저 API 테스트 |

세션 또는 Basic 인증, 페이지네이션, 검색, 필터링과 정렬을 지원합니다.

```json
{
  "success": false,
  "error": {"code": "validation_error", "details": {}}
}
```

## 프로젝트 구조

```text
.
├─ apps/
│  ├─ accounts/       # 사용자, 역할, 데모 계정
│  ├─ devices/        # 제조사, 제품, UDI, LOT, 시리얼, CSV
│  ├─ organizations/  # 고객기관
│  ├─ shipments/      # 출고와 출고품목
│  ├─ recalls/        # 범위, 대상, 조치, 점검, 승인, 첨부
│  ├─ audits/         # 불변 감사 로그
│  └─ reports/        # DOCX/PDF와 Celery 작업
├─ config/            # 설정, URL, Celery, API 오류 처리
├─ templates/         # Bootstrap 화면
├─ static/            # CSS
├─ tests/             # 회귀·PostgreSQL 동시성 테스트
├─ .github/workflows/ # PostgreSQL 기반 CI
├─ Dockerfile
├─ docker-compose.yml
├─ pyproject.toml
└─ manage.py
```

## 환경변수

| 변수 | 설명 | 예시 |
|---|---|---|
| `DEBUG` | 디버그 여부 | `true` |
| `SECRET_KEY` | Django 비밀키 | 운영에서 무작위 값 사용 |
| `DATABASE_URL` | DB 연결 문자열 | `postgresql://udi:udi@db:5432/udi` |
| `REDIS_URL` | Celery Redis | `redis://redis:6379/0` |
| `ALLOWED_HOSTS` | 허용 호스트 | `localhost,127.0.0.1` |
| `MAX_UPLOAD_MB` | 첨부 최대 크기 | `10` |

`.env.example`을 `.env`로 복사합니다. `.env`와 실제 비밀값은 Git에 커밋하지 않습니다.

## Docker 실행

```bash
git clone https://github.com/junhaj27-jpg/udi_recall.git
cd udi_recall
cp .env.example .env
docker compose up -d --build
docker compose exec web python manage.py seed_demo
```

PowerShell에서는 `Copy-Item .env.example .env`를 사용합니다.

- 웹: <http://localhost:8000/>
- Swagger: <http://localhost:8000/api/docs/>
- Admin: <http://localhost:8000/admin/>

```bash
docker compose down
```

`docker compose down -v`는 PostgreSQL 데이터 볼륨도 삭제합니다.

## 로컬 실행

```bash
python -m venv .venv
pip install -e ".[dev]"
cp .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Windows PowerShell 활성화 명령은 `.\.venv\Scripts\Activate.ps1`입니다. `DATABASE_URL`이 없으면 개발 편의를 위해 SQLite를 사용하지만 운영과 동시성 검증은 PostgreSQL 기준입니다.

## 샘플 계정

`python manage.py seed_demo`로 생성합니다.

| 사용자 | 비밀번호 | 역할 |
|---|---|---|
| `staff` | `DemoPass!2026` | STAFF |
| `raqa` | `DemoPass!2026` | RA_QA |
| `admin` | `DemoPass!2026` | ADMIN |

가상 제조사 `가상 새빛메디컬`, 제품 `가상 정밀주입펌프`, 기관 `가상 한빛병원`, UDI·LOT·시리얼과 출고 데이터가 포함됩니다. 운영에서는 샘플 계정을 제거하십시오.

## 테스트

```bash
pytest
python manage.py check
python manage.py makemigrations --check --dry-run
```

현재 결과:

```text
8 passed, 1 skipped
System check identified no issues
No changes detected
```

UDI 중복, API 인증·권한, 대상 자동 선정·중복 방지, 상태 전환, 수량 계산, 승인자 분리, 감사 로그 불변성, CSV, 첨부 검증, DOCX/PDF와 PostgreSQL 동시성을 검사합니다. SQLite에서는 PostgreSQL 전용 동시성 테스트 1건이 skip되며 GitHub Actions에서는 PostgreSQL 16으로 실행됩니다.

## 보안 구현

- Django ORM 매개변수화 쿼리와 템플릿 자동 이스케이프
- CSRF 보호와 HTTPOnly 세션·CSRF 쿠키
- `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`
- 로그인 실패 제한과 비밀번호 검증
- 객체 연결 무결성 및 역할별 접근 검증
- 행 잠금, 원자적 트랜잭션과 DB 유일 제약
- 파일 확장자·크기·UUID 저장명·권한 다운로드
- 감사 로그 수정·삭제 차단

## 운영 배포 전 과제

- `DEBUG=false`, 강력한 비밀키, 정확한 `ALLOWED_HOSTS`
- HTTPS/TLS, HSTS, Secure 쿠키와 리버스 프록시
- Vault/Secret Manager, PostgreSQL 백업·복구·암호화
- Redis 인증·격리와 Celery 재시도·실패 큐·모니터링
- S3 호환 비공개 저장소와 서명 URL
- 악성코드 검사·격리 파이프라인
- 중앙 로그, 감사 로그 외부 보관과 경보
- 조직별 객체 권한, 부하·복구·침투 테스트
- 개인정보·환자정보 입력 방지 정책과 교육
- 샘플 계정 및 기본 비밀번호 제거

## 규제·법적 한계

- 포트폴리오·교육용 MVP이며 특정 국가 의료기기 규정 준수를 인증하지 않습니다.
- 전자서명은 법적 전자서명이나 21 CFR Part 11 준수를 보장하지 않습니다.
- 자동 보고서는 규제기관 제출 적합성을 보장하지 않으며 RA/QA 최종 검토가 필요합니다.
- 환자정보, 주민등록번호, 진료정보 등 민감정보를 입력하거나 저장하면 안 됩니다.
- 감사 로그만으로 기록 보존, 변경관리, 교육, 검증 및 품질시스템 의무가 충족되지는 않습니다.

## 라이선스

별도 라이선스 파일이 추가되기 전까지 저작권은 저장소 소유자에게 있으며 재사용 조건은 소유자와 협의해야 합니다.

