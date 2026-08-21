# 의료 AI 분석 결과 기반 PMS·CAPA 보고서 자동화 시스템

사용자 검증 질문 15개, 페르소나, MoSCoW 가설 백로그와 성과 측정 계획은 [사용자 요구 검증 계획](docs/USER_RESEARCH.md)에 정리했습니다. 실제 인터뷰를 수행하지 않았으며 검증 전 판단은 모두 **가설**로 표시합니다.

의료 AI 분석 결과 또는 의료기기 이상사례를 접수하고 위험평가, 조사, 근본원인 분석, CAPA, 승인과 PMS 규제보고서 생성까지 하나의 감사 가능한 흐름에서 처리하는 취업 포트폴리오용 시스템입니다. 기존 의료기기 UDI·LOT·시리얼·출고 추적과 리콜 기능을 그대로 포함하여 의료 AI, Django 백엔드와 의료기기 RA/QA 역량을 함께 보여줍니다.

> 모든 기기, 기관, 사건과 계정은 가상·비식별 데이터입니다. AI 결과는 참고 정보이며 의료진의 진단을 대체하지 않습니다. 이 시스템과 자동 보고서는 실제 규제 준수나 법적 전자서명을 보장하지 않으며 규제기관 제출 전 담당자의 최종 검토가 필요합니다.

## 해결하려는 문제

- 의료 AI 성능 이상과 의료기기 이상사례가 이메일·스프레드시트·문서에 분산되는 문제
- AI 결과와 UDI·LOT·시리얼 추적 정보가 연결되지 않는 문제
- 위험평가, 조사, CAPA와 승인 선행조건을 수작업으로 관리하는 문제
- 보고서 재생성 시 이전 버전과 승인 근거가 유실되는 문제
- 생성·변경·승인·반려·다운로드 이력을 추적하기 어려운 문제

## 전체 업무 흐름

```text
이상사례 접수
 → 의료 AI 분석 결과 등록 및 사람 검토
 → 심각도·발생가능성 위험평가
 → 조사 및 5 Why/Fishbone 근본원인 분석
 → 시정·예방 CAPA 생성
 → RA/QA 검토
 → 관리자 승인
 → 버전 보존형 PMS DOCX/PDF 보고서
 → 고위험 승인 확인 후 사례 종료
 → 불변 감사 로그 보관
```

## 기술 스택

- Python 3.12, Django 5, Django REST Framework
- PostgreSQL 16 운영 DB, SQLite 개발 DB
- Redis 7, Celery
- Bootstrap 5, Chart.js
- pytest, pytest-django
- drf-spectacular OpenAPI/Swagger
- python-docx, ReportLab
- django-environ, django-axes, WhiteNoise, Gunicorn
- Docker Compose, GitHub Actions

## 시스템 아키텍처

```text
Bootstrap 5 + Chart.js 한국어 UI
                │
       Django Views / DRF API ── OpenAPI·Swagger
                │
 PMS Service Layer ─ UDI/Recall Service Layer ─ Report Template Layer
                │                        │
 PostgreSQL / SQLite                   DOCX / PDF / 보호 첨부파일
                │
        Redis + Celery 비동기 작업
```

화면/API는 업무 규칙을 직접 구현하지 않고 서비스 계층의 원자적 상태 전환·승인·보고서 생성 함수를 사용합니다.

## 역할별 권한

| 역할 | 주요 권한 |
|---|---|
| STAFF | 이상사례 접수, 의료기기·출고 조회, 회수 결과 등록 |
| ANALYST | 의료 AI 결과 등록·사람 검토, 조사와 CAPA 업무 |
| RA_QA | 위험평가, 조사·CAPA 검토, PMS/리콜 보고서 생성 |
| ADMIN | 사용자·권한 관리, CAPA·고위험 종료 승인, 전체 감사 로그 |

Django Groups와 사용자 역할 필드를 함께 사용하며 API 읽기·쓰기별 역할 검사를 적용합니다. CAPA 작성자는 본인이 작성한 CAPA를 최종 승인할 수 없습니다. 로그인·로그아웃·비밀번호 변경과 5회 실패 제한을 제공합니다.

## 핵심 기능

### 이상사례와 의료 AI

- `PMS-YYYYMMDD-랜덤문자` 형식의 중복 없는 사건번호 자동 생성
- 발생일, 접수일, 기존 의료기기·LOT·시리얼, 사건 내용과 환자 비식별 ID
- 접수 → 검토 → 조사 → CAPA → 승인대기 → 보고완료 → 종료 상태 전이
- 사건번호·기기·LOT·시리얼 검색, 상태·위험 필터와 API 정렬·페이지네이션
- AI 모델명, 버전, 실행일, 입력 종류, JSON 예측, 0~1 신뢰도와 분석 상태
- MRI 연동용 병변 부피, 변화율과 마스크 파일 경로 선택 필드
- 사람 검토자, 검토시간, 의견과 결과 확정 상태
- UI, API와 보고서에 의료진 진단 비대체 고지

### 위험평가·조사·CAPA

- 심각도와 발생가능성 각 1~5점 검증
- 위험점수 `심각도 × 발생가능성` 서버 자동 계산
- 1~4 LOW, 5~9 MEDIUM, 10~16 HIGH, 17~25 CRITICAL 자동 분류
- 조사 담당자, 조사 내용, 근본원인, 증거 요약과 첨부파일
- 5 Why 질문·답변 또는 Fishbone 범주를 JSON으로 구조화
- 조사 완료 전 CAPA 단계·검토요청 차단
- 시정/예방 조치, 담당자, 기한, 내용, 상태, 완료일과 효과성 평가
- 작성 → 검토요청 → 승인/반려 → 완료 상태와 반려 사유 필수 검증
- 승인자·승인시간·의견을 감사 가능한 기록으로 저장
- HIGH/CRITICAL 사례는 관리자 승인 없이 종료 불가
- CAPA 기한 초과 서버 판정

### UDI 추적·리콜

- 제조사, 의료기기, UDI-DI, LOT, 제조일·사용기한과 시리얼 관리
- 병원·대리점 고객기관과 출고번호·출고일·수량 관리
- UDI·LOT·시리얼·기관 통합 검색과 출고 역추적
- 조건형 리콜 대상 자동 생성과 데이터베이스 중복 방지
- 예상·실제·미회수 수량 서버 계산, 조치와 효과성 점검
- DRAFT → REVIEW → APPROVED → IN_PROGRESS → COMPLETED → CLOSED 상태 검증
- 기존 리콜 DOCX/PDF 보고서 기능 보존

### PMS 보고서와 감사

- 이상사례, AI 결과, 위험평가, 조사, CAPA와 승인 이력 포함
- DOCX와 PDF를 한 번에 생성
- 사건 기반 보고서 번호, 생성일, 작성자, 버전과 문서 상태
- 재생성 시 이전 파일을 덮어쓰지 않고 버전 보존
- 보고서 텍스트/구조와 생성 로직을 별도 모듈로 분리
- 생성·수정·상태 변경·승인·반려·생성·다운로드 감사 로그
- 민감한 사건 내용과 비식별 ID는 감사 JSON에서 제외
- 감사 로그 수정·삭제 차단

### 보안

- Django ORM, 템플릿 자동 이스케이프와 CSRF 보호
- 비밀번호 최소 10자 및 기본 비밀번호 검증기
- HTTPOnly 쿠키, `nosniff`, `X-Frame-Options: DENY`
- 중요 상태 변경에 `transaction.atomic`, `select_for_update`
- DB `UniqueConstraint`를 통한 동시성 중복 방지
- 첨부 확장자·MIME·크기, UUID 저장명, 경로 조작과 다운로드 권한 검증
- `ENVIRONMENT=production`과 `DEBUG=true` 조합을 배포 시스템 검사에서 오류 처리
- SECRET_KEY, DB, Redis와 외부 API 설정을 `.env`로 분리
- 실제 악성코드 검사는 별도 인프라가 필요

## ERD

```text
Manufacturer ─ MedicalDevice ─ DeviceIdentifier
                      └─ ProductionLot ─ SerialNumber
CustomerOrganization ─ Shipment ─ ShipmentItem
Recall ─ RecallScope / RecallTarget ─ RecallAction
       └─ EffectivenessCheck / Approval / Attachment

IncidentCase ─ MedicalDevice / ProductionLot / SerialNumber / User
├─ AIAnalysisResult ─ Reviewer
├─ RiskAssessment
├─ Investigation ─ CaseAttachment
├─ CAPA ─ CAPAApproval
└─ PMSReport (version + DOCX/PDF)

AuditLog ─ 주요 리소스의 변경 전후 JSON
```

## 주요 화면

- 로그인·로그아웃·비밀번호 변경
- 흰색·딥블루 반응형 PMS 대시보드
- 전체 사례, 미처리, 고위험, CAPA 지연, 보고 완료 지표
- 최근 이상사례, 승인 대기 CAPA, 위험 분포와 월별 접수 차트
- 이상사례 검색·필터·접수·상세
- AI 결과, 위험평가, 조사, CAPA, 승인과 버전별 보고서 통합 상세
- 기존 의료기기·출고·통합 추적·리콜 화면
- Django Admin 사용자·권한·감사 관리와 Swagger

### 화면 캡처 위치

실행 후 다음 파일을 추가하면 README에 포트폴리오 화면을 노출할 수 있습니다.

```markdown
![PMS 대시보드](docs/screenshots/pms-dashboard.png)
![이상사례 상세](docs/screenshots/incident-detail.png)
![Swagger API](docs/screenshots/swagger.png)
```

## REST API

| 경로 | 기능 |
|---|---|
| `/api/pms/cases/` | PMS 이상사례 검색·필터·정렬·CRUD |
| `/api/pms/ai-results/` | 의료 AI 결과와 MRI 선택 필드 |
| `/api/pms/risks/` | 위험평가와 자동 점수·등급 |
| `/api/pms/investigations/` | 조사와 구조화 근본원인 |
| `/api/pms/capas/` | CAPA와 기한 초과 상태 |
| `/api/devices/`, `/api/lots/`, `/api/serials/` | 기기·UDI 생산정보 |
| `/api/shipments/`, `/api/recalls/`, `/api/actions/` | 출고·리콜·회수 |
| `/api/schema/`, `/api/docs/` | OpenAPI와 Swagger UI |

세션 또는 Basic 인증, 검색, 필터링, 정렬과 25건 페이지네이션을 지원합니다. 오류는 `{"success":false,"error":{"code":"...","details":{}}}` 형태입니다.

AI 결과 등록 예시:

```bash
curl -u analyst:DemoPass!2026 -H "Content-Type: application/json" \
  -d '{"case":1,"model_name":"MRI-Net","model_version":"1.0","executed_at":"2026-08-20T09:00:00+09:00","input_data_type":"MRI NIfTI","prediction":{"finding":"volume_increase"},"confidence":"0.9230","status":"SUCCEEDED","lesion_volume_mm3":"1284.400","change_rate_percent":"14.200"}' \
  http://localhost:8000/api/pms/ai-results/
```

## 구조

```text
apps/
├─ accounts/       사용자·ADMIN/RA_QA/ANALYST/STAFF
├─ devices/        제조사·기기·UDI·LOT·시리얼·CSV
├─ organizations/  고객기관
├─ shipments/      출고 추적
├─ recalls/        리콜 범위·대상·조치·승인
├─ audits/         불변 감사 로그
├─ reports/        기존 리콜 보고서
└─ pms/            이상사례·AI·위험·조사·CAPA·PMS 보고서
config/            환경·URL·Celery·API 오류
templates/         Bootstrap 한국어 UI
static/            딥블루 반응형 CSS
tests/             기존 기능·PMS·PostgreSQL 동시성
```

## 환경변수

| 변수 | 설명 |
|---|---|
| `DEBUG` | 개발 디버그 여부 |
| `ENVIRONMENT` | `development` 또는 `production` |
| `SECRET_KEY` | Django 비밀키 |
| `DATABASE_URL` | PostgreSQL 연결 문자열 |
| `REDIS_URL` | Celery Redis URL |
| `ALLOWED_HOSTS` | 허용 호스트 목록 |
| `MAX_UPLOAD_MB` | 첨부 최대 크기 |
| `MRI_API_URL` | 향후 MRI 분석 API URL |
| `MRI_API_KEY` | 향후 MRI API 키 |

`.env.example`을 `.env`로 복사하고 실제 비밀값은 커밋하지 않습니다.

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

종료는 `docker compose down`입니다. `docker compose down -v`는 DB 볼륨을 삭제합니다.

## 로컬 실행

```bash
python -m venv .venv
pip install -e ".[dev]"
cp .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Windows 가상환경 활성화 명령은 `.\.venv\Scripts\Activate.ps1`입니다. `DATABASE_URL`이 없으면 SQLite를 사용합니다.

## 데모 계정·데이터

| 계정 | 비밀번호 | 역할 |
|---|---|---|
| `staff` | `DemoPass!2026` | STAFF |
| `analyst` | `DemoPass!2026` | ANALYST |
| `raqa` | `DemoPass!2026` | RA_QA |
| `admin` | `DemoPass!2026` | ADMIN |

`python manage.py seed_demo`는 가상 기기·기관·UDI·LOT·시리얼·출고와 비식별 PMS 사건, MRI형 AI 결과, 위험평가, 조사와 CAPA를 생성합니다. 운영에서는 데모 계정을 제거하십시오.

## 테스트

```bash
pytest
python manage.py check
python manage.py check --deploy
python manage.py makemigrations --check --dry-run
```

검증 항목은 사건번호 중복, 역할별 접근, 위험점수·등급, 상태 전이, 조사 선행조건, 작성자 승인 분리, 고위험 종료, CAPA 기한, 보고서 버전, 감사 로그, 확장자·MIME, API 성공·실패와 기존 UDI·리콜 회귀 테스트입니다. SQLite에서는 PostgreSQL 전용 동시성 테스트 1건이 skip되고 CI에서는 PostgreSQL 16으로 실행됩니다.

## 운영 전 과제

- `DEBUG=false`, 강력한 비밀키, HTTPS/HSTS/Secure 쿠키와 정확한 호스트 설정
- Vault/Secret Manager, DB 암호화·백업·복구 훈련
- Redis 인증·격리, Celery 재시도·실패 큐·모니터링
- S3형 비공개 파일 저장소, 서명 URL과 악성코드 격리 검사
- 감사 로그 외부 불변 저장, 중앙 로그·경보·보존 정책
- 조직별 객체 권한, 부하·복구·침투·사용자 인수 테스트
- 개인정보·환자정보 입력 방지 정책과 교육, 데모 계정 제거

## MRI·ALPLED 연동 계획

- MRI 프로젝트: 비식별 NIfTI, 병변 분할 마스크, 부피와 변화율을 REST/비동기 작업으로 수신하고 모델·데이터 버전과 추론 추적 ID를 보존
- ALPLED 문서 생성: 승인된 사건·CAPA·감사 데이터를 문서 템플릿 매핑 계층으로 전달해 기관별 PMS/규제 양식 생성
- 외부 연동은 현재 비활성 상태입니다. 실제 연결에는 인증, 전송 암호화, 비식별 검증, 타임아웃·재시도와 장애 격리가 필요합니다.

## 의료·규제 한계

- AI 결과는 의료진 진단을 대체하지 않으며 임상 의사결정은 자격 있는 의료진이 수행해야 합니다.
- 포트폴리오·교육용 MVP로 특정 국가 의료기기 규정 준수를 인증하지 않습니다.
- 승인 기록은 전자서명을 흉내 내지 않으며 21 CFR Part 11 등 법적 전자서명을 보장하지 않습니다.
- 자동 보고서는 제출 적합성을 보장하지 않으며 RA/QA 최종 검토가 필요합니다.
- 환자 이름, 주민번호와 진료정보를 입력하거나 저장해서는 안 됩니다.
- 감사 로그만으로 조직의 기록 보존·변경관리·교육·검증·품질시스템 의무가 충족되지는 않습니다.

## UDI 추적과 PMS·CAPA·리콜 연결

`MedicalDevice → DeviceIdentifier(UDI-DI) → ProductionLot → SerialNumber`가 제품 마스터의 추적 축입니다. 이상사례는 의료기기와 선택적인 LOT·시리얼을 참조하고, 시그널 후보는 동일 의료기기·LOT·사건유형을 집계합니다. 검토가 필요하면 `IncidentCase/SafetySignal → Recall → RecallScope → RecallTarget`으로 연결되며 실제 규제기관 전송 대신 `미제출/모의 제출 준비/모의 제출 완료` 상태만 제공합니다.

업무 추적 흐름은 다음과 같습니다.

```text
이상사례 → 위험평가 → 조사·5 Why → CAPA → 관리자 승인
        → 효과성 평가 ─(효과 없음)→ 추가 CAPA 또는 재조사
        → 안전성 시그널 → 리콜 검토 → 유형별 버전 보고서·감사 로그
```

## 안전성 시그널 탐지 규칙

관리자가 활성 규칙의 관찰기간(`window_days`)과 임계값(`threshold`)을 설정합니다. 서버는 동일 의료기기·LOT·사건유형을 묶어 최근 30일, 90일, 365일 발생 수를 계산하고 관찰기간 내 임계값 이상이면 `CANDIDATE`를 생성합니다. 같은 규칙·기기·LOT·유형 조합은 DB 제약으로 중복되지 않습니다. 이 결과는 확정 안전성 판단이나 자동 리콜 명령이 아니라 RA/QA의 검토 대기 자료입니다.

## 5×5 위험 매트릭스

위험점수는 `심각도(1~5) × 발생가능성(1~5)`입니다. 1~4는 LOW, 5~9는 MEDIUM, 10~16은 HIGH, 17~25는 CRITICAL로 분류합니다. `/pms/risk-matrix/`는 각 셀에 등급 텍스트·점수·사례 수를 함께 표시하고 셀 선택 시 해당 심각도/가능성 사례 목록으로 이동합니다.

## 확장 데모 시나리오

`python manage.py seed_demo` 실행 후 `staff → raqa → analyst → admin` 계정으로 순서대로 확인합니다. 동일 `DEMO-LOT-2601`의 이상사례 3건, 30일 3건 시그널 후보, HIGH 위험평가, 5 Why 조사, CAPA와 효과성 실패, 후속 CAPA, 리콜 검토 데이터가 생성됩니다. 알림센터는 `/pms/notifications/`, 매트릭스는 `/pms/risk-matrix/`, API 명세는 `/api/docs/`입니다.

화면 캡처는 `docs/screenshots/`에 대시보드, 사례 상세, 리스크 매트릭스, 알림센터, 리콜 검토, 보고서 미리보기 순서로 추가할 수 있습니다.

## 실제 운영 전 전문가 검증 항목

- 적용 국가·제품군별 PMS, vigilance, 리콜 분류·보고기한과 필수 양식
- 조직의 위험 매트릭스 경계와 시그널 임계값에 대한 의료·통계적 타당성
- CAPA 효과성 평가 표본·기간·판정 기준과 재조사 승인 절차
- UDI/LOT/시리얼 데이터의 원천 시스템, 코드 체계와 정합성
- 문서번호·개정·승인·보존·전자서명 정책 및 감사 로그의 불변성
- 개인정보 영향평가, 최소수집, 접근통제, 파일 악성코드 검사와 사고대응

리콜 제출과 이메일·Slack 전송은 의도적으로 구현하지 않았습니다. 규제 제출, 법적 전자서명, 자동 임상판단을 제공하거나 보장하지 않습니다.
