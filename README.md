# ZeroSet MVP

중소기업용 IT 자산 관리 시스템 (QR + 네이버웍스)

## 주요 문서

- [PRD](docs/PRD.md) — 무엇을 만드는가
- [ARCHITECTURE](docs/ARCHITECTURE.md) — 어떻게 만드는가
- [CLAUDE.md](CLAUDE.md) — Claude Code 작업 규칙

## 빠른 시작

### 1. 사전 준비

#### 네이버웍스
1. [Developer Console](https://developers.worksmobile.com) 로그인
2. 새 앱 등록 → OAuth Scopes: `bot`, `bot.read`, `directory.read`, `user.read`
3. Service Account + Private Key 발급
4. Bot 등록 → IT팀 채널에 초대 → Bot ID + Channel ID 확인

#### JWT 키 페어
```bash
mkdir -p backend/secrets
openssl genrsa -out backend/secrets/jwt_private.pem 2048
openssl rsa -in backend/secrets/jwt_private.pem -pubout -out backend/secrets/jwt_public.pem
```

### 2. 환경변수 설정

```bash
cp .env.example .env
# .env 편집해서 NW credentials 입력
```

### 3. 실행

```bash
docker-compose up -d
docker-compose exec backend alembic upgrade head
```

- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Admin Web: http://localhost:5173
- Mobile PWA: http://localhost:5174

### 4. 첫 자산 등록

1. 관리자 웹 → 네이버웍스 SSO 로그인
2. 자산 등록 → "MS-NB-0001" 노트북 등록
3. QR 라벨 PDF 출력 → 노트북에 부착
4. 본인 폰으로 QR 스캔 → 인수 액션
5. 네이버웍스 IT팀 채널에 알림 도착 확인

## 디렉토리

```
zeroset-mvp/
├── docs/                    # PRD, ARCHITECTURE
├── backend/                 # FastAPI + PostgreSQL
│   ├── app/
│   ├── alembic/
│   └── tests/
├── frontend-admin/          # IT 관리자 웹 (React)
├── frontend-pwa/            # 직원 모바일 PWA (React)
├── docker-compose.yml
└── CLAUDE.md
```

## Phase 1 구현 순서

`docs/PRD.md`의 Phase 1 기능 요구사항(F1~F5)을 다음 순서로 구현:

1. DB 마이그레이션 (employees, assets, assignments, audit_logs)
2. 네이버웍스 OAuth SSO 플로우
3. 자산 등록 + QR 토큰 + PDF 라벨
4. 모바일 PWA QR 스캐너
5. 인수/반납/이동 액션 + 네이버웍스 봇 알림
6. 직원 Directory 동기화 cron
7. 관리자 대시보드

각 단계는 별도 git branch + PR 권장.

## 라이선스

Proprietary (Milim Syscon 내부용)
