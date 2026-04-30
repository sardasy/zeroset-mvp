# Frontend (Admin Web)

IT 관리자용 React 대시보드. **이 디렉토리는 의도적으로 비어 있습니다** —
Claude Code가 첫 작업 시 Vite 템플릿을 생성하도록 합니다.

## 초기 셋업 명령

```bash
pnpm create vite . --template react-ts
pnpm install
pnpm add @tanstack/react-query axios react-router-dom react-hook-form zod
pnpm add -D tailwindcss postcss autoprefixer
pnpm dlx tailwindcss init -p
pnpm add lucide-react recharts date-fns
```

## 핵심 페이지 (Phase 1)

- `/login` — "네이버웍스로 로그인" 버튼만
- `/dashboard` — 통계 카드 + 자산 테이블 (PRD §6 F4 + 첨부 목업 참조)
- `/assets/new` — 자산 등록 폼 (자산번호, 모델, 시리얼, 카테고리, 구매일)
- `/assets/[id]` — 자산 상세 + 할당 이력 타임라인
- `/assets/qr-batch` — 다중 선택 → QR 라벨 PDF 다운로드
- `/employees` — 직원 목록 + "네이버웍스 동기화" 버튼

## API 클라이언트

`src/api/client.ts`에서 axios + JWT interceptor 설정. 401 시 refresh token으로 재발급, 실패 시 `/login`으로 리다이렉트.

## 디자인 시스템

shadcn/ui + Tailwind. 첨부했던 목업과 동일한 톤 (flat, 0.5px borders, 페일한 테이블).
색상은 status에 의미 부여:
- 온라인/할당됨: green
- 오프라인/미할당: gray
- 사용자 불일치/이상: amber
