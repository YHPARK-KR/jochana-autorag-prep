import { NextResponse } from "next/server";
import { retrieve } from "@/lib/autorag";
import { findWord, guideFor, loadWords } from "@/lib/data";
import { buildSoundDots, phonemeInfo } from "@/lib/phonemes";
import { chatJson } from "@/lib/qwen";
import { LessonRequest, LessonResponse, QwenLessonPick, WordEntry } from "@/lib/schemas";

const SYSTEM = `너는 한국 어린이와 초보 학습자를 위한 영어 파닉스 튜터다.
주어진 후보 단어 중에서만 다음 학습 단어 하나를 고르고, 아래 JSON 객체 하나만 출력한다. 다른 키를 넣지 않는다.
{"word": "<후보 중 하나>", "card_tips": [{"ipa": "<음소, 슬래시 없이>", "tip_ko": "<혀·입 모양 한 문장>"}], "coach_note_ko": "<이 단어를 고른 이유와 연습 포인트 1~2문장>"}
card_tips 는 고른 단어의 음소마다 하나씩, 최대 4개. 조음 가이드 근거를 따르고 지어내지 않는다.`;

export async function POST(req: Request) {
  const parsed = LessonRequest.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return NextResponse.json({ error: parsed.error.issues[0]?.message ?? "잘못된 요청" }, { status: 400 });
  const { weak_phoneme, level, exclude = [] } = parsed.data;

  // 1) AutoRAG 검색: 취약 음소 조음 가이드 + 관련 단어
  const { passages, source: retrieval_source } = await retrieve(`/${weak_phoneme}/ ${weak_phoneme} 조음 가이드 level ${level}`);

  // 2) 후보: 검색된 단어 줄 + DB에서 취약 음소를 포함한 단어. 레벨이 가까운 순, 최근 단어 제외
  const fromRag = passages.flatMap((p) => {
    try {
      const w = WordEntry.safeParse(JSON.parse(p.content));
      return w.success ? [w.data] : [];
    } catch {
      return [];
    }
  });
  const hasWeak = (w: WordEntry) => w.segments.some((s) => s.phoneme === weak_phoneme);
  const pool = [...fromRag, ...loadWords().filter(hasWeak)].filter((w, i, a) => a.findIndex((x) => x.word === w.word) === i);
  let candidates = pool.filter((w) => w.level <= level && !exclude.includes(w.word));
  if (!candidates.length) candidates = pool.filter((w) => !exclude.includes(w.word));
  if (!candidates.length) candidates = loadWords().filter((w) => w.level <= level && !exclude.includes(w.word));
  if (!candidates.length) candidates = loadWords();
  candidates = candidates.sort((a, b) => Math.abs(a.level - level) - Math.abs(b.level - level)).slice(0, 8);

  // 3) Qwen이 후보 중 하나를 고른다. DB에 없는 단어를 내면 버리고 규칙 기반으로 대체
  const guideText = passages.filter((p) => p.source.includes("guide") || p.content.startsWith("## ")).map((p) => p.content).join("\n\n") || guideFor(weak_phoneme) || "";
  const pick = await chatJson(
    QwenLessonPick,
    SYSTEM,
    `학습자 레벨: ${level}\n취약 음소: /${weak_phoneme}/\n최근 학습해 제외할 단어: ${exclude.join(", ") || "없음"}\n\n[후보 단어]\n${candidates
      .map((w) => `${w.word} ${w.ipa} (레벨 ${w.level}, ${w.meaning_ko})`)
      .join("\n")}\n\n[조음 가이드 검색 결과]\n${guideText}`,
  );
  const chosen = (pick && candidates.find((w) => w.word === pick.word.trim().toLowerCase())) || candidates[Math.floor(Math.random() * candidates.length)];
  const entry = findWord(chosen.word) ?? chosen;

  // 4) 카드: 단어의 음소 + 취약 음소, 최대 4개. 팁은 Qwen 것이 있으면 쓰고 없으면 커리큘럼 기본 문구
  const ipas = [...new Set([...entry.segments.map((s) => s.phoneme), weak_phoneme])].slice(0, 4);
  const phoneme_cards = ipas.map((ipa) => {
    const info = phonemeInfo(ipa);
    const tip = pick?.card_tips.find((t) => t.ipa === ipa)?.tip_ko ?? info.tip_ko;
    return { ipa, slug: info.slug, say: info.say, tip_ko: tip };
  });

  const body = LessonResponse.parse({
    level,
    weak_phoneme,
    phoneme_cards,
    word_card: { word: entry.word, ipa: entry.ipa, meaning_ko: entry.meaning_ko, segments: entry.segments },
    sound_dots: buildSoundDots(entry.segments),
    coach_note_ko:
      (pick && pick.word.toLowerCase() === entry.word && pick.coach_note_ko) ||
      `/${weak_phoneme}/ 소리가 들어간 '${entry.word}'로 연습해요. 도트를 하나씩 누른 뒤 왼쪽에서 오른쪽으로 쓸어 이어 읽어 보세요.`,
    source: pick && pick.word.toLowerCase() === entry.word ? "qwen" : "fallback",
    retrieval_source,
  });
  return NextResponse.json(body);
}
