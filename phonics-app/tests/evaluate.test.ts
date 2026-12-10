import { test } from "node:test";
import assert from "node:assert/strict";
import { compareTranscript, normalizeHeard } from "../lib/evaluate.ts";

const ship = [
  { grapheme: "sh", phoneme: "ʃ" },
  { grapheme: "i", phoneme: "ɪ" },
  { grapheme: "p", phoneme: "p" },
];
const sip = [
  { grapheme: "s", phoneme: "s" },
  { grapheme: "i", phoneme: "ɪ" },
  { grapheme: "p", phoneme: "p" },
];

test("정확히 들리면 모두 성공", () => {
  assert.deepEqual(compareTranscript("ship", ship, "Ship.").map((r) => r.ok), [true, true, true]);
});

test("DB에 있는 다른 단어면 음소끼리 비교 (ship → sip: /ʃ/ 실패)", () => {
  const r = compareTranscript("ship", ship, "sip", sip);
  assert.deepEqual(r.map((x) => x.ok), [false, true, true]);
  assert.equal(r[0].heard, "s");
});

test("DB에 없으면 같은 위치 철자끼리 비교", () => {
  const r = compareTranscript("ship", ship, "shap");
  assert.deepEqual(r.map((x) => x.ok), [true, false, true]);
});

test("DB에 없는 단어는 앞뒤 같은 철자를 맞춘다 (ship → sip: sh만 실패)", () => {
  const r = compareTranscript("ship", ship, "sip");
  assert.deepEqual(r.map((x) => x.ok), [false, true, true]);
  assert.equal(r[0].heard, "s");
});

test("모음만 틀리면 모음만 실패 (thin → then)", () => {
  const thin = [
    { grapheme: "th", phoneme: "θ" },
    { grapheme: "i", phoneme: "ɪ" },
    { grapheme: "n", phoneme: "n" },
  ];
  const r = compareTranscript("thin", thin, "then");
  assert.deepEqual(r.map((x) => x.ok), [true, false, true]);
  assert.equal(r[1].heard, "e");
});

test("너무 짧게 들리면 뒤 음소는 heard 없음", () => {
  const r = compareTranscript("ship", ship, "sh");
  assert.deepEqual(r.map((x) => x.heard), ["sh", null, null]);
});

test("인식 문장은 첫 단어만, 소문자 알파벳만", () => {
  assert.equal(normalizeHeard("  Thin, please "), "thin");
});
