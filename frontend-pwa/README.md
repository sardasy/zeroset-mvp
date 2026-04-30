# Frontend (Mobile PWA)

직원이 본인 폰에서 사용하는 모바일 PWA. QR 스캔이 핵심.

## 초기 셋업

```bash
pnpm create vite . --template react-ts
pnpm install
pnpm add html5-qrcode react-router-dom axios
pnpm add -D tailwindcss postcss autoprefixer vite-plugin-pwa
pnpm dlx tailwindcss init -p
```

`vite.config.ts`에 PWA 플러그인 설정 (manifest, service worker).

## 핵심 화면 (Phase 1)

1. **/auth/callback** — 네이버웍스 OAuth redirect 후 token 저장 → `/scan` 이동
2. **/scan** — html5-qrcode 카메라 활성화 → QR 인식되면 `/a/{token}` 이동
3. **/a/[token]** — 자산 정보 + 현재 할당자 + [인수] [반납] [이동] 버튼
4. **/me/assets** — 본인이 할당받은 자산 목록

## QR 스캐너 구현 팁

- 카메라 권한은 명시적으로 요청 (브라우저별 다름)
- iOS Safari는 HTTPS 필수 (개발 시 ngrok 또는 mkcert)
- QR 인식 후 카메라 즉시 정지 → 라우팅 (race condition 주의)

```tsx
import { Html5Qrcode } from 'html5-qrcode';

const scanner = new Html5Qrcode('reader');
await scanner.start(
  { facingMode: 'environment' },
  { fps: 10, qrbox: 250 },
  (decoded) => {
    scanner.stop();
    const token = new URL(decoded).pathname.split('/').pop();
    navigate(`/a/${token}`);
  },
  () => { /* ignore scan errors */ },
);
```

## 인증 처리

- access token: 메모리 (React state)
- refresh token: httpOnly cookie (서버에서 설정)
- 401 → refresh → retry. refresh 실패 → `/api/v1/auth/nw/login`로 redirect

## 디자인 시스템

큰 버튼(min-height 56px), 한 화면에 한 가지 액션. 모바일 가독성 우선.
색상은 의미 단순화 — 액션 버튼은 primary, 위험(반납)은 amber, 취소는 ghost.
