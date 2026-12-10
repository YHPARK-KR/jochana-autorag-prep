import { z } from "zod";

// ── 데이터 ──────────────────────────────────────────────
export const Segment = z.object({ grapheme: z.string().min(1), phoneme: z.string().min(1) });
export type Segment = z.infer<typeof Segment>;

export const WordEntry = z.object({
  id: z.string(),
  word: z.string().min(1),
  level: z.number().int().min(1).max(5),
  ipa: z.string(),
  segments: z.array(Segment).min(1),
  focus_phonemes: z.array(z.string()),
  meaning_ko: z.string(),
});
export type WordEntry = z.infer<typeof WordEntry>;

// 앞뒤 슬래시(/æ/)를 떼어 음소만 남긴다
const Ipa = z.string().trim().min(1).max(8).transform((s) => s.replace(/^\/|\/$/g, ""));

// ── AutoRAG ─────────────────────────────────────────────
export const Passage = z.object({ content: z.string(), source: z.string(), score: z.number().optional() });
export type Passage = z.infer<typeof Passage>;

// AutoRAG API 서버 POST /v1/retrieve 응답
export const AutoRagHttpResponse = z.object({
  passages: z.array(z.object({ doc_id: z.string().optional(), content: z.string(), score: z.number().optional() })),
});

// `autorag lite retrieve --json` 출력
export const AutoRagCliResponse = z.object({
  results: z.array(z.object({ content: z.string(), source: z.string().optional(), score: z.number().optional() })),
});

// ── POST /api/lesson/next ───────────────────────────────
export const LessonRequest = z.object({
  weak_phoneme: Ipa,
  level: z.number().int().min(1).max(5),
  exclude: z.array(z.string().max(20)).max(50).optional(),
});
export type LessonRequest = z.infer<typeof LessonRequest>;

// Qwen이 돌려줘야 하는 JSON (Strict)
export const QwenLessonPick = z.strictObject({
  word: z.string().min(1),
  card_tips: z.array(z.strictObject({ ipa: Ipa, tip_ko: z.string().min(1).max(200) })).max(4),
  coach_note_ko: z.string().min(1).max(300),
});
export type QwenLessonPick = z.infer<typeof QwenLessonPick>;

export const PhonemeCard = z.object({ ipa: z.string(), slug: z.string(), say: z.string(), tip_ko: z.string() });
export type PhonemeCard = z.infer<typeof PhonemeCard>;

export const SoundDot = z.object({
  index: z.number().int(),
  grapheme: z.string(),
  phoneme: z.string(),
  slug: z.string(),
  say: z.string(),
  char_start: z.number().int(),
  char_end: z.number().int(),
});
export type SoundDot = z.infer<typeof SoundDot>;

export const LessonResponse = z.object({
  level: z.number().int(),
  weak_phoneme: z.string(),
  phoneme_cards: z.array(PhonemeCard).min(1).max(4),
  word_card: z.object({ word: z.string(), ipa: z.string(), meaning_ko: z.string(), segments: z.array(Segment) }),
  sound_dots: z.array(SoundDot),
  coach_note_ko: z.string(),
  source: z.enum(["qwen", "fallback"]),
  retrieval_source: z.enum(["autorag-http", "autorag-cli", "mock"]),
});
export type LessonResponse = z.infer<typeof LessonResponse>;

// ── POST /api/pronunciation/evaluate ────────────────────
export const EvaluateRequest = z
  .object({
    word: z.string().min(1).max(20),
    transcript: z.string().max(100).optional(),
    audio_base64: z.string().max(2_000_000).optional(), // 16kHz mono wav, 약 4초면 충분
  })
  .refine((r) => r.transcript || r.audio_base64, { message: "transcript 또는 audio_base64가 필요해요" });
export type EvaluateRequest = z.infer<typeof EvaluateRequest>;

export const QwenEval = z.strictObject({
  phonemes: z.array(z.strictObject({ index: z.number().int().min(0), ok: z.boolean(), heard: z.string().nullable() })),
  feedback_ko: z.string().min(1).max(500),
});
export type QwenEval = z.infer<typeof QwenEval>;

export const QwenFeedback = z.strictObject({ feedback_ko: z.string().min(1).max(500) });

export const PhonemeResult = z.object({
  index: z.number().int(),
  grapheme: z.string(),
  expected: z.string(),
  heard: z.string().nullable(),
  ok: z.boolean(),
});
export type PhonemeResult = z.infer<typeof PhonemeResult>;

export const EvaluateResponse = z.object({
  word: z.string(),
  heard_text: z.string().nullable(),
  results: z.array(PhonemeResult),
  feedback_ko: z.string(),
  tips: z.array(z.object({ phoneme: z.string(), guide_ko: z.string() })),
  method: z.enum(["qwen-audio", "transcript"]),
  feedback_source: z.enum(["qwen", "fallback"]),
  estimated: z.literal(true),
});
export type EvaluateResponse = z.infer<typeof EvaluateResponse>;
