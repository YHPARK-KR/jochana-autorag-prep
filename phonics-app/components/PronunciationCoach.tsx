"use client";

import { useRef, useState } from "react";
import { dotColor } from "@/components/BlendingBoard";
import { blobToWavBase64 } from "@/lib/wav";
import type { EvaluateResponse, SoundDot } from "@/lib/schemas";

const MAX_MS = 4000;

// 크롬·사파리의 음성 인식 (TS 기본 타입에 없음)
type Recognition = { lang: string; maxAlternatives: number; onresult: ((e: any) => void) | null; onerror: (() => void) | null; start(): void; stop(): void };
function makeRecognition(): Recognition | null {
  const C = (globalThis as any).SpeechRecognition ?? (globalThis as any).webkitSpeechRecognition;
  if (!C) return null;
  const r: Recognition = new C();
  r.lang = "en-US";
  r.maxAlternatives = 1;
  return r;
}

export default function PronunciationCoach({ word, dots }: { word: string; dots: SoundDot[] }) {
  const [recording, setRecording] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<EvaluateResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [typed, setTyped] = useState("");
  const stopRef = useRef<() => void>(() => {});

  async function evaluate(body: { transcript?: string; audio_base64?: string }) {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/pronunciation/evaluate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ word, ...body }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error ?? `평가 실패 (${res.status})`);
      setResult(data);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  async function startRecording() {
    setResult(null);
    setError(null);
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setError("마이크를 쓸 수 없어요. 브라우저 마이크 권한을 확인하거나 아래에 들린 단어를 직접 입력해 테스트하세요.");
      return;
    }
    const chunks: Blob[] = [];
    const rec = new MediaRecorder(stream);
    let transcript = "";
    const sr = makeRecognition();
    if (sr) {
      sr.onresult = (e) => (transcript = e.results[0]?.[0]?.transcript ?? "");
      sr.onerror = () => {};
      try {
        sr.start();
      } catch {}
    }
    rec.ondataavailable = (e) => chunks.push(e.data);
    rec.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      setRecording(false);
      sr?.stop();
      await new Promise((r) => setTimeout(r, 600)); // 음성 인식 최종 결과 대기
      let audio_base64: string | undefined;
      try {
        audio_base64 = await blobToWavBase64(new Blob(chunks, { type: rec.mimeType }));
      } catch {
        audio_base64 = undefined;
      }
      if (!audio_base64 && !transcript) {
        setError("녹음을 처리하지 못했어요. 다시 녹음해 주세요.");
        return;
      }
      evaluate({ audio_base64, transcript: transcript || undefined });
    };
    const timer = setTimeout(() => rec.state === "recording" && rec.stop(), MAX_MS);
    stopRef.current = () => {
      clearTimeout(timer);
      if (rec.state === "recording") rec.stop();
    };
    rec.start();
    setRecording(true);
  }

  const resultFor = (i: number) => result?.results.find((r) => r.index === i);

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-center gap-3">
        <button
          onClick={recording ? () => stopRef.current() : startRecording}
          disabled={loading}
          className={`flex items-center gap-2 rounded-full px-6 py-3 font-semibold text-white shadow disabled:opacity-50 ${
            recording ? "animate-pulse bg-red-600" : "bg-slate-800 hover:bg-slate-900"
          }`}
        >
          {recording ? "■ 멈추기 (최대 4초)" : "🎙 녹음하고 평가받기"}
        </button>
        <form
          className="flex items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (typed.trim()) evaluate({ transcript: typed.trim() });
          }}
        >
          <label htmlFor="typed" className="text-xs text-slate-500">
            마이크 없이 테스트: 들린 단어
          </label>
          <input
            id="typed"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            placeholder={`예: ${word}`}
            className="w-28 rounded-lg border border-slate-300 px-2 py-1.5 text-sm"
          />
          <button disabled={loading} className="rounded-lg bg-slate-200 px-3 py-1.5 text-sm font-medium hover:bg-slate-300 disabled:opacity-50">
            평가
          </button>
        </form>
      </div>

      {loading && <p className="text-center text-sm text-slate-500">AI 코치가 듣고 있어요…</p>}
      {error && <p role="alert" className="rounded-xl bg-amber-50 p-3 text-sm text-amber-800">{error}</p>}

      {result && (
        <div className="flex flex-col gap-4 rounded-2xl bg-white p-5 shadow-sm">
          <div className="flex items-end justify-center gap-3">
            {dots.map((d) => {
              const r = resultFor(d.index);
              return (
                <div key={d.index} className="flex flex-col items-center gap-2">
                  <span className={`text-5xl font-bold ${r?.ok === false ? "text-red-600" : "text-slate-800"}`}>{d.grapheme}</span>
                  <span
                    className={`h-7 w-7 rounded-full ${dotColor(r ? (r.ok ? "ok" : "bad") : "idle")}`}
                    aria-label={`${d.grapheme}: ${r?.ok ? "성공" : "다시 연습"}`}
                  />
                  <span className="font-mono text-xs text-slate-500">
                    /{d.phoneme}/{r && !r.ok && r.heard ? ` → ${r.heard}` : ""}
                  </span>
                </div>
              );
            })}
          </div>
          <div className="flex flex-wrap justify-center gap-2 text-xs">
            {result.heard_text && <span className="rounded-full bg-slate-100 px-2 py-0.5">들린 말: “{result.heard_text}”</span>}
            <span className="rounded-full bg-slate-100 px-2 py-0.5">판정: {result.method === "qwen-audio" ? "Qwen 오디오" : "음성 인식 비교"}</span>
            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-amber-800">AI 추정 결과</span>
          </div>
          <p className="rounded-xl bg-sky-50 p-4 leading-relaxed text-slate-800">🧑‍🏫 {result.feedback_ko}</p>
          {result.tips.map((t) => (
            <details key={t.phoneme} className="rounded-xl border border-slate-200 p-3 text-sm">
              <summary className="cursor-pointer font-medium">/{t.phoneme}/ 조음 가이드</summary>
              <p className="mt-2 whitespace-pre-wrap text-slate-600">{t.guide_ko}</p>
            </details>
          ))}
        </div>
      )}
    </div>
  );
}
