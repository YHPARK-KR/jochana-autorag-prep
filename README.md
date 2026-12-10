<!-- design-basis: k1118-copilot/web/DESIGN.md (hallmark: furrow) — 그림 색은 이 파일 토큰만 쓴다 -->
# K-IFRS 1118호 전환 코파일럿

**회계법인이 지금 당장 고객사마다 만들어야 하는 K-IFRS 1118호 3개년 비교 손익계산서를, 회사명 하나로 근거와 함께 만든다.**

![전환 전과 전환 후 포괄손익계산서를 좌우로 비교한 실제 화면(현대자동차 2025 연결)](k1118-copilot/docs/img/02-전환전후.png)

Build with Qwen: AutoRAG Hackathon 2026 자유 아이디어 트랙, 팀 jochana(박윤환, 이경민)

[![시연 영상 2분 40초: 누르면 유튜브에서 재생됩니다](k1118-copilot/docs/img/00-시연영상.png)](https://youtu.be/64NKJWd93fw)

**▶ 시연 영상(2분 40초, 위 그림을 누르면 재생): https://youtu.be/64NKJWd93fw**

## 1. 해결할 문제: 시행까지 3주

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontFamily':'Pretendard, -apple-system, Apple SD Gothic Neo, Malgun Gothic, sans-serif','cScale0':'#e9e4d9','cScaleLabel0':'#14110f','cScale1':'#fc6b33','cScaleLabel1':'#14110f','cScale2':'#14110f','cScaleLabel2':'#f5f1ea','cScale3':'#14110f','cScaleLabel3':'#f5f1ea'}}}%%
timeline
    2026-10-13 : 금감원, 실제 숫자로 새 기준 재무제표와 비교정보를 미리 산출·검증하라고 안내
    2026-12-10 : 오늘, 시행 3주 전
    2027-01-01 : K-IFRS 1118호 의무 적용 시작
    2027 1분기 : 12월 결산 상장사 첫 1118호 분기 재무제표
```

- K-IFRS 1118호(IFRS 18)는 2027년 1월 1일 이후 시작하는 회계연도부터 의무 적용된다. 12월 결산 상장사는 2027년 1분기 재무제표부터 새 기준으로 낸다.
- 손익의 모든 수익·비용을 영업·투자·재무·법인세·중단영업 다섯 범주로 다시 나누고, 영업손익의 뜻도 바뀐다.
- 소급 적용이라 비교 표시하는 과거 연도까지 새 기준으로 다시 만들어야 한다. 사업보고서에 실리는 3개년 손익계산서를 모두 다시 짠다.
- 같은 「이자수익」도 회사의 주요 영업활동(고객 금융 제공, 자산 투자)에 따라 범주가 갈린다. 매핑표 한 장으로 끝나지 않고, 계정마다 기준서 문단과 회사 공시, 감사조서를 근거로 판단해야 한다.
- 이 판단을 회계사가 고객사마다 계정 수십 개씩 손으로 하고 있다. 마감은 3주 뒤다.

출처: 금융감독원 2026-10-13 도입 준비 안내([한울회계법인 정리](https://www.crowe.com/kr/news/news20261126_kr))

## 2. 하는 일

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontFamily':'Pretendard, -apple-system, Apple SD Gothic Neo, Malgun Gothic, sans-serif','lineColor':'#58514c'}}}%%
flowchart LR
    A["DART 공시<br/>(24곳 저장본)"] --> B["AutoRAG 색인<br/>기준서, 공시, 내부자료<br/>임베딩 Qwen text-embedding-v4"]
    B --> C["autorag lite retrieve<br/>계정마다 근거 묶음"]
    C --> D["분류석<br/>qwen4-max"]
    D --> E["감사석<br/>qwen3.8-max"]
    D --> F["반증석<br/>qwen4-35b-a3b"]
    E --> G["judge.py<br/>인용을 원문과 대조"]
    F --> G
    G --> H["3개년 검산<br/>전환 전, 전환 후 표"]
    G -. 보류 계정 .-> I["AutoRAG Agent<br/>autorag search<br/>판단 모델 qwen4-max"]
    I --> J["회계사가 범주 확정"]
    classDef qwen fill:#fed8c4,stroke:#14110f,color:#14110f
    classDef rag fill:#d3edd7,stroke:#14110f,color:#14110f
    classDef code fill:#e9e4d9,stroke:#14110f,color:#14110f
    class D,E,F qwen
    class B,C,I rag
    class A,G,H,J code
```

1. 회사명과 연도를 넣으면 DART 공시에서 손익계산서와 주석을 읽는다.
2. 계정마다 AutoRAG로 기준서 문단, 그 회사 공시, 회계법인 내부자료를 찾는다.
3. Qwen 세 자리가 서로의 답을 모른 채 답한다. 분류석이 범주와 인용을 내고, 감사석이 인용을 검토하고, 반증석이 반대 근거를 찾는다.
4. 최종 판정은 코드가 한다. 인용 문장이 원문에 실제로 있는지, 문단 번호가 기준서에 있는지 대조해 확정, 검토 필요, 보류, 근거 없음으로 나눈다.
5. 3개년 모두 세전이익과 당기순이익이 공시 금액과 같은지 검산하고, 전환 전과 전환 후 포괄손익계산서를 좌우로 보여 준다. CSV로 받는다.
6. 성격이 섞인 계정(외환차이, 금융수익 등)은 「보류」로 남기고, 회계사가 AutoRAG Agent로 근거를 더 찾은 뒤 직접 정한다.

| 판정 | 뜻 | 화면 |
|---|---|---|
| 확정 | 인용이 모두 원문에 있고 감사석과 반증석 이의 없음 | 그대로 반영 |
| 검토 필요 | 반증석이나 감사석이 근거를 들어 이의 | 회계사 확인 |
| 보류 | 한 줄에 성격이 다른 금액이 섞임 | 「회계사 판단 필요」 칸 |
| 근거 없음 | 인용이 원문에 없거나 없는 문단 | 분류를 버리고 보류로 |

## 3. 사용 모델과 용도 (Qwen API)

![화면의 Qwen API 연결 칸과 실시간 호출 기록](k1118-copilot/docs/img/01-qwen-연결.png)

| 자리 | 모델 | 용도 |
|---|---|---|
| 주요 영업활동 판단석 | qwen4-max | 회사가 고객 금융 제공이나 자산 투자를 주요 영업활동으로 하는지 공시 인용과 함께 제안 |
| 분류석 | qwen4-max | 계정 하나를 범주로 분류하고 기준서 문단 번호와 원문 인용을 냄 |
| 인용 감사석 | qwen3.8-max | 분류석 인용이 그 범주를 정말 뒷받침하는지 검토 |
| 반증석 | qwen4-35b-a3b | 분류석 답을 보지 않고 반대 근거를 찾음(다른 모델로 편향을 나눔) |
| 대체 | qwen3.8-max | 위 호출이 실패하거나 형식이 틀리면 한 번 더 |
| AutoRAG Agent 판단 모델 | qwen4-max | `autorag search`에서 검색어 생성, 근거 선택, 재검증 |
| **AutoRAG 검색 임베딩** | **text-embedding-v4** | 기준서, 공시, 내부자료 조각을 Qwen 임베딩 API로 벡터화(1024차원), 계정마다 검색어도 같은 모델로 임베딩 |

- Qwen API는 OpenAI 호환 `/chat/completions`로 부른다(`k1118-copilot/app/qwen.py`). 생각 모드는 끄고 JSON으로 받는다.
- 화면 「Qwen API 연결」 칸에서 키를 입력하고(서버 메모리에만 둠) 「연결 시험」으로 실제 호출을 한 번 해 볼 수 있다. 오른쪽 「실시간 호출 기록」에 좌석별 호출이 모델, 걸린 시간, 토큰과 함께 쌓인다.

## 4. AutoRAG 사용 위치

| 언제 | 명령 | 코드 |
|---|---|---|
| 변환 시작 때 색인 | `autorag lite refresh` (기준서 69, 회사 공시, 내부자료 8 파일) | `k1118-copilot/app/corpus.py` |
| 계정마다 근거 검색 | `autorag lite retrieve --json` (밀집 **Qwen text-embedding-v4 API** + 희소 KURE 하이브리드) | `k1118-copilot/app/retrieve.py` |
| 보류 계정 재조사 | `autorag search --json` (AutoRAG Agent, 판단 모델 Qwen) | `k1118-copilot/app/agent.py`, `app/agent_api.py`, `web/agent.js` |

- **분석부터 검색까지 전부 Qwen이다.** 검색 임베딩(text-embedding-v4), 계정 판단 좌석(qwen4-max, qwen3.8-max, qwen4-35b-a3b), AutoRAG Agent의 판단 모델(qwen4-max)이 모두 같은 Qwen API 키 하나로 돈다.
- 설정은 프로젝트 전용 `autorag/config.json`(`AUTORAG_CONFIG`)이다. Agent 판단 모델은 `provider: qwen`, 검색 임베딩은 `openai:text-embedding-v4`(OpenAI 호환 `/v1/embeddings`)로 지정하고 키는 `apiKeyEnv: QWEN_API_KEY` 이름만 적는다. 서버가 시작할 때 `app/agent.py`의 `ensure_qwen_embedder()`가 이 설정을 맞춘다(`K1118_EMBEDDER=local`이면 로컬 Qwen3-Embedding-0.6B).
- AutoRAG Agent는 한 번에 2∼4분 걸린다(실측 184∼255초). 찾은 답은 `results/agent/`에 저장해 같은 질문은 바로 다시 보여 주고, 「다시 찾기」로 새로 찾는다.

## 5. 실행 방법

```bash
cd k1118-copilot
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
cp .env.example .env                             # QWEN_API_KEY 필수, OPENDART_API_KEY 선택
npm install                                      # 프로젝트 안에 AutoRAG CLI(@autorag/librarian) 설치
.venv/bin/python -m uvicorn app.server:app --port 8118
```

http://127.0.0.1:8118 에서 회사명(예: 현대자동차), 연도, 연결/별도를 넣고 「변환」을 누른다. 키는 화면의 「API 키 입력」으로 넣어도 된다.

- 키 없이 끝까지 돌려 보기: `.venv/bin/python -m unittest tests.test_demo` (Qwen 자리에 가짜 좌석, 검색·판정·검산은 실제 코드)
- 정답 세트 채점: `.venv/bin/python -m eval.run`

## 6. 실제로 돌려 본 결과

| 회사(2025) | 분류한 계정 | 3개년 검산 | 판정 |
|---|---|---|---|
| 누리온로보틱스(가상, 정답 16줄) | 16 | 통과 | 정답 대비 범주 정확도: 분류석 단독 100%, 패널+원문 대조 100%, 근거 없는 답 0건 |
| 현대자동차 연결 | 8 | 통과 | 확정 3, 검토 필요 2, 보류 3 |
| 키움증권 연결 | 21 | 통과 | 확정 5, 검토 필요 5, 보류 10, 근거 없음 1 |
| IBK기업은행 연결 | 20 | 통과 | 확정 5, 검토 필요 5, 보류 9, 근거 없음 1 |

- 주요 회사 24곳의 2025 사업보고서 공시를 `k1118-copilot/data/snapshots/`에 미리 받아 두었고, 전부 원자료 3개년 검산을 통과했다.
- 결과는 초안이며 실무자 검토가 필요하다. 한계와 상세 설계는 [k1118-copilot/README.md](k1118-copilot/README.md)에 있다.
