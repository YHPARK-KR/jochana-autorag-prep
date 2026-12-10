# k1118-copilot

K-IFRS 1118호(IFRS 18) 전환 때 회계사가 만들어야 하는 **3개년 비교 손익계산서 초안**을 만든다. 손익 계정마다 기준서 문단·회사 공시·회계법인 내부자료를 **AutoRAG**로 찾고, **Qwen** 좌석 세 개(분류·인용 감사·반증)가 서로 모르게 답한 뒤, 인용이 원문에 실제로 있는지와 3개년 합계가 보고 금액과 같은지는 **코드가 판정**한다. 결과는 초안이며 실무자 검토가 필요하다.

처리 흐름도: [docs/architecture.html](docs/architecture.html) · 판정 순서도: [docs/judge-flow.html](docs/judge-flow.html) · 계정 한 줄 시퀀스: [docs/sequence.html](docs/sequence.html) · 진행 계획표: [docs/plan.html](docs/plan.html) · 설계 메모: [설계.md](설계.md) · **시연 대본(3분)**: [docs/demo-script.md](docs/demo-script.md)

## 왜
- 1118호는 손익을 영업·투자·재무·법인세·중단영업 범주로 다시 나누고, 소급 적용이라 사업보고서에 실리는 3개년을 모두 새 기준으로 다시 짜야 한다.
- 선례가 없다. 모델 하나에 물으면 문단 번호를 지어내거나, 「지금 영업수익 안에 있으니 영업」처럼 근거가 틀린 답을 낸다. 영업손익 숫자가 바뀌는 일이라 틀린 답 하나가 손해다.
- 회계법인은 이미 재무제표·감사조서·회계정책 문서를 갖고 있다. 이것을 근거로 함께 검색하면 공시만으로는 「보류」인 계정(외환차이·파생상품 등)도 근거 있는 제안이 된다.

## 흐름
1. **수집**: DART 홈페이지 공시 화면(키 불필요)에서 손익계산서 표와 사업의 내용·주석을 받고, 실패하면 OpenDART 인증키가 있을 때 OpenDART(`fnlttSinglAcntAll`, `document.xml`)로 받는다. 2025 사업보고서부터 OpenDART 응답의 줄 순서가 표 순서와 달라 홈페이지를 먼저 쓴다. 받은 공시는 `data/snapshots/`에 저장해 다음부터 네트워크 없이 바로 쓴다(주요 회사는 미리 받아 둠).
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

## 사용 모델과 용도 (Qwen API, OpenAI 호환 엔드포인트)
| 자리 | 기본 모델 | 용도 | 바꾸는 환경변수 |
|---|---|---|---|
| 주요 영업활동 판단석 | qwen4-max | 회사가 자산 투자·고객 금융 제공을 주요 영업활동으로 하는지 공시 인용과 함께 제안 | `K1118_MAIN_MODEL` |
| 분류석 | qwen4-max | 계정 하나를 영업·투자·재무·보류로 분류, 문단 번호와 원문 인용 | `K1118_CLASSIFY_MODEL` |
| 인용 감사석 | qwen3.8-max | 분류석 인용이 그 범주를 정말 뒷받침하는지 검토(범주는 새로 정하지 않음) | `K1118_AUDIT_MODEL` |
| 반증석 | qwen4-35b-a3b | 분류석 답을 보지 않고 반대 근거(원천 혼재·다른 범주)를 찾음. 다른 크기의 모델로 편향을 나눔 | `K1118_REFUTE_MODEL` |
| 대체 | qwen3.8-max | 위 모델 호출이 실패하면 한 번 더 | `K1118_FALLBACK_MODEL` |
| AutoRAG Agent 판단 모델 | qwen4-max | 계정 상세의 「AutoRAG Agent로 더 찾기」(`autorag search`)에서 검색어 생성·근거 선택·재검증 | `K1118_AGENT_MODEL` |

검색은 AutoRAG(`@autorag/librarian`)가 맡는다. 변환 중 계정마다 `autorag lite retrieve`, 계정 상세에서는 AutoRAG Agent(`autorag search`)를 부른다.

## 시연: 가상 회사와 가상 회계법인
- 공시: `data/snapshots/누리온로보틱스_2025_CFS.json`. 산업용 로봇 제조사이면서 종속기업이 고객 할부금융을 제공한다(B32(b)). 그래서 65·56문단의 회계정책 선택, 외환차이 원천 혼재(B65~B68), 투자부동산·관계기업이 한 회사 안에 다 나온다.
- 내부자료: `corpus/firm/가상_다온_*.md` 7종. 전환 방법론, 주요 영업활동 판단 메모, 1차 계정 매핑표(일부러 넣은 오류 2건과 매니저 검토 의견 포함), 손익 원천 감사조서, 고객 회계정책 PBC, 외환차이 기술검토 메모, AutoRAG 색인용 작성 표준.
- 정답: `eval/gold.tsv`의 누리온로보틱스 16줄. 시나리오를 설계하며 정한 답이다.
- 키 없이 끝까지 돌려 보기: `.venv\Scripts\python -m unittest tests.test_demo`. Qwen 자리에는 원문만 인용하는 가짜 좌석을 넣고, 검색·판정·3개년 검산은 실제 코드로 돈다.
- 영상 대본: [docs/demo-script.md](docs/demo-script.md)

## 실행
```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env        (QWEN_API_KEY 필수, OPENDART_API_KEY 선택)
npm install                   (프로젝트 안에 AutoRAG CLI 설치. Microsoft Store 파이썬은 전역 npm 설치를 못 본다. 없으면 키워드 검색으로 대체되고 화면에 그렇게 표시된다)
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
`corpus/firm/`에 마크다운이나 텍스트로 넣는다(감사조서 요약, 회계정책 문서, 계정 명세, 외화 포지션 메모 등). 다음 변환 때 색인되고 근거 카드에 「내부자료」로 표시된다. 이 폴더는 저장소에 올라가지 않는다(시연용 `가상_*.md`만 예외). 실제 업무에는 시연 파일을 지우고 쓴다.

## 평가
`eval/gold.tsv`에 사람이 기준서를 보고 단 정답(회사·연도·계정·정답 범주)을 넣고 `python -m eval.run`. A = 분류석 단독(판정 전 답), B = 패널 + 원문 대조. 범주 정확도, 근거 없는 답 비율, 부호검정 p값을 낸다. 한 번의 변환 결과로 A와 B를 함께 채점한다.

## 한계
- 기준서 코퍼스는 AASB 18 공개본(문단 번호가 IFRS 18·K-IFRS 1118호와 같음)을 읽고 쓴 **한국어 요지**다(`data/standard_paras.md`). 공식 번역문이 아니다.
- 「기타수익」처럼 여러 계정이 묶인 줄은 주석 내역으로 쪼개지 않고 한 줄로 판정한다.
- DART 홈페이지 경로의 손익계산서 표 읽기는 단순하다(이름 칸 뒤 숫자 칸 셋). 읽기가 틀리면 원자료 검산이 「실패」로 드러난다.
- 전표·계정과목 수준 분리, 현금흐름표, 경영진이 정의한 성과측정치(MPM) 공시는 하지 않는다.
- 변환의 계정별 검색은 빠른 `lite retrieve`를 쓰고, 느린 AutoRAG Agent(`autorag search`)는 사람이 계정 상세에서 눌렀을 때만 부른다.
- AutoRAG Agent 한 번에 2∼4분이 걸려(실측 184∼255초), 찾은 답은 `results/agent/`에 저장해 같은 질문은 바로 다시 보여 준다. 새로 찾으려면 「다시 찾기」를 누른다.
