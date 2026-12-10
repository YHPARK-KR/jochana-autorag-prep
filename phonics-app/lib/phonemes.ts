import curriculum from "@/data/phonics_curriculum.json";
import type { Segment, SoundDot } from "@/lib/schemas";

export type PhonemeInfo = (typeof curriculum.phonemes)[number];

const byIpa = new Map(curriculum.phonemes.map((p) => [p.ipa, p]));

export const FOCUS_PHONEMES = curriculum.focus_phonemes;
export const LEVELS = curriculum.levels;

export function phonemeInfo(ipa: string): PhonemeInfo {
  return byIpa.get(ipa) ?? { ipa, slug: ipa, say: ipa, kind: "consonant", tip_ko: "" };
}

// 각 철자 조각이 단어 안에서 차지하는 글자 범위를 계산해 도트 데이터로 만든다
export function buildSoundDots(segments: Segment[]): SoundDot[] {
  let pos = 0;
  return segments.map((s, index) => {
    const info = phonemeInfo(s.phoneme);
    const dot = { index, grapheme: s.grapheme, phoneme: s.phoneme, slug: info.slug, say: info.say, char_start: pos, char_end: pos + s.grapheme.length };
    pos += s.grapheme.length;
    return dot;
  });
}
