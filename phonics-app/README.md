# 소리 도트 파닉스 (MVP)

알파벳 이름 대신 음소(IPA)를 먼저 익히고, 단어 아래 사운드 도트(●)를 따라 소리를 이어 읽는 파닉스 웹 앱.
Next.js App Router 풀스택 + AutoRAG 검색 + Qwen(DashScope OpenAI 호환).

```bash
npm install
cp .env.example .env.local   # 비워 두면 mock 검색 + 규칙 기반으로 동작
npm run dev                  # http://localhost:3000
npm run seed                 # data/g2p_phonics_db.jsonl 재생성 + 검증
npm test                     # 발음 비교 로직 테스트
```

## 구조
```
app/page.tsx                         3단계 화면 (소리 카드 → 도트 블렌딩 → 발음 테스트)
app/api/lesson/next/route.ts         AutoRAG 검색 → 후보 단어 → Qwen 선택(JSON) → 카드·도트
app/api/pronunciation/evaluate/...   Qwen-Omni 오디오 판정 또는 음성 인식 비교 → 가이드 검색 → 교정 피드백
components/                          PhonemeCardDeck, BlendingBoard, PronunciationCoach
lib/schemas.ts                       Zod 스키마 (요청·응답·Qwen JSON·AutoRAG 응답)
lib/autorag.ts                       Retriever: http | cli | mock (실패하면 mock)
lib/qwen.ts                          텍스트 JSON(재시도 1회) / 오디오(스트리밍)
lib/evaluate.ts                      음성 인식 결과 ↔ 목표 음소 비교 (순수 함수)
data/                                g2p_phonics_db.jsonl(50단어), korean_ipa_guide.md, phonics_curriculum.json
scripts/build-seed.mjs               단어표 → jsonl 생성 + 검증
```

## AutoRAG
- `AUTORAG_MODE=http`: `POST {AUTORAG_API_URL}/v1/retrieve` `{query, top_k}` → `{passages:[{doc_id, content, score}]}`
- `AUTORAG_MODE=cli`: `autorag lite retrieve <q> --top-k k --json` 를 `AUTORAG_WORKSPACE`에서 실행
- `data/` 의 세 파일을 AutoRAG에 올리면 된다. 단어 줄은 JSON 그대로 검색되어야 후보로 쓰인다.

## 알아 둘 한계
- 음소 소리: `public/phonemes/{slug}.mp3`(slug는 curriculum의 `slug`, 예: `ae.mp3`, `sh.mp3`)가 없으면 TTS가 힌트("sss", "a, apple")를 읽는다. 순수 음가가 아니므로 실제 학습용이면 녹음 파일을 넣는다.
- 오디오 판정: `qwen2-audio-instruct`는 DashScope 네이티브 엔드포인트용이라, compatible-mode에서는 Qwen-Omni(`QWEN_AUDIO_MODEL`)를 쓴다. 음소 정렬(forced alignment)이 아니므로 결과는 "AI 추정"이다.
- 음성 인식 비교는 크롬/사파리의 SpeechRecognition에 의존한다. 마이크가 없으면 화면의 "들린 단어" 입력칸으로 테스트한다.
