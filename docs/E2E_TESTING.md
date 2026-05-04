# ZeroSet MVP — E2E 테스트 환경 구성 & 사용 가이드

> 깨끗한 머신에서 처음부터 끝까지 실행하는 전체 플로우.
> 시연(2026-05-04)에서 검증된 절차입니다.

---

## 1. 사전 요구사항

| 도구 | 버전 | 용도 |
|---|---|---|
| Docker / Docker Desktop | 25+ (Compose v2) | DB + backend |
| Node.js | 20+ | PWA dev server |
| pnpm | 9+ | PWA 패키지 |
| OpenSSL | 1.1+ | JWT RSA 키 페어 |
| `gh` CLI (선택) | — | PR 작업용 |
| 현대 브라우저 | Chrome/Edge | PWA + Swagger |

확인:

```bash
docker --version && node --version && pnpm --version && openssl version
```

---

## 2. 저장소 가져오기

```bash
git clone https://github.com/sardasy/zeroset-mvp.git
cd zeroset-mvp
git checkout fix/enum-mapping-and-migration   # PR #1 머지 전이라면
```

---

## 3. 환경 변수 & 비밀키 준비

### 3.1 `.env` 생성

```bash
cp .env.example .env
```

`.env`에서 **반드시 수정해야 할 줄**:

```ini
# Docker bind-mount(./backend:/app) 경로에 맞춤
JWT_PRIVATE_KEY_PATH=/app/secrets/jwt_private.pem
JWT_PUBLIC_KEY_PATH=/app/secrets/jwt_public.pem
```

NW(네이버웍스) 자격증명은 일단 비워둬도 됩니다. 자산 액션은 작동하고, Bot 알림만 무음 실패합니다.

### 3.2 JWT RSA 키 페어 생성

```bash
mkdir -p backend/secrets
openssl genrsa -out backend/secrets/jwt_private.pem 2048
openssl rsa -in backend/secrets/jwt_private.pem -pubout -out backend/secrets/jwt_public.pem
```

`backend/secrets/`는 `.gitignore`에 포함되어 커밋되지 않습니다.

### 3.3 (선택) NW credentials 설정

실제 SSO 로그인까지 테스트하려면:

```ini
NW_CLIENT_ID=<발급된 OAuth Client ID>
NW_CLIENT_SECRET=<발급된 Client Secret>
NW_SERVICE_ACCOUNT=<service@your-domain>
NW_PRIVATE_KEY_PATH=/app/secrets/nw_private.key
NW_BOT_ID=<Bot ID>
NW_NOTIFICATION_CHANNEL_ID=<IT팀 채널 ID>
```

`backend/secrets/nw_private.key`에 NW Developer Console에서 받은 private key 배치.

NW 미설정 시 동작:

- ✅ JWT 직접 발급 → 자산 등록·조회·인수·반납·이동 모두 가능
- ❌ `/auth/nw/login` → 502 (NW callback 실패)
- ⚠️ Bot 알림 → audit_logs에 warning만, 액션은 성공

---

## 4. 스택 기동

### 4.1 DB + Backend (Docker)

```bash
docker compose up -d
```

상태 확인:

```bash
docker compose ps
# db: healthy, backend: Up
curl http://localhost:8000/health
# {"status":"ok"}
```

### 4.2 마이그레이션 적용

```bash
docker compose exec backend alembic upgrade head
```

마지막 줄이 `Running upgrade … -> 0005, Add photo_url column`이면 정상.

> **에러로 멈추면** PR #1이 아직 master에 머지되지 않은 것입니다. PR의 마이그레이션 패치가 필요합니다.

### 4.3 Mobile PWA dev 서버

별도 터미널:

```bash
cd frontend-pwa
pnpm install     # 첫 실행만
pnpm dev
# Vite at http://localhost:5174
```

### 4.4 모든 서비스 헬스 체크

```bash
curl -s http://localhost:8000/health         # {"status":"ok"}
curl -sI http://localhost:8000/docs          # 200
curl -sI http://localhost:5174/              # 200
docker compose exec db pg_isready -U zeroset # accepting connections
```

---

## 5. 테스트용 admin 계정 + JWT 발급

NW 미설정 시 SSO를 우회해 admin 직원을 직접 INSERT:

```bash
docker compose exec -T -e PGCLIENTENCODING=UTF8 db psql -U zeroset -d zeroset \
  -c "INSERT INTO employees (nw_user_id, email, name, department, role, is_active, last_synced_at)
      VALUES ('demo_admin', 'admin@demo.local', 'Demo Admin', 'IT', 'admin', true, NOW())
      RETURNING id;"
```

> 한글 이름을 넣고 싶으면 `psql` 직접 입력 대신 ORM/API 경로를 써야 합니다 — Windows 호스트에서 `docker exec`로 한글 SQL을 보내면 mojibake가 됩니다.

JWT 발급 (60분 access + 30일 refresh):

```bash
docker compose exec -T backend python -c "
from app.core.security import create_access_token, create_refresh_token
print('ACCESS=' + create_access_token(1, 'admin'))
print('REFRESH=' + create_refresh_token(1))
"
```

`ACCESS=...` 값을 환경변수로 export:

```bash
export TOKEN="eyJhbGc..."
```

---

## 6. E2E 시나리오 (curl 기준)

### 6.1 자산 3건 등록

```bash
for i in 1 2 3; do
  case $i in
    1) NO=MS-NB-0001; CAT=notebook; MODEL="LG gram 14" ;;
    2) NO=MS-MN-0002; CAT=monitor;  MODEL="Dell U2723QE" ;;
    3) NO=MS-PR-0003; CAT=printer;  MODEL="HP LaserJet M404" ;;
  esac
  curl -s -X POST http://localhost:8000/api/v1/assets \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d "{\"asset_no\":\"$NO\",\"category\":\"$CAT\",\"model\":\"$MODEL\",\"serial\":\"SN-$i\"}" \
    | python -m json.tool
done
```

기대: HTTP 201 × 3, 각 응답에 `qr_token` 필드.

### 6.2 자산 목록 / 검색 / 필터

```bash
# 전체
curl -s http://localhost:8000/api/v1/assets -H "Authorization: Bearer $TOKEN" | python -m json.tool

# 카테고리 필터
curl -s "http://localhost:8000/api/v1/assets?category=notebook" -H "Authorization: Bearer $TOKEN"

# 키워드 검색 (asset_no 또는 model)
curl -s "http://localhost:8000/api/v1/assets?q=gram" -H "Authorization: Bearer $TOKEN"
```

### 6.3 QR 라벨 PDF (4×4=16개씩 A4)

```bash
curl -s -X POST http://localhost:8000/api/v1/assets/qr-batch.pdf \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"asset_ids":[1,2,3]}' \
  -o qr-labels.pdf
ls -lh qr-labels.pdf
```

PDF 열어서 QR 3개가 보이면 정상.

### 6.4 자산 조회 (QR 스캔 시뮬레이션)

위 6.1 응답에서 받은 `qr_token` 으로:

```bash
QR=<from-step-6.1>
curl -s "http://localhost:8000/api/v1/assets/by-token/$QR" \
  -H "Authorization: Bearer $TOKEN" | python -m json.tool
```

기대: `current_holder: null`, `status: "available"`.

### 6.5 인수 (assign)

```bash
curl -s -X POST http://localhost:8000/api/v1/assignments/assign \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  --data-raw '{"qr_token":"'"$QR"'","location":"Office 3F"}'
# {"status":"ok"}
```

재조회하면 `status: "assigned"`, `current_holder.id: 1`.

### 6.6 위치 이동 (move)

```bash
curl -s -X POST http://localhost:8000/api/v1/assignments/move \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  --data-raw '{"qr_token":"'"$QR"'","location":"Office 5F Meeting Room"}'
```

### 6.7 반납 (return)

```bash
curl -s -X POST http://localhost:8000/api/v1/assignments/return \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  --data-raw '{"qr_token":"'"$QR"'"}'
```

### 6.8 이력 + 대시보드

```bash
# 자산 이력 타임라인
curl -s http://localhost:8000/api/v1/assets/1/history \
  -H "Authorization: Bearer $TOKEN" | python -m json.tool

# 대시보드 집계
curl -s http://localhost:8000/api/v1/stats/dashboard \
  -H "Authorization: Bearer $TOKEN" | python -m json.tool
```

기대: assigned → moved → returned 3개 row, 대시보드 `available` 카운트가 다시 +1.

---

## 7. PWA 브라우저 시연

### 7.1 데스크톱 (NW 미설정 환경)

`frontend-pwa/dev-login.html` (시연용, **커밋하지 말 것**):

```html
<!doctype html><html><body>
<script>
  sessionStorage.setItem("access_token", "PASTE_TOKEN_HERE");
  sessionStorage.setItem("refresh_token", "PASTE_TOKEN_HERE");
  location.href = "/a/PASTE_QR_TOKEN_HERE";
</script>
</body></html>
```

`http://localhost:5174/dev-login.html` 접속 → 자산 페이지로 자동 이동.

### 7.2 실제 모바일 (카메라 QR 스캔)

PWA 카메라 권한은 **HTTPS or localhost** 만 허용됩니다. 같은 와이파이의 폰에서 테스트하려면:

**옵션 A — Cloudflare Tunnel (권장)**

```bash
cloudflared tunnel --url http://localhost:5174
# https://your-temp-domain.trycloudflare.com 발급
```

**옵션 B — Vite의 `--host` + 자체 서명 인증서**

```bash
cd frontend-pwa
pnpm dev --host    # http://192.168.x.x:5174 노출
```

> Chrome 안드로이드는 LAN IP에 한해 카메라 허용. iOS Safari는 HTTPS 필수.

폰 카메라로 6.3에서 인쇄한 PDF의 QR을 비추면:

1. `https://.../a/{token}` URL 인식
2. 미인증 상태면 `/api/v1/auth/nw/login`으로 리디렉션 (NW credentials 필요)
3. 인증 후 자산 페이지 → 인수/반납/이동 버튼

NW 없이 모바일까지 보고 싶다면, 폰 브라우저에서 dev-login.html을 열어 sessionStorage 주입 후 진행.

---

## 8. 자동화 테스트 (pytest)

회귀 방지용 pytest는 testcontainers로 격리 PostgreSQL을 띄웁니다 — Docker만 있으면 별도 DB 준비 불필요.

```bash
cd backend
uv sync                                # 또는 pip install -e .
uv run pytest -v                       # 전체
uv run pytest tests/test_asset_flow.py # 스모크만
uv run pytest --cov=app --cov-report=term-missing
```

> 현재 커버리지가 매우 낮음(스모크 1개 + 스텁 4개). PR #1의 enum 버그 회귀 방지 테스트 추가가 다음 우선순위입니다.

---

## 9. 체크리스트 (전체 E2E 통과 기준)

```
□ docker compose ps → backend Up, db healthy
□ alembic upgrade head → 0005 까지
□ POST /assets 201
□ POST /assets/qr-batch.pdf 200 + PDF 17KB+
□ GET /assets/by-token/{qr} 200, current_holder=null
□ POST /assignments/assign 201
□ GET /assets/by-token/{qr} 200, current_holder.id=1, status="assigned"
□ POST /assignments/move 201
□ POST /assignments/return 201
□ GET /assets/{id}/history 200, 3 rows
□ GET /stats/dashboard 200
□ PWA http://localhost:5174 → 200
□ pytest 통과
```

---

## 10. 정리(cleanup)

```bash
# DB 데이터 보존하면서 정지
docker compose stop

# 완전 정리 (DB 데이터 삭제)
docker compose down -v

# JWT/NW 키 삭제
rm -rf backend/secrets/

# PWA dev 서버는 Ctrl+C
```

---

## 11. 자주 부딪치는 트러블슈팅

| 증상 | 원인 | 처방 |
|---|---|---|
| `alembic upgrade head` 가 `type "asset_category" already exists` | 이전 실행에서 enum이 남음 | `docker compose down -v` 후 재시도. 그래도 나면 PR #1 마이그레이션 패치 필요 |
| `POST /assets` 가 500 + `invalid input value for enum: "NOTEBOOK"` | 모델의 `values_callable` 누락 | PR #1 머지/체크아웃 |
| `GET /assets/by-token/...` 500 + `InFailedSQLTransactionError` | 동일 root, inventory_audit 쿼리에서 enum `'OPEN'` 바인딩 | 동상 |
| PWA 카메라 검정 화면 | HTTP에서 카메라 차단 | localhost 또는 HTTPS 사용 |
| 한글 직원명이 mojibake | psql 클라이언트 codepage | API(`POST /employees/sync`) 또는 `PGCLIENTENCODING=UTF8` 환경변수로 INSERT |
| `JWT_PRIVATE_KEY_PATH` 에러 | 컨테이너 안 경로 불일치 | `.env`의 `/run/secrets/...`을 `/app/secrets/...`로 수정 |
| backend 컨테이너 재시작 루프 | uvicorn `--reload`가 변경 감지 못 함 | `docker compose restart backend` |

---

## 12. 변경 이력

| 버전 | 날짜 | 내용 |
|---|---|---|
| 1.0 | 2026-05-04 | 초안 — 시연 검증 절차 기반 작성 |
