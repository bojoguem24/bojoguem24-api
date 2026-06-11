# bojoguem24-api

> 정부 지원금/보조금 매칭 서비스 — 백엔드 API

공공데이터포털 **보조금24 Open API**에서 지원금 데이터를 자동 수집하고, 사용자 조건(나이·지역·소득·가구형태·취업상태)에 맞는 지원금을 스코어링해 매칭해 주는 REST API 서버.

---

## 기술 스택

| 구분 | 기술 |
|---|---|
| 언어 | Python 3.12+ |
| 프레임워크 | FastAPI 0.115+ |
| DB | PostgreSQL 16 (asyncpg) |
| 캐시 | Redis 7 |
| ORM | SQLAlchemy 2.0 async |
| 마이그레이션 | Alembic |
| 스케줄러 | APScheduler 3.x (CronTrigger) |
| HTTP 클라이언트 | httpx (async) |
| 설정 | pydantic-settings (`.env` + `.env.local`) |
| 로깅 | structlog |
| 테스트 | pytest + pytest-asyncio |
| 린터/포매터 | ruff (line-length 120) |
| 타입 체크 | mypy (strict) |
| 컨테이너 | Docker + Docker Compose |

---

## 아키텍처: DDD + Clean Architecture

```
presentation (FastAPI routers)
        │
        ▼
application (Use Cases, DTOs)
        │
        ▼
domain (Entities, Value Objects, Repository ABCs, Domain Services)
        ▲
        │
infrastructure (SQLAlchemy, Redis, httpx, APScheduler)
```

**의존성 방향**: `presentation → application → domain ← infrastructure`

- **domain** — 순수 Python. FastAPI·SQLAlchemy import 절대 금지.
- **application** — domain만 의존. 유즈케이스·DTO 정의.
- **infrastructure** — domain 인터페이스(ABC) 구현체. ORM 모델은 여기에만.
- **presentation** — HTTP 라우터, 미들웨어, 의존성 주입(FastAPI Depends).

---

## 프로젝트 구조

```
bojoguem24-api/
├── src/
│   ├── domain/                          # 순수 비즈니스 로직
│   │   ├── constants.py                 # 매직 넘버 상수 (스코어 가중치 등)
│   │   ├── entities/
│   │   │   ├── subsidy.py               # 보조금 애그리거트 루트
│   │   │   ├── category.py              # 서비스 분야 카테고리
│   │   │   ├── ministry.py              # 부처 (3NF 분리)
│   │   │   ├── region.py                # 지역 (자기참조 계층)
│   │   │   └── sync_log.py              # 동기화 감사 로그
│   │   ├── value_objects/
│   │   │   ├── search_filter.py         # 불변 검색 조건 + IncomeLevel/FamilyStatus/EmploymentStatus enum
│   │   │   └── date_range.py
│   │   ├── repositories/                # ABC 인터페이스만 (구현체 없음)
│   │   │   ├── subsidy_repository.py
│   │   │   ├── category_repository.py
│   │   │   ├── ministry_repository.py
│   │   │   ├── region_repository.py
│   │   │   └── sync_log_repository.py
│   │   ├── services/
│   │   │   └── subsidy_matching_service.py  # 스코어링 엔진 (keyword·income·family·employment·age·region)
│   │   └── exceptions.py
│   │
│   ├── application/                     # 유즈케이스 + DTO
│   │   ├── dto/
│   │   │   ├── subsidy_dto.py           # SearchSubsidiesRequest/Response, SubsidyListItemResponse, SyncResponse
│   │   │   ├── category_dto.py          # CategoryResponse, CategoryTreeResponse
│   │   │   └── stats_dto.py             # StatsResponse
│   │   ├── interfaces/
│   │   │   └── subsidy_api_client.py    # SubsidyApiClient ABC
│   │   └── use_cases/
│   │       ├── search_subsidies.py      # DB 검색 → 도메인 스코어링 2-phase
│   │       ├── get_subsidy_detail.py
│   │       ├── get_categories.py        # 트리 빌딩 (O(n) 2-pass)
│   │       ├── get_stats.py             # asyncio.gather로 병렬 카운트
│   │       └── sync_subsidies.py        # 보조금24 API 전체 동기화 + SyncLog 감사
│   │
│   ├── infrastructure/                  # 기술 구현체
│   │   ├── config.py                    # pydantic-settings (.env + .env.local)
│   │   ├── cache/
│   │   │   └── redis_cache.py           # JSON 직렬화, SCAN 기반 패턴 무효화
│   │   ├── external/
│   │   │   └── gov_subsidy_api_client.py  # 보조금24 API + 지수 백오프 재시도
│   │   ├── persistence/
│   │   │   ├── database.py              # async_engine, sessionmaker, init_db
│   │   │   ├── models/
│   │   │   │   ├── subsidy_model.py     # 3NF: ministry_id FK, structured eligibility 컬럼
│   │   │   │   ├── category_model.py
│   │   │   │   ├── ministry_model.py    # UUID5(name) PK, upsert_by_names 지원
│   │   │   │   ├── region_model.py      # 자기참조 FK (시도 → 시군구)
│   │   │   │   ├── subsidy_region_model.py  # M2M 조인 테이블 (bare Table)
│   │   │   │   └── sync_log_model.py
│   │   │   └── repositories/
│   │   │       ├── subsidy_repository_impl.py   # 읽기 캐시(Redis), 배치 upsert(ON CONFLICT)
│   │   │       ├── category_repository_impl.py
│   │   │       ├── ministry_repository_impl.py  # upsert_by_names → dict[name, id]
│   │   │       ├── region_repository_impl.py
│   │   │       └── sync_log_repository_impl.py
│   │   └── scheduler/
│   │       └── sync_scheduler.py        # APScheduler CronTrigger UTC 18:00 (KST 03:00)
│   │
│   ├── presentation/                    # FastAPI
│   │   ├── api/v1/
│   │   │   ├── subsidies.py             # GET /api/v1/subsidies, /{id}
│   │   │   ├── categories.py            # GET /api/v1/categories
│   │   │   ├── stats.py                 # GET /api/v1/stats
│   │   │   └── admin.py                 # POST /api/v1/admin/sync (X-Admin-Key 인증)
│   │   ├── dependencies.py              # FastAPI Depends 팩토리 + 스케줄러용 팩토리
│   │   └── middleware/
│   │       └── __init__.py              # LoggingMiddleware (요청 시간 ms 로깅)
│   │
│   └── main.py                          # lifespan, CORS, 에러 핸들러, /health
│
├── tests/
│   ├── unit/domain/
│   │   ├── test_subsidy.py              # is_active, is_open_at, 상태 전환, soft_delete
│   │   ├── test_search_filter.py        # 기본값, offset 계산, 유효성 검증
│   │   └── test_subsidy_matching_service.py  # keyword·income·family·employment·age·region 스코어링
│   └── integration/api/
│       ├── conftest.py                  # ASGITransport + AsyncMock 의존성 주입
│       ├── test_subsidies.py            # 검색/상세 API
│       ├── test_categories.py           # 카테고리 트리 API
│       ├── test_stats.py                # 통계 API
│       └── test_admin.py                # 관리자 동기화 (인증 포함)
│
├── alembic/
│   ├── env.py                           # 전체 모델 import (autogenerate 지원)
│   └── versions/
│       ├── 0001_initial_schema.py       # categories, subsidies (원본)
│       └── 0002_3nf_normalization.py    # ministries, regions, sync_logs, subsidies 변경, GIN trgm
│
├── scripts/
│   ├── seed.py                          # 보조금24 API에서 N건 시드 (--page-size 옵션)
│   └── setup-local.sh                   # venv 생성, .env.local 복사, localhost URL 치환
│
├── docker/
│   └── init.sql                         # DB/유저 생성, pg_trgm/btree_gin/uuid-ossp 익스텐션
│
├── .vscode/
│   ├── launch.json                      # FastAPI uvicorn 디버그 + pytest 디버그
│   ├── settings.json                    # ruff formatOnSave, mypy 설정
│   └── extensions.json                  # 권장 익스텐션 목록
│
├── Makefile                             # install/dev/test/lint/format/migrate/seed/docker-* 타깃
├── pyproject.toml                       # ruff·mypy·pytest 설정 통합
├── Dockerfile / Dockerfile.dev
├── .env.example
└── CLAUDE.md                            # AI 어시스턴트용 프로젝트 컨텍스트
```

---

## DB 스키마 (3NF)

```
ministries          regions (self-ref)
    │                   │
    │ (FK ministry_id)  │ (M2M via subsidy_regions)
    ▼                   ▼
subsidies ──────── subsidy_regions ──── regions
    │
    └── (감사) sync_logs

categories (독립)
```

| 테이블 | 주요 역할 |
|---|---|
| `subsidies` | 보조금 본체. 구조화 적격성 컬럼(income_level, family_status, employment_status, min/max_age), soft-delete, GIN trgm 인덱스 |
| `ministries` | UUID5(name) PK, upsert_by_names으로 동기화 시 자동 생성 |
| `regions` | 시도/시군구 2단계 계층, 자기참조 FK |
| `subsidy_regions` | 보조금↔지역 M2M 조인 |
| `categories` | 서비스분야 분류, 2단계 계층 |
| `sync_logs` | 동기화 실행 감사 (RUNNING → SUCCESS/FAILED) |

---

## API 엔드포인트

```
GET  /api/v1/subsidies            지원금 검색 (keyword, category_id, age, region, income_level, family_status, employment_status, page, page_size)
GET  /api/v1/subsidies/{id}       지원금 상세
GET  /api/v1/categories           카테고리 트리 (부모/자녀 2단계)
GET  /api/v1/stats                통계 (전체·활성·비활성·드래프트 건수, 카테고리 수)
POST /api/v1/admin/sync           데이터 동기화 트리거 (헤더: X-Admin-Key)
GET  /health                      DB + Redis 연결 상태 확인
GET  /docs                        Swagger UI (development 환경만)
```

### 검색 스코어링 로직

보조금 검색은 **2-phase** 로 동작합니다.

1. **Phase 1 — DB 쿼리**: keyword(ILIKE), category_id로 필터링 + 페이지네이션
2. **Phase 2 — 도메인 스코어링**: 사용자 프로필(age/region/income_level/family_status/employment_status)이 있을 때만 활성화. SubsidyMatchingService가 현재 페이지를 재정렬하고 0점 항목을 제거

| 스코어 | 가중치 |
|---|---|
| name 키워드 일치 | +4 |
| 적격성 직접 매칭 (구조화 필드) | +5 |
| income_level=HIGH (제한 없음) | +3 |
| description/기준 키워드 일치 | +2 |
| region 정확 일치 | +3 |
| region 전국 일치 | +1 |

---

## 빠른 시작

### Docker (권장)

```bash
# 1. 환경 변수 설정
cp .env.example .env
# .env 에 GOV_API_KEY, ADMIN_API_KEY 입력

# 2. 컨테이너 실행
make docker-up

# 3. DB 마이그레이션
docker exec -it bojoguem24-api alembic upgrade head

# 4. 시드 데이터 적재 (보조금24 API에서 50건)
docker exec -it bojoguem24-api python scripts/seed.py

# 5. API 문서 확인
open http://localhost:8000/docs
```

### 로컬 venv (디버깅)

```bash
# 1. 초기 설정 (venv 생성 + .env.local 복사)
bash scripts/setup-local.sh

# 2. venv 활성화
source .venv/bin/activate

# 3. PostgreSQL·Redis는 Docker로 실행
make docker-up

# 4. DB 마이그레이션 + 서버 실행
make migrate
make dev
```

VS Code에서 `F5` → "FastAPI: uvicorn" 또는 "pytest: run tests" 선택 가능.

---

## Makefile 타깃

```bash
make install      # pip install .[dev]
make dev          # uvicorn 개발 서버 (--reload)
make test         # pytest -v
make test-cov     # pytest --cov=src
make lint         # ruff check src/ tests/
make format       # ruff format src/ tests/
make migrate      # alembic upgrade head
make seed         # python scripts/seed.py
make docker-up    # docker-compose -f docker-compose.dev.yml up -d
make docker-down  # docker-compose -f docker-compose.dev.yml down
make docker-logs  # docker-compose -f docker-compose.dev.yml logs -f api
make clean        # __pycache__, .pyc, .coverage, htmlcov 삭제
```

---

## 환경 변수

`.env.example` 복사 후 수정. `.env.local`이 있으면 `.env`를 오버라이드합니다.

| 변수 | 기본값 | 설명 |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://bojoguem:bojoguem123@db:5432/bojoguem24` | PostgreSQL 연결 URL |
| `REDIS_URL` | `redis://redis:6379/0` | Redis 연결 URL |
| `GOV_API_KEY` | _(필수)_ | 공공데이터포털 API 키 |
| `ADMIN_API_KEY` | `change-me-in-production` | 관리자 API 키 (동기화 엔드포인트) |
| `ENV` | `development` | 환경 식별자 (`production`이면 `/docs` 비활성) |
| `LOG_LEVEL` | `DEBUG` | structlog 레벨 |
| `CORS_ORIGINS` | `http://localhost:3000` | 쉼표 구분 Origin 목록 |
| `CACHE_TTL_SEARCH` | `3600` | 검색 결과 Redis TTL (초) |
| `GOV_API_PAGE_SIZE` | `100` | 동기화 시 페이지당 건수 |
| `GOV_API_MAX_RETRIES` | `3` | API 재시도 횟수 |

API 키 발급: [공공데이터포털 보조금24 Open API](https://www.data.go.kr/data/15113968/openapi.do)

---

## 개발 가이드

### 코딩 컨벤션

- **함수 최대 20줄** — 그 이상이면 분리
- **Google style docstring** — 모든 public 함수에 필수
- **타입 힌트 필수** — mypy strict 통과
- **불리언 함수** — `is_`, `has_`, `can_` 접두사
- **bare `except` 금지** — 커스텀 예외 사용
- **`async/await` 일관 사용** — sync 블로킹 IO 금지
- **커밋**: Conventional Commits (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`)

### 새 엔드포인트 추가 흐름

```
1. domain/entities/ 에 엔티티 정의
2. domain/repositories/ 에 ABC 추가
3. infrastructure/persistence/models/ 에 ORM 모델 작성
4. infrastructure/persistence/repositories/ 에 구현체 작성
5. alembic/versions/ 에 마이그레이션 추가
6. application/dto/ 에 Request/Response DTO 정의
7. application/use_cases/ 에 유즈케이스 작성
8. presentation/api/v1/ 에 라우터 추가
9. presentation/dependencies.py 에 DI 팩토리 등록
10. tests/ 에 unit + integration 테스트 작성
```

### 테스트 전략

| 레이어 | 도구 | 특징 |
|---|---|---|
| 도메인 유닛 테스트 | pytest (sync) | 실제 DB·Redis·httpx 없음. 순수 Python 로직만. |
| API 통합 테스트 | pytest-asyncio + httpx ASGITransport | ASGI lifespan 비활성화, AsyncMock으로 유즈케이스 대체. 실제 DB 불필요. |

```bash
# 단위 테스트만
pytest tests/unit/ -v

# 통합 테스트만
pytest tests/integration/ -v

# 커버리지 포함
make test-cov
```

### 자동 동기화 스케줄

APScheduler CronTrigger로 **매일 KST 03:00** (UTC 18:00)에 보조금24 API 전체 동기화 실행.
수동 실행: `POST /api/v1/admin/sync` (헤더 `X-Admin-Key: <key>`)

---

## 관련 레포

- 프론트엔드: [bojoguem24-web](https://github.com/bojoguem24/bojoguem24-web) (별도 레포, REST API 통신)
