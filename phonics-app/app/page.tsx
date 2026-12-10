"use client";

import { useCallback, useEffect, useState } from "react";
import BlendingBoard from "@/components/BlendingBoard";
import PhonemeCardDeck from "@/components/PhonemeCardDeck";
import PronunciationCoach from "@/components/PronunciationCoach";
import { FOCUS_PHONEMES, LEVELS } from "@/lib/phonemes";
import type { LessonResponse } from "@/lib/schemas";

function Stage({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-4 rounded-3xl bg-slate-50 p-5 sm:p-7">
      <h2 className="flex items-center gap-3 text-lg font-bold text-slate-800">
        <span className="flex h-8 w-8 items-center justify-center rounded-full bg-sky-600 text-sm text-white">{n}</span>
        {title}
      </h2>
      {children}
    </section>
  );
}

export default function Home() {
  const [level, setLevel] = useState(1);
  const [weak, setWeak] = useState("æ");
  const [lesson, setLesson] = useState<LessonResponse | null>(null);
  const [history, setHistory] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    async (exclude: string[]) => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetch("/api/lesson/next", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ weak_phoneme: weak, level, exclude }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error ?? `오류 ${res.status}`);
        setLesson(data);
        setHistory((h) => [...h, data.word_card.word].slice(-10));
      } catch (e) {
        setError((e as Error).message);
      } finally {
        setLoading(false);
      }
    },
    [weak, level],
  );

  useEffect(() => {
    load([]);
  }, [load]);

  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-8">
      <header className="flex flex-col gap-4">
        <div>
          <h1 className="text-3xl font-extrabold text-slate-900">소리 도트 파닉스</h1>
          <p className="text-slate-600">알파벳 이름 대신 소리(발음기호)를 먼저 익히고, 도트를 따라 이어 읽어요.</p>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-slate-500">레벨</span>
            <select value={level} onChange={(e) => setLevel(Number(e.target.value))} className="rounded-lg border border-slate-300 bg-white px-3 py-2">
              {LEVELS.map((l) => (
                <option key={l.level} value={l.level}>
                  {l.level}. {l.title}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="text-slate-500">약한 소리</span>
            <select value={weak} onChange={(e) => setWeak(e.target.value)} className="rounded-lg border border-slate-300 bg-white px-3 py-2 font-mono">
              {FOCUS_PHONEMES.map((p) => (
                <option key={p} value={p}>
                  /{p}/
                </option>
              ))}
            </select>
          </label>
          <button
            onClick={() => load(history)}
            disabled={loading}
            className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-700 disabled:opacity-50"
          >
            다음 단어 →
          </button>
        </div>
      </header>

      {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {!lesson && loading && <p className="text-slate-500">수업을 준비하고 있어요…</p>}

      {lesson && (
        <div key={lesson.word_card.word} className={`flex flex-col gap-6 ${loading ? "opacity-60" : ""}`}>
          <Stage n={1} title="오늘의 소리 카드">
            <PhonemeCardDeck cards={lesson.phoneme_cards} weak={lesson.weak_phoneme} />
          </Stage>

          <Stage n={2} title="사운드 도트로 이어 읽기">
            <BlendingBoard word={lesson.word_card.word} dots={lesson.sound_dots} />
            <p className="text-center text-sm text-slate-500">
              <span className="font-mono">{lesson.word_card.ipa}</span> · {lesson.word_card.meaning_ko}
            </p>
            <p className="rounded-xl bg-white p-3 text-sm text-slate-700">💡 {lesson.coach_note_ko}</p>
          </Stage>

          <Stage n={3} title="발음 테스트 & AI 코치">
            <PronunciationCoach word={lesson.word_card.word} dots={lesson.sound_dots} />
          </Stage>

          <p className="text-center text-xs text-slate-400">
            단어 선택: {lesson.source === "qwen" ? "Qwen" : "규칙 기반(키 없음)"} · 검색: {lesson.retrieval_source}
          </p>
        </div>
      )}
    </main>
  );
}
