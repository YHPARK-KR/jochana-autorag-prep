import type { PhonemeResult, Segment } from "./schemas.ts";

/** 인식된 첫 단어를 소문자 알파벳만 남겨 정리한다 */
export function normalizeHeard(text: string): string {
  return (text.trim().split(/\s+/)[0] ?? "").toLowerCase().replace(/[^a-z]/g, "");
}

/**
 * 음성 인식 결과(단어)와 목표 단어를 음소 단위로 비교한다.
 * heardSegments: 들린 단어가 DB에 있으면 그 단어의 분절. 길이가 같으면 음소끼리, 아니면 같은 위치의 철자끼리 비교한다.
 */
export function compareTranscript(word: string, target: Segment[], heardText: string, heardSegments?: Segment[] | null): PhonemeResult[] {
  const heard = normalizeHeard(heardText);
  const base = (s: Segment, i: number) => ({ index: i, grapheme: s.grapheme, expected: s.phoneme });

  if (heard === word) return target.map((s, i) => ({ ...base(s, i), heard: s.phoneme, ok: true }));

  if (heardSegments && heardSegments.length === target.length)
    return target.map((s, i) => ({ ...base(s, i), heard: heardSegments[i].phoneme, ok: heardSegments[i].phoneme === s.phoneme }));

  // 앞뒤로 같은 철자는 맞은 것으로 보고, 가운데 다른 부분에 걸친 조각만 틀린 것으로 본다 (ship ↔ sip: sh만 틀림)
  let pre = 0;
  while (pre < Math.min(word.length, heard.length) && word[pre] === heard[pre]) pre++;
  let suf = 0;
  const maxSuf = Math.min(word.length, heard.length) - pre;
  while (suf < maxSuf && word[word.length - 1 - suf] === heard[heard.length - 1 - suf]) suf++;

  let pos = 0;
  let firstBad = true;
  return target.map((s, i) => {
    const start = pos;
    const end = (pos += s.grapheme.length);
    const ok = end <= pre || start >= word.length - suf;
    if (ok) return { ...base(s, i), heard: s.grapheme, ok };
    // 틀린 구간에서 들린 철자는 첫 틀린 조각에만 붙인다
    const chunk = firstBad ? heard.slice(Math.min(start, pre), heard.length - suf) : "";
    firstBad = false;
    return { ...base(s, i), heard: chunk || null, ok };
  });
}
