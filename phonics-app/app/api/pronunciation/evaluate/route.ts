import { NextResponse } from "next/server";
import { retrieve } from "@/lib/autorag";
import { findWord, guideFor } from "@/lib/data";
import { compareTranscript, normalizeHeard } from "@/lib/evaluate";
import { phonemeInfo } from "@/lib/phonemes";
import { audioJson, chatJson } from "@/lib/qwen";
import { EvaluateRequest, EvaluateResponse, QwenEval, QwenFeedback, type PhonemeResult } from "@/lib/schemas";

export async function POST(req: Request) {
  const parsed = EvaluateRequest.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return NextResponse.json({ error: parsed.error.issues[0]?.message ?? "잘못된 요청" }, { status: 400 });
  const { word, transcript, audio_base64 } = parsed.data;

  const entry = findWord(word);
  if (!entry) return NextResponse.json({ error: `DB에 없는 단어예요: ${word}` }, { status: 404 });
  const segs = entry.segments;

  // 1) 오디오가 있으면 Qwen-Omni로 음소별 판정 시도
  let results: PhonemeResult[] | null = null;
  let method: "qwen-audio" | "transcript" = "transcript";
  let feedback: string | null = null;
  if (audio_base64) {
    const ev = await audioJson(
      QwenEval,
      audio_base64,
      `학습자가 영어 단어 "${entry.word}" ${entry.ipa} 를 읽은 녹음이다. 음소 목록(index: 철자 → 목표 음소):
${segs.map((s, i) => `${i}: ${s.grapheme} → /${s.phoneme}/`).join("\n")}
각 음소를 목표대로 발음했는지 판정하고, 아래 JSON 객체 하나만 출력한다.
{"phonemes": [{"index": 0, "ok": true, "heard": "<들린 음소 IPA 또는 null>"}], "feedback_ko": "<한국어로 친절하게, 틀린 음소의 혀 위치·입 모양 교정 2~3문장>"}`,
    );
    // 음소 수가 맞지 않으면 신뢰하지 않는다
    if (ev && ev.phonemes.length === segs.length && ev.phonemes.every((p, i) => p.index === i)) {
      results = segs.map((s, i) => ({ index: i, grapheme: s.grapheme, expected: s.phoneme, heard: ev.phonemes[i].heard, ok: ev.phonemes[i].ok }));
      method = "qwen-audio";
      feedback = ev.feedback_ko;
    }
  }

  // 2) 아니면 음성 인식 텍스트로 비교
  if (!results) {
    if (!transcript)
      return NextResponse.json({ error: "오디오 평가를 쓸 수 없고 음성 인식 결과도 없어요. 다시 녹음하거나 들린 단어를 직접 입력해 주세요." }, { status: 422 });
    results = compareTranscript(entry.word, segs, transcript, findWord(normalizeHeard(transcript))?.segments);
  }

  // 3) 틀린 음소의 조음 가이드를 AutoRAG에서 찾아 피드백을 만든다
  const wrong = results.filter((r) => !r.ok);
  const tips = await Promise.all(
    [...new Set(wrong.map((r) => r.expected))].map(async (ph) => {
      const { passages } = await retrieve(`/${ph}/ ${ph} 혀 위치 입 모양 교정`, 3);
      const guide = passages.find((p) => p.content.includes(`/${ph}/`) && !p.content.startsWith("{"))?.content ?? guideFor(ph) ?? phonemeInfo(ph).tip_ko;
      return { phoneme: ph, guide_ko: guide };
    }),
  );

  let feedback_source: "qwen" | "fallback" = feedback ? "qwen" : "fallback";
  if (!feedback && wrong.length) {
    const fb = await chatJson(
      QwenFeedback,
      `너는 한국어로 말하는 친절한 영어 발음 코치다. 조음 가이드 근거만 사용해 {"feedback_ko": "..."} JSON 하나로 답한다. 2~3문장, 칭찬 한 마디로 시작하고 혀 위치와 입 모양을 구체적으로 말한다.`,
      `목표 단어: ${entry.word} ${entry.ipa}\n들린 단어: ${transcript ?? "(알 수 없음)"}\n틀린 음소: ${wrong
        .map((r) => `${r.grapheme} → 목표 /${r.expected}/, 들림 ${r.heard ? `"${r.heard}"` : "없음"}`)
        .join("; ")}\n\n[조음 가이드]\n${tips.map((t) => t.guide_ko).join("\n\n")}`,
    );
    if (fb) {
      feedback = fb.feedback_ko;
      feedback_source = "qwen";
    }
  }
  if (!feedback) {
    feedback = wrong.length
      ? `좋은 시도예요! ${wrong.map((r) => `'${r.grapheme}' /${r.expected}/`).join(", ")} 소리를 다시 연습해 봐요. ${wrong
          .map((r) => phonemeInfo(r.expected).tip_ko)
          .join(" ")}`
      : `완벽해요! '${entry.word}'의 모든 소리를 정확하게 이어 읽었어요.`;
  }

  return NextResponse.json(
    EvaluateResponse.parse({
      word: entry.word,
      heard_text: transcript ?? null,
      results,
      feedback_ko: feedback,
      tips,
      method,
      feedback_source,
      estimated: true,
    }),
  );
}
