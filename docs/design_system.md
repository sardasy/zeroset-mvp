# ZeroSet Design System

> 자산관리 SaaS 대시보드를 위한 디자인 시스템 가이드라인
> 4개 핵심 화면(대시보드, 자산 목록, 라이선스 현황, 통계 보고서) 기반

---

## 1. 디자인 원칙 (Design Principles)

| 원칙 | 설명 |
|------|------|
| **명료성 (Clarity)** | 데이터 중심 화면이므로 정보 위계가 즉각 파악되어야 함 |
| **일관성 (Consistency)** | 모든 화면에서 동일한 컴포넌트, 간격, 색상 규칙 적용 |
| **데이터 가독성** | 차트, 테이블, 카드의 정보 밀도와 여백의 균형 유지 |
| **미니멀 컬러** | 보라색 단일 Primary + 데이터 시각화 전용 팔레트 분리 |
| **카드 기반 레이아웃** | 화이트 카드 + 라벤더 배경의 부드러운 대비 |

---

## 2. 컬러 시스템 (Color System)

### 2.1 Brand Colors

| 토큰 | HEX | 용도 |
|------|-----|------|
| `--brand-primary` | `#7C3AED` | 메인 브랜드, 주요 버튼, 활성 메뉴 |
| `--brand-primary-hover` | `#6D28D9` | 버튼 hover 상태 |
| `--brand-primary-light` | `#EDE9FE` | 활성 메뉴 배경, Tag 배경 |
| `--brand-secondary` | `#A78BFA` | 보조 강조, 차트 보조 색상 |

### 2.2 Neutral Colors

| 토큰 | HEX | 용도 |
|------|-----|------|
| `--bg-app` | `#F4F4F8` | 앱 전체 배경 (라벤더 톤 그레이) |
| `--bg-surface` | `#FFFFFF` | 카드, 모달, 패널 배경 |
| `--bg-subtle` | `#F9FAFB` | 테이블 헤더, 호버 행 |
| `--border-default` | `#E5E7EB` | 카드 보더, 구분선 |
| `--border-subtle` | `#F3F4F6` | 테이블 행 구분선 |
| `--text-primary` | `#111827` | 주요 텍스트, 제목 |
| `--text-secondary` | `#4B5563` | 본문, 라벨 |
| `--text-tertiary` | `#9CA3AF` | 보조 정보, placeholder |
| `--text-disabled` | `#D1D5DB` | 비활성 텍스트 |

### 2.3 Semantic Colors (상태 표시)

| 토큰 | HEX | 용도 |
|------|-----|------|
| `--success` | `#10B981` | 정상, 활성, 라이선스 유효 |
| `--success-bg` | `#D1FAE5` | 성공 Tag 배경 |
| `--warning` | `#F59E0B` | 만료 임박, 주의 |
| `--warning-bg` | `#FEF3C7` | 경고 Tag 배경 |
| `--danger` | `#EF4444` | 만료, 오류, 위험 |
| `--danger-bg` | `#FEE2E2` | 오류 Tag 배경 |
| `--info` | `#3B82F6` | 정보, 신규 |
| `--info-bg` | `#DBEAFE` | 정보 Tag 배경 |

### 2.4 Data Visualization Palette

차트(도넛/바/라인)에서만 사용하는 카테고리 팔레트입니다. 색상 순서를 항상 동일하게 유지하여 차트 간 일관성을 확보합니다.

| 순서 | 토큰 | HEX |
|------|------|-----|
| 1 | `--chart-1` | `#7C3AED` (Purple) |
| 2 | `--chart-2` | `#EC4899` (Pink) |
| 3 | `--chart-3` | `#3B82F6` (Blue) |
| 4 | `--chart-4` | `#10B981` (Green) |
| 5 | `--chart-5` | `#F59E0B` (Amber) |
| 6 | `--chart-6` | `#06B6D4` (Cyan) |
| 7 | `--chart-7` | `#8B5CF6` (Violet) |
| 8 | `--chart-8` | `#F43F5E` (Rose) |

---

## 3. 타이포그래피 (Typography)

### 3.1 Font Family

```css
--font-sans: 'Pretendard', 'Noto Sans KR', -apple-system, BlinkMacSystemFont,
             'Segoe UI', Roboto, sans-serif;
--font-mono: 'JetBrains Mono', 'D2Coding', monospace; /* IP, MAC, 시리얼 표시용 */
```

### 3.2 Type Scale

| 토큰 | 크기 | Line-height | Weight | 용도 |
|------|------|-------------|--------|------|
| `--text-display` | 32px | 1.25 | 700 | 통계 카드 큰 숫자 (예: "100개") |
| `--text-h1` | 24px | 1.3 | 700 | 페이지 타이틀 |
| `--text-h2` | 20px | 1.4 | 600 | 카드 헤더, 섹션 제목 |
| `--text-h3` | 16px | 1.5 | 600 | 차트 제목, 서브 헤더 |
| `--text-body` | 14px | 1.5 | 400 | 본문, 테이블 셀 |
| `--text-body-strong` | 14px | 1.5 | 600 | 강조 본문, 테이블 헤더 |
| `--text-caption` | 12px | 1.4 | 400 | 보조 정보, 범례 |
| `--text-tiny` | 11px | 1.4 | 500 | Tag, Badge 내부 텍스트 |

### 3.3 Numeric (숫자 표기 규칙)

- KPI 카드 큰 숫자는 **tabular-nums** 적용 (`font-variant-numeric: tabular-nums`)
- IP/MAC/시리얼은 `--font-mono` 사용
- 천 단위 구분자 콤마 사용 (예: `1,234`)

---

## 4. 간격 시스템 (Spacing)

8px 그리드 기반.

| 토큰 | 값 | 용도 |
|------|-----|------|
| `--space-1` | 4px | 아이콘-텍스트 간격 |
| `--space-2` | 8px | Tag 내부 패딩 |
| `--space-3` | 12px | 입력 폼 내부 |
| `--space-4` | 16px | 카드 내부 기본 패딩 |
| `--space-5` | 20px | 카드 사이 간격 |
| `--space-6` | 24px | 섹션 패딩 |
| `--space-8` | 32px | 페이지 패딩 |
| `--space-10` | 40px | 큰 섹션 분리 |

---

## 5. 둥근 모서리 (Border Radius)

| 토큰 | 값 | 용도 |
|------|-----|------|
| `--radius-sm` | 4px | Tag, Badge |
| `--radius-md` | 8px | 버튼, 입력창 |
| `--radius-lg` | 12px | 카드, 모달 |
| `--radius-full` | 9999px | 아바타, 점(dot) |

---

## 6. 그림자 (Elevation)

| 토큰 | 값 | 용도 |
|------|-----|------|
| `--shadow-sm` | `0 1px 2px rgba(17, 24, 39, 0.04)` | 카드 기본 |
| `--shadow-md` | `0 4px 12px rgba(17, 24, 39, 0.06)` | 호버 카드, 드롭다운 |
| `--shadow-lg` | `0 12px 32px rgba(17, 24, 39, 0.12)` | 모달, 사이드 패널 |

---

## 7. 레이아웃 (Layout)

### 7.1 글로벌 구조

```
┌────────────────────────────────────────────────────┐
│  Top Header (height: 56px)                         │
├────────┬───────────────────────────────────────────┤
│        │                                           │
│        │                                           │
│Sidebar │           Main Content Area               │
│(220px) │           padding: 24px ~ 32px            │
│        │           background: --bg-app            │
│        │                                           │
└────────┴───────────────────────────────────────────┘
```

| 영역 | 사양 |
|------|------|
| **Sidebar** | 너비 220px, 배경 `--bg-surface`, 우측 보더 |
| **Top Header** | 높이 56px, 배경 white, 하단 보더 |
| **Main** | 배경 `--bg-app`, 패딩 24~32px |
| **Max Content Width** | 1440px (그 이상은 중앙 정렬) |

### 7.2 그리드

- 대시보드: 12 컬럼 그리드, gutter 20px
- KPI 카드 행: 4컬럼 균등 분할
- 차트 카드 행: 2~3컬럼 (콘텐츠 양에 따라 가변)

---

## 8. 컴포넌트 (Components)

### 8.1 Sidebar Navigation

- 로고 영역: 상단 56px, 좌측 정렬
- 메뉴 아이템: 높이 40px, 좌측 패딩 16px, 아이콘 + 텍스트
- **활성 상태**: 배경 `--brand-primary-light`, 텍스트/아이콘 `--brand-primary`, 좌측 4px 보더 `--brand-primary`
- **호버 상태**: 배경 `--bg-subtle`
- 그룹 헤더: 12px caption, `--text-tertiary`, uppercase 가능

### 8.2 KPI Card (통계 카드)

```
┌────────────────────────┐
│ 라벨 (text-caption)    │
│                        │
│ 100 개 (text-display)  │
│                        │
│ ▲ 5% 전월 대비 (옵션)  │
└────────────────────────┘
```

- 패딩: 20px 24px
- 배경: `--bg-surface`
- 모서리: `--radius-lg` (12px)
- 좌측 4px 컬러 액센트 바 (Primary 또는 Chart 컬러로 구분)
- 아이콘은 우측 상단 배치, 40x40 원형 light 배경

### 8.3 Chart Card

- 헤더: 좌측 제목(h3) + 우측 옵션(필터/기간)
- 본문: 차트 영역 (최소 240px height)
- **도넛 차트**: 중앙에 큰 숫자 + 하단 범례
- **바 차트**: 카테고리 팔레트 순서대로 색상 적용
- **범례(Legend)**: 12px caption, dot(8px) + 텍스트, 가로 정렬

### 8.4 Data Table

| 요소 | 사양 |
|------|------|
| 헤더 행 | 배경 `--bg-subtle`, 텍스트 `--text-body-strong`, 높이 44px |
| 본문 행 | 높이 48px, 하단 보더 `--border-subtle` |
| 호버 행 | 배경 `--bg-subtle` |
| 선택 행 | 배경 `--brand-primary-light` |
| 체크박스 컬럼 | 너비 40px, 좌측 정렬 |
| 정렬 아이콘 | 헤더 텍스트 우측, 14px |
| 페이지네이션 | 하단 우측, 페이지 번호 + 이전/다음 |

링크 텍스트(자산명 등)는 `--brand-primary` + 호버 시 underline.

### 8.5 Tag / Badge

```
[ 활성 ]  ← 라운드 12px, padding 2px 10px, font-size 11px, weight 500
```

| 상태 | 배경 | 텍스트 |
|------|------|--------|
| 활성/정상 | `--success-bg` | `--success` |
| 만료임박 | `--warning-bg` | `--warning` |
| 만료/오류 | `--danger-bg` | `--danger` |
| 정보/신규 | `--info-bg` | `--info` |
| 기본 | `--brand-primary-light` | `--brand-primary` |

### 8.6 Buttons

| 종류 | 배경 | 텍스트 | 보더 |
|------|------|--------|------|
| **Primary** | `--brand-primary` | white | none |
| **Secondary** | white | `--text-primary` | `--border-default` |
| **Ghost** | transparent | `--text-secondary` | none |
| **Danger** | `--danger` | white | none |

- 높이: 36px (default), 32px (small), 40px (large)
- 모서리: `--radius-md`
- 패딩: 0 16px
- 아이콘 + 텍스트 사이 8px

### 8.7 Form Controls

- **Input**: 높이 36px, 보더 `--border-default`, focus 시 `--brand-primary` 보더 + 그림자
- **Select**: Input과 동일 + 우측 chevron 아이콘
- **Checkbox/Radio**: 16x16, 체크 시 `--brand-primary` 배경
- **Search**: 좌측 search 아이콘, placeholder `--text-tertiary`

### 8.8 Side Panel (자산 상세)

- 너비: 360~420px
- 우측에서 슬라이드 인
- 헤더: 제목 + 닫기(×) 버튼
- 본문: 정의 리스트(Definition List) 형태로 라벨/값 쌍 나열
- QR/이미지: 카드 형태로 분리, 다운로드 버튼 포함
- 배경: `--bg-surface`, 좌측 그림자 `--shadow-lg`

### 8.9 Modal / Dialog

- 너비: 480px (small), 640px (medium), 800px (large)
- 패딩: 24px
- 헤더 + 본문 + 푸터(버튼 영역) 3단 구조
- 오버레이: `rgba(17, 24, 39, 0.4)`

---

## 9. 아이콘 (Iconography)

- **권장 라이브러리**: Lucide / Heroicons (Outline 기본)
- **기본 크기**: 16px (인라인), 20px (버튼/메뉴), 24px (카드 헤더)
- **stroke-width**: 1.5~2px
- 의미 일관성 유지: 자산=`server`, 라이선스=`key`, 통계=`bar-chart-3`, 사용자=`users`

---

## 10. 데이터 시각화 가이드 (Charts)

### 10.1 공통 규칙

- 색상은 `--chart-1` ~ `--chart-8` 순서대로 적용 (재사용 시 동일 카테고리는 동일 색상 유지)
- 그리드 라인: `--border-subtle`, 점선 권장
- 축 라벨: `--text-caption` (12px), `--text-tertiary`
- 툴팁: 흰 배경 + `--shadow-md` + `--radius-md`

### 10.2 도넛 차트 (Donut)

- 두께: 24px
- 중앙 텍스트: 큰 숫자 + 라벨 (예: "99 / 전체 자산")
- 호버 시 해당 세그먼트만 외곽으로 4px 확장

### 10.3 바 차트 (Bar)

- 막대 두께: 카테고리 수에 따라 가변, 최대 32px
- 막대 모서리: 상단만 `--radius-sm` (4px) 라운드
- 그룹 간 간격: 막대 두께의 50%

### 10.4 라인/에어리어 차트

- 선 두께: 2px
- 데이터 포인트: 호버 시에만 4px 원형 표시
- Area fill: 라인 색상의 12% opacity

---

## 11. 상태 / 인터랙션 (States & Motion)

### 11.1 상태

모든 상호작용 가능한 요소는 5가지 상태를 정의합니다.

| 상태 | 변화 |
|------|------|
| Default | 기본 |
| Hover | 배경 또는 보더 톤 한 단계 진하게, `--shadow-md` |
| Focus | `--brand-primary` 2px outline + 2px offset |
| Active | 약간 어둡게 (-4% lightness) |
| Disabled | opacity 0.5, cursor not-allowed |

### 11.2 모션

```css
--ease-out: cubic-bezier(0.16, 1, 0.3, 1);
--duration-fast: 120ms;
--duration-base: 200ms;
--duration-slow: 320ms;
```

- 호버/포커스: `--duration-fast`
- 모달/사이드 패널 슬라이드: `--duration-slow` + `--ease-out`
- 차트 진입 애니메이션: 400ms, 한 번만 실행

---

## 12. 접근성 (Accessibility)

- 텍스트 대비율: WCAG AA 이상 (본문 4.5:1, 큰 텍스트 3:1)
- 모든 인터랙티브 요소는 키보드 포커스 가능, focus ring 명시
- 차트 색상만으로 정보 전달하지 않음 (라벨/패턴 병행)
- 폼 라벨은 항상 명시적으로 연결 (`for`/`id`)
- Tag의 색상은 텍스트 라벨과 함께 사용

---

## 13. 컴포넌트 토큰 매핑 예시 (CSS Variables)

```css
:root {
  /* Brand */
  --brand-primary: #7C3AED;
  --brand-primary-hover: #6D28D9;
  --brand-primary-light: #EDE9FE;

  /* Neutral */
  --bg-app: #F4F4F8;
  --bg-surface: #FFFFFF;
  --bg-subtle: #F9FAFB;
  --border-default: #E5E7EB;
  --border-subtle: #F3F4F6;
  --text-primary: #111827;
  --text-secondary: #4B5563;
  --text-tertiary: #9CA3AF;

  /* Semantic */
  --success: #10B981;
  --warning: #F59E0B;
  --danger: #EF4444;
  --info: #3B82F6;

  /* Spacing */
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 20px;
  --space-6: 24px;

  /* Radius */
  --radius-sm: 4px;
  --radius-md: 8px;
  --radius-lg: 12px;

  /* Shadow */
  --shadow-sm: 0 1px 2px rgba(17, 24, 39, 0.04);
  --shadow-md: 0 4px 12px rgba(17, 24, 39, 0.06);
  --shadow-lg: 0 12px 32px rgba(17, 24, 39, 0.12);

  /* Motion */
  --duration-fast: 120ms;
  --duration-base: 200ms;
  --duration-slow: 320ms;
  --ease-out: cubic-bezier(0.16, 1, 0.3, 1);
}
```

---

## 14. 화면별 적용 패턴 요약

### 14.1 대시보드 (Dashboard)
- 상단: KPI 카드 4개 (균등 분할, 서로 다른 액센트 컬러)
- 중단: 도넛/바 차트 카드 3~4개
- 하단: 최근 로그 테이블 + 만료 예정 목록 테이블 2분할

### 14.2 자산 목록 (Asset List)
- 상단: 검색 + 필터 바 + 일괄 작업 버튼
- 본문: 데이터 테이블 (체크박스, 정렬, 페이지네이션)
- 우측: 행 선택 시 슬라이드 인되는 상세 패널 (QR 포함)

### 14.3 라이선스 현황 (License Status)
- 탭 전환 (구독/영구)
- 필터 + 검색
- 테이블 (남은 일수에 따라 Tag 컬러 가변: 정상/임박/만료)

### 14.4 통계 보고서 (Statistics Report)
- 기간/필터 선택
- 다양한 차트 카드 그리드 (도넛, 바, 멀티 시리즈)
- 우측 상단: 내보내기(Export) 버튼

---

## 15. 변경 이력 (Changelog)

| 버전 | 날짜 | 내용 |
|------|------|------|
| 1.0.0 | 2026-04-30 | 초안 작성 (4개 화면 기반 토큰/컴포넌트 정의) |
