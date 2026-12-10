"use client";

import { useRef, useState } from "react";
import { playPhoneme, speak } from "@/lib/audio";
import type { SoundDot } from "@/lib/schemas";

/** 도트 색: 기본 빨강, 평가 결과가 있으면 초록/빨강 */
export function dotColor(state: "idle" | "ok" | "bad" | "active") {
  return { idle: "bg-red-500", ok: "bg-emerald-500", bad: "bg-red-500 ring-4 ring-red-200", active: "bg-amber-400 scale-125" }[state];
}

export default function BlendingBoard({ word, dots }: { word: string; dots: SoundDot[] }) {
  const [lit, setLit] = useState<Set<number>>(new Set());
  const [busy, setBusy] = useState(false);
  const visited = useRef<number[]>([]);
  const dragging = useRef(false);

  async function playDot(d: SoundDot) {
    setLit((s) => new Set(s).add(d.index));
    await playPhoneme(d.slug, d.say);
    setLit((s) => {
      const n = new Set(s);
      n.delete(d.index);
      return n;
    });
  }

  async function blendAll() {
    if (busy) return;
    setBusy(true);
    for (const d of dots) await playDot(d);
    setLit(new Set(dots.map((d) => d.index)));
    await speak(word, 0.75);
    setLit(new Set());
    setBusy(false);
  }

  // 드래그: 왼쪽→오른쪽으로 새 도트를 지날 때마다 그 음소를 재생, 모두 순서대로 지나면 단어 전체 발음
  function dotAt(x: number, y: number) {
    const el = document.elementFromPoint(x, y)?.closest<HTMLElement>("[data-dot]");
    return el ? Number(el.dataset.dot) : null;
  }
  function onPointerDown(e: React.PointerEvent) {
    dragging.current = true;
    visited.current = [];
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
    const i = dotAt(e.clientX, e.clientY);
    if (i !== null) {
      visited.current = [i]; // 도트 하나 클릭 = 그 음소 재생
      playDot(dots[i]);
    }
  }
  function visit(x: number, y: number) {
    const i = dotAt(x, y);
    if (i === null || visited.current.includes(i)) return;
    if (i !== (visited.current.at(-1) ?? -1) + 1) return; // 바로 오른쪽 도트만 인정
    visited.current.push(i);
    globalThis.speechSynthesis?.cancel();
    playDot(dots[i]);
  }
  async function onPointerUp() {
    if (!dragging.current) return;
    dragging.current = false;
    if (visited.current[0] === 0 && visited.current.length === dots.length && dots.length > 1) {
      setBusy(true);
      setLit(new Set(dots.map((d) => d.index)));
      await new Promise((r) => setTimeout(r, 350));
      await speak(word, 0.75);
      setLit(new Set());
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col items-center gap-6">
      <div
        className="flex select-none items-end justify-center gap-1 rounded-3xl bg-white px-8 py-8 shadow-inner sm:gap-3"
        style={{ touchAction: "none" }}
        onPointerDown={onPointerDown}
        onPointerMove={(e) => dragging.current && visit(e.clientX, e.clientY)}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
      >
        {dots.map((d) => (
          <div key={d.index} className="flex flex-col items-center gap-4">
            <span
              className={`font-sans text-7xl font-bold tracking-wide transition-colors sm:text-8xl ${lit.has(d.index) ? "text-amber-500" : "text-slate-800"}`}
            >
              {d.grapheme}
            </span>
            <button
              data-dot={d.index}
              onClick={(e) => {
                if (e.detail === 0) playDot(d); // 키보드(Enter/Space)로 눌렀을 때만; 마우스는 pointer 처리
              }}
              aria-label={`${d.grapheme} /${d.phoneme}/ 소리`}
              className={`h-9 w-9 rounded-full transition-transform focus:outline-none focus-visible:ring-4 focus-visible:ring-sky-300 ${dotColor(lit.has(d.index) ? "active" : "idle")}`}
            />
            <span className="font-mono text-sm text-slate-500">/{d.phoneme}/</span>
          </div>
        ))}
      </div>
      <p className="text-center text-sm text-slate-600">도트(●)를 하나씩 눌러 보고, 왼쪽에서 오른쪽으로 쓸어서 소리를 이어 보세요.</p>
      <button
        onClick={blendAll}
        disabled={busy}
        className="rounded-full bg-sky-600 px-6 py-2.5 font-semibold text-white shadow hover:bg-sky-700 disabled:opacity-50"
      >
        ▶ 이어 읽기
      </button>
    </div>
  );
}
