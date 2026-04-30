# ZeroSet MVP — Architecture

> **버전**: 1.1 (네이버웍스 단일화)
> **목적**: PRD를 만족시키는 기술적 구현 명세

---

## 1. 시스템 구성도

```
┌─────────────────┐         ┌─────────────────┐
│  Mobile PWA     │         │  Admin Web      │
│  (직원용)        │         │  (IT 관리자)     │
│  React + Vite   │         │  React + Vite   │
└────────┬────────┘         └────────┬────────┘
         │                            │
         └─────────┬──────────────────┘
                   │ HTTPS + JWT
                   ▼
         ┌─────────────────────┐
         │  FastAPI Backend     │
         │  (Python 3.11)       │
         └──┬──────────────┬────┘
            │              │
            ▼              ▼
     ┌────────────┐ ┌──────────────────┐
     │ PostgreSQL │ │ Naver Works      │
     │   (자산,    │ │ ─ OAuth 2.0      │
     │   할당,     │ │ ─ Bot API 2.0    │
     │   직원캐시)  │ │ ─ Directory API  │
     └────────────┘ └──────────────────┘
```

## 2. 기술 스택

| 레이어 | 기술 | 버전 | 선정 사유 |
|---|---|---|---|
| Backend | FastAPI | 0.115+ | 비동기, OpenAPI 자동 생성, 친숙도 |
| ORM | SQLAlchemy | 2.0 | async 지원, type-safe |
| Migration | Alembic | 1.13+ | SQLAlchemy 표준 |
| DB | PostgreSQL | 16 | 트랜잭션, JSONB, 외래키 |
| QR | qrcode + reportlab | 7+ / 4+ | QR 생성 + A4 라벨 PDF |
| Auth | python-jose, authlib | 3.3+ / 1.3+ | JWT, OAuth 2.0 client |
| HTTP Client | httpx | 0.27+ | async, retry |
| Frontend | React + TS | 18 / 5 | 표준 |
| Build | Vite | 5+ | 빠른 dev server |
| Mobile QR | html5-qrcode | 2.3+ | 카메라 + QR 디코딩 |
| UI | Tailwind + shadcn/ui | latest | 빠른 프로토타이핑 |
| Charts | Recharts | 2+ | 대시보드 차트 |
| Container | Docker Compose | 2+ | 개발 환경 통합 |

## 3. 데이터 모델

### 3.1 ERD (간략)

```
employees ──┐
            ├─< assignments >─── assets ───< audit_logs
            │
employees ──┘ (actor_id)
```

### 3.2 테이블 정의

#### `employees`
네이버웍스 Directory에서 동기화. 자체 마스터 아님.

```sql
CREATE TABLE employees (
    id              BIGSERIAL PRIMARY KEY,
    nw_user_id      VARCHAR(64) UNIQUE NOT NULL,    -- Naver Works user ID
    email           VARCHAR(255) NOT NULL,
    name            VARCHAR(100) NOT NULL,
    department      VARCHAR(100),
    role            VARCHAR(20) DEFAULT 'user',     -- 'admin' | 'user'
    is_active       BOOLEAN DEFAULT TRUE,
    last_synced_at  TIMESTAMPTZ NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_employees_email ON employees(email);
CREATE INDEX idx_employees_nw ON employees(nw_user_id);
```

#### `assets`

```sql
CREATE TYPE asset_category AS ENUM ('pc', 'notebook', 'monitor', 'printer');
CREATE TYPE asset_status AS ENUM ('available', 'assigned', 'maintenance', 'retired');

CREATE TABLE assets (
    id              BIGSERIAL PRIMARY KEY,
    asset_no        VARCHAR(32) UNIQUE NOT NULL,     -- e.g. "MS-NB-0152"
    qr_token        VARCHAR(64) UNIQUE NOT NULL,     -- URL-safe, secret-ish
    category        asset_category NOT NULL,
    model           VARCHAR(200) NOT NULL,
    serial          VARCHAR(100),
    status          asset_status DEFAULT 'available',
    location        VARCHAR(200),                    -- 마지막으로 보고된 위치
    purchased_at    DATE,
    notes           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_assets_status ON assets(status);
CREATE INDEX idx_assets_category ON assets(category);
```

#### `assignments`
자산-직원 할당 이력. 모든 인수/반납/이동 이벤트가 여기 기록됨.

```sql
CREATE TYPE assignment_action AS ENUM ('assigned', 'returned', 'moved');

CREATE TABLE assignments (
    id              BIGSERIAL PRIMARY KEY,
    asset_id        BIGINT NOT NULL REFERENCES assets(id),
    employee_id     BIGINT REFERENCES employees(id),  -- moved 시 NULL 가능
    actor_id        BIGINT NOT NULL REFERENCES employees(id),  -- 이 액션을 한 사람
    action          assignment_action NOT NULL,
    location        VARCHAR(200),
    note            TEXT,
    occurred_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_assignments_asset ON assignments(asset_id, occurred_at DESC);
CREATE INDEX idx_assignments_employee ON assignments(employee_id, occurred_at DESC);
```

> **현재 할당자 조회 쿼리**: `assignments`에서 `asset_id` 기준 가장 최근 row 가져오면 됨. `action='returned'`이면 미할당 상태.

#### `audit_logs`

```sql
CREATE TABLE audit_logs (
    id              BIGSERIAL PRIMARY KEY,
    actor_id        BIGINT REFERENCES employees(id),
    actor_email     VARCHAR(255),                    -- denormalize: 직원 삭제 후에도 추적
    event_type      VARCHAR(50) NOT NULL,            -- 'asset.created', 'assignment.action'
    target_type     VARCHAR(50),                     -- 'asset', 'employee'
    target_id       BIGINT,
    payload         JSONB,
    ip              INET,
    user_agent      TEXT,
    occurred_at     TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_audit_actor ON audit_logs(actor_id, occurred_at DESC);
CREATE INDEX idx_audit_target ON audit_logs(target_type, target_id);
```

## 4. API 사양 (주요 엔드포인트)

### 4.1 인증

| Method | Path | 설명 |
|---|---|---|
| GET | `/api/v1/auth/nw/login` | NW OAuth 2.0 redirect 시작 |
| GET | `/api/v1/auth/nw/callback` | NW OAuth callback → JWT 발급 |
| POST | `/api/v1/auth/refresh` | JWT 갱신 |
| GET | `/api/v1/auth/me` | 현재 로그인 직원 정보 |

### 4.2 자산

| Method | Path | 권한 | 설명 |
|---|---|---|---|
| POST | `/api/v1/assets` | Admin | 자산 등록 (QR 토큰 자동 발급) |
| GET | `/api/v1/assets` | Admin | 자산 목록 (검색/필터) |
| GET | `/api/v1/assets/{id}` | Admin | 자산 상세 |
| GET | `/api/v1/assets/by-token/{qr_token}` | User | QR 스캔 후 조회 |
| PATCH | `/api/v1/assets/{id}` | Admin | 자산 수정 |
| GET | `/api/v1/assets/{id}/qr.pdf` | Admin | 단일 QR 라벨 PDF |
| POST | `/api/v1/assets/qr-batch.pdf` | Admin | 다중 QR 라벨 PDF (A4 16개씩) |

### 4.3 할당

| Method | Path | 권한 | 설명 |
|---|---|---|---|
| POST | `/api/v1/assignments/assign` | User | 인수 (본인) |
| POST | `/api/v1/assignments/return` | User | 반납 (본인) |
| POST | `/api/v1/assignments/move` | User | 위치 이동 |
| GET | `/api/v1/assets/{id}/history` | Admin | 할당 이력 |

### 4.4 직원

| Method | Path | 권한 | 설명 |
|---|---|---|---|
| GET | `/api/v1/employees` | Admin | 직원 목록 |
| POST | `/api/v1/employees/sync` | Admin | NW Directory 수동 동기화 |
| GET | `/api/v1/employees/{id}/assets` | Admin | 직원이 보유한 자산 목록 |

### 4.5 통계

| Method | Path | 권한 | 설명 |
|---|---|---|---|
| GET | `/api/v1/stats/dashboard` | Admin | 대시보드용 집계 |

## 5. 통합 아키텍처

### 5.1 네이버웍스 (단일 외부 통합)

#### OAuth 2.0 Flow (직원 SSO)

```
1. 직원이 PWA 접속 → /api/v1/auth/nw/login
2. 서버 → NW authorize URL로 302 redirect
   https://auth.worksmobile.com/oauth2/v2.0/authorize
   ?client_id={CLIENT_ID}
   &redirect_uri={CALLBACK}
   &response_type=code
   &scope=user.read
   &state={CSRF_TOKEN}
3. 직원이 NW에서 동의 → callback에 code 전달
4. 서버: code → access_token 교환 (token endpoint)
5. 서버: access_token으로 user info 조회
6. 서버: employees 테이블에서 nw_user_id 매칭 (없으면 자동 생성)
7. 서버: 자체 JWT 발급 → PWA로 redirect
```

#### Directory API (직원 동기화)

- 인증: Service Account + Private Key (JWT Bearer)
- 엔드포인트: `GET /v1.0/users` (페이지네이션)
- 빈도: 1일 1회 cron + 관리자 수동 트리거
- 매칭 키: `nw_user_id` (NW의 userId 필드)

#### Bot API 2.0 (알림)

- Bot 등록 후 IT팀 채널(또는 1:N message room)에 초대
- 자산 액션 발생 시 `POST /v1.0/bots/{botId}/channels/{channelId}/messages`
- 메시지 형식: text (Phase 1), flex card (Phase 2)
- 실패 시: audit_logs에 warning 기록 (사용자 액션은 차단하지 않음)

## 6. 보안

### 6.1 JWT
- 알고리즘: RS256 (asymmetric, 키 회전 가능)
- 페이로드: `{ sub: employee_id, role: 'admin'|'user', exp, iat }`
- 만료: access 1시간 / refresh 30일
- 저장: PWA는 메모리 + httpOnly cookie (refresh)

### 6.2 권한
- `role`은 employees 테이블에 컬럼 (Phase 1: 수동 지정)
- IT팀 멤버를 admin으로 표시
- API 미들웨어에서 `Depends(require_admin)` 데코레이터 사용

### 6.3 QR 토큰 보안
- UUID v4 + base64 → 22자 (예: `dQw4w9WgXcQabc-XYZ123`)
- 토큰을 가진 사람이 자산 페이지 접근 가능 (의도적)
- 단, 액션(인수/반납)은 SSO 로그인 필요
- 토큰 노출 위험 시 관리자가 재발급 (이전 라벨 폐기)

## 7. 배포

### Phase 1 (개발)
- `docker-compose.yml`로 PostgreSQL + backend 동시 실행
- 환경변수: `.env` 파일 (NW credentials만)

### Phase 1 (운영)
- 단일 서버 (작은 VM, 4vCPU/8GB) 충분
- HTTPS는 Cloudflare Tunnel 또는 Caddy reverse proxy
- DB 백업: 일일 dump → S3 (또는 Naver Cloud Object Storage)

## 8. 디렉토리 구조

```
zeroset-mvp/
├── docs/
│   ├── PRD.md
│   └── ARCHITECTURE.md (이 문서)
├── backend/
│   ├── pyproject.toml
│   ├── alembic/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── core/          # JWT, security, deps
│   │   ├── models/        # SQLAlchemy
│   │   ├── schemas/       # Pydantic
│   │   ├── api/v1/        # 엔드포인트
│   │   ├── services/      # 비즈니스 로직 (qr, asset, assignment)
│   │   └── integrations/  # nw_client (네이버웍스 only)
│   └── tests/
├── frontend-admin/        # IT 관리자 웹
└── frontend-pwa/          # 직원 모바일 PWA
```

## 9. 테스트 전략

- **Unit**: 모델, 서비스 로직 (pytest, in-memory SQLite 가능)
- **Integration**: API 엔드포인트 (pytest + httpx + testcontainers PostgreSQL)
- **External Mock**: NW는 `respx`로 HTTP mock
- **E2E**: Phase 1에서는 manual (Playwright는 Phase 2)

목표 커버리지: backend 70% (services는 90%+)
