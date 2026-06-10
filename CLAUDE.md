# CLAUDE.md — bojoguem24-api

## 프로젝트 개요

정부 지원금/보조금 정보를 자동 수집하여 조건별 매칭해 주는 서비스의 백엔드 API.
공공데이터포털(data.go.kr) 보조금24 Open API가 데이터 소스.
프론트엔드(bojoguem24-web)와 별도 레포, REST API 통신.

## 기술 스택

- Python 3.12+ / FastAPI / SQLAlchemy 2.0 async (asyncpg)
- PostgreSQL 16 / Redis 7 / Alembic / APScheduler
- httpx (async) / pydantic / pydantic-settings / structlog
- pytest + pytest-asyncio / ruff / mypy
- Docker (개발 + 프로덕션)

## 아키텍처: DDD + MVC

```
src/
├── domain/                      # 순수 비즈니스 로직 (외부 의존 금지)
│   ├── entities/
│   │   ├── subsidy.py
│   │   └── category.py
│   ├── value_objects/
│   │   ├── search_filter.py
│   │   └── date_range.py
│   ├── repositories/            # ABC 인터페이스만
│   │   ├── subsidy_repository.py
│   │   └── category_repository.py
│   ├── services/
│   │   └── subsidy_matching_service.py
│   └── exceptions.py
│
├── application/                 # 유즈케이스, DTO
│   ├── use_cases/
│   │   ├── search_subsidies.py
│   │   ├── get_subsidy_detail.py
│   │   ├── get_categories.py
│   │   └── sync_subsidies.py
│   ├── dto/
│   │   ├── subsidy_dto.py
│   │   └── category_dto.py
│   └── interfaces/
│       └── subsidy_api_client.py
│
├── infrastructure/              # 기술 구현체
│   ├── persistence/
│   │   ├── database.py
│   │   ├── models/
│   │   └── repositories/
│   ├── external/
│   │   └── gov_subsidy_api_client.py
│   ├── cache/
│   │   └── redis_cache.py
│   ├── scheduler/
│   │   └── sync_scheduler.py
│   └── config.py
│
├── presentation/                # FastAPI 라우터
│   ├── api/v1/
│   │   ├── subsidies.py
│   │   ├── categories.py
│   │   └── admin.py
│   ├── middleware/
│   └── dependencies.py
│
└── main.py

tests/
├── unit/domain/
└── integration/api/

scripts/
└── seed.py

alembic/
```

## DDD 레이어 규칙

1. **domain** → 순수 Python만. FastAPI, SQLAlchemy 임포트 절대 금지.
2. **application** → domain만 의존. infrastructure 직접 임포트 금지.
3. **infrastructure** → domain 인터페이스 구현. SQLAlchemy 모델은 여기에만.
4. **presentation** → application 유즈케이스 호출만. 비즈니스 로직 금지.
5. 의존성 방향: presentation → application → domain ← infrastructure

## 데이터 소스

- 보조금24 Open API: https://api.odcloud.kr/api/gov24/v3/serviceList
- API 키: `.env`의 `GOV_API_KEY`
- 호출 제한: 일 1,000건 (운영 신청 시 10,000건)

## API 엔드포인트

```
GET  /api/v1/subsidies          검색 (쿼리 파라미터 필터)
GET  /api/v1/subsidies/{id}     상세
GET  /api/v1/categories         카테고리
GET  /api/v1/stats              통계
POST /api/v1/admin/sync         수동 동기화 (ADMIN_API_KEY)
GET  /health                    헬스체크
GET  /docs                      Swagger
```

## 환경 변수

```
DATABASE_URL=postgresql+asyncpg://bojoguem:bojoguem123@db:5432/bojoguem24
REDIS_URL=redis://redis:6379/0
GOV_API_KEY=your_api_key_here
ADMIN_API_KEY=your_admin_key_here
ENV=development
LOG_LEVEL=DEBUG
CORS_ORIGINS=http://localhost:3000
```

## 자주 쓰는 명령어

```bash
# Docker 개발 환경 (루트에서)
docker-compose -f docker-compose.dev.yml up -d
docker-compose -f docker-compose.dev.yml logs -f api
docker exec -it bojoguem24-api alembic upgrade head
docker exec -it bojoguem24-api python scripts/seed.py
docker exec -it bojoguem24-api pytest -v
```

## 코딩 컨벤션

- ruff (line-length 120), Google docstring, 타입 힌트 필수
- async/await 일관 사용, 커스텀 예외 (bare except 금지)
- 커밋: Conventional Commits (feat:, fix:, refactor:, docs:, test:)
