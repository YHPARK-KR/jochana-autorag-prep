# k1118-copilot

K-IFRS 1118호(IFRS 18) 전환 때 회계사가 만들어야 하는 **3개년 비교 손익계산서 초안**을 만든다. 손익 계정마다 기준서 문단·회사 공시·회계법인 내부자료를 **AutoRAG**로 찾고, **Qwen** 좌석 세 개(분류·인용 감사·반증)가 서로 모르게 답한 뒤, 인용이 원문에 실제로 있는지와 3개년 합계가 보고 금액과 같은지는 **코드가 판정**한다. 결과는 초안이며 실무자 검토가 필요하다.

처리 흐름도: [docs/architecture.html](docs/architecture.html) · 판정 순서도: [docs/judge-flow.html](docs/judge-flow.html) · 계정 한 줄 시퀀스: [docs/sequence.html](docs/sequence.html) · 진행 계획표: [docs/plan.html](docs/plan.html) · 설계 메모: [설계.md](설계.md)

## 왜
- 1118호는 손익을 영업·투자·재무·법인세·중단영업 범주로 다시 나누고, 소급 적용이라 사업보고서에 실리는 3개년을 모두 새 기준으로 다시 짜야 한다.
- 선례가 없다. 모델 하나에 물으면 문단 번호를 지어내거나, 「지금 영업수익 안에 있으니 영업」처럼 근거가 틀린 답을 낸다. 영업손익 숫자가 바뀌는 일이라 틀린 답 하나가 손해다.
- 회계법인은 이미 재무제표·감사조서·회계정책 문서를 갖고 있다. 이것을 근거로 함께 검색하면 공시만으로는 「보류」인 계정(외환차이·파생상품 등)도 근거 있는 제안이 된다.

## 흐름
1. **수집**: OpenDART 인증키가 있으면 OpenDART(`fnlttSinglAcntAll` 3개년 금액·XBRL 계정 ID, `document.xml` 본문), 없으면 DART 홈페이지 공시 화면. 받은 공시는 `data/snapshots/`에 저장해 다음부터 네트워크 없이 쓴다.
2. **AutoRAG 색인**: `corpus/standard`(기준서 문단 하나 = 파일 하나), `corpus/company`(이 회사 공시 칸), `corpus/firm`(내부자료)을 프로젝트 전용 설정(`autorag/config.json`, `AUTORAG_CONFIG`)으로 `autorag lite refresh`. 이 PC의 다른 AutoRAG 색인은 건드리지 않는다.
3. **주요 영업활동(49문단, B30~B41)**: 판단석이 none/invest/finance/both를 공시 인용과 함께 제안한다. 전제는 사람이 정한다(화면에서 골라 다시 변환).
4. **계정마다**: `autorag lite retrieve`로 근거 묶음 → 분류석 → 감사석·반증석(동시, 서로 모름) → `judge.py`가 원문 대조로 확정 / 검토 필요 / 보류 / 근거 없음.
5. **3개년 손익계산서**: 범주별 합, 영업손익, 재무손익 및 법인세 차감 전 손익. 기간마다 세전이익·당기순이익이 보고 금액과 같은지 검산하고, 현행 영업이익 → 1118호 영업손익 차이표를 만든다. 기타포괄손익은 그대로 아래에 붙인다. CSV로 받는다.

| 판정 | 조건 |
|---|---|
| 확정 | 분류석 인용이 모두 근거 원문에 있고, 문단이 기준서 코퍼스에 있고, 감사석·반증석 이의 없음 |
| 검토 필요 | 반증석이 근거를 인용해 다른 범주를 제시했거나 감사석이 문제를 지적 |
| 보류 | 분류석이 보류라고 답했거나, 반증석이 근거와 함께 「원천에 따라 갈림」을 지적 |
| 근거 없음 | 인용 문장이 원문에 없거나 코퍼스에 없는 문단 → 분류를 버리고 보류 칸으로 |

화면 맨 위에 AutoRAG 검색 횟수(대체 경로 포함)와 Qwen 모델별 호출·토큰이 찍히고, 계정 상세에 좌석별 모델 ID가 붙는다.

## 실행
```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env        (QWEN_API_KEY 필수, OPENDART_API_KEY 선택)
npm i -g @autorag/librarian   (AutoRAG CLI. 없으면 키워드 검색으로 대체되고 화면에 그렇게 표시된다)
.venv\Scripts\python -m uvicorn app.server:app --port 8118
```
http://127.0.0.1:8118 에서 회사명(공시 표기, 예: 현대자동차)·연도·연결/별도를 넣는다.

명령줄:
```
.venv\Scripts\python -m app.convert 삼성전자 2025                 (연결, 주요 영업활동은 AI 제안값)
.venv\Scripts\python -m app.convert 키움증권 2025 --mode both
.venv\Scripts\python -m app.convert LG 2025 --separate --fetch-only  (공시만 받아 원자료 검산, Qwen 불필요)
.venv\Scripts\python -m unittest discover tests                  (오프라인 자가 검사)
.venv\Scripts\python -m eval.run                                  (A/B 채점)
```

## 회계법인 내부자료 넣기
`corpus/firm/`에 마크다운이나 텍스트로 넣는다(감사조서 요약, 회계정책 문서, 계정 명세, 외화 포지션 메모 등). 다음 변환 때 색인되고 근거 카드에 「내부자료」로 표시된다. 이 폴더는 저장소에 올라가지 않는다.

## 평가
`eval/gold.tsv`에 사람이 기준서를 보고 단 정답(회사·연도·계정·정답 범주)을 넣고 `python -m eval.run`. A = 분류석 단독(판정 전 답), B = 패널 + 원문 대조. 범주 정확도, 근거 없는 답 비율, 부호검정 p값을 낸다. 한 번의 변환 결과로 A와 B를 함께 채점한다.

## 한계
- 기준서 코퍼스는 AASB 18 공개본(문단 번호가 IFRS 18·K-IFRS 1118호와 같음)을 읽고 쓴 **한국어 요지**다(`data/standard_paras.md`). 공식 번역문이 아니다.
- 「기타수익」처럼 여러 계정이 묶인 줄은 주석 내역으로 쪼개지 않고 한 줄로 판정한다.
- DART 홈페이지 경로의 손익계산서 표 읽기는 단순하다(이름 칸 뒤 숫자 칸 셋). 읽기가 틀리면 원자료 검산이 「실패」로 드러난다.
- 전표·계정과목 수준 분리, 현금흐름표, 경영진이 정의한 성과측정치(MPM) 공시는 하지 않는다.
- `autorag search`(모델이 큐레이션하는 깊은 검색)는 쓰지 않는다. 프로젝트 설정에 모델을 두지 않았다.
