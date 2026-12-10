import { readFileSync } from "node:fs";
import path from "node:path";
import { WordEntry } from "@/lib/schemas";

const dataDir = path.join(process.cwd(), "data");

let words: WordEntry[] | null = null;
export function loadWords(): WordEntry[] {
  words ??= readFileSync(path.join(dataDir, "g2p_phonics_db.jsonl"), "utf8")
    .split("\n")
    .filter(Boolean)
    .map((line) => WordEntry.parse(JSON.parse(line)));
  return words;
}

export function findWord(word: string): WordEntry | undefined {
  const w = word.trim().toLowerCase();
  return loadWords().find((e) => e.word === w);
}

export type GuideSection = { phoneme: string; text: string };
let guide: GuideSection[] | null = null;
// korean_ipa_guide.md 를 "## /x/ ..." 섹션 단위로 나눈다
export function guideSections(): GuideSection[] {
  guide ??= readFileSync(path.join(dataDir, "korean_ipa_guide.md"), "utf8")
    .split(/^## /m)
    .slice(1)
    .map((s) => ({ phoneme: s.match(/^\/(.+?)\//)?.[1] ?? "", text: "## " + s.trim() }));
  return guide;
}

export function guideFor(phoneme: string): string | undefined {
  return guideSections().find((g) => g.phoneme === phoneme)?.text;
}
