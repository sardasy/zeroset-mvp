# CLAUDE.md

> Claude Code가 이 프로젝트에서 작업할 때 따라야 할 규칙과 컨텍스트.
> 모든 새 세션에서 가장 먼저 이 파일을 읽으세요.

---

## 프로젝트 개요

**ZeroSet MVP** — 중소기업용 IT 자산 관리 시스템.
QR 코드 + 모바일 PWA + 네이버웍스 연동.

자세한 사양: `docs/PRD.md`, `docs/ARCHITECTURE.md` (반드시 먼저 읽기)

## 작업 시작 전 체크리스트

1. `docs/PRD.md` — 무엇을 만들고 무엇을 만들지 않는지 확인
2. `docs/ARCHITECTURE.md` — 데이터 모델, API 사양, NW 통합 방식
3. 현재 작업이 Phase 1 스코프에 있는지 확인. 아니면 사용자에게 확인 요청.

## 코드 컨벤션

### Python (backend)

- Python 3.11+, type hints 필수 (PEP 604 union: `str | None`)
- Async/await 우선 (FastAPI, SQLAlchemy 2.0 async session)
- 의존성 주입: `Depends(get_db)`, `Depends(get_current_user)`
- Pydantic v2 (`BaseModel`, `model_config = ConfigDict(...)`)
- 외부 API 호출은 반드시 `app/integrations/`에 격리 (테스트 시 mock)
- 비즈니스 로직은 `app/services/`에 (라우터에서 직접 ORM 쿼리 금지)
- 모든 DB 변경은 audit_logs 기록 (decorator 또는 service layer에서)
- import 순서: stdlib → third-party → local (isort)
- 포맷: `ruff format` (Black 호환), `ruff check`

### TypeScript (frontend)

- React 18 + TypeScript strict mode
- 함수형 컴포넌트 + hooks
- 상태 관리: 단순한 건 useState, 서버 상태는 TanStack Query
- 폼: react-hook-form + zod
- 스타일: Tailwind utility class 우선, 복잡한 건 shadcn/ui 컴포넌트
- API 클라이언트: `src/api/client.ts` (axios + interceptor for JWT)

### 명명 규칙

- 파일: snake_case (Python), kebab-case (TS file), PascalCase (React component)
- DB 테이블: snake_case 복수형 (`assets`, `assignments`)
- API 경로: kebab-case (`/api/v1/qr-batch.pdf`)
- 환경변수: SCREAMING_SNAKE_CASE

## 명령어

```bash
# Backend 개발 서버
cd backend && uv run uvicorn app.main:app --reload --port 8000

# DB 마이그레이션
cd backend && uv run alembic revision --autogenerate -m "메시지"
cd backend && uv run alembic upgrade head

# 테스트
cd backend && uv run pytest

# Lint + Format
cd backend && uv run ruff check . && uv run ruff format .

# 전체 통합 (Docker)
docker-compose up -d

# Frontend (관리자)
cd frontend-admin && pnpm dev

# Frontend (모바일 PWA)
cd frontend-pwa && pnpm dev
```

## 작업 패턴

### 새 API 엔드포인트 추가 시

1. `app/schemas/`에 Pydantic Request/Response 정의
2. `app/services/`에 비즈니스 로직 함수
3. `app/api/v1/{도메인}.py`에 라우터 추가
4. `app/main.py`에 라우터 include
5. `tests/api/test_{도메인}.py`에 통합 테스트
6. 외부 통합(NW) 호출 있으면 mock으로 unit 테스트도

### 새 DB 테이블 추가 시

1. `app/models/`에 SQLAlchemy 모델
2. `app/models/__init__.py`에서 export
3. `alembic revision --autogenerate -m "..."`로 마이그레이션
4. 생성된 마이그레이션 검토 후 `alembic upgrade head`

### 외부 API 연동 시

- 절대 `app/api/v1/`에서 직접 호출하지 말 것
- `app/integrations/{provider}.py`에 클라이언트 클래스
- 모든 메서드는 async + httpx
- 에러는 도메인 에러로 변환 (예: `NaverWorksAPIError`)
- NW 호출은 best-effort: 실패해도 사용자 액션은 차단하지 않음 (audit_logs에 warning만)

## 절대 하지 말 것

- ❌ 라우터에서 SQL/ORM 직접 호출 (services 거치기)
- ❌ NW 호출이 실패했다고 해서 자산 액션 자체를 실패시키기 (best-effort 원칙)
- ❌ 직원 PII를 audit_logs.payload에 평문으로 저장 (이메일은 OK, 전화번호 X)
- ❌ NW credentials을 코드에 하드코딩 (환경변수만)
- ❌ Phase 1 비목표 기능을 임의로 추가 (Salesforce, Agent, SW 라이선스 등)
- ❌ alembic upgrade를 자동 실행 (사용자 확인 후)
- ❌ assets 테이블에 employees 정보 denormalize (현재 할당자는 assignments 최신 row)

## 테스트 가이드

### Backend pytest 패턴

```python
# tests/conftest.py에 fixture 정의
@pytest.fixture
async def client(db_session):
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

# 외부 API mock
@pytest.fixture
def nw_mock(respx_mock):
    respx_mock.post("https://auth.worksmobile.com/oauth2/v2.0/token").mock(
        return_value=httpx.Response(200, json={"access_token": "test"})
    )
    return respx_mock
```

### 인증 필요 테스트

```python
@pytest.fixture
async def auth_headers(client, test_employee):
    token = create_test_jwt(employee_id=test_employee.id, role="admin")
    return {"Authorization": f"Bearer {token}"}
```

## 자주 묻는 결정사항

**Q: 자산의 "현재 할당자"를 어떻게 조회하나요?**
A: assets 테이블에 컬럼으로 두지 말 것. assignments에서 asset_id 기준 최신 row 가져와서 action='returned'면 미할당, 아니면 employee_id가 현재 할당자. 뷰(view)로 만들어도 OK.

**Q: 직원이 회사를 떠나면 assignments는 어떻게 처리하나요?**
A: employees.is_active = false. assignments는 그대로 보존 (감사 목적). UI에서 비활성 직원은 회색 처리.

**Q: QR 토큰을 분실/노출 시?**
A: assets 테이블에 새 qr_token 발급, 라벨 재출력. 이전 토큰으로 들어온 요청은 404. 폐기 사유 audit_logs에 기록.

**Q: 네이버웍스가 다운되면?**
A: 자산 액션은 가능 (DB에 기록), Bot 알림만 실패. 알림 실패는 audit_logs에 warning 기록. 사용자에게는 "처리됨"으로 표시.

**Q: 네이버웍스 OAuth가 실패하면 직원이 자산 액션을 못 하나요?**
A: 한 번 SSO 로그인하면 JWT가 1시간 유효. NW가 잠깐 다운되어도 1시간 안에는 액션 가능. JWT refresh도 30일 유효.

## 프로젝트 외 참고

- 네이버웍스 개발자 문서: https://developers.worksmobile.com/kr/docs/bot-api
- FastAPI: https://fastapi.tiangolo.com
- SQLAlchemy 2.0: https://docs.sqlalchemy.org/en/20/

## 변경 이력

- 2026-04-30 v1.1: Salesforce 통합 제거, 네이버웍스 단일화
- 2026-04-30 v1.0: 초기 버전
