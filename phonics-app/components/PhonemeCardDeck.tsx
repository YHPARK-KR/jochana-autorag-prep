"use client";

import { useState } from "react";
import { playPhoneme } from "@/lib/audio";
import type { PhonemeCard } from "@/lib/schemas";

export default function PhonemeCardDeck({ cards, weak }: { cards: PhonemeCard[]; weak: string }) {
  const [active, setActive] = useState<string | null>(null);

  async function play(c: PhonemeCard) {
    setActive(c.ipa);
    await playPhoneme(c.slug, c.say);
    setActive(null);
  }

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {cards.map((c) => (
        <button
          key={c.ipa}
          onClick={() => play(c)}
          aria-label={`${c.ipa} 소리 듣기`}
          className={`flex flex-col items-center gap-2 rounded-2xl border-2 bg-white p-4 text-left shadow-sm transition hover:-translate-y-0.5 hover:shadow-md focus:outline-none focus-visible:ring-4 focus-visible:ring-sky-300 ${
            active === c.ipa ? "border-sky-500 ring-4 ring-sky-200" : c.ipa === weak ? "border-rose-300" : "border-slate-200"
          }`}
        >
          <span className="font-mono text-4xl font-semibold text-slate-800">/{c.ipa}/</span>
          {c.ipa === weak && <span className="rounded-full bg-rose-100 px-2 py-0.5 text-xs font-medium text-rose-700">집중 음소</span>}
          <span className="text-xs leading-relaxed text-slate-600">{c.tip_ko}</span>
          <span className="text-xs text-sky-600">🔊 눌러서 듣기</span>
        </button>
      ))}
    </div>
  );
}
