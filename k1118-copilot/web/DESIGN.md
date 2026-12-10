---
version: alpha
name: k1118-copilot 작업 화면
description: K-IFRS 1118호 전환 코파일럿 시연 화면(회계사가 쓰는 작업형 화면)
colors:
  primary: "#14110f"
  ink-2: "#2c2825"
  muted: "#58514c"
  paper: "#f5f1ea"
  sheet: "#fffdfa"
  paper-3: "#e9e4d9"
  rule: "#dbd7ce"
  grid: "#e2ddd4"
  accent: "#fc6b33"
  accent-soft: "#fed8c4"
  focus: "#d84a00"
  green: "#246e3a"
  green-soft: "#d3edd7"
  contour: "#a67c5c"
  contour-deep: "#7f512d"
  water: "#628699"
  water-deep: "#335e74"
  danger: "#b02a2d"
  danger-soft: "#ffdfdc"
  annot: "#e3262d"
typography:
  display:
    fontFamily: Pretendard
    fontSize: 26px
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: -0.02em
  heading:
    fontFamily: Pretendard
    fontSize: 17px
    fontWeight: 700
    lineHeight: 1.3
  body:
    fontFamily: Pretendard
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: Pretendard
    fontSize: 12px
    fontWeight: 500
    lineHeight: 1.4
  figure:
    fontFamily: Red Hat Mono
    fontSize: 13px
    fontWeight: 500
    lineHeight: 1.4
rounded:
  none: 0px
  key: 6px
  sheet: 3px
spacing:
  xs: 4px
  sm: 8px
  md: 14px
  lg: 20px
  xl: 32px
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.primary}"
    rounded: "{rounded.key}"
    height: 40px
  button-secondary:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.primary}"
    rounded: "{rounded.key}"
    height: 40px
  sheet:
    backgroundColor: "{colors.sheet}"
    rounded: "{rounded.sheet}"
---

hallmark: furrow
<!-- 출처 표지(훅 호환): hallmark: furrow, deal: manual -->

## Overview

회계사가 공시 손익계산서를 K-IFRS 1118호(IFRS 18) 다섯 칸으로 옮기며 근거를 확인하는 작업형 화면이다. 심사위원은 3분 시연 영상으로 본다. 그래서 화면은 감사 조서처럼 읽혀야 하고, 영상 속 작은 크기에서도 「전환 전 | 전환 후」 두 표와 판정 표지가 한눈에 갈려야 한다.

- 테마: Hallmark **Furrow**(`deal: manual`). 테마 설명이 「작업 기록의 목소리, 괘선 친 장부」(records·compliance·inspection)라 회계 조서와 맞는다. Cobalt는 지금 화면(흰 바탕+파랑)과 거의 같아 바뀐 것이 안 보이고, Blueprint·Rim은 어두운 바탕이라 숫자 표가 많은 화면에서 읽기 어렵고, Wayfind는 전부 고정폭 글꼴이라 한글이 안 맞아 버렸다.
- 지도(survey map)·노트 격자 같은 테마 고유 장식은 쓰지 않는다. 작업 화면이라 「The book as an index: 흰 종이 위 괘선 표」 범위만 가져온다.
- 미학 방향 한 줄: 마닐라 조서 바탕 위에 흰 장부 종이를 놓고, 잉크 괘선과 귤색 하나로 행동을 표시하는 회계 작업대.

## Colors

- 바탕 `paper` #f5f1ea(마닐라), 표·카드 종이 `sheet` #fffdfa, 잉크 `primary` #14110f, 보조 글 `muted` #58514c, 행 괘선 `rule` #dbd7ce.
- 강조색은 `accent` #fc6b33(귤색) 하나다. 글자색으로 쓰지 않고 잉크 글자를 얹은 채우기로만 쓴다(주 버튼, 고른 연도, 선택한 줄 표시). 포커스 링은 `focus` #d84a00.
- 의미색은 판정 표지와 1118호 범주에만 쓴다. 테마 안의 색에서 파생했다.
  - 판정: 확정=`green`, 검토 필요=`contour-deep`, 보류=`muted`, 근거 없음=`danger`, AI 제안=`water-deep`.
  - 범주: 영업=`accent`, 투자=`green`, 재무=`water`, 법인세=`contour`, 중단영업=`muted`, 보류=`danger`. 범주는 색만으로 구분하지 않고 칩 글자(「영업」 등)를 항상 같이 쓴다.
- 다크 모드는 두지 않는다. 시연 영상을 밝은 화면으로 녹화하기 때문이다.

## Typography

- 한글 본문·제목: Pretendard(jsDelivr `pretendard@1.3.9`, SIL OFL 1.1). 테마의 Red Hat Display·Text는 한글 글리프가 없어 Pretendard로 바꿨다.
- 금액·연도·초 같은 숫자: Red Hat Mono 500(Google Fonts, SIL OFL), `tabular-nums`. 테마 규칙대로 라벨·칩·제목에는 고정폭을 쓰지 않는다.
- 제목은 문장형, 대문자 자간 라벨·키커 없음.

## Layout

- 콘텐츠 폭 최대 1240px, 가운데 정렬, 좌우 여백 20px.
- 머리띠: 잉크(`primary`) 판 위에 종이색 제목. 시연 영상 첫 장면에서 바뀐 화면이 바로 보이게 하는 연출 하나다.
- 표: 목록 위 1px 잉크 괘선, 줄 사이 `rule` 괘선, 합계 줄 위 2px 잉크 괘선.

## Elevation & Depth

- 그림자는 종이(`sheet`) 카드 하나에만 낮게 쓴다: `0 1px 0 rule, 0 8px 18px -14px` 잉크 25%. 테두리와 그림자를 겹쳐 두껍게 만들지 않는다.

## Shapes

- 종이 카드 모서리 3px, 버튼·입력 6px(성형 키), 칩 3px. 알약형은 쓰지 않는다.

## Components

- 기반 라이브러리 없음(정적 HTML). 부품은 직접 만들되 아래 모양만 쓴다.
- 주 버튼: 귤색 채우기+잉크 글자, 위쪽 밝은 안쪽 선, 누르면 1px 내려감. 보조 버튼: 종이색+`rule` 테두리.
- 판정 표지: 테두리 없는 연한 바탕+진한 글자.
- 범주 줄 표시: 첫 칸 앞 8px 사각 표지(색 띠 `border-left` 대신).

## Video

- 시연 영상(`docs/video/`)은 이 화면과 같은 토큰을 쓴다. 장면 카드 1920x1080, 제목 Pretendard 700, 숫자 Red Hat Mono.
- 강조 상자 `annot` #e3262d: 영상에서 짚는 곳에만 4px 빨간 테두리 상자와 빨간 이름표를 붙인다. 화면 앱 자체에는 쓰지 않는다. 한 장면에 상자 두 개까지.

## Do's and Don'ts

- Do: 숫자는 Red Hat Mono, 오른쪽 정렬, `tabular-nums`.
- Do: 모든 버튼·입력에 `:focus-visible` 링.
- Don't: 귤색을 글자색으로 쓰기, 색 `border-left` 띠, 카드 안 카드, 키커, 이모지 아이콘, 보라 그라디언트.
- Don't: 기본 시스템 글꼴 그대로 두기, `transition: all`.
- Don't: 눈에 띄는 연출을 머리띠 말고 더 넣기.
