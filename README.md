# bojoguem24-api

> 정부 지원금/보조금 매칭 서비스 — 백엔드 API

공공데이터포털 보조금24 Open API에서 지원금 데이터를 자동 수집하고, 사용자 조건(나이, 지역, 소득 등)에 맞는 지원금을 매칭해 주는 REST API 서버.

## 기술 스택

| 구분 | 기술 |
|------|------|
| 언어 | Python 3.12+ |
| 프레임워크 | FastAPI |
| DB | PostgreSQL 16 + Redis 7 |
| ORM | SQLAlchemy 2.0 (async) |
| 아키텍처 | DDD + MVC (Clean Architecture) |
| 컨테이너 | Docker |

## 아키텍처

```
presentation (FastAPI) → application (Use Cases) → domain (Entities, Services)
                                                        ↑
                                              infrastructure (DB, API, Cache)
```

- **domain**: 순수 비즈니스 로직. 외부 프레임워크 의존 없음.
- **application**: 유즈케이스 조합. domain만 의존.
- **infrastructure**: DB, 외부 API, 캐시 구현체.
- **presentation**: HTTP 라우터, 미들웨어.

## 실행 (Docker)

```bash
# 루트 디렉토리(04_bojoguem24)에서
./setup.sh dev

# 또는 직접
docker-compose -f docker-compose.dev.yml up -d
```

API 문서: http://localhost:8000/docs

## API 엔드포인트

```
GET  /api/v1/subsidies          지원금 검색
GET  /api/v1/subsidies/{id}     지원금 상세
GET  /api/v1/categories         카테고리 목록
GET  /api/v1/stats              통계
POST /api/v1/admin/sync         데이터 동기화 (관리자)
GET  /health                    헬스체크
```

## 개발

```bash
# 테스트
docker exec -it bojoguem24-api pytest -v

# 린트
docker exec -it bojoguem24-api ruff check .

# DB 마이그레이션
docker exec -it bojoguem24-api alembic upgrade head

# 시드 데이터
docker exec -it bojoguem24-api python scripts/seed.py
```

## 환경 변수

`.env.example` 참고. 공공데이터포털에서 API 키 발급 필요:
https://www.data.go.kr/data/15113968/openapi.do

## 관련 레포

- 프론트엔드: [bojoguem24-web](https://github.com/bojoguem24/bojoguem24-web)
